"""The turn recorder: play one turn and capture the engine's own state after every event of it.

It is the one way to record a turn. The explorer's animation and saved games both go through it, and `steps.py`
turns its frames into steps. It wraps engine functions while it records, so a recording must never overlap another
use of the engine in the same process (the explorer holds one lock for both).
"""
from __future__ import annotations

from . import game, mega
from .pretty import _describe, mon_name, move_name
from .rng import Rng

# Bookkeeping that is not a frame of its own. A `hit` still names a move's target and outcome.
QUIET = {"hit", "rng", "turn", "start"}
OUTCOMES = {"hit", "protected", "immune", "missed", "blocked"}


def mon_record(mon, slot):
    """The plain facts about one Pokemon. slot: its field slot, None on the bench."""
    return {"ref": mon.ref, "species": mon.species, "types": list(mon.types), "ability": mon.ability, "item": mon.item,
            "moves": [{"id": m, "pp": mon.pp.get(m)} for m in mon.moves], "hp": mon.hp, "max_hp": mon.max_hp,
            "status": mon.status, "stages": {k: v for k, v in mon.stages.items() if v}, "slot": slot,
            "fainted": mon.fainted}


def _condition(battle, kind):
    which = battle.arena.get(kind)
    return {"id": which, "left": battle.arena.get(f"{kind}_turns")} if which else None


def frame_state(battle):
    sides = []
    for side in battle.sides:
        slots = {i: n for n, i in enumerate(side.active) if i is not None}
        sides.append({"active": list(side.active), "team": [mon_record(m, slots.get(i)) for i, m in enumerate(side.team)]})
    return {"sides": sides, "arena": {"weather": _condition(battle, "weather"), "terrain": _condition(battle, "terrain")}}


def record_turn(battle, choices, seed=None):
    """Play one turn of `choices` on a recording copy of `battle`. seed: the turn's luck; None uses a copy of the
    battle's own. Returns (the battle after the turn, the frames, {group number: its kind}). `battle` is untouched.

    A frame is {kind, text, data, group, state}; a `move` frame adds `targets` [{mon, outcome}]. A group is `start`,
    `action` (a move and everything it causes; a Mega Evolution shares its move's), `residual` or `replace`.
    """
    after = battle.clone(rng=Rng(seed) if seed is not None else None, record=True)
    frames, groups = [], {0: "start"}
    group, after_mega, latest_move = 0, False, None
    log = after.log_event

    def tap(kind, **data):
        nonlocal latest_move
        log(kind, **data)
        if latest_move and kind in OUTCOMES | {"fail"} and data.get("mon") and data.get("move") == latest_move["data"]["move"]:
            outcome = "failed" if kind == "fail" else kind
            target = {"mon": data["mon"], "outcome": outcome}
            if target not in latest_move["targets"] and not (kind == "fail" and data["mon"] == latest_move["data"]["mon"]):
                latest_move["targets"].append(target)
        if kind == "move":
            text = f"{mon_name(data['mon'])} used {move_name(data['move'])}!"
        elif kind in QUIET:
            return
        else:
            text = _describe(after.log[-1])
        if text is None:
            return
        frame = {"kind": kind, "text": text, "data": data, "group": group, "state": frame_state(after)}
        if kind == "move":
            frame["targets"] = []
            latest_move = frame
        frames.append(frame)

    def wire(sink):                     # Pokemon and the dice hold the battle's log function itself
        after.rng.sink = sink
        for side in after.sides:
            for m in side.team:
                m._log = sink

    def new_group(kind):
        nonlocal group, latest_move
        group += 1
        groups[group] = kind
        latest_move = None

    originals = {(game, "run_action"): game.run_action, (game, "run_residuals"): game.run_residuals,
                 (game, "request_replacements"): game.request_replacements, (mega, "evolve"): mega.evolve}

    def wrap(fn, before_call):
        def wrapped(b, *args, **kwargs):
            if b is after:
                before_call()
            return fn(b, *args, **kwargs)
        return wrapped

    def action():
        nonlocal after_mega
        if after_mega:
            after_mega = False              # a Mega Evolution and the move after it are one action
        else:
            new_group("action")

    def evolving():
        nonlocal after_mega
        new_group("action")
        after_mega = True

    hooks = {"run_action": action, "evolve": evolving, "run_residuals": lambda: new_group("residual"),
             "request_replacements": lambda: new_group("replace")}
    after.log_event = tap
    wire(tap)
    try:
        for (module, name), fn in originals.items():
            setattr(module, name, wrap(fn, hooks[name]))
        game.play_turn(after, choices)
    finally:
        for (module, name), fn in originals.items():
            setattr(module, name, fn)
        del after.log_event
        wire(after.log_event)
    end = frame_state(after)
    if not frames or frames[-1]["state"] != end:                    # changes no event showed, like a countdown
        frames.append({"kind": "turn_end", "text": f"End of turn {after.turn}", "data": {}, "group": group, "state": end})
    return after, frames, groups
