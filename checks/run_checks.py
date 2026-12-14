"""
Load the CSVs into SQLite, run every check in checks.sql, and write:
  output/flags.csv        the fix list (one row per problem found)
  output/results.json     summary numbers the dashboard reads
It also scores the checks against data/raw/planted_errors.csv (the errors we
planted on purpose), so we know how many they catch and how many they get wrong.

Run:  python checks/run_checks.py
"""
import csv
import json
import math
import os
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "output")
os.makedirs(OUT, exist_ok=True)

SETTINGS = {
    "yield_min": 0.18, "yield_max": 0.36,      # biochar kg / feedstock kg
    "temp_min": 450, "temp_max": 750,          # deg C
    "max_kg_per_acre": 400,
    "max_speed_kmh": 60,
    "lat_min": 17.70, "lat_max": 18.25, "lon_min": 78.00, "lon_max": 78.55,
}

# What each check means for the credit claim, and what the field team should do.
CHECKS = {
    "batch_overdrawn":            ("Critical", "Credits at risk: more biochar claimed as applied than was produced.",
                                   "Ops lead: reconcile delivery slips for this batch; void duplicate entries."),
    "yield_out_of_range":         ("Critical", "Production figure is implausible, so the batch total is unreliable.",
                                   "Facility: recheck scale logs for feedstock and biochar weight."),
    "delivery_before_production": ("Critical", "Delivery logged before the batch existed.",
                                   "Field officer: correct the batch ID or the delivery time."),
    "duplicate_farmer":           ("Critical", "Same farmer counted twice; inflates farmer numbers and payouts.",
                                   "Data team: merge the two farmer IDs and move deliveries to the original."),
    "gps_outside_area":           ("Major", "Application location cannot be verified.",
                                   "Field officer: revisit or re-capture GPS at the plot."),
    "impossible_travel":          ("Major", "Officer could not have been at both places; one record is likely backfilled.",
                                   "Supervisor: call the officer and confirm both deliveries."),
    "missing_consent":            ("Major", "No signed consent; record cannot go into the claim.",
                                   "Field officer: get the form signed on the next visit."),
    "application_rate_outlier":   ("Major", "Rate far above normal; likely a typo in kg or acres.",
                                   "Field officer: confirm bag count and plot size with the farmer."),
    "kiln_temp_out_of_range":     ("Major", "Pyrolysis may not meet the method's conditions.",
                                   "Facility: check thermocouple data for this batch."),
    "missing_photo":              ("Minor", "Evidence gap for the auditor.",
                                   "Field officer: upload the photo from the phone gallery."),
}
LABELS = {
    "batch_overdrawn": "Batch over-drawn", "yield_out_of_range": "Yield out of range",
    "delivery_before_production": "Delivered before produced", "duplicate_farmer": "Duplicate farmer",
    "gps_outside_area": "GPS outside project area", "impossible_travel": "Impossible travel",
    "missing_consent": "Missing consent", "application_rate_outlier": "Application rate outlier",
    "kiln_temp_out_of_range": "Kiln temperature", "missing_photo": "Missing photo",
}


def km(lat1, lon1, lat2, lon2):
    if None in (lat1, lon1, lat2, lon2):
        return None
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    d = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(d))


def read(name):
    with open(os.path.join(RAW, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


NUMERIC = {"feedstock_kg", "biochar_kg", "peak_temp_c", "moisture_pct", "plot_lat", "plot_lon",
           "plot_acres", "gps_lat", "gps_lon"}


def load(con, table, rows):
    cols = list(rows[0].keys())
    con.execute(f"DROP TABLE IF EXISTS {table}")
    con.execute(f"CREATE TABLE {table} ({', '.join(c + (' REAL' if c in NUMERIC else ' TEXT') for c in cols)})")
    con.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(cols))})",
                    [[(float(r[c]) if c in NUMERIC and r[c] != "" else r[c]) for c in cols] for r in rows])


def main():
    batches, farmers, deliveries = read("batches.csv"), read("farmers.csv"), read("deliveries.csv")
    db = os.path.join(ROOT, "data", "biochar.db")
    con = sqlite3.connect(db)
    con.create_function("km", 4, km)
    load(con, "batches", batches)
    load(con, "farmers", farmers)
    load(con, "deliveries", deliveries)
    con.execute("DROP TABLE IF EXISTS settings")
    con.execute("CREATE TABLE settings (k TEXT PRIMARY KEY, v REAL)")
    con.executemany("INSERT INTO settings VALUES (?, ?)", SETTINGS.items())
    con.commit()

    sql = open(os.path.join(ROOT, "checks", "checks.sql"), encoding="utf-8").read()
    blocks = re.split(r"^-- name: (\w+)\s*$", sql, flags=re.M)[1:]
    d_by_id = {d["delivery_id"]: d for d in deliveries}

    flags = []
    for name, body in zip(blocks[::2], blocks[1::2]):
        sev, why, fix = CHECKS[name]
        for rtype, rid, officer, detail in con.execute(body).fetchall():
            ts = d_by_id[rid]["delivered_ts"] if rtype == "delivery" else ""
            flags.append({"check": name, "check_label": LABELS[name], "severity": sev,
                          "record_type": rtype, "record_id": rid, "officer_id": officer or "",
                          "date": ts[:10], "detail": detail, "why_it_matters": why, "suggested_fix": fix})

    sev_rank = {"Critical": 0, "Major": 1, "Minor": 2}
    flags.sort(key=lambda f: (sev_rank[f["severity"]], f["check"], f["record_id"]))
    with open(os.path.join(OUT, "flags.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(flags[0].keys()))
        w.writeheader()
        w.writerows(flags)

    # ---------- score against planted errors
    planted = read("planted_errors.csv")
    truth = defaultdict(set)
    for p in planted:
        truth[p["error_type"]].add(p["record_id"])
    found = defaultdict(set)
    for fl in flags:
        found[fl["check"]].add(fl["record_id"])
    scoring = []
    for c in CHECKS:
        tp = len(found[c] & truth[c])
        fp = len(found[c] - truth[c])
        fn = len(truth[c] - found[c])
        scoring.append({"check": c, "label": LABELS[c], "severity": CHECKS[c][0], "planted": len(truth[c]),
                        "flagged": len(found[c]), "caught": tp, "false_alarms": fp, "missed": fn,
                        "false_alarm_ids": sorted(found[c] - truth[c]), "missed_ids": sorted(truth[c] - found[c])})
    all_truth = {(p["error_type"], p["record_id"]) for p in planted}
    all_found = {(fl["check"], fl["record_id"]) for fl in flags}
    tp = len(all_truth & all_found)

    # ---------- officer view (delivery-level flags only)
    per_officer = Counter(d["officer_id"] for d in deliveries)
    flagged_deliv = defaultdict(set)
    for fl in flags:
        if fl["record_type"] == "delivery":
            flagged_deliv[fl["officer_id"]].add(fl["record_id"])
    officers = []
    for o in sorted(per_officer):
        n = per_officer[o]
        k = len(flagged_deliv[o])
        officers.append({"officer_id": o, "deliveries": n, "flagged": k, "rate": round(k / n, 4)})
    rates = sorted(x["rate"] for x in officers)
    median = (rates[len(rates) // 2 - 1] + rates[len(rates) // 2]) / 2
    for x in officers:
        x["outlier"] = x["rate"] > 2.5 * median

    # ---------- weekly trend
    def week(ts):
        d = datetime.fromisoformat(ts)
        return d.strftime("%G-W%V")
    weekly_total = Counter(week(d["delivered_ts"]) for d in deliveries)
    weekly_flag = Counter()
    seen = set()
    for fl in flags:
        if fl["record_type"] == "delivery" and fl["record_id"] not in seen:
            seen.add(fl["record_id"])
            weekly_flag[week(d_by_id[fl["record_id"]]["delivered_ts"])] += 1
    weeks = [{"week": w, "deliveries": weekly_total[w], "flagged": weekly_flag[w]} for w in sorted(weekly_total)]

    # ---------- mass balance and headline numbers
    produced = sum(float(b["biochar_kg"]) for b in batches)
    delivered = sum(float(d["biochar_kg"]) for d in deliveries)
    flagged_ids = {fl["record_id"] for fl in flags}
    bad_batches = {fl["record_id"] for fl in flags if fl["record_type"] == "batch" and fl["severity"] == "Critical"}
    blocking = {fl["record_id"] for fl in flags if fl["record_type"] == "delivery" and fl["severity"] != "Minor"}
    clean_deliv = [d for d in deliveries if d["delivery_id"] not in blocking and d["batch_id"] not in bad_batches]
    claimable = sum(float(d["biochar_kg"]) for d in clean_deliv)

    results = {
        "generated_at": datetime.now().isoformat(timespec="minutes"),
        "settings": SETTINGS,
        "totals": {
            "batches": len(batches), "farmers": len(farmers), "deliveries": len(deliveries),
            "biochar_produced_kg": round(produced), "biochar_delivered_kg": round(delivered),
            "claimable_kg": round(claimable), "held_kg": round(delivered - claimable),
            "flags": len(flags), "records_flagged": len(flagged_ids),
            "critical": sum(f["severity"] == "Critical" for f in flags),
            "major": sum(f["severity"] == "Major" for f in flags),
            "minor": sum(f["severity"] == "Minor" for f in flags),
            "period_start": min(d["delivered_ts"] for d in deliveries)[:10],
            "period_end": max(d["delivered_ts"] for d in deliveries)[:10],
        },
        "scoring": {"planted": len(all_truth), "caught": tp, "false_alarms": len(all_found - all_truth),
                    "missed": len(all_truth - all_found), "by_check": scoring},
        "officers": officers, "officer_median_rate": median, "weeks": weeks,
    }
    with open(os.path.join(OUT, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"{len(flags)} flags on {len(flagged_ids)} records")
    print(f"planted {len(all_truth)} | caught {tp} | false alarms {len(all_found - all_truth)} | missed {len(all_truth - all_found)}")
    for s in scoring:
        print(f"  {s['check']:28s} planted {s['planted']:3d}  caught {s['caught']:3d}  false {s['false_alarms']:3d}  missed {s['missed']:3d}"
              + (f"  FP:{s['false_alarm_ids'][:5]}" if s['false_alarms'] else "")
              + (f"  MISS:{s['missed_ids'][:5]}" if s['missed'] else ""))
    print("officers:", [(o["officer_id"], f"{o['rate']:.0%}", "OUTLIER" if o["outlier"] else "") for o in officers])


if __name__ == "__main__":
    main()
