"""Save and replay games, and snapshot state.

A replay is the inputs only: format, seed, teams, and each turn's choices. Playing it again gives the same
game, because all randomness comes from the seeded Rng. The event log is a derived output (save_log).
"""
from __future__ import annotations

import json
from pathlib import Path

from .actions import from_dict
from .events import Event
from .game import play_turn, start
from .rng import Rng
from .state import STAT_KEYS, Battle, Mon, Side
from .rooms import ROOMS
from .teams import build_battle

REPLAY_VERSION = 1


class ReplayError(ValueError):
    pass


def make_replay(teams, seed, turns, format="doubles"):
    """turns: list of lists of Move/Switch choices (or their dicts)."""
    return {"version": REPLAY_VERSION, "format": format, "seed": seed, "teams": teams,
            "turns": [[c if isinstance(c, dict) else c.to_dict() for c in t] for t in turns]}


def save_replay(path, teams, seed, turns, format="doubles"):
    Path(path).write_text(json.dumps(make_replay(teams, seed, turns, format), indent=1) + "\n")


def load_replay(path):
    r = json.loads(Path(path).read_text())
    if r.get("version") != REPLAY_VERSION:
        raise ReplayError(f"replay version {r.get('version')!r} not supported (engine reads {REPLAY_VERSION})")
    for k in ("format", "seed", "teams", "turns"):
        if k not in r:
            raise ReplayError(f"replay is missing {k!r}")
    return r


def play_replay(r):
    b = start(r["teams"], r["seed"], r["format"])
    for choices in r["turns"]:
        play_turn(b, [from_dict(c) for c in choices])
    return b


def replay(path):
    return play_replay(load_replay(path))


def log_to_list(battle):
    return [e.to_dict() for e in battle.log]


def save_log(path, battle):
    Path(path).write_text(json.dumps(log_to_list(battle), indent=1) + "\n")


_MON_FIELDS = ("species", "types", "ability", "item", "moves", "stats", "hp", "max_hp", "side", "idx",
               "stages", "status", "status_turns", "volatiles", "last_move", "turns_out", "pp", "mega", "nature", "sp",
               "failed_last_turn", "times_attacked", "form")


def _copy(v):
    if isinstance(v, dict):
        return {k: _copy(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_copy(x) for x in v]
    return v


def snapshot(b):
    """Plain-dict copy of everything needed to continue a battle, including the RNG state."""
    return {
        "format": b.format, "turn": b.turn, "winner": b.winner, "arena": json.loads(json.dumps(b.arena)),
        "seed": b.rng.seed, "rng_state": b.rng.getstate(), "log": log_to_list(b),
        "sides": [{"active": list(s.active), "conditions": json.loads(json.dumps(s.conditions)),
                   "mega_used": s.mega_used, "order": list(s.order),
                   "team": [{f: json.loads(json.dumps(getattr(m, f))) for f in _MON_FIELDS} for m in s.team]}
                  for s in b.sides],
    }


def _canonical(v):
    """A value with no insertion order left in it: an object becomes name-sorted [name, value] pairs."""
    if isinstance(v, dict):
        return [[k, _canonical(v[k])] for k in sorted(v)]
    if isinstance(v, (list, tuple)):
        return [_canonical(x) for x in v]
    return v


def digest(b):
    """The state compactly, as the engines are compared after every turn. This is its one definition: the Rust engine
    writes the same structure (rust/src/state.rs), and the parity harness asks this."""
    def condition(kind):
        which = b.arena.get(kind)
        return [which, b.arena.get(f"{kind}_turns")] if which else None

    def mon(m):
        return {"hp": m.hp, "status": m.status, "status_turns": m.status_turns,
                "stages": [m.stages[k] for k in STAT_KEYS], "item": m.item, "ability": m.ability,
                "types": "/".join(m.types), "turns_out": m.turns_out, "last_move": m.last_move,
                "pp": [m.pp.get(mv) for mv in m.moves], "mega": m.mega, "volatiles": _canonical(m.volatiles),
                "failed_last_turn": m.failed_last_turn, "times_attacked": m.times_attacked, "form": m.form}

    return {"turn": b.turn, "winner": b.winner,
            "field": {"weather": condition("weather"), "terrain": condition("terrain"),
                      "trick_room": b.arena.get("trick_room") or None,
                      "rooms": [[name, b.arena[name]] for name in ROOMS if name in b.arena],
                      "last_used": b.arena.get("last_used")},
            "sides": [{"active": list(s.active),
                       "conditions": [[k, s.conditions[k]] for k in sorted(s.conditions) if s.conditions[k]],
                       "mega_used": s.mega_used, "order": list(s.order), "team": [mon(m) for m in s.team]} for s in b.sides]}


def restore(d):
    """A battle from a snapshot. It shares nothing with `d`, so playing it leaves the snapshot as it was."""
    d = _copy(d)
    sides = [Side(team=[Mon(**m) for m in sd["team"]], active=list(sd["active"]),
                  conditions=dict(sd["conditions"]), mega_used=sd["mega_used"], order=sd.get("order") or []) for sd in d["sides"]]
    rng = Rng(d["seed"])
    rng.setstate(d["rng_state"])
    b = Battle(sides=sides, rng=rng, format=d["format"], arena=dict(d["arena"]), turn=d["turn"],
               log=[Event(e["turn"], e["kind"], e["data"]) for e in d["log"]], winner=d["winner"])
    return b
