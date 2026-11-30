#!/usr/bin/env python3
"""Does the Rust engine play as the Python one does? The Python engine is the reference.

    rust/compare.py parity [--meta N] [--random N] [--seed S] [--show K] [--dump FILE] [--file FILE]
    rust/compare.py bench  [--games N] [--repeat R]

`parity` plays the same games in both engines and compares every event (each random draw is one) and the state digest
after the start and after each turn. It exits non-zero on any mismatch. `--dump` saves the failing games; `--file`
plays a saved file again. `bench` times both engines on meta-team games.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from champions import rustbin, stats                                                     # noqa: E402
from champions.engine import game, items, mega, teams                                    # noqa: E402
from champions.engine.effects_table import INERT_ABILITIES, MODELED_ABILITIES, MOVES     # noqa: E402
from champions.engine.replay import digest, log_to_list                                  # noqa: E402
from champions.solver.rollout import random_choices                                      # noqa: E402

MAX_TURNS = 60
META_DIR = ROOT / "teams" / "meta"


def meta_teams():
    """Each tournament team as the four it brings, leads first."""
    out = []
    for path in sorted(META_DIR.glob("*.json")):
        entry = json.loads(path.read_text())
        by_species = {spec["species"]: spec for spec in entry["team"]}
        out.append([by_species[name] for name in entry["bring"]])
    return out


def random_spec(rnd, species, stones, abilities, held):
    name = rnd.choice(species)
    spread = [0] * 6
    for _ in range(rnd.randint(0, stats.MAX_SP_TOTAL)):
        i = rnd.randrange(6)
        spread[i] = min(stats.MAX_SP_PER_STAT, spread[i] + 1)
    if rnd.random() < 0.25:                      # about one in four holds its own Mega Stone
        name = rnd.choice(sorted(stones))
        item = rnd.choice(stones[name])
    else:
        item = rnd.choice(held)
    return {"species": name, "ability": rnd.choice(abilities), "item": item,
            "nature": rnd.choice(sorted(set(stats._UP_DOWN) | stats.NEUTRAL)), "sp": "/".join(map(str, spread)),
            "moves": rnd.sample(sorted(MOVES), 4)}


def random_pool():
    """Species, who has which Mega Stone, every ability the engine takes and every item it takes."""
    species = sorted(name for name, p in teams._species().items() if not p["is_mega"])
    stones = {}
    for stone in sorted(items._mega_stones()):
        for name in species:
            form = mega.form_for(type("Held", (), {"item": stone, "species": name}))
            if form and mega.form_ability(form) in MODELED_ABILITIES | INERT_ABILITIES:
                stones.setdefault(name, []).append(stone)
    return species, stones, sorted(MODELED_ABILITIES | INERT_ABILITIES), sorted(items.MODELED_ITEMS | items.INERT_ITEMS)


def meta_games(count, rnd):
    pool = meta_teams()
    return [{"label": f"meta {n}", "teams": rnd.sample(pool, 2), "seed": rnd.randrange(2 ** 31),
             "policy_seed": rnd.randrange(2 ** 31), "max_turns": MAX_TURNS, "format": "doubles"} for n in range(count)]


def random_games(count, rnd):
    pool = random_pool()
    out = []
    for n in range(count):
        singles = rnd.random() < 0.15
        sizes = (1, 3, 4) if singles else (2, 3, 4, 4, 6)
        both = []
        for _ in range(2):
            size = rnd.choice(sizes)
            both.append([random_spec(rnd, *pool) for _ in range(size)])
        out.append({"label": f"random {n}", "teams": both, "seed": rnd.randrange(2 ** 31),
                    "policy_seed": rnd.randrange(2 ** 31), "max_turns": MAX_TURNS,
                    "format": "singles" if singles else "doubles"})
    return out


def play(item, record=True):
    """One game in the Python engine, in the form of a `champions-rs run` line. Returns (line, turns played)."""
    battle, states, error = None, [], None
    rnd = random.Random(item["policy_seed"])
    try:
        battle = game.start(item["teams"], item["seed"], item["format"])
        battle.record = record
        if record:
            states.append(digest(battle))
        while battle.winner is None and battle.turn < item["max_turns"]:
            game.play_turn(battle, random_choices(battle, 0, rnd) + random_choices(battle, 1, rnd))
            if record:
                states.append(digest(battle))
    except Exception as e:                      # whatever stops Python must stop Rust too
        error = str(e) or type(e).__name__
    events = log_to_list(battle) if battle is not None and record else []
    line = {"events": events, "states": states, "error": error}
    return json.loads(json.dumps(line)), battle.turn if battle is not None else 0


def _first_difference(a, b):
    for i in range(max(len(a), len(b))):
        if i >= len(a) or i >= len(b) or a[i] != b[i]:
            return i
    return None


def _at(seq, i):
    return json.dumps(seq[i]) if i < len(seq) else "(nothing: this engine stopped here)"


def _paths(a, b, path="state"):
    """Where two digests differ."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            yield from _paths(a.get(k), b.get(k), f"{path}.{k}")
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from _paths(x, y, f"{path}[{i}]")
    elif a != b:
        yield f"{path}: Python {json.dumps(a)}, Rust {json.dumps(b)}"


def difference(python, rust):
    """What differs between two lines, as text, or None."""
    i = _first_difference(python["events"], rust.get("events", []))
    if i is not None:
        before = [f"      {json.dumps(e)}" for e in python["events"][max(0, i - 6):i]]
        return "\n".join([f"    event {i} differs. Before it:", *before, f"    Python {_at(python['events'], i)}",
                          f"    Rust   {_at(rust.get('events', []), i)}",
                          f"    errors: Python {python['error']!r}, Rust {rust.get('error')!r}"])
    i = _first_difference(python["states"], rust.get("states", []))
    if i is not None:
        states = rust.get("states", [])
        if i < len(python["states"]) and i < len(states):
            return "\n".join([f"    state {i} differs:", *(f"      {p}" for p in
                                                          list(_paths(python["states"][i], states[i]))[:12])])
        return f"    Python has {len(python['states'])} states, Rust {len(states)}"
    if (python["error"] is None) != (rust.get("error") is None):
        return f"    errors differ: Python {python['error']!r}, Rust {rust.get('error')!r}"
    return None


def parity(args):
    if args.file:
        games = json.loads(Path(args.file).read_text())
    else:
        rnd = random.Random(args.seed)
        games = meta_games(args.meta, rnd) + random_games(args.random, rnd)
    started = time.perf_counter()
    binary = rustbin.build()
    lines, _ = rustbin.run("run", games, "--record", binary=binary)
    turns = events = draws = errors = 0
    failed = []
    for item, rust in zip(games, lines):
        python, played = play(item)
        turns += played
        events += len(python["events"])
        draws += sum(1 for e in python["events"] if e["kind"] == "rng")
        errors += python["error"] is not None
        found = difference(python, rust)
        if found:
            failed.append((item, found))
    for item, found in failed[:args.show]:
        print(f"MISMATCH {item.get('label', '')}: seed {item['seed']}, policy seed {item['policy_seed']}, "
              f"{item['format']}\n{found}")
    if len(lines) != len(games):
        print(f"champions-rs returned {len(lines)} lines for {len(games)} games")
    if failed and args.dump:
        Path(args.dump).write_text(json.dumps([item for item, _ in failed]))
        print(f"failing games saved: rust/compare.py parity --file {args.dump}")
    mismatches = len(failed) + len(games) - len(lines)
    print(f"parity: {len(games)} games, {turns} turns, {events} events, {draws} draws, {errors} engine errors, "
          f"{mismatches} mismatches ({time.perf_counter() - started:.1f} s)")
    return 1 if mismatches else 0


def bench(args):
    games = meta_games(args.games, random.Random(args.seed))
    started = time.perf_counter()
    turns = sum(play(item, record=False)[1] for item in games)
    python = time.perf_counter() - started
    binary = rustbin.build()
    _, timing = rustbin.run("run", games, "--repeat", str(args.repeat), binary=binary)
    measured = dict(re.findall(r"(\S+)=(\S+)", timing))
    rust_ms = float(measured["ms/turn"])
    python_ms = python * 1000 / turns
    print(f"Python: {len(games)} games, {turns} turns, {python_ms:.3f} ms/turn, {len(games) / python:.0f} games/s")
    print(f"Rust:   {timing}")
    print(f"bench: Rust is {python_ms / rust_ms:.0f} times as fast per turn")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("parity")
    p.add_argument("--meta", type=int, default=200)
    p.add_argument("--random", type=int, default=800)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--show", type=int, default=3)
    p.add_argument("--dump")
    p.add_argument("--file")
    p = sub.add_parser("bench")
    p.add_argument("--games", type=int, default=400)
    p.add_argument("--repeat", type=int, default=20)
    p.add_argument("--seed", type=int, default=1)
    args = parser.parse_args(argv)
    try:
        return (parity if args.command == "parity" else bench)(args)
    except rustbin.RustUnavailable as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
