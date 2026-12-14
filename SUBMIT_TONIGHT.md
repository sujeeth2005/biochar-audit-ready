# Submit tonight: checklist (about 45 minutes)

## 1. Add Claude's labels (10 min)
1. Open `ai/prompt_for_claude_ai.txt`, copy all of it, and paste it into a **new** chat on claude.ai.
2. Copy the JSON reply (the part from `[` to `]`) into a new file called `ai/claude_labels.json`.
3. Run:
```bash
cd biochar-audit-ready
pip3 install reportlab
python3 run.py --author "Your Name"
open docs/index.html
```
Check that the **AI on field notes** section now has a Claude column. If Claude gets some notes wrong, **leave them in**. Showing where AI fails is the point of this section.

## 2. Put it on GitHub and turn on Pages (10 min)
1. On github.com, create a new **public** repo called `biochar-audit-ready`, with no README.
2. Push the code:
```bash
cd biochar-audit-ready
git init
git add .
git commit -m "Audit-Ready: biochar data health check prototype"
git branch -M main
git remote add origin https://github.com/<your-username>/biochar-audit-ready.git
git push -u origin main
```
3. In the repo, open **Settings, then Pages**, set Source to "Deploy from a branch", Branch to `main`, and folder to `/docs`. Then save.
4. After 1–2 minutes, the page is live at `https://<your-username>.github.io/biochar-audit-ready/`
5. Put that link in the README, where it says "Live dashboard".

## 3. Record a 2-minute video (15 min): Loom, or QuickTime screen recording
**0:00–0:15.** "Varaha's biochar credits depend on field records. I read the public verification report for the Medak corn-cob facility and built a prototype of the data-quality tool I'd want as a product intern. It runs on simulated data."
**0:15–0:40.** Overview: "121 tonnes delivered. 105 are claimable now, and 16 are held because of issues."
**0:40–1:00.** The scorecard: "I planted 104 errors, such as swapped GPS, duplicate farmers and over-drawn batches. The checks caught all of them with zero false alarms. That's expected on simulated data; the real test is your data."
**1:00–1:20.** The officer chart: "One officer has 47% of deliveries flagged against a 7% median. That's a training conversation, not 40 row fixes." Then filter the fix list to FO-07 and click Download: "This goes to his supervisor on WhatsApp."
**1:20–1:45.** AI section: "Keyword rules fail on Telugu and Hindi notes. Claude does much better, but I only auto-accept high-confidence labels; the rest go to a person. Here's where it was wrong."
**1:45–2:00.** Audit pack: "One click gives the PDF and CSVs a verifier asks for. Next step: run it on one real week of records and read every miss."

## 4. Application message (copy and edit)
> Hi Varaha team,
> I'm applying for the Product Intern role. Instead of only sending a resume, I built a small prototype of the kind of tool the role describes: monitoring operational data, flagging issues early, automating repeat work, and using AI with checks on when to trust it.
>
> **Audit-Ready** traces simulated biochar from kiln batch to farmer, runs 10 data-quality checks in SQL, finds the field officer who needs support, uses Claude to label Telugu and Hindi field notes (accuracy measured, with low-confidence labels sent to a person), and exports an audit pack in one click. It's modelled on public information about your Medak facility and uses no real data.
>
> Live: <link> · Code: <link> · 2-min walkthrough: <link>
>
> I'd love to learn how your team handles this today and where the real gaps are.
> <Your name> · <phone> · <LinkedIn>

## Before you send
- [ ] The page says "simulated data" and "not affiliated" at the top (it already does; don't remove it)
- [ ] Your name is set using `--author`
- [ ] The Claude column is filled in
- [ ] All three links open in a private or incognito window
