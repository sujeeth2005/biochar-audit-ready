# PRD: Audit-Ready (biochar data health check)

*Prototype PRD. Written as a product intern would write it for week one, before talking to the field team.*

## 1. Problem
Biochar delivery records (batch, farmer, kg, GPS, photo, consent) are entered on phones by field officers. Errors are found late, during internal review or external verification. Fixing them then means revisits, delayed issuance, and credits that are held or lost.

## 2. Users
| User | Need |
|---|---|
| Field officer | Know which of *my* records are wrong, and exactly what to do about each one |
| Field supervisor | See which officers or villages need attention this week |
| Facility operator | Learn quickly when a batch's numbers look wrong |
| Ops / MRV lead | A trustworthy claimable total, and an audit pack without a week of spreadsheet work |
| Partners / verifier | Clean, consistent evidence |

## 3. Goals and success metrics
| Metric | Baseline (to measure) | Target after 8 weeks |
|---|---|---|
| Share of deliveries with a blocking issue at month end | ? | Down 50% |
| Median days from error to fix | ? | Under 7 days |
| Hours to prepare the monitoring data pack | ? | Under 2 hours |
| Planted-error recall (regression test on every release) | 100% | Stays 100% |
| False alarms per 100 records (from officer feedback) | ? | Under 2 |
| AI note labels auto-accepted that turned out wrong (weekly spot-check) | ? | Under 3% |

## 4. Scope
**In (v1):** 10 checks; severity levels; a fix list per officer; officer error rates; claimable vs held totals; the audit pack; Claude tagging of notes with a confidence threshold.
**Out (v1):** blocking errors inside the field app, satellite checks, and automatic edits to source data. The tool flags problems; people fix them.

## 5. Requirements
1. Checks run daily on new records, and on demand.
2. Every flag has: severity, the record, the owner, a plain-language reason, and a suggested fix.
3. Thresholds can be changed without a code change.
4. The fix list can be filtered by officer and exported, so it can go on WhatsApp in a minute.
5. The audit pack is reproducible: the same inputs always give the same pack.
6. AI labels are never final on their own. Low-confidence labels go to a person, and a sample of high-confidence ones is spot-checked every week.
7. All checks are tested against a fixed set of planted errors before any change goes live.

## 6. Rollout
| Week | Step |
|---|---|
| 1 | Run on last month's real records, read every flag with the ops lead, and tune the thresholds |
| 2 | Share fix lists with 2 supervisors; collect "false alarm" feedback |
| 3–4 | Daily run for one district; train officers (15 min, in person, in the local language) |
| 5–8 | All districts; weekly officer report; measure the metrics in section 3 |

## 7. Risks
- **Alert fatigue:** too many Minor flags and people stop reading. *Mitigation:* show Critical first, and send weekly digests for Minor.
- **Blame culture:** officer error rates feel like surveillance. *Mitigation:* frame them as support, follow up with training not penalties, and review them together.
- **Over-trusting AI:** *Mitigation:* the confidence threshold, a weekly spot-check, and a person always signs off before anything goes into the claim.
- **Wrong thresholds:** *Mitigation:* take them from the methodology and the facility's history, and review them monthly.

## 8. Open questions for the team
1. Which checks already exist in the current app, and where are the gaps?
2. What blocked or delayed the last verification?
3. How do officers want to receive fixes: in-app, WhatsApp or a call?
