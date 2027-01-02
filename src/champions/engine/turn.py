"""Turn order and end-of-turn. Actions sort by kind (switch, Mega, move), priority, then Speed.

Priority is read when the turn starts; Speed is re-read after every action (`resort`). Exact ties are broken with
the seeded RNG, once.
"""
from __future__ import annotations

from collections import namedtuple

from ..calc.field import using
from . import arena, forms, future, rooms, screens, status, volatiles, wish
from .actions import Switch
from .effects_table import move_effects
from .hooks import fire
from .handlers.field import tick_field
from .items import STATUS_ORBS
from .effects_table import move_effects
from .stages import change_stat
from .teams import moves_data

Action = namedtuple("Action", "kind choice priority speed")
SWITCH, MEGA, MOVE = 0, 1, 2


def speed(battle, mon):
    s = mon.stats["spe"]
    st = mon.stages["spe"]
    s = int(s * ((2 + st) / 2 if st >= 0 else 2 / (2 - st)))
    if mon.status == "par":
        s //= 2
    if battle.sides[mon.side].conditions.get("tailwind"):
        s *= 2
    s *= arena.speed_multiplier(battle, mon)
    if "unburden" in mon.volatiles and not mon.item and mon.ability == "unburden":
        s *= 2
    if using(mon) == "choicescarf":
        s = s * 3 // 2
    elif using(mon) == "ironball":
        s //= 2
    if mon.ability == "slowstart" and "slowstart" in mon.volatiles:
        s //= 2
    return s


def move_priority(battle, mon, move_id):
    """The move's priority now: Prankster adds 1 to status moves (re-read after a Mega Evolution changes the ability)."""
    data = moves_data()[move_id]
    return (data["priority"] + (1 if mon.ability == "prankster" and data["category"] == "Status" else 0)
            + arena.priority_bonus(battle, mon, data, move_effects(move_id)))


def _placed(battle, choice):
    """Where a real game's record put this Pokémon in the turn's order (spec 021), or after everyone it placed. The record sets
    `battle.told_order`, a list of (side, slot); a game that is played, not recorded, has none."""
    told = getattr(battle, "told_order", None)
    if not told:
        return 0
    spot = (choice.side, choice.slot)
    return told.index(spot) if spot in told else len(told)


def order_actions(battle, choices):
    actions = []
    for c in choices:
        mon = battle.mon(c.side, c.slot)
        sp = speed(battle, mon)
        if isinstance(c, Switch):
            actions.append(Action(SWITCH, c, 0, sp))
            continue
        if c.mega:
            actions.append(Action(MEGA, c, 0, sp))
        actions.append(Action(MOVE, c, move_priority(battle, mon, c.move), sp))
    reverse = bool(battle.arena.get("trick_room"))   # Trick Room reverses Speed, not priority

    def key(a):
        return (a.kind, _placed(battle, a.choice), -a.priority, a.speed if reverse else -a.speed)

    actions.sort(key=key)
    out, i = [], 0
    while i < len(actions):                       # break exact ties with the seeded RNG
        j = i
        while j < len(actions) and key(actions[j]) == key(actions[i]):
            j += 1
        group = actions[i:j]
        while len(group) > 1:
            out.append(group.pop(battle.rng.randint(0, len(group) - 1, "speed_tie")))
        out += group
        i = j
    return out


def run_residuals(battle):
    """End of turn, in Speed order. Burn, poison and Toxic damage, then clears flinch.
    Weather runs first (sand damage, Rain Dish, Ice Body), then Grassy Terrain healing; the terrain counts
    down in tick_field. TODO(residuals): items, screens and Tailwind countdowns."""
    arena.weather_residual(battle)
    future.strike(battle)
    wish.come_true(battle)
    arena.terrain_heal(battle)
    for m in sorted((m for s in battle.sides for _, m in s.alive_active() if using(m)), key=lambda m: -speed(battle, m)):
        fire(battle, "on_residual", m, [f"item:{m.item}"])          # Leftovers
    mons = [m for s in battle.sides for _, m in s.alive_active()]
    mons.sort(key=lambda m: -speed(battle, m))
    for m in mons:
        volatiles.soak_up(battle, m)
    for m in mons:
        if m.fainted:
            continue                                  # fainted to the sandstorm
        dmg = status.residual_damage(m)
        if m.ability == "poisonheal" and m.status in ("psn", "tox"):
            m.heal(max(1, m.max_hp // 8), cause="poisonheal")
        elif dmg:
            m.take(dmg, cause=m.status)
        if not m.fainted:
            status.tick_yawn(battle, m)
        volatiles.residual(battle, m)
        if "perishsong" in m.volatiles and not m.fainted:
            perish_count(battle, m)
        if m.ability == "healer" and not m.fainted:
            for _, ally in battle.sides[m.side].alive_active():
                if ally is not m and ally.status and battle.rng.chance(50, "healer"):
                    ally.cure_status()                                        # 30% per ailing adjacent ally
        if m.ability == "speedboost" and m.turns_out > 0 and not m.fainted:
            m.boost("spe", 1, cause="speedboost")
        if m.ability == "moody" and not m.fainted:
            moody(battle, m)
        if "mustrecharge" in m.volatiles and m.volatiles["mustrecharge"] < battle.turn:
            m.remove_volatile("mustrecharge")                          # its recharge turn is over (037)
        if using(m) in STATUS_ORBS and not m.fainted:                     # after its own status damage
            status.try_set_status(battle, m, STATUS_ORBS[m.item], m, announce=False)
        if "slowstart" in m.volatiles and m.turns_out > 0 and not m.fainted:
            m.volatiles["slowstart"] -= 1
            if m.volatiles["slowstart"] <= 0:
                m.remove_volatile("slowstart")
        forms.hunger_switch(battle, m)
        m.volatiles.pop("helpinghand", None)
        if "roost" in m.volatiles:
            m.types = list(m.volatiles.pop("roost"))                    # Roost's type loss lasts the turn
        m.volatiles.pop("flinch", None)
        m.volatiles.pop("protect", None)
        m.volatiles.pop("endure", None)
        m.volatiles.pop("followme", None)
        m.volatiles.pop("ragepowder", None)
        m.volatiles.pop("electrify", None)
        m.volatiles.pop("helpinghand", None)
    for side in battle.sides:
        for g in ("wideguard", "quickguard"):          # these last the turn they were used
            if side.conditions.pop(g, None):
                battle.log_event("field", effect="side", which=g, side=battle.sides.index(side), end=True, cause="turn")
    screens.tick(battle)
    tick_field(battle)
    rooms.tick(battle)
    arena.terrain_tick(battle)


def perish_count(battle, m):
    """Perish Song (037): the count goes down at the end of each turn; at 0 the Pokémon faints."""
    m.volatiles["perishsong"] -= 1
    left = m.volatiles["perishsong"]
    battle.log_event("perish", mon=m.ref, count=left)
    if left <= 0:
        m.remove_volatile("perishsong")
        m.take(m.hp, cause="perishsong")


MOODY_STATS = ("atk", "def", "spa", "spd", "spe")


def moody(battle, m):
    """Moody (037): +2 to a random stat below +6, then -1 to another random one above -6 (not accuracy or evasion)."""
    up = [s for s in MOODY_STATS if m.stages[s] < 6]
    raised = up[battle.rng.randint(0, len(up) - 1, "moody")] if up else None
    down = [s for s in MOODY_STATS if m.stages[s] > -6 and s != raised]
    lowered = down[battle.rng.randint(0, len(down) - 1, "moody")] if down else None
    for stat, n in ((raised, 2), (lowered, -1)):
        if stat:
            change_stat(battle, m, stat, n, source=m, cause="self")


def moved_up(battle, mon):
    """-1 if After You made it the next to move, 1 if Quash made it the last, else 0 (051)."""
    place = [mon.side, mon.idx]
    return -1 if battle.arena.get("after_you") == place else 1 if place in battle.arena.get("quashed", ()) else 0


def resort(battle, remaining, chosen_by):
    """Gen 8+ ordering: Speed is re-read after every action, so Tailwind, Trick Room or paralysis set mid-turn
    changes who moves next. Stable: actions that tie keep the order the seeded tie-break gave them."""
    reverse = bool(battle.arena.get("trick_room"))
    fresh = []
    for a in remaining:
        mon = chosen_by[(a.choice.side, a.choice.slot)]
        prio = move_priority(battle, mon, a.choice.move) if a.kind == MOVE else a.priority
        fresh.append(a._replace(speed=speed(battle, mon), priority=prio))
    fresh.sort(key=lambda a: (a.kind, _placed(battle, a.choice), moved_up(battle, chosen_by[(a.choice.side, a.choice.slot)]), -a.priority, a.speed if reverse else -a.speed))
    return fresh
