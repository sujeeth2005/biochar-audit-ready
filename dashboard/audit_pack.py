"""
Build the "audit pack": the files an auditor or partner asks for, in one zip.
  docs/audit_pack/audit_summary.pdf
  docs/audit_pack/fix_list.csv              every problem, who should fix it
  docs/audit_pack/claimable_deliveries.csv  deliveries with no blocking issue
  docs/audit_pack/batch_mass_balance.csv    produced vs delivered, per batch
  docs/audit_pack/audit_pack.zip            all of the above
"""
import csv
import json
import os
import shutil
import zipfile
from collections import defaultdict

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "audit_pack")


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def build():
    os.makedirs(OUT, exist_ok=True)
    res = json.load(open(os.path.join(ROOT, "output", "results.json")))
    flags = read(os.path.join(ROOT, "output", "flags.csv"))
    batches = read(os.path.join(ROOT, "data", "raw", "batches.csv"))
    deliveries = read(os.path.join(ROOT, "data", "raw", "deliveries.csv"))

    shutil.copy(os.path.join(ROOT, "output", "flags.csv"), os.path.join(OUT, "fix_list.csv"))

    bad_batches = {f["record_id"] for f in flags if f["record_type"] == "batch" and f["severity"] == "Critical"}
    blocking = {f["record_id"] for f in flags if f["record_type"] == "delivery" and f["severity"] != "Minor"}
    clean = [d for d in deliveries if d["delivery_id"] not in blocking and d["batch_id"] not in bad_batches]
    write(os.path.join(OUT, "claimable_deliveries.csv"), clean, list(deliveries[0].keys()))

    out_by_batch = defaultdict(float)
    n_by_batch = defaultdict(int)
    for d in deliveries:
        out_by_batch[d["batch_id"]] += float(d["biochar_kg"])
        n_by_batch[d["batch_id"]] += 1
    batch_flags = defaultdict(list)
    for f in flags:
        if f["record_type"] == "batch":
            batch_flags[f["record_id"]].append(f["check_label"])
    mb = []
    for b in batches:
        prod = float(b["biochar_kg"])
        dl = out_by_batch[b["batch_id"]]
        mb.append({"batch_id": b["batch_id"], "end_ts": b["end_ts"], "feedstock_kg": int(float(b["feedstock_kg"])),
                   "biochar_kg": int(prod), "yield_pct": round(100 * prod / float(b["feedstock_kg"]), 1),
                   "delivered_kg": round(dl), "remaining_kg": round(prod - dl), "deliveries": n_by_batch[b["batch_id"]],
                   "issues": "; ".join(batch_flags[b["batch_id"]])})
    write(os.path.join(OUT, "batch_mass_balance.csv"), mb, list(mb[0].keys()))

    # ---------------- PDF
    t = res["totals"]
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=17, alignment=0, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9.5, leading=13)
    small = ParagraphStyle("s", parent=body, fontSize=8, textColor=colors.HexColor("#6b6b6b"))

    def table(data, widths, header_bg="#1f2a24"):
        tb = Table(data, colWidths=widths, repeatRows=1)
        tb.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_bg)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f1ec")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d6d2c8")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        return tb

    story = [
        Paragraph("Audit pack: biochar data health check", h1),
        Paragraph(f"Reporting period {t['period_start']} to {t['period_end']} &nbsp;|&nbsp; generated {res['generated_at']}", small),
        Paragraph("Independent prototype on SIMULATED data, modelled on public information about a corn-cob "
                  "biochar facility in Medak, Telangana. Not affiliated with or endorsed by Varaha.", small),
        Spacer(1, 6),
        Paragraph("1. Mass balance", h2),
        table([["", "kg", "tonnes"],
               ["Biochar produced (all batches)", f"{t['biochar_produced_kg']:,}", f"{t['biochar_produced_kg'] / 1000:.1f}"],
               ["Biochar delivered to farmers", f"{t['biochar_delivered_kg']:,}", f"{t['biochar_delivered_kg'] / 1000:.1f}"],
               ["Delivered, no blocking issue (claimable now)", f"{t['claimable_kg']:,}", f"{t['claimable_kg'] / 1000:.1f}"],
               ["Delivered, held until fixed", f"{t['held_kg']:,}", f"{t['held_kg'] / 1000:.1f}"]],
              [100 * mm, 35 * mm, 35 * mm]),
        Paragraph("Held = deliveries with a Critical or Major issue, or from a batch with a Critical issue. "
                  "Missing photos are Minor and do not hold a delivery.", small),
        Paragraph("2. Issues found", h2),
        Paragraph(f"{t['flags']} issues on {t['records_flagged']} records "
                  f"({t['critical']} critical, {t['major']} major, {t['minor']} minor) across {t['batches']} batches, "
                  f"{t['farmers']} farmer records and {t['deliveries']} deliveries.", body),
        Spacer(1, 4),
    ]
    rows = [["Check", "Severity", "Found", "Action"]]
    by = defaultdict(int)
    first = {}
    for f in flags:
        by[f["check_label"]] += 1
        first.setdefault(f["check_label"], f)
    for label, n in sorted(by.items(), key=lambda kv: ({"Critical": 0, "Major": 1, "Minor": 2}[first[kv[0]]["severity"]], -kv[1])):
        rows.append([label, first[label]["severity"], str(n), Paragraph(first[label]["suggested_fix"], body)])
    story.append(table(rows, [45 * mm, 20 * mm, 15 * mm, 90 * mm]))

    story.append(Paragraph("3. Batches with critical issues", h2))
    rows = [["Batch", "Finished", "Yield %", "Produced kg", "Delivered kg", "Issue"]]
    for m in mb:
        if m["batch_id"] in bad_batches:
            rows.append([m["batch_id"], m["end_ts"][:10], m["yield_pct"], m["biochar_kg"], m["delivered_kg"], m["issues"]])
    story.append(table(rows, [18 * mm, 24 * mm, 17 * mm, 24 * mm, 25 * mm, 62 * mm]))

    story.append(Paragraph("4. Field officers", h2))
    rows = [["Officer", "Deliveries", "Flagged", "Rate", "Note"]]
    for o in res["officers"]:
        rows.append([o["officer_id"], o["deliveries"], o["flagged"], f"{o['rate']:.0%}",
                     "Above 2.5x team median: refresher training + supervisor spot-check" if o["outlier"] else ""])
    story.append(table(rows, [22 * mm, 24 * mm, 20 * mm, 16 * mm, 88 * mm]))

    story.append(Paragraph("5. Files in this pack", h2))
    story.append(Paragraph("fix_list.csv (every issue, why it matters, who fixes it) &middot; claimable_deliveries.csv &middot; "
                           "batch_mass_balance.csv &middot; this summary.", body))
    story.append(Spacer(1, 18))
    story.append(table([["Prepared by", "Reviewed by (ops lead)", "Date"], ["", "", ""]],
                       [57 * mm, 57 * mm, 56 * mm], header_bg="#5b6b58"))

    pdf = os.path.join(OUT, "audit_summary.pdf")
    SimpleDocTemplate(pdf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                      bottomMargin=16 * mm, title="Audit pack - biochar data health check").build(story)

    zpath = os.path.join(OUT, "audit_pack.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ["audit_summary.pdf", "fix_list.csv", "claimable_deliveries.csv", "batch_mass_balance.csv"]:
            z.write(os.path.join(OUT, name), name)
    print("audit pack written to docs/audit_pack/")


if __name__ == "__main__":
    build()
