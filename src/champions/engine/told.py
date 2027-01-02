"""A real game's corrections (spec 023): after an action, what the player saw replaces what the engine had.

Only a recording copy of a battle ever gets these; a played or searched battle never does.
A fix is {"SIDE:TEAM INDEX": {hp, status, boosts {stat: stage}, item (False: gone, or the item it holds now), confused,
flinched}}, each field optional. Beside the Pokémon it may hold two names of its own (052):
  move   {id (None: a move I can't name), failed}: the action did nothing in the engine; what I saw is the rest of the fix
  field  {weather, terrain (a kind, or None: over), room (bool), sides [{condition: bool}, ...]}
"""
from __future__ import annotations

from copy import deepcopy

from . import arena, hazards, screens
from .actions import Move
from .commander import inside
from .decisions import slot_now, target_kind
from .effects_table import is_supported_move, move_effects
from .items import CHOICE_ITEMS, update_all
from .status import SLEEP_LONG, try_set_status
from .turn import move_priority
from .volatiles import ONE_TURN, TIMED, count_down

CONFUSED_TURNS = 3
STATUSES = ("brn", "par", "slp", "frz", "psn", "tox")
STATS = ("atk", "def", "spa", "spd", "spe")
ROOM_TURNS = 5
ASLEEP = ("sleeptalk", "snore")          # used while asleep, and it sleeps on
SIDE_KINDS = (*screens.SIDE_CONDITIONS, *hazards.HAZARDS)


def of_mons(fix):
    """The part of a fix that is about Pokémon: {"SIDE:TEAM INDEX": fields}."""
    return {ref: f for ref, f in fix.items() if ref not in ("move", "field")}


def apply_field(battle, said, ended=False):
    """The field as I saw it after an action. What already stands as said keeps its count. ended: the turn's end has counted
    the field down already, so what starts now has this turn taken off its count."""
    spent = 1 if ended else 0
    if "weather" in said:
        if said["weather"]:
            if arena.set_weather(battle, said["weather"], cause="told"):
                battle.arena["weather_turns"] -= spent
        elif was := battle.arena.pop("weather", None):
            battle.arena.pop("weather_turns", None)
            battle.log_event("field", effect="weather", which=was, end=True, cause="told")
    if "terrain" in said:
        if said["terrain"]:
            if arena.set_terrain(battle, said["terrain"], cause="told"):
                battle.arena["terrain_turns"] -= spent
        else:
            arena.end_terrain(battle, "told")
    if "room" in said and said["room"] != bool(battle.arena.get("trick_room")):
        if said["room"]:
            battle.arena["trick_room"] = ROOM_TURNS - spent
            battle.log_event("field", effect="trick_room", start=True, turns=ROOM_TURNS, mon=None, cause="told")
        else:
            battle.arena.pop("trick_room")
            battle.log_event("field", effect="trick_room", end=True, cause="told")
    for side, kinds in enumerate(said.get("sides") or []):
        conds = battle.sides[side].conditions
        for name, on in kinds.items():
            if on == bool(conds.get(name)):
                continue
            if not on:
                screens.remove_condition(battle, side, name, "told")
            elif name in hazards.HAZARDS:
                hazards.lay(battle, side, name, None, "told")
            else:                                       # Aurora Veil too, whatever the weather: I saw it go up
                conds[name] = screens.DURATION[name] - spent
                battle.log_event("field", effect="side", which=name, side=side, start=True, turns=screens.DURATION[name], mon=None, cause="told")


def apply(battle, fix, ended=False):
    if fix.get("field"):
        apply_field(battle, fix["field"], ended)
    for ref, f in of_mons(fix).items():
        side, idx = (int(x) for x in ref.split(":"))
        mon = battle.sides[side].team[idx]
        if f.get("item") is False and mon.item:
            battle.log_event("item", mon=mon.ref, item=mon.item, cause="told")
            mon.item = None
        elif f.get("item") and f["item"] != mon.item:
            mon.item = f["item"]
            mon.remove_volatile("choicelock")
            battle.log_event("item", mon=mon.ref, item=mon.item, cause="told_got")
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
        if f.get("flinched") and mon.ref not in battle.arena.get("moved", ()):
            mon.add_volatile("flinch")
        if "hp" in f:                                      # last: a faint clears what came before it
            change = max(0, min(f["hp"], mon.max_hp)) - mon.hp
            if change < 0:
                mon.take(-change, cause="told")
            elif change > 0:
                mon.heal(change, cause="told")


def lasting(battle):
    """{"SIDE:TEAM INDEX": what lasts on it now}, for every Pokémon that stands."""
    return {f"{s}:{i}": deepcopy(m.volatiles) for s, side in enumerate(battle.sides) for i, m in enumerate(side.team) if not m.fainted}


def keep_lasting(battle, held, engine, fix, ended):
    """One the engine had fainted but I say survived still has what lasted on it before (055): a faint in the engine cleared
    it. held: `lasting` before the action. ended: this was the turn's end, which takes a turn off and ends what lasts one."""
    for ref, f in of_mons(fix).items():
        if engine[ref]["hp"] > 0 or f.get("hp", 0) <= 0 or engine[ref]["slot"] is None or ref not in held:
            continue
        side, idx = (int(x) for x in ref.split(":"))
        mon = battle.sides[side].team[idx]
        gone = (*ONE_TURN, "roost") if ended else ()
        mon.volatiles = {**{k: v for k, v in held[ref].items() if k not in gone and not k.startswith("raised:")}, **mon.volatiles}
        mon.heal(f["hp"], cause="told")
        mon.fell = 0
        if ended:
            count_down(mon)
            if "perishsong" in mon.volatiles:
                mon.volatiles["perishsong"] = max(1, mon.volatiles["perishsong"] - 1)


def survived(battle, choice, engine, fix):
    """One the engine had fainted but I say survived still takes the move's likely effects: the engine never rolled them."""
    user = battle.mon(choice.side, slot_now(battle, choice.side, choice.slot))
    effects = move_effects(choice.move).get("secondary", []) if isinstance(choice, Move) and user else []
    if not effects or "move" in fix:
        return
    for ref, f in of_mons(fix).items():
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
                               "protected": "protect" in m.volatiles, "inside": inside(m)}
    return out


class Cards:
    """One card per action of a recorded turn, and one for its end: what the engine had happen, then what I saw."""

    def __init__(self, battle, fixes):
        self.fixes, self.cards = fixes or {}, []
        self.group = lambda: 0                          # the recorder's frame group now, so a card knows its steps
        self.last, self.draws, self.events = snapshot(battle), 0, len(battle.log)
        self.held = lasting(battle)                     # what a Pokémon the engine faints by mistake gets back
        self.priority = {}                              # each move's priority as the action now playing began
        self.key = None                                 # the action now playing

    def begins(self, battle, choice):
        self.priority, self.key = priorities(battle), f"{choice.side},{choice.slot}"

    def nothing(self, battle, mon):
        """Did the action now playing do nothing in the engine: a move it doesn't have (or not in this set), or one I say failed (052)? Then it is
        noted as used, and True."""
        said = (self.fixes.get(self.key) or {}).get("move")
        if said is None:
            return False
        move, modeled = said.get("id"), is_supported_move(said.get("id")) and said["id"] in mon.moves
        if mon.status == "slp" and move in ASLEEP:
            mon.status_turns = max(1, mon.status_turns - 1)      # it moved in its sleep
        elif mon.status in ("slp", "frz"):
            mon.cure_status()                            # it moved
        if move is None:
            battle.log_event("unknown", mon=mon.ref, failed=bool(said.get("failed")))
        else:
            battle.log_event("move", mon=mon.ref, move=move, **({} if modeled else {"unmodeled": True}))
        if modeled:
            mon.last_move = move
            mon.pp[move] = max(0, mon.pp.get(move, 0) - 1)
            if mon.item in CHOICE_ITEMS and "choicelock" not in mon.volatiles:
                mon.add_volatile("choicelock", move)
        if said.get("failed"):
            if move is not None:
                battle.log_event("fail", mon=mon.ref, move=move, reason="as_seen")
            mon.move_failed = True
        for chain in ("charging", "protect_chain", "switch_chain"):
            mon.volatiles.pop(chain, None)
        mon.turns_out += 1
        battle.arena["moved"].append(mon.ref)
        return True

    def __call__(self, battle, choice):
        """choice: the action that just resolved, or None for the end of the turn."""
        key = "end" if choice is None else f"{choice.side},{choice.slot}"
        engine = snapshot(battle)
        fix = self.fixes.get(key)
        if fix:
            keep_lasting(battle, self.held, engine, fix, choice is None)
            if choice is not None:
                survived(battle, choice, engine, fix)
            apply(battle, fix, ended=choice is None)
            update_all(battle)              # a berry my numbers set off is used now, on this card ...
            apply(battle, {ref: {"hp": f["hp"]} for ref, f in of_mons(fix).items() if "hp" in f})      # ... and the HP I saw stands
        now = snapshot(battle)
        draws = getattr(battle.rng, "draws", [])
        self.cards.append({"key": key, "choice": choice, "group": self.group(), "before": self.last, "engine": engine, "after": now,
                           "draws": [d["key"] for d in draws[self.draws:]], "kinds": aim_kinds(battle), "priority": self.priority, "events": (self.events, len(battle.log)),
                           "marks": [(e.kind, e.data.get("mon"), e.data.get("move")) for e in battle.log[self.events:]]})
        self.last, self.held, self.draws, self.events = now, lasting(battle), len(draws), len(battle.log)
