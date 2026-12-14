# Audit-Ready: a biochar data health check

**Every bag of biochar, traced from kiln batch to farmer's field. Bad records are caught and assigned to someone to fix before they reach a verifier, and the audit pack is built in one click.**

> Independent prototype on **simulated data**. It is modelled on public information about a corn-cob biochar facility in Medak, Telangana (listed on the Puro.earth registry). It is not affiliated with or endorsed by Varaha, and it uses no real Varaha, farmer or field data. All names are invented.

**Live dashboard:** `https://<your-github-username>.github.io/biochar-audit-ready/`

![dashboard](docs/screenshot.png)

## The problem

A biochar carbon credit is only as strong as the records behind it: how much biomass went into each kiln batch, how much biochar came out, which farmer received it, where, and whether they signed. These records are typed by field officers on phones, in villages, in three languages. Small errors, such as a swapped GPS value, a plot size typed as 0.25 instead of 2.5, or the same farmer registered twice, add up. They surface at the worst possible time: during verification.

## What it does

| Step | What happens | Where |
|---|---|---|
| 1. Data | A simulated quarter: 182 kiln batches, 630 farmer records, 648 deliveries and 150 field notes, with **104 errors planted on purpose** | `data/generate.py` |
| 2. Checks | **10 checks in plain SQL**, with every threshold in one settings table | `checks/checks.sql` |
| 3. Scoring | Every check is scored against the planted errors: caught, missed and false alarms | `checks/run_checks.py` |
| 4. Field officers | Each officer's error rate is compared with the team median, to find who needs training | `checks/run_checks.py` |
| 5. AI on notes | Claude labels field notes written in Telugu, Hindi, English and Tenglish. Accuracy is measured against an answer key, and low-confidence labels go to a person | `ai/` |
| 6. Audit pack | Summary PDF, fix list, claimable deliveries and batch mass balance in one zip | `dashboard/audit_pack.py` |
| 7. Dashboard | One static page with no server, hosted free on GitHub Pages | `docs/index.html` |

### The 10 checks

| Severity | Check | Why it matters |
|---|---|---|
| Critical | Batch over-drawn | More biochar claimed as applied than was produced |
| Critical | Yield out of range | Production figure is implausible |
| Critical | Delivered before produced | Wrong batch ID or wrong timestamp |
| Critical | Duplicate farmer (same phone) | Inflates farmer count and payouts |
| Major | GPS outside project area | Application location cannot be verified (catches (0,0) and swapped lat/lon) |
| Major | Impossible travel | Same officer at two places 30+ km apart within minutes, so one record was likely backfilled |
| Major | Missing consent | Record cannot go into the claim |
| Major | Application rate outlier | Usually a typo in kg or acres |
| Major | Kiln temperature out of range | Pyrolysis conditions may not meet the method |
| Minor | Missing photo | Evidence gap |

A delivery is **held** if it has a Critical or Major issue, or comes from a batch with a Critical issue. Everything else is **claimable now**.

## Results (simulated data)

- **104 of 104 planted errors caught, 0 false alarms on clean records.** This is expected, because the checks were written for these errors. The real test is running them on real records.
- **105.1 t of 121.4 t delivered is claimable now. 16.3 t is held** until fixed.
- **FO-07 has 47% of deliveries flagged, against a team median of 7%.** This needs a refresher training session and a supervisor spot-check, not row-by-row fixes.
- **AI on field notes:** English keyword rules reach 100% on English notes but only 24% on Hindi and 38% on Telugu (71% overall). Claude's results, and the trust rule, are on the dashboard.

## Run it

```bash
pip install -r requirements.txt          # only needs reportlab
python run.py --author "Your Name"       # data -> checks -> AI score -> audit pack -> dashboard
open docs/index.html                     # on Windows: start docs\index.html
```

### Add Claude's labels

Option A, with an API key:
```bash
export ANTHROPIC_API_KEY=sk-ant-...
python ai/tag_notes.py api
python run.py --author "Your Name"
```
Option B, with no API key:
1. Run `python ai/tag_notes.py prompt`, which writes `ai/prompt_for_claude_ai.txt`.
2. Paste that file into a new chat on claude.ai.
3. Save Claude's JSON reply as `ai/claude_labels.json`.
4. Run `python run.py --author "Your Name"`.

The model only ever sees `note_id` and the note text. The answer key in `data/raw/note_labels.csv` is never sent.

## Product documents

- [PRD](docs/PRD.md): problem, users, success metrics, rollout plan, risks

## Honest limits and next steps

- Thresholds (yield 18–36%, 450–750 °C, 400 kg/acre, 60 km/h) are **placeholders**. They should come from the methodology and the facility's own history.
- The project area is a box. The real version should use the registered boundary and the plot outlines.
- **Next steps:**
  1. Run it on one week of real records and read every miss
  2. Move the checks into the field app, so errors are blocked at the moment they are typed
  3. Add a satellite check (Sentinel-2 NDVI) that application plots are cultivated land
  4. Feed claimable totals straight into the monitoring report

## Stack

Python, SQLite (window functions plus a registered haversine function), vanilla JS/SVG, ReportLab and Claude. No frameworks, so anyone can read and change it.
