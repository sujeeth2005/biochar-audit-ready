"""
Generate a SIMULATED dataset for a corn-cob biochar project.

Context (public): Varaha's Puro.earth-listed facility in Kothur, Medak, Telangana
converts corn cob waste into biochar that is given to nearby farmers as a soil
amendment. Every number below is simulated. No real Varaha, farmer or field data
is used. Names are invented.

Outputs (data/raw/):
  batches.csv        one row per production batch at the facility
  farmers.csv        registered farmers
  deliveries.csv     biochar deliveries from a batch to a farmer's plot
  field_notes.csv    free-text notes field officers typed (Telugu / Hindi / English)
  planted_errors.csv ground truth: which records we broke on purpose, and how
  note_labels.csv    ground truth label for every field note (kept apart from the notes)

Run:  python data/generate.py
"""
import csv
import math
import os
import random
from datetime import datetime, timedelta

SEED = 42
rng = random.Random(SEED)

OUT = os.path.join(os.path.dirname(__file__), "raw")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- settings
START = datetime(2026, 9, 1)
DAYS = 91                      # one simulated quarter: Sep-Nov 2026
BATCHES_PER_DAY = 2
N_FARMERS = 620
N_OFFICERS = 8
PROBLEM_OFFICER = "FO-07"      # most planted field errors go to this officer

from config import AREA, FACILITY, MANDALS  # noqa: E402

FIRST = ["Ramesh", "Lakshmi", "Srinivas", "Padma", "Venkatesh", "Anjali", "Raju",
         "Sujatha", "Mahesh", "Saritha", "Krishna", "Swapna", "Narsimha", "Kavitha",
         "Yadagiri", "Manjula", "Balraj", "Renuka", "Mallesh", "Bhavani", "Shekar",
         "Jyothi", "Prakash", "Sunitha", "Anil", "Vijaya", "Ravi", "Shanthi",
         "Sathaiah", "Radha", "Kistaiah", "Pushpa", "Ramulu", "Yellamma"]
LAST = ["Goud", "Reddy", "Yadav", "Naik", "Rao", "Mudiraj", "Kurma", "Chary",
        "Banoth", "Bheemreddy", "Pittala", "Kummari", "Boya", "Erukala"]

OFFICERS = [f"FO-{i:02d}" for i in range(1, N_OFFICERS + 1)]


def km(a, b):
    """Great-circle distance in km between (lat, lon) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    d = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(d))


def jitter(lat, lon, spread_km=3.0):
    dlat = rng.uniform(-spread_km, spread_km) / 111.0
    dlon = rng.uniform(-spread_km, spread_km) / (111.0 * math.cos(math.radians(lat)))
    return round(lat + dlat, 5), round(lon + dlon, 5)


def write(name, rows, fields):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


planted = []   # (table, record_id, error_type, detail)


def plant(table, rid, etype, detail=""):
    planted.append({"table": table, "record_id": rid, "error_type": etype, "detail": detail})


# ---------------------------------------------------------------- batches
batches = []
for d in range(DAYS):
    day = START + timedelta(days=d)
    for k in range(BATCHES_PER_DAY):
        start = day + timedelta(hours=6 + 10 * k)
        end = start + timedelta(hours=rng.uniform(6.5, 8.5))
        feed = round(rng.uniform(2200, 3800), 0)        # corn cob in, kg (dry)
        y = rng.uniform(0.22, 0.31)                     # simulated normal yield band
        batches.append({
            "batch_id": f"B{d * BATCHES_PER_DAY + k + 1:04d}",
            "start_ts": start.isoformat(timespec="minutes"),
            "end_ts": end.isoformat(timespec="minutes"),
            "feedstock": "corn cob",
            "feedstock_kg": feed,
            "biochar_kg": round(feed * y, 0),
            "peak_temp_c": round(rng.uniform(520, 680), 0),
            "moisture_pct": round(rng.uniform(8, 14), 1),
            "operator": rng.choice(["OP-A", "OP-B", "OP-C"]),
        })

# planted batch errors
for b in rng.sample(batches[10:], 5):
    y = rng.choice([rng.uniform(0.08, 0.15), rng.uniform(0.42, 0.55)])
    b["biochar_kg"] = round(b["feedstock_kg"] * y, 0)
    plant("batches", b["batch_id"], "yield_out_of_range", f"yield {y:.0%}")
rest = [b for b in batches[10:] if b["batch_id"] not in {p["record_id"] for p in planted}]
for b in rng.sample(rest, 4):
    t = rng.choice([rng.uniform(300, 380), rng.uniform(820, 900), 0])
    b["peak_temp_c"] = round(t, 0)
    plant("batches", b["batch_id"], "kiln_temp_out_of_range", f"{t:.0f} C")

# ---------------------------------------------------------------- farmers
farmers = []
used_phones = set()
officer_mandals = {o: [] for o in OFFICERS}
for i, m in enumerate(MANDALS):
    officer_mandals[OFFICERS[i % N_OFFICERS]].append(m)

for i in range(N_FARMERS):
    m = rng.choice(MANDALS)
    while True:
        phone = "9" + "".join(str(rng.randint(0, 9)) for _ in range(9))
        if phone not in used_phones:
            used_phones.add(phone)
            break
    lat, lon = jitter(m[1], m[2], 4)
    lat = min(max(lat, AREA["lat_min"] + 0.02), AREA["lat_max"] - 0.02)
    lon = min(max(lon, AREA["lon_min"] + 0.02), AREA["lon_max"] - 0.02)
    farmers.append({
        "farmer_id": f"F{i + 1:04d}",
        "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
        "phone": phone,
        "village": m[0],
        "plot_lat": lat, "plot_lon": lon,
        "plot_acres": round(rng.uniform(0.6, 4.5), 2),
        "registered_on": (START - timedelta(days=rng.randint(10, 300))).date().isoformat(),
    })

# planted duplicates: same person registered again under a new ID
dups = []
for f in rng.sample(farmers, 10):
    new = dict(f)
    new["farmer_id"] = f"F{len(farmers) + len(dups) + 1:04d}"
    new["registered_on"] = (START + timedelta(days=rng.randint(5, 60))).date().isoformat()
    if rng.random() < 0.5:   # a small spelling change, same phone
        new["name"] = new["name"].replace("a", "aa", 1)
    dups.append(new)
    plant("farmers", new["farmer_id"], "duplicate_farmer", f"same phone as {f['farmer_id']}")
farmers += dups

# ---------------------------------------------------------------- deliveries
farmers_by_mandal = {}
for f in farmers:
    farmers_by_mandal.setdefault(f["village"], []).append(f)

stock = {b["batch_id"]: b["biochar_kg"] * 0.9 for b in batches}  # keep 10% buffer
batch_end = {b["batch_id"]: datetime.fromisoformat(b["end_ts"]) for b in batches}

deliveries = []
did = 0
for d in range(2, DAYS):
    day = START + timedelta(days=d)
    ready = [b for b in batches if batch_end[b["batch_id"]] < day and stock[b["batch_id"]] > 60]
    for o in rng.sample(OFFICERS, len(OFFICERS)):
        t = day + timedelta(hours=9, minutes=rng.randint(0, 40))
        pos = FACILITY
        for _ in range(rng.randint(1, 3)):
            m = rng.choice(officer_mandals[o])
            f = rng.choice(farmers_by_mandal.get(m[0]) or farmers)
            dest = (f["plot_lat"], f["plot_lon"])
            travel_h = km(pos, dest) / rng.uniform(18, 28) + rng.uniform(0.4, 0.9)
            t = t + timedelta(hours=travel_h)
            rate = rng.uniform(40, 110)                  # kg per acre (mixed with manure)
            kg = round(f["plot_acres"] * rate / 10) * 10
            ready = [b for b in ready if stock[b["batch_id"]] >= kg]
            if not ready:
                break
            b = ready[0]
            stock[b["batch_id"]] -= kg
            did += 1
            lat, lon = jitter(dest[0], dest[1], 0.15)
            deliveries.append({
                "delivery_id": f"D{did:05d}",
                "batch_id": b["batch_id"],
                "farmer_id": f["farmer_id"],
                "officer_id": o,
                "delivered_ts": t.isoformat(timespec="minutes"),
                "gps_lat": lat, "gps_lon": lon,
                "biochar_kg": kg,
                "plot_acres": f["plot_acres"],
                "photo_id": f"IMG_{did:05d}.jpg",
                "consent_signed": "Y",
                "note_id": "",
            })
            pos = dest

taken = set()


def pick(n, officer_bias=0.5, pool=None):
    """Pick n untouched deliveries; about half from the problem officer."""
    pool = pool or deliveries
    out = []
    bad = [x for x in pool if x["officer_id"] == PROBLEM_OFFICER and x["delivery_id"] not in taken]
    good = [x for x in pool if x["officer_id"] != PROBLEM_OFFICER and x["delivery_id"] not in taken]
    nb = min(len(bad), round(n * officer_bias))
    out = rng.sample(bad, nb) + rng.sample(good, n - nb)
    for x in out:
        taken.add(x["delivery_id"])
    return out


for x in pick(16):
    kind = rng.choice(["swap", "zero", "far"])
    if kind == "swap":
        x["gps_lat"], x["gps_lon"] = x["gps_lon"], x["gps_lat"]
    elif kind == "zero":
        x["gps_lat"], x["gps_lon"] = 0.0, 0.0
    else:
        x["gps_lat"], x["gps_lon"] = round(rng.uniform(17.30, 17.45), 5), round(rng.uniform(78.35, 78.55), 5)
    plant("deliveries", x["delivery_id"], "gps_outside_area", kind)

for x in pick(26):
    x["photo_id"] = ""
    plant("deliveries", x["delivery_id"], "missing_photo")

for x in pick(15):
    x["consent_signed"] = "N"
    plant("deliveries", x["delivery_id"], "missing_consent")

for x in pick(10):
    # typo in plot size (e.g. 2.5 typed as 0.25), so kg/acre looks far too high
    x["plot_acres"] = round(x["biochar_kg"] / rng.uniform(600, 1200), 2)
    plant("deliveries", x["delivery_id"], "application_rate_outlier",
          f"{x['biochar_kg'] / x['plot_acres']:.0f} kg/acre")

for x in pick(6):
    x["delivered_ts"] = (batch_end[x["batch_id"]] - timedelta(hours=rng.uniform(3, 30))).isoformat(timespec="minutes")
    plant("deliveries", x["delivery_id"], "delivery_before_production")

# impossible travel: same officer, two places far apart, minutes apart
by_officer_day = {}
for x in deliveries:
    by_officer_day.setdefault((x["officer_id"], x["delivered_ts"][:10]), []).append(x)
candidates = [v for v in by_officer_day.values() if len(v) >= 2 and not any(y["delivery_id"] in taken for y in v)]
rng.shuffle(candidates)
candidates.sort(key=lambda v: v[0]["officer_id"] != PROBLEM_OFFICER)  # problem officer first
for grp in candidates[:8]:
    a, b = grp[0], grp[1]
    ta = datetime.fromisoformat(a["delivered_ts"])
    b["delivered_ts"] = (ta + timedelta(minutes=rng.randint(8, 20))).isoformat(timespec="minutes")
    # move b to a mandal at least 35 km from a
    far = sorted(MANDALS, key=lambda m: -km((a["gps_lat"], a["gps_lon"]), (m[1], m[2])))[:3]
    m = rng.choice(far)
    b["gps_lat"], b["gps_lon"] = jitter(m[1], m[2], 1)
    for y in grp:
        taken.add(y["delivery_id"])
    plant("deliveries", b["delivery_id"], "impossible_travel", f"after {a['delivery_id']}")

# over-drawn batches: extra deliveries logged against a batch that is already used up
over_batches = rng.sample([b for b in batches[20:150] if b["batch_id"] not in {p["record_id"] for p in planted}], 4)
for b in over_batches:
    already = sum(x["biochar_kg"] for x in deliveries if x["batch_id"] == b["batch_id"])
    extra_needed = b["biochar_kg"] - already + rng.uniform(150, 600)
    o = PROBLEM_OFFICER if rng.random() < 0.5 else rng.choice(OFFICERS)
    while extra_needed > 0:
        f = rng.choice(farmers[:N_FARMERS])
        kg = min(round(f["plot_acres"] * 100 / 10) * 10, 300)
        did += 1
        t = batch_end[b["batch_id"]] + timedelta(days=rng.randint(2, 6), hours=rng.randint(1, 6))
        lat, lon = jitter(f["plot_lat"], f["plot_lon"], 0.15)
        deliveries.append({
            "delivery_id": f"D{did:05d}", "batch_id": b["batch_id"], "farmer_id": f["farmer_id"],
            "officer_id": o, "delivered_ts": t.isoformat(timespec="minutes"),
            "gps_lat": lat, "gps_lon": lon, "biochar_kg": kg, "plot_acres": f["plot_acres"],
            "photo_id": f"IMG_{did:05d}.jpg", "consent_signed": "Y", "note_id": "",
        })
        taken.add(f"D{did:05d}")
        extra_needed -= kg
    plant("batches", b["batch_id"], "batch_overdrawn", "deliveries exceed output")

# give the duplicate farmer IDs some deliveries so they matter
for f in dups:
    x = rng.choice([y for y in deliveries if y["delivery_id"] not in taken])
    x["farmer_id"] = f["farmer_id"]
    taken.add(x["delivery_id"])

# ---------------------------------------------------------------- field notes
LABELS = ["no_issue", "farmer_unavailable", "quantity_dispute",
          "transport_delay", "quality_complaint", "consent_issue"]

NOTES = {
    "no_issue": [
        ("en", "Delivered and spread in field, farmer happy."),
        ("en", "All good. Farmer helped unload the bags."),
        ("en", "Done. Farmer asked when next lot comes."),
        ("te", "రైతు సంతోషంగా ఉన్నారు, బయోచార్ పొలంలో వేశారు."),
        ("te", "అంతా బాగుంది, డెలివరీ పూర్తయింది."),
        ("hi", "सब ठीक है, किसान ने बायोचार खेत में डाल दिया।"),
        ("mix", "Delivery complete, raithu bagane unnaru."),
    ],
    "farmer_unavailable": [
        ("en", "Farmer not at home, will come back tomorrow."),
        ("en", "Nobody at the plot, called twice, no answer."),
        ("te", "రైతు ఇంట్లో లేరు, రేపు మళ్ళీ వస్తాను."),
        ("te", "రైతు ఫోన్ ఎత్తలేదు, పొలం దగ్గర ఎవరూ లేరు."),
        ("hi", "किसान घर पर नहीं थे, कल फिर आऊंगा।"),
        ("mix", "Farmer oorlo ledu, wife cheppindi next week randi."),
    ],
    "quantity_dispute": [
        ("en", "Farmer says he got 2 bags less than the slip."),
        ("en", "Weight on slip does not match, farmer counted fewer bags."),
        ("te", "బస్తాలు తక్కువ వచ్చాయి అని రైతు చెప్పారు."),
        ("hi", "किसान का कहना है कि बोरियां कम आईं।"),
        ("mix", "Slip lo 8 bags, kani raithu 6 bags ani antunnaru."),
    ],
    "transport_delay": [
        ("en", "Tractor broke down on the way, delivered late."),
        ("en", "Road flooded near tank, reached plot after 4 pm."),
        ("te", "ట్రాక్టర్ పాడైంది, డెలివరీ ఆలస్యం అయింది."),
        ("hi", "ट्रैक्टर खराब हो गया, डिलीवरी में देरी हुई।"),
        ("mix", "Vehicle late vachindi, driver leave lo unnadu."),
    ],
    "quality_complaint": [
        ("en", "Biochar was wet and lumpy, farmer complained."),
        ("en", "Lot of dust, farmer worried about spreading it."),
        ("te", "బయోచార్ తడిగా ఉంది, రైతు ఫిర్యాదు చేశారు."),
        ("hi", "बायोचार गीला था, किसान ने शिकायत की।"),
        ("mix", "Bags lo stones unnayi ani raithu complaint chesaru."),
    ],
    "consent_issue": [
        ("en", "Farmer refused to sign the form, wants son to read it first."),
        ("en", "Consent form not signed, farmer asked what the carbon money is."),
        ("te", "రైతు సంతకం పెట్టడానికి ఒప్పుకోలేదు."),
        ("hi", "किसान ने फॉर्म पर साइन करने से मना कर दिया।"),
        ("mix", "Form meeda sign cheyyanu annaru, mundu panchayat lo adugutha annaru."),
    ],
}
# Harder, mixed or ambiguous notes. The label is what a careful reviewer would pick.
HARD = [
    ("en", "Delivered but farmer said bags felt light, will weigh tomorrow.", "quantity_dispute"),
    ("en", "Reached late because of rain, farmer was fine with it.", "transport_delay"),
    ("en", "Son received it, father will sign the form when he is back.", "consent_issue"),
    ("mix", "Biochar ok, kani konchem tadiga undi.", "quality_complaint"),
    ("en", "Farmer happy but asked for more next time.", "no_issue"),
    ("te", "లారీ ఆలస్యంగా వచ్చింది, కానీ రైతు సంతోషంగా ఉన్నారు.", "transport_delay"),
    ("hi", "किसान खेत पर नहीं मिले, पड़ोसी को दे दिया।", "farmer_unavailable"),
    ("en", "Weighed again at plot, 40 kg short.", "quantity_dispute"),
]

notes, note_labels = [], []
weights = [0.40, 0.14, 0.12, 0.12, 0.12, 0.10]
note_targets = rng.sample(deliveries, 150)
for i, x in enumerate(note_targets):
    nid = f"N{i + 1:04d}"
    if i < len(HARD) * 2:
        lang, text, label = HARD[i % len(HARD)]
    else:
        label = rng.choices(LABELS, weights)[0]
        lang, text = rng.choice(NOTES[label])
    x["note_id"] = nid
    notes.append({"note_id": nid, "delivery_id": x["delivery_id"], "officer_id": x["officer_id"],
                  "language": lang, "text": text})
    note_labels.append({"note_id": nid, "true_label": label, "hard_case": "Y" if i < len(HARD) * 2 else "N"})

# ---------------------------------------------------------------- write
write("batches.csv", batches, list(batches[0].keys()))
write("farmers.csv", farmers, list(farmers[0].keys()))
deliveries.sort(key=lambda r: r["delivery_id"])
write("deliveries.csv", deliveries, list(deliveries[0].keys()))
write("field_notes.csv", notes, list(notes[0].keys()))
write("note_labels.csv", note_labels, list(note_labels[0].keys()))
write("planted_errors.csv", planted, ["table", "record_id", "error_type", "detail"])

print(f"batches {len(batches)}  farmers {len(farmers)}  deliveries {len(deliveries)}  "
      f"notes {len(notes)}  planted errors {len(planted)}")
