"""Damage in Showdown's modifier order, flooring each step. Level is fixed at 50 in Champions.

Weather (Sun/Rain damage, Sand Sp. Def for Rock, Snow Def for Ice) and terrain (base power) are modeled.
Items (type boosts, Muscle Band, Wise Glasses, Life Orb, Expert Belt, Light Ball, resist berries) are in items.py.
Stubbed to 1.0 for now (TODO S1): screens, abilities (except Guts).
"""
from __future__ import annotations

from types import SimpleNamespace

from . import abilities, items
from .field import defending_stat, field_bp_mod, modify, using, weather_damage_mod
from .typechart import move_effectiveness

LEVEL = 50
ROLLS = tuple(range(85, 101))


def stage_multiplier(stage):
    return (2 + stage) / 2 if stage >= 0 else 2 / (2 - stage)


def _stat(value, stage):
    return int(value * stage_multiplier(stage))


def fixed_damage(rule, attacker, defender):
    """A move whose damage is set, whatever anyone's stats, types, items or stages say (its type may still do nothing)."""
    if rule == "half_hp":
        return max(1, defender.hp // 2)        # Super Fang (037)
    if rule == "user_hp":
        return attacker.hp                     # Final Gambit (051)
    if rule == "level":
        return LEVEL                           # Night Shade, Seismic Toss (053)
    if rule == "ohko":
        return defender.max_hp                 # Fissure and the like (053)
    if rule == "endeavor":
        return max(0, defender.hp - attacker.hp)
    return rule                                # Counter and the like: what its user is owed


def damage(attacker, defender, move, *, crit=False, roll=100, spread=False, ignore_immunity_to=(),
           weather=None, terrain=None, berry_ok=True, screens=(), doubles=False, hit_mod=4096, fairy_aura=False, friend_guard=False, charged=False):
    """attacker/defender: engine Mon-like (stats, stages, types, status). move: a moves.json entry.
    hit_mod: 4096ths multiplier on this hit's power (Parental Bond's 2nd hit: 1024); fairy_aura: a Fairy Aura is on the field.
    friend_guard: the defender's partner has Friend Guard; charged: the attacker's partner has Plus or Minus;
    screens: names of the defender side's screens ("reflect", "lightscreen", "auroraveil"); doubles: the format has 2 a side.
    berry_ok: False when the defender cannot eat its berry (a foe's Unnerve), so a resist berry does nothing.
    weather: "sun" | "rain" | "sand" | "snow" | None; terrain: "electric" | "grassy" | "misty" | "psychic" | None.
    Returns an int; 0 if the defender is immune."""
    bp = move["base_power"]
    if not bp or move["category"] == "Status":
        return 0
    if "fixed" in move:
        immune = move_effectiveness(move, defender.types, ignore_immunity_to) == 0
        return 0 if immune else fixed_damage(move["fixed"], attacker, defender)
    held = attacker is not defender        # confusion's self-hit ignores items, terrain and weather
    if abilities.breaks(attacker, defender):           # Mold Breaker: the defender's ability does nothing here
        defender = SimpleNamespace(**{**defender.__dict__, "ability": "noability"})
    chain = field_bp_mod(weather, terrain, move, attacker, defender)
    if held:
        chain = items.chain(chain, items.base_power_mod(attacker, move))
        chain = items.chain(chain, abilities.base_power_mod(attacker, move, fairy_aura))
        chain = items.chain(chain, hit_mod)                # Parental Bond's second hit
        for _ in range(getattr(attacker, "volatiles", {}).get("helpinghand", 0)):
            chain = items.chain(chain, 6144)
        if "charge" in getattr(attacker, "volatiles", ()) and move["type"] == "Electric":
            chain = items.chain(chain, 8192)               # Charge (053)
    if move.get("bp_mod"):
        chain = items.chain(chain, move["bp_mod"])         # Knock Off's x1.5, Expanding Force's x1.5
    if chain != 4096:
        bp = max(1, modify(bp, chain))
    special = move["category"] == "Special"
    a_key, d_key = ("spa", "spd") if special else ("atk", "def")
    a_key, d_key = move.get("atk_stat", a_key), move.get("def_stat", d_key)      # Body Press, Psyshock
    a_stage, d_stage = attacker.stages[a_key], defender.stages[d_key]
    a_base = defending_stat(attacker, a_key)
    if move.get("foul_play"):                  # Foul Play: the target's Attack, with its stages (037)
        a_base, a_stage = defender.stats["atk"], defender.stages["atk"]
    if held and defender.ability == "unaware":
        a_stage = 0
    if held and attacker.ability == "unaware":
        d_stage = 0
    if crit:  # a crit ignores the attacker's drops and the defender's boosts
        a_stage, d_stage = max(a_stage, 0), min(d_stage, 0)
    if move.get("ignore_stages"):
        d_stage = 0                          # Darkest Lariat: the target's defending stat is taken at stage 0
    own_attack = held and "atk_stat" not in move           # Body Press: nothing that raises Attack applies to it
    a = _stat(a_base, a_stage) * (items.attack_stat_mod(attacker) if own_attack else 1)
    if own_attack:
        a = abilities.attack_stat(a, attacker, defender, move, weather)
    d = _stat(defending_stat(defender, d_key), d_stage)
    if held:
        if own_attack and special and charged and attacker.ability in abilities.CHARGED:
            a = modify(a, 6144)                # Plus, Minus (053)
        if own_attack and using(attacker) == ("choicespecs" if special else "choiceband"):
            a = modify(a, 6144)
        if using(defender) == "assaultvest" and d_key == "spd":
            d = modify(d, 6144)
        if defender.ability == "marvelscale" and defender.status and d_key == "def":
            d = modify(d, 6144)                # Marvel Scale: x1.5 Defense with a status (037)

    if weather == "sand" and d_key == "spd" and "rock" in defender.types:
        d = d * 3 // 2                       # Sand: Rock-types get 1.5x Sp. Def
    elif weather == "snow" and d_key == "def" and "ice" in defender.types:
        d = d * 3 // 2                       # Snow: Ice-types get 1.5x Defense

    guts = attacker.ability == "guts" and attacker.status and not special and "atk_stat" not in move
    if guts:
        a = a * 3 // 2
    eff = 1.0 if move["type"] is None else move_effectiveness(move, defender.types, ignore_immunity_to)
    if eff == 0:
        return 0
    dmg = (2 * LEVEL // 5 + 2) * bp * a // d // 50 + 2
    if spread:
        dmg = dmg * 3 // 4
    wm = weather_damage_mod(weather, move["type"])
    if wm:
        dmg = modify(dmg, 6144 if wm == (3, 2) else 2048)
    if crit:
        dmg = dmg * 3 // 2
    dmg = dmg * roll // 100
    if move["type"] and move["type"].lower() in attacker.types:  # STAB
        n, dd = abilities.stab(attacker)
        dmg = dmg * n // dd
    dmg = int(dmg * eff)
    if attacker.status == "brn" and not special and not guts:
        dmg //= 2
    if held:
        fm = items.final_mod(attacker, defender, move, eff, berry_ok, items.screen_mod(screens, move, crit, doubles))
        fm = items.chain(fm, abilities.defense_mod(defender, eff, move))
        if friend_guard and attacker.ability not in abilities.MOLD_BREAKERS:
            fm = items.chain(fm, 3072)
        if "glaiverush" in getattr(defender, "volatiles", ()):
            fm = items.chain(fm, 8192)         # it used Glaive Rush: x2 until its next move (051)
        if "minimize" in getattr(defender, "volatiles", ()) and "minimize" in move.get("flags", ()):
            fm = items.chain(fm, 8192)         # Body Slam and the like flatten a Minimized target (053)
        if move.get("hit_hidden"):
            fm = items.chain(fm, 8192)         # Earthquake at a Pokémon underground, Surf at one underwater (053)
        if fm != 4096:
            dmg = modify(dmg, fm)
    return max(1, dmg)
