# biochar-audit-ready: full project write-up

**Author:** Sujeeth · **Live dashboard:** https://sujeeth2005.github.io/biochar-audit-ready/ · **Code:** https://github.com/sujeeth2005/biochar-audit-ready

> All data in this project is **simulated**. The numbers are based on public information about a corn-cob biochar facility in Medak, Telangana, which is listed on the Puro.earth registry with public verification reports. The project is not affiliated with or endorsed by Varaha and uses no real farmer, field or company data. All people's names are invented. Place names are real public mandal names in Medak district, used only to make the map look realistic.

---

## Contents

1. [Summary](#1-summary)
2. [Background: biochar credits and why records matter](#2-background-biochar-credits-and-why-records-matter)
3. [The problem](#3-the-problem)
4. [What the tool does](#4-what-the-tool-does)
5. [How it works, step by step](#5-how-it-works-step-by-step)
6. [The simulated data](#6-the-simulated-data)
7. [The 10 checks](#7-the-10-checks)
8. [Scoring the checks against planted errors](#8-scoring-the-checks-against-planted-errors)
9. [Held vs claimable](#9-held-vs-claimable)
10. [Field officer analysis](#10-field-officer-analysis)
11. [AI on field notes](#11-ai-on-field-notes)
12. [The dashboard](#12-the-dashboard)
13. [The audit pack](#13-the-audit-pack)
14. [Results](#14-results)
15. [Design decisions](#15-design-decisions)
16. [Limits](#16-limits)
17. [What I'd do next](#17-what-id-do-next)
18. [Repository layout](#18-repository-layout)
19. [Running it yourself](#19-running-it-yourself)
20. [How I used AI](#20-how-i-used-ai)
21. [Glossary](#21-glossary)
22. [Public sources used for context](#22-public-sources-used-for-context)

---

## 1. Summary

Biochar carbon credits depend on a chain of records: how much biomass went into each kiln batch, how much biochar came out, which farmer received it, where it was applied, and whether the farmer gave consent. These records are typed on phones by field staff, often in villages, in several languages. Small mistakes are normal, and they tend to surface late, during verification.

This project is a working prototype that:

- traces every delivery back to its **kiln batch** and its **farmer**;
- runs **10 data-quality checks** written in plain SQL;
- **tests those checks** against 104 errors planted on purpose, measuring how many it catches, misses and wrongly flags;
- splits delivered biochar into **claimable now** and **held until fixed**;
- finds the **field officer** whose records need the most support;
- compares **Claude vs simple keyword rules** for sorting field notes written in Telugu, Hindi, English and mixed Telugu-English, with a confidence rule for when to trust the AI;
- produces a one-click **audit pack** (summary PDF and CSVs);
- shows everything on a **static dashboard** that works on phone, tablet and desktop.

Headline results on the simulated quarter (Sep–Nov 2026):

| | |
|---|---|
| Biochar produced | 143.2 t (182 batches) |
| Biochar delivered | 121.4 t (648 deliveries) |
| Claimable now | **105.1 t (87%)** |
| Held until fixed | **16.3 t** |
| Issues found | 104 (25 critical, 53 major, 26 minor) |
| Planted errors caught | **104 / 104, with 0 false alarms** |
| Outlier field officer | FO-07: 43 of 91 deliveries flagged (47%) vs team median 7% |
| Keyword rules on field notes | 100% on English notes, 24% on Hindi, 38% on Telugu (71% overall) |

---

## 2. Background: biochar credits and why records matter

**Biochar** is a charcoal-like material made by heating biomass (crop residue, invasive shrubs and so on) with little oxygen, a process called pyrolysis. Much of the carbon in the biomass ends up locked in a stable form. When biochar is mixed into soil, that carbon stays out of the atmosphere for a long time, so it can be sold as a **carbon dioxide removal (CDR) credit**.

A buyer or a verifier needs to trust three things:

1. **Production:** the batch really produced the amount claimed, under the right conditions (feedstock, temperature).
2. **Application:** the biochar really went into soil, at a real farm, inside the project area.
3. **People:** each farmer is real, counted once, and gave consent.

Each of these depends on field records. With one industrial plant, there's one set of scales and a few operators. With a **distributed** project (many small kilns at mobile sites, many field staff), there are far more records from far more people, so errors and gaps grow quickly.

Developers like Varaha already collect geo-tagged, timestamped photos through a mobile app and cross-check field boundaries with remote sensing. This project explores a **second layer** that looks **across** records (batch vs delivery vs farmer) rather than at one form at a time.

---

## 3. The problem

Typical mistakes in field data, all of which this project simulates:

| Mistake | Example | Why it hurts |
|---|---|---|
| Swapped or empty GPS | `78.33, 17.87` instead of `17.87, 78.33`, or `0, 0` | Can't prove where biochar was applied |
| Plot size typo | 2.5 acres typed as 0.25 | Application rate looks impossible |
| Duplicate farmer | Same phone, name spelled slightly differently | Farmer counted twice |
| Over-drawn batch | More delivered from a batch than it made | Credits claimed for biochar that doesn't exist |
| Wrong batch / time | Delivery logged before the batch finished | Broken chain of custody |
| Backfilled records | One officer "in" two villages 35 km apart within 15 minutes | One record probably wasn't made on site |
| Missing evidence | No photo, no signed consent | Record can't go into the claim |
| Bad production numbers | Yield of 11% or 54% | Batch total is unreliable |

Found during verification, each of these means revisits, delays, or credits written off. Found within a week, most are a phone call.

---

## 4. What the tool does

```
 field records (CSV)                          outputs
 ┌─────────────┐
 │ batches     │──┐
 │ farmers     │──┼──► SQLite ──► 10 SQL checks ──► fix list (who fixes what)
 │ deliveries  │──┘                    │            claimable vs held tonnes
 │ field notes │──► Claude / keywords  │            officer error rates
 └─────────────┘         │             ▼            weekly trend
                         ▼      scored against      audit pack (PDF + CSV)
                  scored against planted errors     dashboard (static HTML)
                  answer key
```

One command (`python run.py`) runs every step.

---

## 5. How it works, step by step

| Step | Script | What it does |
|---|---|---|
| 1 | `data/generate.py` | Creates the simulated quarter and plants 104 errors, saving exactly which records were broken and how (`planted_errors.csv`). Uses a fixed random seed (42), so anyone gets identical data. |
| 2 | `checks/run_checks.py` | Loads the CSVs into SQLite, writes thresholds into a `settings` table, runs each check in `checks.sql`, and writes `output/flags.csv` (the fix list) and `output/results.json` (all the numbers). It then scores the checks against the planted errors. |
| 3 | `ai/evaluate.py` | Scores the keyword baseline, plus Claude's labels if `ai/claude_labels.json` exists, against the answer key. Writes `output/ai_results.json`. |
| 4 | `dashboard/audit_pack.py` | Builds the summary PDF, the CSVs and the zip in `docs/audit_pack/`. |
| 5 | `dashboard/build.py` | Puts all results into `dashboard/template.html` and writes `docs/index.html`. GitHub Pages serves this file. |

---

## 6. The simulated data

All settings live in `data/generate.py` and `data/config.py`.

### Batches (182)
- 2 batches a day for 91 days (1 Sep – 30 Nov 2026), each running 6.5–8.5 hours.
- Feedstock: corn cob, 2,200–3,800 kg per batch.
- Normal yield (biochar ÷ feedstock): 22–31%.
- Peak kiln temperature: 520–680 °C. Moisture: 8–14%. Three operators.

### Farmers (630)
- 620 real farmers plus 10 planted duplicates.
- Spread across 18 Medak district mandals (public place names); plot locations are jittered a few km around each mandal and kept inside the project area.
- Plot size: 0.6–4.5 acres. Each farmer has a unique 10-digit phone number, except the planted duplicates.

### Deliveries (648)
- 8 field officers (FO-01 to FO-08), each covering 2–3 mandals.
- Each officer makes 1–3 deliveries a day, starting from the facility. Travel time is based on real distance at 18–28 km/h, plus 25–55 minutes at each stop. That makes clean records physically possible, which matters for the impossible-travel check.
- Application rate: 40–110 kg per acre (biochar is usually mixed with manure).
- Deliveries only draw from batches that have finished, and use at most 90% of a batch's output. So clean data never over-draws a batch.
- The total is limited by how much biochar was produced, as it would be in real life.

### Field notes (150)
- Attached to random deliveries. Languages: 70 English, 39 Telugu, 17 Hindi, 24 Telugu written in English letters.
- Six labels: `no_issue` (58), `quantity_dispute` (25), `transport_delay` (20), `quality_complaint` (20), `consent_issue` (14), `farmer_unavailable` (13).
- 16 are deliberately **tricky**: two things mentioned in one note, such as "reached late because of rain, farmer was fine with it", where a careful reviewer would pick one label.
- The correct labels are stored separately in `note_labels.csv` and are never sent to the model.

### Planted errors (104)

| Error | Count | How it was planted |
|---|---|---|
| Missing photo | 26 | Photo ID blanked |
| GPS outside project area | 16 | Lat/lon swapped, set to (0, 0), or moved near Hyderabad |
| Missing consent | 15 | Consent flag set to N |
| Duplicate farmer | 10 | Same person re-registered under a new ID with the same phone, sometimes with a spelling change, and given deliveries |
| Application rate outlier | 10 | Plot size typo, giving 600–1,200 kg/acre |
| Impossible travel | 8 | Second delivery moved to a far mandal, 8–20 minutes after the first |
| Delivered before produced | 6 | Delivery time set 3–30 hours before the batch finished |
| Yield out of range | 5 | Biochar weight changed to give 8–15% or 42–55% yield |
| Kiln temperature | 4 | Set to 300–380 °C, 820–900 °C, or 0 (sensor failure) |
| Batch over-drawn | 4 | Extra deliveries logged against a batch that was already used up |

About half of the field-level errors were given to **FO-07** on purpose, to see if the officer analysis would find them.

While building this, an early version also produced **side effects**: inflating kg on some deliveries over-drew their batches, and a few farmer plots near the edge fell outside the project box. Those showed up as false alarms, and I changed how the errors are planted (typo in plot size rather than in kg; plots kept inside the area). This was a real example of the scoring catching a problem in my own setup.

---

## 7. The 10 checks

All checks are in `checks/checks.sql`. Each one returns `record_type, record_id, officer_id, detail`. Thresholds come from the `settings` table, so an ops team can change them without touching the SQL.

| # | Check | Severity | Rule (simplified) | Threshold |
|---|---|---|---|---|
| 1 | Batch over-drawn | Critical | `SUM(delivery kg per batch) > batch biochar kg` | n/a |
| 2 | Yield out of range | Critical | `biochar_kg / feedstock_kg` outside the range | 18%–36% |
| 3 | Delivered before produced | Critical | `delivered_ts < batch end_ts` | n/a |
| 4 | Duplicate farmer | Critical | Another farmer with the same phone was registered earlier | n/a |
| 5 | GPS outside project area | Major | Lat or lon outside the project box | 17.70–18.25 N, 78.00–78.55 E |
| 6 | Impossible travel | Major | Same officer, same day, consecutive deliveries more than 5 km apart, at an implied speed over the limit | 60 km/h |
| 7 | Missing consent | Major | `consent_signed <> 'Y'` | n/a |
| 8 | Application rate outlier | Major | `kg / acres` above the limit | 400 kg/acre |
| 9 | Kiln temperature | Major | Peak temperature outside the range | 450–750 °C |
| 10 | Missing photo | Minor | Photo ID empty | n/a |

Some notes on the logic:

- **Duplicate farmer** flags only the *later* registration, so the original ID is kept and the fix is "merge into the original".
- **Impossible travel** uses a SQL window function (`LAG` over each officer's day, ordered by time) and a haversine distance function registered from Python. Points already flagged for bad GPS are left out, so one bad GPS reading doesn't create two flags.
- Every flag has a plain-language **why it matters** and a **suggested fix** that names who should act (field officer, supervisor, facility, data team or ops lead).

**Severity** means:
- **Critical:** the credit claim itself is at risk.
- **Major:** the delivery can't go into the claim until it's fixed.
- **Minor:** an evidence gap that doesn't block the delivery.

---

## 8. Scoring the checks against planted errors

Because the generator saves exactly which records it broke, every check gets three numbers:

- **Caught:** planted errors the check found.
- **Missed:** planted errors it didn't find.
- **False alarms:** clean records it flagged by mistake.

Both matter. A check that misses errors lets bad credits through. A check that raises false alarms wastes field visits and teaches people to ignore the fix list.

**Result: 104 caught, 0 missed, 0 false alarms.**

This is expected, because the checks were written with these error types in mind. The real value of this setup is as a **regression test**: if someone changes a threshold or a query, the same planted set shows straight away whether anything broke. Real data will have problems nobody planned for, and the honest first step would be to run the tool on real records and go through every miss with the ops team.

---

## 9. Held vs claimable

Each delivery ends up in one of two groups:

- **Held:** it has a Critical or Major issue, **or** it comes from a batch with a Critical issue (over-drawn or bad yield).
- **Claimable:** everything else. A missing photo alone doesn't hold a delivery.

| | kg | t |
|---|---|---|
| Produced | 143,240 | 143.2 |
| Delivered | 121,430 | 121.4 |
| Claimable now | 105,130 | 105.1 |
| Held until fixed | 16,300 | 16.3 |

The difference between produced and delivered is biochar still in stock at the end of the quarter, because the simulation keeps a 10% buffer per batch.

---

## 10. Field officer analysis

For each officer: number of deliveries, number with at least one issue, and the share flagged. An officer is marked as an outlier if their rate is **more than 2.5× the team median**.

| Officer | Deliveries | Flagged | Rate |
|---|---|---|---|
| FO-01 | 84 | 3 | 4% |
| FO-02 | 85 | 2 | 2% |
| FO-03 | 77 | 4 | 5% |
| FO-04 | 70 | 5 | 7% |
| FO-05 | 77 | 11 | 14% |
| FO-06 | 73 | 5 | 7% |
| **FO-07** | **91** | **43** | **47%** ← outlier |
| FO-08 | 91 | 8 | 9% |

Team median: 7%.

The point is that this is a **training problem, not 43 separate data fixes**. The suggested action is a refresher session with FO-07 and a supervisor spot-check of their next deliveries. On the dashboard, the fix list can be filtered to one officer and downloaded, so a supervisor gets exactly their own team's list to send on WhatsApp.

There's also a **weekly trend** of deliveries and flagged deliveries, to show whether data quality is getting better or worse.

---

## 11. AI on field notes

### Why
Field officers write a short note after each delivery, often in Telugu or Hindi, or in Telugu written in English letters. Someone has to read these and route them: a quantity dispute goes to the ops lead, a quality complaint goes to the facility, and so on. That's slow by hand and hard to do with simple rules.

### Two approaches, both scored against the same answer key

**1. Keyword rules (the no-AI baseline).** English keywords checked in order: consent words first, then quantity, quality, delay, then absence; otherwise `no_issue`.

**2. Claude.** `ai/tag_notes.py` sends notes in batches of 25 with a fixed instruction: one label per note, a confidence from 0 to 1, and a one-line English translation. It can run two ways:
- through the API: `python ai/tag_notes.py api` with `ANTHROPIC_API_KEY` set (standard library only, no extra packages);
- without an API key: `python ai/tag_notes.py prompt` writes a prompt file to paste into claude.ai, and the JSON reply is saved as `ai/claude_labels.json`.

The model only sees `note_id` and the note text, never the correct label.

### When to trust it
Claude's label is **auto-accepted only if its confidence is ≥ 0.8**. Everything below goes to a person. `ai/evaluate.py` reports:
- how many notes were auto-accepted, and how many of those were right;
- how many went to a person, and how many of those Claude actually got wrong (errors caught by review);
- how many wrong labels still got through (so a weekly spot-check of auto-accepted notes is still needed);
- accuracy by language and on the tricky notes, plus a list of every note Claude got wrong.

### Baseline results

| Language | Notes | Keyword rules |
|---|---|---|
| English | 70 | 100% |
| Telugu in English letters | 24 | 71% |
| Telugu | 39 | 38% |
| Hindi | 17 | 24% |
| Tricky notes | 16 | 63% |
| **All** | **150** | **71%** |

Keyword rules work for English and fail on the languages field staff actually write in. That's the case for trying an LLM here, with a confidence rule and human review rather than blind trust.

Claude's numbers appear on the dashboard after `ai/claude_labels.json` is added and `python run.py` is run again.

---

## 12. The dashboard

`docs/index.html` is one static page with no server, no frameworks and no external libraries. All data is embedded as JSON, and the charts are drawn as SVG with plain JavaScript.

Sections:
- **Summary:** produced, delivered, claimable, held and the number of issues.
- **Checks vs planted errors:** the scorecard table and a bar chart of issues per check, coloured by severity.
- **Field officers:** flagged share per officer, with the team-median line and the outlier highlighted.
- **Deliveries per week:** all vs flagged.
- **GPS map:** delivery points inside the project area, coloured clean vs flagged, with the facility marked. Points far outside, such as (0, 0) and swapped coordinates, are listed below the map.
- **Fix list:** filter by severity, check, officer or text; shows 20 at a time with "Show more"; **Download CSV** exports the full filtered list.
- **Field notes (AI):** keyword rules vs Claude by language, the trust rule, and the notes Claude got wrong.
- **Audit pack files** and **Limits / next steps**.

It's **responsive**:
- On phones, the side menu becomes a sticky bar across the top that scrolls sideways.
- Charts redraw at the screen's width, so labels stay readable.
- The fix list turns into cards.
- Inputs are large enough to tap, and iPhones won't zoom in on them.

It's tested at 390 px (phone), 820 px (tablet) and 1280 px (desktop), with no sideways scrolling and no script errors.

---

## 13. The audit pack

Built by `dashboard/audit_pack.py` into `docs/audit_pack/`:

| File | Contents |
|---|---|
| `audit_summary.pdf` | Reporting period, mass balance (produced, delivered, claimable, held), issues by check with actions, batches with critical issues, officer table, and sign-off lines |
| `fix_list.csv` | Every issue: severity, check, record, officer, date, detail, why it matters, suggested fix |
| `claimable_deliveries.csv` | Deliveries with no blocking issue |
| `batch_mass_balance.csv` | Per batch: feedstock, biochar, yield %, delivered, remaining, number of deliveries, issues |
| `audit_pack.zip` | All of the above |

The same inputs always give the same pack.

---

## 14. Results

- **Checks:** 104 / 104 planted errors caught, 0 false alarms (see section 8 for why this is expected, and why it still matters as a regression test).
- **Mass balance:** 105.1 t of 121.4 t delivered is claimable now (87%); 16.3 t is held.
- **Issues:** 104 in total: 25 critical, 53 major, 26 minor.
- **People:** FO-07 has 47% of deliveries flagged against a 7% median. That's a training conversation, not 43 row fixes.
- **Field notes:** keyword rules reach 71% overall but only 24% on Hindi and 38% on Telugu. Claude results are added once it has been run (section 11).

---

## 15. Design decisions

| Decision | Why |
|---|---|
| **Plain SQL for checks** | Easy for anyone on an ops or data team to read and review. Rules are visible, not hidden in application code. |
| **Thresholds in a settings table** | Ops can tune limits without code changes. |
| **Planted-error testing** | You can't know if a check works without known answers. This turns the checks into a tested system rather than "it looks right". |
| **Severity levels** | Not every issue is equal. Critical issues threaten the credit; minor ones are evidence gaps. This keeps the fix list focused and avoids alert fatigue. |
| **Held vs claimable** | Turns a list of errors into the number a business cares about: how much can be claimed today. |
| **Officer-level view** | Most data problems are patterns in a person or a place, not one-off typos. |
| **Fix list with an owner** | A flag without an owner doesn't get fixed. |
| **AI with a confidence threshold** | AI handles languages that rules can't, but its output is only auto-accepted when it's confident, and a person reviews the rest and spot-checks the auto-accepted ones. |
| **The model never sees the labels** | Otherwise the accuracy number would mean nothing. |
| **Static dashboard** | Free to host, nothing to maintain, opens on any phone, and no server security to worry about. |
| **Fixed random seed** | Anyone can rerun the project and get exactly the same numbers. |
| **Simulated data, clearly labelled** | Shows the approach without using anyone's real data, and is honest about it. |

---

## 16. Limits

- **The data is simulated.** Catching all planted errors is expected because the checks were designed for them. Real records will contain problems nobody planned for.
- **The thresholds are my estimates:** yield 18–36%, kiln 450–750 °C, 400 kg/acre and 60 km/h. Real values should come from the methodology and the facility's own history.
- **The project area is a rectangle.** It should be the registered project boundary and the actual plot outlines.
- **It models one facility.** Distributed projects with many small kilns need a kiln-site and operator level (see section 17).
- **The duplicate check uses phone number only.** Real duplicates may have different phones, or share a family phone, so fuzzy matching on name, village and plot location would be needed, with care to avoid merging different family members.
- **No photo analysis.** The tool checks that a photo exists, not what it shows.
- **Field-note labels are my own.** A real answer key should come from the ops team.

---

## 17. What I'd do next

1. **Run it on one real week of records** and go through every flag and every miss with the ops team, then tune the thresholds.
2. **Add a kiln-site level for distributed projects:** yield per site, photo and GPS gaps per site, and two batches logged too close together at the same kiln.
3. **Move the checks into the field app,** so bad entries are stopped when they're typed, with this tool as the second layer across records. It's also a way to test the app's own rules.
4. **Add a satellite check** (Sentinel-2 NDVI) that application plots are actually farmed land.
5. **Use real boundaries and plot outlines** instead of a box.
6. **Feed the claimable total into the monitoring report** automatically.
7. **Run it on a schedule** (daily or weekly) and send each supervisor their team's fix list automatically.

A rollout plan with success metrics is in [`docs/PRD.md`](PRD.md).

---

## 18. Repository layout

```
biochar-audit-ready/
├── run.py                    one command: data → checks → AI score → audit pack → dashboard
├── requirements.txt          reportlab (for the PDF)
├── README.md
├── data/
│   ├── config.py             project area, facility, mandals
│   ├── generate.py           simulated data + planted errors
│   └── raw/                  batches, farmers, deliveries, field_notes, note_labels, planted_errors (CSV)
├── checks/
│   ├── checks.sql            the 10 checks
│   └── run_checks.py         loads SQLite, runs checks, scores them, officer + weekly stats
├── ai/
│   ├── tag_notes.py          Claude tagging (API or claude.ai paste)
│   ├── evaluate.py           scoring, keyword baseline, confidence routing
│   └── prompt_for_claude_ai.txt
├── dashboard/
│   ├── template.html         dashboard layout and charts
│   ├── build.py              fills the template → docs/index.html
│   └── audit_pack.py         PDF + CSVs + zip
├── output/                   flags.csv, results.json, ai_results.json
└── docs/                     served by GitHub Pages
    ├── index.html            the dashboard
    ├── audit_pack/           summary PDF, CSVs, zip
    ├── PRD.md                rollout plan, metrics, risks
    ├── PROJECT.md            this document
    └── screenshot.png
```

---

## 19. Running it yourself

Needs Python 3.9+ and one package.

```bash
pip install reportlab
python run.py --author "Your Name"
```

Open `docs/index.html` in a browser.

To add Claude's labels:

```bash
# with an API key
export ANTHROPIC_API_KEY=sk-ant-...      # Windows PowerShell: $env:ANTHROPIC_API_KEY="sk-ant-..."
python ai/tag_notes.py api
python run.py --author "Your Name"

# or without one
python ai/tag_notes.py prompt           # paste ai/prompt_for_claude_ai.txt into a new claude.ai chat
                                        # save the JSON reply as ai/claude_labels.json
python run.py --author "Your Name"
```

To change a threshold, edit `SETTINGS` in `checks/run_checks.py` and rerun. The scorecard immediately shows whether any check now misses errors or raises false alarms.

---

## 20. How I used AI

I used Claude as a coding partner. It wrote most of the code and the dashboard.

My part:
- picking the problem after reading the public Puro.earth verification report for the Medak facility;
- deciding what to check, how severe each issue is, and the held/claimable rule;
- setting up the planted-error test, so the checks are measured rather than assumed to work;
- reviewing the results. When early runs showed false alarms, I traced them to side effects in how errors were planted and fixed the generator;
- making sure the AI part is tested honestly: the model never sees the answer key, and its labels are only trusted above a confidence threshold.

---

## 21. Glossary

| Term | Meaning |
|---|---|
| **Biochar** | Charcoal-like material from heating biomass with little oxygen; locks carbon in a stable form |
| **Pyrolysis** | Heating biomass without much oxygen to make biochar |
| **Kon-Tiki kiln** | A simple cone-shaped open kiln used for small-scale biochar production |
| **CDR** | Carbon dioxide removal |
| **Credit / CORC** | A certificate representing one tonne of CO₂ removed (CORC is Puro.earth's name for it) |
| **MRV / dMRV** | Measurement, reporting and verification; "d" = digital |
| **Puro.earth** | A carbon removal standard and registry that certifies biochar projects |
| **Verifier / auditor** | Independent body that checks a project's evidence before credits are issued |
| **Mass balance** | Checking that what came out (delivered) doesn't exceed what was produced |
| **Yield** | Biochar weight ÷ feedstock weight |
| **Application rate** | kg of biochar applied per acre |
| **Mandal** | An administrative sub-division of a district in Telangana |
| **False alarm (false positive)** | A clean record wrongly flagged |
| **Regression test** | A fixed test run after every change, to catch anything that breaks |

---

## 22. Public sources used for context

- Puro.earth registry: Varaha Corn Seed Facility 1 (Medak, Telangana) — https://registry.puro.earth/projects/301704
- TechCrunch: Google's biochar carbon removal deal with Varaha (Jan 2025) — https://techcrunch.com/2025/01/16/google-strikes-worlds-largest-biochar-carbon-removal-deal-with-indian-startup-varaha
- AgFunderNews: Varaha's mobile app for geo-tagged, timestamped field evidence — https://agfundernews.com/breaking-varaha-signs-landmark-deal-with-google-to-make-smallholders-part-of-the-carbon-removal-solution
- YourStory: Varaha–Microsoft biochar offtake, cotton stalks from Maharashtra (Jan 2026) — https://yourstory.com/2026/01/varaha-offtake-agreement-microsoft-remove-carbon-dioxide
- Outlook Business: community-led biochar project rating; about 450 Kon-Tiki kilns at mobile sites (Oct 2026) — https://www.outlookbusiness.com/spotlight/pr-wire/varahas-community-led-biochar-project-achieves-a-bezero-carbon-ex-ante-rating-of-apre
- IndiaAI: Varaha's field app and remote-sensing boundary checks — https://aikosh.indiaai.gov.in/home/use-cases/details/varaha_scaling_high_integrity_nature_based_carbon_removals_through_ai_driven_verification.html

These were used only for context. No data from them is used in the simulation.
