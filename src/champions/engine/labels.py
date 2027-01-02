"""Display names for what a UI shows. The rules' own tables are the source; a UI keeps no copy of them."""
from __future__ import annotations

import json
from functools import lru_cache

from ..calc.field import using
from .arena import TERRAIN_WORDS, WEATHER_NAMES
from .items import CHOICE_ITEMS, _item_data, item_name
from .pretty import move_name
from .hazards import HAZARDS
from .future import NAMES as FUTURE
from .rooms import ROOM_NAMES
from .screens import LASTING, SIDE_WORDS
from .teams import DATA, key, moves_data

TRICK_ROOM_NAME = "Trick Room"
MEGA_USED_NAME = "Mega used"
# Lasting volatiles with a plain name. One-turn ones (Protect, Endure, flinch, Follow Me, Rage Powder) and engine
# bookkeeping (protect_chain) have no label: between turns they mean nothing.
EFFECT_NAMES = {"confusion": "Confused", "taunt": "Taunted", "encore": "Encore", "disable": "Disabled",
                "leechseed": "Seeded", "trapped": "Trapped", "yawn": "Drowsy", "substitute": "Substitute",
                "choicelock": "Locked into", "protean": "Type changed", "throatchop": "Throat Chop", "healblock": "Heal Block",
                "flashfire": "Flash Fire", "helpinghand": "Helping Hand", "slowstart": "Slow Start",
                "commanding": "Inside Dondozo", "commanded": "Commanded",
                "mustrecharge": "Recharging", "imprison": "Imprison", "perishsong": "Perish",
                "glaiverush": "Open: ×2 damage", "retyped": "Type changed", "own_stats": "Stats changed", "saltcure": "Salt Cure",
                "curse": "Cursed", "focusenergy": "Focus Energy", "dragoncheer": "Dragon Cheer", "octolock": "Octolock",
                "syrupbomb": "Syrup Bomb", "noretreat": "No Retreat", "minimize": "Minimized",
                "aquaring": "Aqua Ring", "ingrain": "Ingrain", "magnetrise": "Magnet Rise", "charge": "Charged", "lockon": "Taking aim",
                "smackdown": "Grounded", "torment": "Tormented", "attract": "In love", "destinybond": "Destiny Bond",
                "stockpile": "Stockpile", "gastroacid": "No ability",
                "rampage": "Can't stop", "uproar": "Uproar"}


COUNTED = ("taunt", "throatchop", "healblock", "magnetrise", "slowstart")      # their value is the ends of turn left, which both players can count

STAT_SHORT = {"atk": "Atk", "def": "Def", "spa": "SpA", "spd": "SpD", "spe": "Spe", "acc": "Acc", "eva": "Eva"}
# What damaged or healed a Pokemon, when the engine's cause is not an item or an ability.
CAUSE_WORDS = {"brn": "burn", "psn": "poison", "tox": "poison", "recoil": "recoil", "drain": "drain",
               "confusion": "confusion", "substitute": "substitute", "leechseed": "Leech Seed", "trapped": "trap",
               "grassy": "Grassy Terrain", "sand": "sandstorm", "told": "as seen",
               "disguise": "Disguise", "crash": "crash", "curse_cost": "Curse",
               "stealthrock": "Stealth Rock", "spikes": "Spikes"}                      # hazards (038)


def cause_label(cause):
    if cause in CAUSE_WORDS:
        return CAUSE_WORDS[cause]
    if cause in moves_data() and cause not in _item_data() and cause not in _abilities():
        return move_name(cause)                                          # Slack Off, Life Dew
    return (item_name(cause) if cause in _item_data() else ability_name(cause)).lower()


@lru_cache(maxsize=1)
def _abilities():
    data = json.loads((DATA / "abilities.json").read_text())["abilities"]
    return {key(k): v["name"] for k, v in data.items()}              # the engine's ids carry no hyphens


def ability_name(ability):
    return "No ability" if ability == "noability" else _abilities().get(ability) or ability.title()


def ability_or_words(reason):
    """Why a move was stopped: an ability by its name (Armor Tail), anything else as words."""
    return _abilities().get(reason) or reason.replace("_", " ")


def effect_labels(mon):
    """Short labels for the lasting effects on `mon`, in the order they landed."""
    out = []
    for kind, value in () if mon.fainted else mon.volatiles.items():
        name = EFFECT_NAMES.get(kind)
        if name is None or (kind == "choicelock" and using(mon) not in CHOICE_ITEMS):
            continue
        if kind in COUNTED:
            out.append(f"{name} · {value} left")
        elif kind == "perishsong":
            out.append(f"{name} {min(value, 3)}")
        elif kind == "stockpile":
            out.append(f"{name} ×{value & 3}")
        elif kind == "rampage":
            out.append(f"{name}: {move_name(value['move'])}")
        elif kind in ("encore", "disable"):
            out.append(f"{name}: {move_name(value['move'])} · {value['turns']} left")
        elif kind == "choicelock":
            out.append(f"{name} {move_name(value)}")
        elif kind == "substitute":
            out.append(f"{name} · {max(1, round(100 * value['hp'] / mon.max_hp))}% HP")
        elif name not in out:                                            # two kinds of type change are one label
            out.append(name)
    return out


def field_chips(battle):
    """(whole-field chips, one list per side), each chip {name, left}. `left` is the turns left, or None."""
    a, both = battle.arena, []
    if a.get("weather"):
        both.append({"name": WEATHER_NAMES[a["weather"]], "left": a.get("weather_turns")})
    if a.get("terrain"):
        both.append({"name": TERRAIN_WORDS[a["terrain"]], "left": a.get("terrain_turns")})
    if a.get("trick_room"):
        both.append({"name": TRICK_ROOM_NAME, "left": a["trick_room"]})
    both += [{"name": name, "left": a[room]} for room, name in ROOM_NAMES.items() if a.get(room)]
    sides = []
    for side in battle.sides:
        chips = [{"name": SIDE_WORDS[k] + (f" ×{v}" if k in HAZARDS and v > 1 else ""), "left": None} if k in LASTING
                 else {"name": SIDE_WORDS[k], "left": v % 10 if k in FUTURE else v} for k, v in side.conditions.items() if v]      # hazards: layers
        if side.mega_used:
            chips.append({"name": MEGA_USED_NAME, "left": None})
        sides.append(chips)
    return both, sides


__all__ = ["EFFECT_NAMES", "HAZARDS", "SIDE_WORDS", "WEATHER_NAMES", "TERRAIN_WORDS", "ability_name", "effect_labels",
           "field_chips", "item_name", "move_name"]
