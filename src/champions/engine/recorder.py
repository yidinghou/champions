"""The turn recorder: play one turn, or a battle's opening, and capture the engine's own state after every event of it.

It is the one way to record a turn. The explorer's animation and saved games both go through it, and `steps.py`
turns its frames into steps. It wraps engine functions while it records, so a recording must never overlap another one, or anything else that
plays turns in the same process (the explorer holds a lock around recordings; its searches run in Rust, outside it).
"""
from __future__ import annotations

from collections import namedtuple

from . import forms, game, labels, mega
from .pretty import _describe, mon_name, move_name
from .rooms import ROOMS
from .rng import Rng
from .told import Cards
from .teams import build_battle

# Bookkeeping that is not a frame of its own. A `hit` still names a move's target and outcome.
QUIET = {"hit", "rng", "turn"}
OUTCOMES = {"hit", "protected", "immune", "missed", "blocked"}


def mon_record(mon, slot, team=()):
    """The plain facts about one Pokemon. slot: its field slot, None on the bench. team: its party, for an Illusion."""
    return {"ref": mon.ref, "species": mon.species, "types": list(mon.types), "ability": mon.ability, "item": mon.item,
            "moves": [{"id": m, "pp": mon.pp.get(m)} for m in mon.moves], "hp": mon.hp, "max_hp": mon.max_hp,
            "status": mon.status, "stages": {k: v for k, v in mon.stages.items() if v}, "slot": slot,
            "fainted": mon.fainted, "look": forms.look(mon, team), "form": forms.form_words(mon, team),
            "became": mon.volatiles.get("transformed"), "effects": labels.effect_labels(mon)}


def _condition(battle, kind):
    which = battle.arena.get(kind)
    return {"id": which, "left": battle.arena.get(f"{kind}_turns")} if which else None


def frame_state(battle):
    sides, room = [], battle.arena.get("trick_room")
    for side in battle.sides:
        slots = {i: n for n, i in enumerate(side.active) if i is not None}
        sides.append({"active": list(side.active), "team": [mon_record(m, slots.get(i), side.team) for i, m in enumerate(side.team)]})
    return {"sides": sides, "arena": {"weather": _condition(battle, "weather"), "terrain": _condition(battle, "terrain"),
                                       "room": {"id": "trickroom", "left": room} if room else None,
                                       "rooms": [{"id": name, "left": battle.arena[name]} for name in ROOMS if name in battle.arena],
                                       "sides": [{k: v for k, v in side.conditions.items() if v} for side in battle.sides]}}


# battle: after the opening. before: the state before it. frames and groups: as record_turn gives them.
Opening = namedtuple("Opening", "battle before frames groups")


class _Tape:
    """Records everything `battle` logs between `wire` and `unwire`. Only this battle is tapped."""

    def __init__(self, battle):
        self.battle = battle
        self.frames, self.groups, self.group = [], {0: "start"}, 0
        self.latest_move = None
        self._log = battle.log_event

    def __call__(self, kind, **data):
        self._log(kind, **data)
        move = self.latest_move
        if move and kind in OUTCOMES | {"fail"} and data.get("mon") and data.get("move") == move["data"]["move"]:
            target = {"mon": data["mon"], "outcome": "failed" if kind == "fail" else kind}
            if target not in move["targets"] and not (kind == "fail" and data["mon"] == move["data"]["mon"]):
                move["targets"].append(target)
        if move and kind == "rng" and data["label"].split("|")[0] == f"accuracy:{move['data']['move']}":
            move["rolled"] = True                          # it could have missed (074)
        if kind == "move":
            text = f"{mon_name(data['mon'])} used {move_name(data['move'])}!"
        elif kind == "start":
            text = "Battle start"
        elif kind in QUIET:
            return
        else:
            text = _describe(self.battle.log[-1])
        if text is None:
            return
        frame = {"kind": kind, "text": text, "data": data, "group": self.group, "state": frame_state(self.battle)}
        if kind == "move":
            frame["targets"], frame["rolled"] = [], False
            self.latest_move = frame
        self.frames.append(frame)

    def _sink(self, fn):                    # Pokemon and the dice hold the battle's log function itself
        self.battle.rng.sink = fn
        for side in self.battle.sides:
            for m in side.team:
                m._log = fn

    def wire(self):
        self.battle.log_event = self
        self._sink(self)

    def unwire(self):
        del self.battle.log_event
        self._sink(self.battle.log_event)

    def new_group(self, kind):
        self.group += 1
        self.groups[self.group] = kind
        self.latest_move = None

    def close(self):
        """Add a closing frame if something changed that no event showed, like a countdown."""
        end = frame_state(self.battle)
        if not self.frames or self.frames[-1]["state"] != end:
            self.frames.append({"kind": "turn_end", "text": f"End of turn {self.battle.turn}", "data": {},
                                "group": self.group, "state": end})


def _empty_field(battle):
    """The state before the opening: nobody on the field yet, no weather or terrain."""
    state = frame_state(battle)
    for side in state["sides"]:
        side["active"] = [None] * len(side["active"])
        side["team"] = [{**mon, "slot": None} for mon in side["team"]]
    return state


def record_start(teams, seed=0, format="doubles", rng=None):
    """The same battle `game.start` gives, with its opening recorded. rng: the dice to use (a watched game's opening)."""
    battle = build_battle(teams, seed, format, rng)
    game.validate_teams(battle)
    before = _empty_field(battle)
    tape = _Tape(battle)
    tape.wire()
    try:
        game.open_battle(battle, seed)
    finally:
        tape.unwire()
    tape.close()
    return Opening(battle, before, tape.frames, tape.groups)


def record_turn(battle, choices, seed=None, hold=None, rng=None, order=None, sends=None, fixes=None):
    """Play one turn of `choices` on a recording copy of `battle`. seed: the turn's luck; None uses a copy of the
    battle's own. Returns (the battle after the turn, the frames, {group number: its kind}). `battle` is untouched.

    A frame is {kind, text, data, group, state}; a `move` frame adds `targets` [{mon, outcome}]. A group is `start`,
    `action` (a move and everything it causes; a Mega Evolution shares its move's), `residual` or `replace`.
    hold: a side that chooses its own replacements (see `game.request_replacements`).
    rng: the dice to use (a real game's record); order: [(side, slot)] in the order they acted, if told.
    fixes: a real game's corrections per action (`told.Cards`); not None also keeps a card per action in `after.cards`.
    """
    after = battle.clone(rng=rng if rng is not None else Rng(seed) if seed is not None else None, record=True)
    after.told_order = order
    after.hit_seen = getattr(battle, "hit_seen", None)        # an observer of each hit carries onto the copy (028)
    after.told_sends, after.sends = sends, []
    if fixes is not None:
        after.after_action = Cards(after, fixes)
        after.cards = after.after_action.cards
    tape = _Tape(after)
    if fixes is not None:
        after.after_action.group = lambda: tape.group
    after_mega = False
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
            tape.new_group("action")

    def evolving():
        nonlocal after_mega
        tape.new_group("action")
        after_mega = True

    hooks = {"run_action": action, "evolve": evolving, "run_residuals": lambda: tape.new_group("residual"),
             "request_replacements": lambda: tape.new_group("replace")}
    tape.wire()
    try:
        for (module, name), fn in originals.items():
            setattr(module, name, wrap(fn, hooks[name]))
        game.play_turn(after, choices, hold)
    finally:
        for (module, name), fn in originals.items():
            setattr(module, name, fn)
        tape.unwire()
    tape.close()
    return after, tape.frames, tape.groups


def record_replace(battle, side, pick, seed=None):
    """After a turn played with `hold=side`: send in `pick` for that side (and the other side's next in order) on a
    recording copy of `battle`, as one `replace` group. Returns (the battle after, the frames, {group: kind}).
    `battle` is untouched."""
    after = battle.clone(rng=Rng(seed) if seed is not None else None, record=True)
    tape = _Tape(after)
    tape.wire()
    try:
        tape.new_group("replace")
        game.finish_replacement(after, side, pick)
    finally:
        tape.unwire()
    tape.close()
    return after, tape.frames, tape.groups
