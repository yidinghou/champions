"""Entry hazards (038): Stealth Rock, Spikes, Toxic Spikes and Sticky Web (053) lie on a side and hurt the Pokémon that come in on it.

State: `battle.sides[i].conditions[name]` = layers (Stealth Rock has one). They don't count down. Toxic Debris lays
Toxic Spikes when its holder is hit by a physical attack; Mortal Spin clears the user's side. Showdown's rules
(data/moves.ts spikes, toxicspikes, stealthrock, mortalspin; data/abilities.ts toxicdebris). Champions has no
Heavy-Duty Boots.
"""
from __future__ import annotations

from ..calc.field import is_grounded
from ..calc.typechart import effectiveness
from .stages import change_stat
from .status import try_set_status

HAZARDS = ("stealthrock", "spikes", "toxicspikes", "stickyweb")       # the order they act on entry (Showdown: the order they were set)
MAX_LAYERS = {"stealthrock": 1, "spikes": 3, "toxicspikes": 2, "stickyweb": 1}
SPIKES_24THS = (0, 3, 4, 6)                               # 1/8, 1/6, 1/4 of max HP for 1, 2 and 3 layers


def lay(battle, side, name, mon, cause):
    """One more layer of `name` on `side`. Returns "max_layers" when it can't take another, else None."""
    conds = battle.sides[side].conditions
    layers = conds.get(name, 0)
    if layers >= MAX_LAYERS[name]:
        return "max_layers"
    conds[name] = layers + 1
    battle.log_event("field", effect="side", which=name, side=side, start=True, layers=layers + 1,
                     mon=mon.ref if mon else None, cause=cause)
    return None


def clear(battle, side, cause, mon=None):
    """Take every hazard off `side` (Mortal Spin, Rapid Spin, Defog, Tidy Up). Returns True if there was one."""
    found = any(battle.sides[side].conditions.get(name) for name in HAZARDS)
    for name in HAZARDS:
        if battle.sides[side].conditions.pop(name, None):
            battle.log_event("field", effect="side", which=name, side=side, end=True, cause=cause,
                             mon=mon.ref if mon else None)
    return found


def on_entry(battle, mon):
    """The hazards on `mon`'s side act on it as it comes in, before its ability."""
    conds = battle.sides[mon.side].conditions
    for name in HAZARDS:
        layers = conds.get(name, 0)
        if not layers or mon.fainted:
            continue
        if name == "stealthrock":
            if mon.ability != "magicguard":
                mult = effectiveness("Rock", mon.types)
                mon.take(max(1, int(mon.max_hp * mult) // 8), cause="stealthrock")
        elif not is_grounded(mon):
            continue
        elif name == "spikes":
            if mon.ability != "magicguard":
                mon.take(max(1, SPIKES_24THS[layers] * mon.max_hp // 24), cause="spikes")
        elif name == "stickyweb":
            change_stat(battle, mon, "spe", -1, source=battle.mon(1 - mon.side, 0), cause="stickyweb")
        elif "poison" in mon.types:
            conds.pop(name)
            battle.log_event("field", effect="side", which=name, side=mon.side, end=True, cause="absorbed", mon=mon.ref)
        elif "steel" not in mon.types:
            foe = battle.mon(1 - mon.side, 0)                  # Showdown names the foe's first slot as the source
            try_set_status(battle, mon, "tox" if layers >= 2 else "psn", foe, "toxicspikes", announce=False)
