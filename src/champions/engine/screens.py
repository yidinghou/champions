"""Side conditions: Reflect, Light Screen, Aurora Veil and Tailwind. State in `battle.sides[i].conditions`
as name -> turns left (the turn it was set counts, and it ends at the end of its last turn).

Safeguard lasts 5 turns and stops status and confusion that another mon would inflict (Yawn's sleep, Rest and
Infiltrator users get through). Reflect and Light Screen last 5 turns (8 with Light Clay), Aurora Veil 5 (8) and only starts in snow, Tailwind 4.
A screen cuts damage by 1/2 (singles) or 2732/4096 (doubles) unless the hit is a crit; Aurora Veil covers both
categories, and several screens never stack. Brick Break and Psychic Fangs remove them. Numbers are Showdown's
gen 9 values; Champions may differ (flagged `verify` in the catalogue).
"""
from __future__ import annotations

from ..calc.field import using

SIDE_CONDITIONS = ("reflect", "lightscreen", "auroraveil", "safeguard", "tailwind")      # also the end-of-turn order
DURATION = {"reflect": 5, "lightscreen": 5, "auroraveil": 5, "safeguard": 5, "tailwind": 4}
CLAY = ("reflect", "lightscreen", "auroraveil")
SCREENS = CLAY
CATEGORY = {"reflect": "Physical", "lightscreen": "Special"}     # Aurora Veil covers both
SIDE_WORDS = {"reflect": "Reflect", "lightscreen": "Light Screen", "auroraveil": "Aurora Veil", "safeguard": "Safeguard", "tailwind": "Tailwind",
              "wideguard": "Wide Guard", "quickguard": "Quick Guard",
              "stealthrock": "Stealth Rock", "spikes": "Spikes", "toxicspikes": "Toxic Spikes", "stickyweb": "Sticky Web",       # hazards (038, 053)
              "healingwish": "Healing Wish"}                                                          # engine/wish.py (051)
SIDE_WORDS["wish0"] = SIDE_WORDS["wish1"] = "Wish"                # one for each place (053)
SIDE_WORDS["future0"] = SIDE_WORDS["future1"] = "Future Sight"    # one for each place, and it says when it hits (053)
LASTING = ("stealthrock", "spikes", "toxicspikes", "stickyweb", "healingwish", "wish0", "wish1")        # no turns to count


def active_screens(battle, side):
    """Names of the screens up on `side`, as a tuple (what the calc is given)."""
    c = battle.sides[side].conditions
    return tuple(n for n in SCREENS if c.get(n))


def set_condition(battle, side, name, setter=None, cause=None):
    """Put `name` on `side`. Returns the reason it failed ("already_up", "no_snow") or None on success."""
    conds = battle.sides[side].conditions
    if conds.get(name):
        return "already_up"
    from .arena import weather
    if name == "auroraveil" and weather(battle) != "snow":
        return "no_snow"
    n = 8 if name in CLAY and setter is not None and using(setter) == "lightclay" else DURATION[name]
    conds[name] = n
    battle.log_event("field", effect="side", which=name, side=side, start=True, turns=n,
                     mon=setter.ref if setter else None, cause=cause)
    return None


def remove_condition(battle, side, name, cause):
    if battle.sides[side].conditions.pop(name, None) is not None:
        battle.log_event("field", effect="side", which=name, side=side, end=True, cause=cause)
        return True
    return False


def tick(battle):
    """End of turn: count each condition down and end it at zero."""
    for side in range(len(battle.sides)):
        conds = battle.sides[side].conditions
        for name in SIDE_CONDITIONS:
            left = conds.get(name)
            if not left:
                continue
            if left - 1 > 0:
                conds[name] = left - 1
            else:
                remove_condition(battle, side, name, "expired")
