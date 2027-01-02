"""Read a key log (spec 059, as 040 records it): where typing fell short.

    python scripts/clicks.py                       # the newest log in runs/keys/
    python scripts/clicks.py runs/keys/<file>.jsonl
    python scripts/clicks.py --all                 # every log, ranked: what to fix first (052)

Under each logged line it shows the clicks that went into it (which tile, how far down the menu, the blank it filled,
what was typed first), the Enters the page answered with a ✕, and the lines taken back. Then the totals.
"""
import json
import re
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
            elif e.get("how") == "refused":
                trouble.append(f"  refused: {e.get('read') or ''} · typed {e.get('typed') or ''!r}")
            elif e.get("how") == "undone":
                totals["lines taken back"] += 1
                trouble.append(f"  taken back: {e.get('text', '')}")
    print("Totals")
    for k in ("lines logged", "lines taken back", "picked by Tab", "picked by click", "Enters", "Enters refused", "keys in logged lines"):
        print(f"  {k}: {totals[k]}")
    if totals["lines logged"]:
        print(f"  keys a line: {totals['keys in logged lines'] / totals['lines logged']:.1f}")


def plain(msg):
    """A refusal without what it was about, so the same one counts together."""
    return re.sub(r"[“‘\"][^”’\"]*[”’\"]", "“…”", msg.removeprefix("✕").strip())


def everything(folder):
    """Every log together, worst first. Older logs have no seconds or skipped words, so those lists start with 052."""
    refused, samples, skipped, unmodeled, back, slow, lines, logs = Counter(), {}, Counter(), Counter(), Counter(), [], 0, 0
    for path in sorted(Path(folder).glob("*.jsonl")):
        logs += 1
        for raw in path.read_text().splitlines():
            try:
                e = json.loads(raw)
            except ValueError:
                continue
            how = e.get("how") if e.get("kind") == "line" else None
            if how == "refused":
                why = plain(e.get("read") or "")                    # a line's reason is in `read` (keylog.js)
                refused[why] += 1
                samples.setdefault(why, []).append(e.get("typed") or "")
            elif how == "logged":
                lines += 1
                skipped.update((e.get("skipped") or "").split())
                if e.get("unmodeled"):
                    unmodeled[e["unmodeled"]] += 1
                if e.get("secs"):
                    slow.append((e["secs"], e.get("text", "").strip()))
            elif how == "undone":
                back[e.get("text", "").strip()] += 1
    print(f"{logs} logs, {lines} lines logged")

    def show(title, rows):
        print(f"\n{title}")
        print("\n".join(rows) if rows else "  none")
    show("Refused", [f"  {n:>4}  {msg}   e.g. {samples[msg][-1]!r}" for msg, n in refused.most_common(15)])
    show("Words skipped", [f"  {n:>4}  {w}" for w, n in skipped.most_common(15)])
    show("Moves not modeled", [f"  {n:>4}  {w}" for w, n in unmodeled.most_common(15)])
    show("Lines taken back", [f"  {n:>4}  {w}" for w, n in back.most_common(15)])
    show("Slowest lines, in seconds", [f"  {s:>6.1f}  {w}" for s, w in sorted(slow, reverse=True)[:15]])


if __name__ == "__main__":
    if "--all" in sys.argv[1:]:
        everything(ROOT / "runs" / "keys")
        sys.exit()
    main(sys.argv[1] if len(sys.argv) > 1 else newest())
