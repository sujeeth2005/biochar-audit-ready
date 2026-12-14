"""
Score note tagging against the true labels (data/raw/note_labels.csv).

Compares:
  - a simple English keyword rule (the "no AI" baseline; always runs)
  - Claude's labels from ai/claude_labels.json (if that file exists)

Also tests a trust rule: accept Claude's label automatically only when its
confidence is >= THRESHOLD; send the rest to a person. We report how many notes
a person still has to read, and how accurate the auto-accepted ones are.

Writes output/ai_results.json for the dashboard.
"""
import csv
import json
import os
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THRESHOLD = 0.8

KEYWORDS = [  # checked in this order; first match wins
    ("consent_issue", ["sign", "consent", "form"]),
    ("quantity_dispute", ["less", "short", "fewer", "match", "light"]),
    ("quality_complaint", ["wet", "dust", "lump", "stone", "complain"]),
    ("transport_delay", ["late", "tractor", "road", "delay", "rain", "vehicle"]),
    ("farmer_unavailable", ["not at home", "nobody", "no answer", "not at"]),
]


def keyword_label(text):
    t = text.lower()
    for label, words in KEYWORDS:
        if any(w in t for w in words):
            return label
    return "no_issue"


def score(pred, truth, meta):
    rows = [(nid, pred.get(nid), truth[nid]) for nid in truth]
    correct = sum(p == t for _, p, t in rows)
    by_lang = defaultdict(lambda: [0, 0])
    for nid, p, t in rows:
        by_lang[meta[nid]["language"]][0] += p == t
        by_lang[meta[nid]["language"]][1] += 1
    hard = [(p == t) for nid, p, t in rows if meta[nid]["hard_case"] == "Y"]
    return {
        "accuracy": round(correct / len(rows), 4), "correct": correct, "total": len(rows),
        "by_language": {k: {"accuracy": round(v[0] / v[1], 4), "n": v[1]} for k, v in sorted(by_lang.items())},
        "hard_cases": {"accuracy": round(sum(hard) / len(hard), 4) if hard else None, "n": len(hard)},
        "errors": [{"note_id": nid, "text": meta[nid]["text"], "predicted": p, "true": t}
                   for nid, p, t in rows if p != t],
    }


def main():
    with open(os.path.join(ROOT, "data", "raw", "note_labels.csv"), encoding="utf-8") as f:
        lab = {r["note_id"]: r for r in csv.DictReader(f)}
    with open(os.path.join(ROOT, "data", "raw", "field_notes.csv"), encoding="utf-8") as f:
        notes = {r["note_id"]: r for r in csv.DictReader(f)}
    truth = {k: v["true_label"] for k, v in lab.items()}
    meta = {k: {**notes[k], "hard_case": lab[k]["hard_case"]} for k in truth}

    out = {"threshold": THRESHOLD, "label_counts": Counter(truth.values()),
           "languages": Counter(m["language"] for m in meta.values())}
    out["baseline"] = score({k: keyword_label(meta[k]["text"]) for k in truth}, truth, meta)
    print(f"Keyword baseline: {out['baseline']['accuracy']:.0%}  by language: "
          + ", ".join(f"{k} {v['accuracy']:.0%}" for k, v in out["baseline"]["by_language"].items()))

    path = os.path.join(ROOT, "ai", "claude_labels.json")
    if os.path.exists(path):
        raw = json.load(open(path, encoding="utf-8"))
        items = raw["labels"] if isinstance(raw, dict) else raw
        model = raw.get("model", "Claude (claude.ai)") if isinstance(raw, dict) else "Claude (claude.ai)"
        pred = {x["note_id"]: x["label"] for x in items}
        conf = {x["note_id"]: float(x.get("confidence", 0)) for x in items}
        eng = {x["note_id"]: x.get("english", "") for x in items}
        c = score(pred, truth, meta)
        auto = [k for k in truth if conf.get(k, 0) >= THRESHOLD]
        review = [k for k in truth if conf.get(k, 0) < THRESHOLD]
        auto_ok = sum(pred.get(k) == truth[k] for k in auto)
        review_wrong = sum(pred.get(k) != truth[k] for k in review)
        c["model"] = model
        c["routing"] = {
            "auto_accepted": len(auto), "sent_to_human": len(review),
            "auto_accuracy": round(auto_ok / len(auto), 4) if auto else None,
            "errors_caught_by_review": review_wrong,
            "errors_that_slipped_through": len(auto) - auto_ok,
        }
        for e in c["errors"]:
            e["english"] = eng.get(e["note_id"], "")
            e["confidence"] = conf.get(e["note_id"])
        confusion = Counter((truth[k], pred.get(k)) for k in truth if pred.get(k) != truth[k])
        c["top_confusions"] = [{"true": a, "predicted": b, "n": n} for (a, b), n in confusion.most_common(5)]
        out["claude"] = c
        r = c["routing"]
        print(f"Claude ({model}): {c['accuracy']:.0%}  by language: "
              + ", ".join(f"{k} {v['accuracy']:.0%}" for k, v in c["by_language"].items()))
        print(f"  auto-accepted {r['auto_accepted']} at {r['auto_accuracy']:.0%} accuracy; "
              f"{r['sent_to_human']} sent to a person ({r['errors_caught_by_review']} of them were wrong)")
    else:
        out["claude"] = None
        print("No ai/claude_labels.json yet. Run: python ai/tag_notes.py prompt   (or: api)")

    os.makedirs(os.path.join(ROOT, "output"), exist_ok=True)
    with open(os.path.join(ROOT, "output", "ai_results.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
