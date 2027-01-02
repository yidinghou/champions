"""What tends to follow a pair of moves (049): the turn played with them, then MCTS playing both sides to the end, several times
over with different luck. The matrix opens it from a cell."""
from __future__ import annotations

import json
import random
import statistics
from concurrent.futures import ThreadPoolExecutor

from .. import rustbin
from ..engine.errors import Unsupported
from ..engine import teams
from ..engine.replay import restore
from ..solver import native, slot
from ..solver.actions import at_anyone, slot_choices
from . import api

GAMES = 16                  # enough to tell a good pair from a bad one, not two close ones
ITERATIONS = {2: 3000, 4: 1000}     # a move, by how many a side brought: light searches, so a click is answered in seconds
AHEAD = 40                  # turns; a game still going then counts as unfinished
AT_ONCE = 4                 # the open turn's search keeps running beside it


class Stopped(Exception):
    """Another cell was clicked meanwhile."""


def _one(battle, mine, theirs, seed, view, stopped, iterations):
    """One game on from `battle`: its turns, each in the shape the page replays."""
    luck, turns, value = random.Random(seed), [], None
    while True:
        if stopped():
            raise Stopped
        reply = api.play(battle, list(mine) + list(theirs), luck.getrandbits(30))
        turns.append({"turn": reply["turn"], "before": reply["before"], "arena_before": reply["arena_before"], "steps": reply["steps"],
                      "board": reply["after"], "value": value,
                      "mine": [view(battle, c) for c in mine], "theirs": [view(battle, c) for c in theirs]})
        battle = restore(reply["state"])
        if api.over(battle) or len(turns) == AHEAD:
            return {"winner": battle.winner, "over": api.over(battle), "turns": turns}
        found = native.solve_slot(battle, budget=30, iterations=iterations, seed=luck.getrandbits(30))
        mine, theirs = (pairs[slot.plays([p.p for p in pairs], luck.getrandbits(30))[0]].choices for pairs in (found.rows, found.cols))
        value = found.value


def wear(mon, set_):
    """Put a set on a Pokémon in play, as the search does (`wear` in slot.rs): PP and its share of HP stay, and one that has
    Mega Evolved keeps its item, ability and form."""
    new = teams.build_mon(set_)
    mon.pp = {m: mon.pp.get(m, full) for m, full in new.pp.items()}
    mon.moves, mon.nature, mon.sp = new.moves, new.nature, new.sp
    if mon.mega:
        return
    mon.item, mon.ability, mon.stats = new.item, new.ability, new.stats
    if mon.hp > 0:
        mon.hp = min(new.max_hp, max(1, round(mon.hp / mon.max_hp * new.max_hp)))
    mon.max_hp = new.max_hp


def dressed(battle, theirs, sets, rng):
    """`battle` with each of side 1's Pokémon in a set drawn from `sets` (029), one it can make its choice in `theirs` with.
    With no such set it stays as it stands."""
    out = battle.clone(record=False)
    for i, given in enumerate(sets):
        slot = next((k for k, at in enumerate(out.sides[1].active) if at == i), None)
        choice = next((c for c in theirs if c.slot == slot), None) if slot is not None else None
        for one in sorted(given or [], key=lambda s: -rng.random() ** (1 / s["w"])):         # a weighted draw, then the next
            worn = out.clone(record=False)
            wear(worn.sides[1].team[i], one["set"])
            legal = slot_choices(worn, 1).get(slot, [])
            if choice is None or choice in legal or choice in at_anyone(worn, 1, legal):
                out = worn
                break
    return out


def typical(games):
    """The game to show first: of the commonest result, the one whose length is nearest the middle."""
    results = [g["winner"] for g in games]
    common = max(dict.fromkeys(results), key=results.count)
    alike = [k for k, g in enumerate(games) if g["winner"] == common]
    middle = statistics.median(len(games[k]["turns"]) for k in alike)
    return min(alike, key=lambda k: (abs(len(games[k]["turns"]) - middle), k))


def play_on(battle, mine, theirs, view, games=GAMES, stopped=lambda: False, *, sets=None):
    """{games, first, won, lost, iterations}. The same position and moves give the same games. Their luck is never the
    open game's own, so this can't tell me how my turn will roll. `sets`: what each of theirs could be, drawn for each game (077)."""
    name = json.dumps([battle.turn, [c.to_dict() for c in list(mine) + list(theirs)]], sort_keys=True)
    iterations = ITERATIONS[2 if max(len(side.team) for side in battle.sides) <= 2 else 4]
    start = lambda k: dressed(battle, theirs, sets, random.Random(f"their sets {k} {name}")) if sets else battle
    try:
        with ThreadPoolExecutor(AT_ONCE) as pool:
            out = list(pool.map(lambda k: _one(start(k), mine, theirs, f"play on {k} {name}", view, stopped, iterations), range(games)))
    except (Unsupported, rustbin.RustUnavailable) as e:
        raise api.ApiError(str(e)) from None
    except Stopped:
        raise api.ApiError("another pair was opened meanwhile") from None
    return {"games": out, "first": typical(out), "won": sum(g["winner"] == 0 for g in out), "lost": sum(g["winner"] == 1 for g in out),
            "iterations": iterations}
