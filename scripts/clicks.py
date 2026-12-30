"""Read a key log (spec 059, as 040 records it): where typing fell short.

    python scripts/clicks.py                       # the newest log in runs/keys/
    python scripts/clicks.py runs/keys/<file>.jsonl

Under each logged line it shows the clicks that went into it (which tile, how far down the menu, the blank it filled,
what was typed first), the Enters the page answered with a ✕, and the lines taken back. Then the totals.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PICKS = {"recorder", "recsay", "recuse", "recwhomove", "reccomer", "recsw", "recmg", "recflip", "receffect", "rechits",
         "leadpick", "sendin", "reclog"}


def newest():
    logs = sorted((ROOT / "runs" / "keys").glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not logs:
        sys.exit("no key logs in runs/keys/")
    return logs[-1]


def main(path):
    events = [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]
    print(f"{path}  ({len(events)} events)\n")
    trouble, totals = [], Counter()
    for e in events:
        kind = e.get("kind")
        if kind == "click" and e.get("act") in PICKS:
            totals["picked by click"] += 1
            where = f" #{e['i'] + 1} of {len(e.get('menu') or [])}" if "i" in e else ""
            trouble.append(f"  click {e.get('label', '')!r}{where} · blank {e.get('want') or '-'!r} · typed {e.get('box') or ''!r}")
        elif kind == "key" and e.get("key") == "Tab" and e.get("box"):
            totals["picked by Tab"] += 1
        elif kind == "key" and e.get("key") == "Enter":
            totals["Enters"] += 1
            if (e.get("msg") or "").startswith("✕"):
                totals["Enters refused"] += 1
                trouble.append(f"  refused: {e['msg']} · typed {e.get('box') or ''!r}")
        elif kind == "line":
            if e.get("how") == "logged":
                totals["lines logged"] += 1
                totals["keys in logged lines"] += e.get("keys", 0)
                if trouble:
                    print(f"turn {e.get('turn') or '?'} · {e.get('text', '').strip()}" + (f"  ({e['keys']} keys)" if "keys" in e else ""))
                    print("\n".join(trouble))
                    print()
                trouble = []
            else:
                totals["lines taken back"] += 1
                trouble.append(f"  taken back: {e.get('text', '')}")
    print("Totals")
    for k in ("lines logged", "lines taken back", "picked by Tab", "picked by click", "Enters", "Enters refused", "keys in logged lines"):
        print(f"  {k}: {totals[k]}")
    if totals["lines logged"]:
        print(f"  keys a line: {totals['keys in logged lines'] / totals['lines logged']:.1f}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else newest())
