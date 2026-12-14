"""
Run the whole pipeline in one go:
  1. generate simulated data      data/generate.py
  2. run the checks + score them  checks/run_checks.py
  3. score AI note tagging        ai/evaluate.py
  4. build the audit pack         dashboard/audit_pack.py
  5. build the dashboard          dashboard/build.py  -> docs/index.html

  python run.py --author "Your Name"
Needs Python 3.9+ and reportlab (pip install reportlab). Nothing else.
"""
import subprocess
import sys

author = sys.argv[sys.argv.index("--author") + 1] if "--author" in sys.argv else ""
steps = [
    ["data/generate.py"],
    ["checks/run_checks.py"],
    ["ai/evaluate.py"],
    ["dashboard/audit_pack.py"],
    ["dashboard/build.py", "--author", author],
]
for s in steps:
    print(f"\n== {s[0]}")
    subprocess.run([sys.executable] + s, check=True)
print("\nDone. Open docs/index.html in your browser.")
