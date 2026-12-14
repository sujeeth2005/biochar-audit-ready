# biochar-audit-ready

A small tool that checks biochar delivery records (kiln batch → farmer → field) for errors, makes a fix list for the field team, and builds the files an auditor asks for.

**Live dashboard:** https://sujeeth2005.github.io/biochar-audit-ready/  
**Full write-up:** [docs/PROJECT.md](docs/PROJECT.md)

![dashboard](docs/screenshot.png)

> The data is simulated. I based the numbers on the corn-cob biochar facility in Medak, Telangana, because it has public Puro.earth registry and verification reports. It is not affiliated with Varaha and has no real farmer or company data. All names are made up.

## Why I made this

A biochar credit depends on the records behind it: how much went into each kiln batch, how much came out, who got it, where, and whether they signed. These get typed on phones in villages, so small mistakes creep in, like a swapped GPS value, 2.5 acres typed as 0.25, or the same farmer registered twice. Usually you find out during verification, which is the worst time. I wanted to see how far simple checks could get.

This gets harder as projects spread out. A single plant has one set of scales and a few operators. A distributed project has hundreds of small kilns at mobile sites and lots of field staff, so more records come in from more people. That's the case I'm most interested in, and why the checks look across records (batch vs delivery vs farmer) instead of one form at a time.

## What's in it

- `data/generate.py`: makes one simulated quarter (182 batches, 630 farmers, 648 deliveries, 150 field notes). I break 104 records on purpose and save which ones, so the checks can be scored.
- `checks/checks.sql`: 10 checks in plain SQL (SQLite). All the limits are in one settings table.
- `checks/run_checks.py`: runs the checks, scores them against the planted errors, and works out the error rate per field officer.
- `ai/`: sorts the field notes (Telugu, Hindi, English, mixed) into issue types with Claude, and compares that with simple keyword rules.
- `dashboard/`: builds the dashboard (one static HTML page) and the audit pack (PDF and CSVs).
- `docs/PRD.md`: how I'd roll this out with a real team.

### The checks

| Severity | Check | Why |
|---|---|---|
| Critical | Batch over-drawn | More biochar delivered than the batch made |
| Critical | Yield out of range | Batch weight numbers don't make sense |
| Critical | Delivered before produced | Wrong batch ID or wrong time |
| Critical | Duplicate farmer (same phone) | Same person counted twice |
| Major | GPS outside project area | Catches (0,0) and swapped lat/lon too |
| Major | Impossible travel | Same officer 30+ km apart within minutes |
| Major | Missing consent | Can't go into the claim |
| Major | Application rate outlier | Usually a kg or acres typo |
| Major | Kiln temperature | Outside the expected range |
| Minor | Missing photo | Evidence gap |

A delivery is **held** if it has a Critical or Major issue, or its batch has a Critical one. Otherwise it's **claimable**.

## Results on the simulated data

- All 104 planted errors were caught, with 0 clean records flagged by mistake. That's expected because I wrote the checks for those errors. Real data will have problems I didn't plan for.
- 105.1 t of the 121.4 t delivered is claimable. 16.3 t is held until fixed.
- One officer (FO-07) has 47% of deliveries flagged against a team median of 7%. That looks like a training issue, not 40 separate fixes.
- Keyword rules get 100% of English notes right but only 24% of Hindi and 38% of Telugu notes. That's the reason to try an LLM here.

## How I used AI

I used Claude as a coding partner to write most of the code and the dashboard. What I did: picked the problem after reading Varaha's public Puro verification report, decided what the checks and the held/claimable rule should be, and set up the planted-error test so I'm not just trusting that the code works. For the note tagging, Claude only sees the note text, never the correct labels, and I only auto-accept its answer when its confidence is high.

## Run it

```
pip install reportlab
python run.py --author "Your Name"
```
Then open `docs/index.html`.

To add Claude's note labels: run `python ai/tag_notes.py api` (needs `ANTHROPIC_API_KEY`), or run `python ai/tag_notes.py prompt`, paste `ai/prompt_for_claude_ai.txt` into claude.ai and save the reply as `ai/claude_labels.json`. Then run `python run.py` again.

## Limits / next steps

- The limits (yield 18–36%, 450–750 °C, 400 kg/acre, 60 km/h) are my guesses. They should come from the methodology and the facility's history.
- The project area is a rectangle. It should use the real boundary and plot outlines.
- I modelled one facility. For distributed kilns I'd add the kiln site and operator as another level: yield per site, photo/GPS gaps per site, and two batches logged too close together at the same kiln.
- Varaha's app already blocks some bad entries at the time of capture. This would sit on top as a second check across records, and as a way to test the app's own rules.
- Next: run it on one real week of data and go through every miss, put the checks inside the field app, add a satellite check that plots are farmed, and feed the claimable total into the monitoring report.
