"""A real game's corrections (spec 023): after an action, what the player saw replaces what the engine had.

Only a recording copy of a battle ever gets these; a played or searched battle never does.
A fix is {"SIDE:TEAM INDEX": {hp, status, boosts {stat: stage}, item (False: gone), confused}}, each field optional.
"""
from __future__ import annotations

from .actions import Move
from .decisions import slot_now, target_kind
from .effects_table import move_effects
from .items import update_all
from .status import SLEEP_LONG, try_set_status
from .turn import move_priority
from .volatiles import TIMED

CONFUSED_TURNS = 3
STATUSES = ("brn", "par", "slp", "frz", "psn", "tox")
STATS = ("atk", "def", "spa", "spd", "spe")


def apply(battle, fix):
    for ref, f in fix.items():
        side, idx = (int(x) for x in ref.split(":"))
        mon = battle.sides[side].team[idx]
        if f.get("item") is False and mon.item:
            battle.log_event("item", mon=mon.ref, item=mon.item, cause="told")
            mon.item = None
        if "status" in f and f["status"] != mon.status:
            mon.cure_status()
            if f["status"]:
                mon.set_status(f["status"], SLEEP_LONG if f["status"] == "slp" else 0)
        for stat, stage in (f.get("boosts") or {}).items():
            if stage != mon.stages[stat]:
                mon.boost(stat, stage - mon.stages[stat], cause="told")
        if "confused" in f and f["confused"] != ("confusion" in mon.volatiles):
            if f["confused"]:
                mon.add_volatile("confusion", CONFUSED_TURNS)
            else:
                mon.remove_volatile("confusion")
        if "hp" in f:                                      # last: a faint clears what came before it
            change = max(0, min(f["hp"], mon.max_hp)) - mon.hp
            if change < 0:
                mon.take(-change, cause="told")
            elif change > 0:
                mon.heal(change, cause="told")


def survived(battle, choice, engine, fix):
    """One the engine had fainted but I say survived still takes the move's likely effects: the engine never rolled them."""
    user = battle.mon(choice.side, slot_now(battle, choice.side, choice.slot))
    effects = move_effects(choice.move).get("secondary", []) if isinstance(choice, Move) and user else []
    if not effects:
        return
    for ref, f in fix.items():
        side, idx = (int(x) for x in ref.split(":"))
        mon = battle.sides[side].team[idx]
        if side == choice.side or engine[ref]["hp"] > 0 or f.get("hp", 0) <= 0 or engine[ref]["slot"] is None:
            continue
        apply(battle, {ref: {"hp": f["hp"]}})
        for effect in effects:
            told = getattr(battle.rng, "told", {}).get(f"secondary:{choice.move}|{user.ref}|{mon.ref}|0")
            if effect.get("self") or not (effect["chance"] >= 50 if told is None else told):
                continue                                    # the likely ones, and any I said happened (042)
            if effect.get("status"):
                try_set_status(battle, mon, effect["status"], user, choice.move, announce=False)
            for stat, n in effect.get("boost", {}).items():
                mon.boost(stat, n, cause="foe")
            if effect.get("volatile") == "flinch" and mon.ref not in battle.arena.get("moved", ()) and mon.ability != "innerfocus":
                mon.add_volatile("flinch")
            elif effect.get("volatile") in TIMED:
                mon.add_volatile(effect["volatile"], TIMED[effect["volatile"]])


def aim_kinds(battle):
    """{"SIDE,SLOT": {move: its target kind now}} for each Pokemon on the field: what came before in the turn can change
    it (Grassy Surge ends Psychic Terrain, so Expanding Force goes back to one target)."""
    return {f"{s},{slot}": {mv: target_kind(battle, m, mv) for mv in m.moves}
            for s, side in enumerate(battle.sides) for slot, m in side.alive_active()}


def priorities(battle):
    """{"SIDE,SLOT": {move: its priority now}} for each Pokemon on the field: a line typed late is placed by it (044)."""
    return {f"{s},{slot}": {mv: move_priority(battle, m, mv) for mv in m.moves}
            for s, side in enumerate(battle.sides) for slot, m in side.alive_active()}


def snapshot(battle):
    """{"SIDE:TEAM INDEX": the facts a card shows and lets me change}, for every Pokémon."""
    out = {}
    for s, side in enumerate(battle.sides):
        slots = {i: n for n, i in enumerate(side.active) if i is not None}
        for i, m in enumerate(side.team):
            out[f"{s}:{i}"] = {"species": m.species, "slot": slots.get(i), "hp": m.hp, "max": m.max_hp, "status": m.status,
                               "boosts": {k: m.stages[k] for k in STATS}, "item": m.item,
                               "confused": "confusion" in m.volatiles, "flinched": "flinch" in m.volatiles,
                               "protected": "protect" in m.volatiles}
    return out


class Cards:
    """One card per action of a recorded turn, and one for its end: what the engine had happen, then what I saw."""

    def __init__(self, battle, fixes):
        self.fixes, self.cards = fixes or {}, []
        self.group = lambda: 0                          # the recorder's frame group now, so a card knows its steps
        self.last, self.draws, self.events = snapshot(battle), 0, len(battle.log)
        self.priority = {}                              # each move's priority as the action now playing began

    def begins(self, battle):
        self.priority = priorities(battle)

    def __call__(self, battle, choice):
        """choice: the action that just resolved, or None for the end of the turn."""
        key = "end" if choice is None else f"{choice.side},{choice.slot}"
        engine = snapshot(battle)
        fix = self.fixes.get(key)
        if fix:
            if choice is not None:
                survived(battle, choice, engine, fix)
            apply(battle, fix)
            update_all(battle)              # a berry my numbers set off is used now, on this card ...
            apply(battle, {ref: {"hp": f["hp"]} for ref, f in fix.items() if "hp" in f})      # ... and the HP I saw stands
        now = snapshot(battle)
        draws = getattr(battle.rng, "draws", [])
        self.cards.append({"key": key, "choice": choice, "group": self.group(), "before": self.last, "engine": engine, "after": now,
                           "draws": [d["key"] for d in draws[self.draws:]], "kinds": aim_kinds(battle), "priority": self.priority, "events": (self.events, len(battle.log)),
                           "marks": [(e.kind, e.data.get("mon"), e.data.get("move")) for e in battle.log[self.events:]]})
        self.last, self.draws, self.events = now, len(draws), len(battle.log)
