"""List the turn-entry notes (spec 040): what each typed line should have done, kept apart from the page's 👍👎.

    python scripts/entry_notes.py            # every note in runs/feedback/entry.jsonl
    python scripts/entry_notes.py --tests    # each as a stub to add to tests/js/reader.test.mjs once agreed

Each note keeps the line, what the reader made of it word by word, anything skipped or refused, and the keys it took.
"""
import json
import sys
from pathlib import Path

NOTES = Path(__file__).resolve().parent.parent / "runs" / "feedback" / "entry.jsonl"


def main(tests):
    if not NOTES.exists():
        sys.exit("no entry notes yet: turn on ✎ Entry notes in the logger")
    notes = [json.loads(x) for x in NOTES.read_text().splitlines() if x.strip()]
    for i, n in enumerate(notes, 1):
        if tests:
            print(f"check('note {i}: {n['want'][:60]}', () => {{\n  const ev = r({json.dumps(n.get('typed', ''))});\n"
                  f"  // want: {n['want']}\n  // read as: {n.get('read', '')}\n}});\n")
            continue
        print(f"{i}. turn {n.get('turn', '?')} · typed `{n.get('typed', '')}`{' (last line)' if n.get('last') else ''}")
        print(f"   want: {n['want']}")
        for k in ("read", "skipped", "refused"):
            if n.get(k):
                print(f"   {k}: {n[k]}")
        print(f"   {n.get('keys', 0)} keys · {n.get('tabs', 0)} Tab · {n.get('dels', 0)} ⌫ · {n.get('clicks', 0)} clicks\n")
    print(f"{len(notes)} notes")


if __name__ == "__main__":
    main("--tests" in sys.argv)
