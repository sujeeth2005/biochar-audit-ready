"""
Build docs/index.html: one self-contained page (no server, no packages) that
GitHub Pages can host. Data is embedded in the page as JSON.

  python dashboard/build.py --author "Your Name"
"""
import argparse
import csv
import html
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "data"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--author", default=os.environ.get("AUTHOR", ""))
    args = ap.parse_args()

    from config import FACILITY, MANDALS  # same constants the data came from

    res = json.load(open(os.path.join(ROOT, "output", "results.json"), encoding="utf-8"))
    ai = json.load(open(os.path.join(ROOT, "output", "ai_results.json"), encoding="utf-8"))
    with open(os.path.join(ROOT, "output", "flags.csv"), encoding="utf-8") as f:
        flags = list(csv.DictReader(f))
    with open(os.path.join(ROOT, "data", "raw", "deliveries.csv"), encoding="utf-8") as f:
        points = [[d["delivery_id"], float(d["gps_lat"]), float(d["gps_lon"])] for d in csv.DictReader(f)]

    payload = {"results": res, "ai": ai, "flags": flags, "points": points,
               "mandals": [[m[0], m[1], m[2]] for m in MANDALS], "facility": list(FACILITY)}
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    tpl = open(os.path.join(ROOT, "dashboard", "template.html"), encoding="utf-8").read()
    author = f" · built by {html.escape(args.author)}" if args.author.strip() else ""
    page = tpl.replace("__DATA__", data).replace("__AUTHOR__", author)

    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    with open(os.path.join(ROOT, "docs", "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    print(f"dashboard written to docs/index.html ({len(page) // 1024} KB)")


if __name__ == "__main__":
    main()
