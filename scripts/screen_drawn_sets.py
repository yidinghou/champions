"""Spec 029's screen: the search that draws the opponent's sets from the guess against the one that plays the
guess's likeliest set (027's stand-ins), with every set hidden.

    python3 scripts/screen_drawn_sets.py [--games N] [--iterations N] [--seed N] [--json FILE]

Each pair of games takes two `teams/meta/` files; each side's true sets are drawn from usage for its file's `bring`, and
the engines swap sides for the second game. Each engine knows its own sets, sees the other's four species, and learns
the moves the other uses as they are used. It needs the Rust binary (python3 -m champions.rustbin).
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from champions.engine import game                     # noqa: E402
from champions.explore import api                      # noqa: E402
from champions.explore.closed import ClosedSheet      # noqa: E402
from champions.solver import native, slot             # noqa: E402

MAX_TURNS = 40
ENGINES = ("draw", "likeliest")


def metas():
    return [json.loads(p.read_text()) for p in sorted((ROOT / "teams" / "meta").glob("*.json"))]


def true_team(sheet, rng):
    """One set per Pokémon of a sheet, drawn from usage as the search would draw it."""
    fake = SimpleNamespace(sides=[None, SimpleNamespace(team=[SimpleNamespace(species=sh.slug, item=sh.spec.get("item"))
                                                             for sh in sheet.sheets])])
    out = []
    for sets in sheet.drawn_sets(fake, rng.randrange(1 << 30)):
        x, run = rng.random(), 0.0
        for s in sets:
            run += s["w"]
            if x < run:
                break
        out.append(s["set"])
    return out


def pair_for(k, rng_seed, files):
    """Pair k: two meta files whose bring the closed sheet can read, and both sides' true sets."""
    rng = random.Random(rng_seed * 1000 + k)
    while True:
        a, b = rng.sample(range(len(files)), 2)
        try:
            sheets = [ClosedSheet(files[i]["bring"], files[i]["name"]) for i in (a, b)]
        except api.ApiError:
            continue
        return [files[a]["name"], files[b]["name"]], [true_team(sh, rng) for sh in sheets]


def opponent_sets(engine, sheet, battle, side, seed):
    foe = 1 - side
    if engine == "draw":
        return sheet.drawn_sets(battle, seed, side=foe)
    specs = {sh.slug: sh.spec for sh in sheet.sheets}
    return [[{"w": 1.0, "set": specs[m.species]}] for m in battle.sides[foe].team]


def play(g, args, files):
    names, teams = pair_for(g // 2, args.seed, files)
    order = list(ENGINES) if g % 2 == 0 else list(reversed(ENGINES))     # order[side]: the engine playing that side
    b = game.start(teams, seed=args.seed * 100_003 + g, format="doubles")
    sheets = [ClosedSheet([m["species"] for m in teams[1 - s]], "foe") for s in (0, 1)]   # what side s knows of its foe
    seen = 0
    while b.winner is None and b.turn < MAX_TURNS:
        choices = []
        for side in (0, 1):
            seed = args.seed * 1_000_003 + g * 1009 + b.turn
            sets = opponent_sets(order[side], sheets[side], b, side, seed)
            r = native.solve_slot(b, iterations=args.iterations, seed=seed, sets=sets, sets_side=1 - side)
            pairs = r.rows if side == 0 else r.cols
            if pairs:
                k, _ = slot.plays([p.p for p in pairs], seed)
                choices += list(pairs[k].choices)
        if not choices:
            break
        game.play_turn(b, choices)
        for e in b.log[seen:]:                                     # each engine learns the moves the other used
            if e.kind == "move":
                user_side = int(e.data["mon"][1]) - 1
                species = e.data["mon"].split(":", 1)[1]
                try:
                    sheets[1 - user_side].log(species, "move", e.data["move"], b.turn)
                except api.ApiError:
                    pass
        seen = len(b.log)
    winner = None if b.winner in (None, -1) else order[b.winner]
    return {"game": g, "teams": names, "order": order, "winner": winner, "turns": b.turn}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--games", type=int, default=40)
    p.add_argument("--iterations", type=int, default=10_000)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--json")
    args = p.parse_args()
    files, games, started = metas(), [], time.time()
    for g in range(args.games):
        t0 = time.time()
        r = play(g, args, files)
        games.append(r)
        print(f"game {g}: {' vs '.join(r['teams'])}, {r['order'][0]} as P1: {(r['winner'] + ' won') if r['winner'] else 'no winner'} in {r['turns']} turns "
              f"({time.time() - t0:.0f}s)", flush=True)
    wins = {e: sum(r["winner"] == e for r in games) for e in ENGINES}
    as_p1 = {e: sum(r["winner"] == e and r["order"][0] == e for r in games) for e in ENGINES}
    draws = sum(r["winner"] is None for r in games)
    turns = sum(r["turns"] for r in games) / max(1, len(games))
    print(f"draw {wins['draw']} - {wins['likeliest']} likeliest ({draws} without a winner, {len(games)} games, {turns:.1f} turns a game, "
          f"{(time.time() - started) / 60:.1f} min); as P1: draw {as_p1['draw']}, likeliest {as_p1['likeliest']}")
    if args.json:
        Path(args.json).write_text(json.dumps({"wins": wins, "draws": draws, "as_p1": as_p1, "games": games}, indent=1))


if __name__ == "__main__":
    main()
