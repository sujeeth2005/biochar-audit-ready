"""
Tag field officers' free-text notes (Telugu, Hindi, English, mixed) with Claude.

Two ways to run it:

  1) With an API key (no extra packages needed):
       export ANTHROPIC_API_KEY=sk-ant-...
       python ai/tag_notes.py api
     Writes ai/claude_labels.json

  2) Without an API key, using claude.ai:
       python ai/tag_notes.py prompt
     Open ai/prompt_for_claude_ai.txt, paste it into a new chat at claude.ai,
     copy the JSON Claude returns, and save it as ai/claude_labels.json

Then score it:  python ai/evaluate.py

The notes sent to Claude contain only note_id and text. The true labels live in
data/raw/note_labels.csv and are never shown to the model.
"""
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.environ.get("CLAUDE_MODEL", "claude-haiku-5-5")
BATCH = 25

LABELS = {
    "no_issue": "delivery went fine, nothing to act on",
    "farmer_unavailable": "farmer absent / unreachable / someone else received it",
    "quantity_dispute": "bags or weight do not match the slip",
    "transport_delay": "vehicle, road, weather or driver delay",
    "quality_complaint": "biochar wet, dusty, lumpy, stones, smell",
    "consent_issue": "consent form not signed, refused, or signer not the farmer",
}

INSTRUCTIONS = f"""You are helping the operations team of a biochar carbon-removal project in Telangana, India.
Field officers write short notes after delivering biochar to smallholder farmers. Notes may be in
Telugu, Hindi, English, or Telugu/Hindi written in English letters.

Give each note exactly one label:
{chr(10).join(f'- {k}: {v}' for k, v in LABELS.items())}

If a note mentions more than one thing, pick the one the ops team must act on
(a consent or quantity problem matters more than a delay that was already resolved).

For each note also give:
- confidence: a number from 0 to 1 for how sure you are of the label
- english: a one-line English translation or summary

Reply with ONLY a JSON array, no other text, like:
[{{"note_id": "N0001", "label": "no_issue", "confidence": 0.95, "english": "..."}}]
"""


def load_notes():
    with open(os.path.join(ROOT, "data", "raw", "field_notes.csv"), encoding="utf-8") as f:
        return [{"note_id": r["note_id"], "text": r["text"]} for r in csv.DictReader(f)]


def ask_claude(notes, key):
    body = json.dumps({
        "model": MODEL,
        "max_tokens": 4000,
        "system": INSTRUCTIONS,
        "messages": [{"role": "user", "content": json.dumps(notes, ensure_ascii=False)}],
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=body, method="POST",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read())
            text = "".join(b.get("text", "") for b in data["content"])
            return json.loads(text[text.index("["): text.rindex("]") + 1])
        except (urllib.error.HTTPError, urllib.error.URLError, ValueError) as e:
            if attempt == 3:
                raise
            print(f"  retrying after error: {e}")
            time.sleep(3 * (attempt + 1))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "prompt"
    notes = load_notes()
    if mode == "prompt":
        path = os.path.join(HERE, "prompt_for_claude_ai.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(INSTRUCTIONS + "\nNotes:\n" + json.dumps(notes, ensure_ascii=False, indent=1))
        print(f"Wrote {path} ({len(notes)} notes). Paste it into claude.ai and save the JSON reply as ai/claude_labels.json")
        return
    if mode != "api":
        sys.exit("usage: python ai/tag_notes.py [prompt|api]")
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        sys.exit("Set ANTHROPIC_API_KEY first, or use: python ai/tag_notes.py prompt")
    out = []
    for i in range(0, len(notes), BATCH):
        chunk = notes[i:i + BATCH]
        print(f"notes {i + 1}-{i + len(chunk)} ...")
        out += ask_claude(chunk, key)
    with open(os.path.join(HERE, "claude_labels.json"), "w", encoding="utf-8") as f:
        json.dump({"model": MODEL, "labels": out}, f, ensure_ascii=False, indent=1)
    print(f"Saved {len(out)} labels to ai/claude_labels.json. Now run: python ai/evaluate.py")


if __name__ == "__main__":
    main()
