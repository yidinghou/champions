"""Weather and terrain: state in `battle.arena`, setting, end-of-turn effects, and the rules other code asks about.

State: arena["weather"] ("sun" | "rain" | "sand" | "snow") with arena["weather_turns"] left, and the same for
arena["terrain"] ("electric" | "grassy" | "misty" | "psychic"). Absent means none. Turns count the one it was set on
and, as in Showdown, the weather ends before its end-of-turn effect on the last turn.

Numbers are Showdown's gen 9 values (5 turns, 8 with the matching rock or Terrain Extender); Champions may
differ, so the catalogue flags them `verify`.
TODO(weather): Hydration, Dry Skin, Solar Power, Forecast, Hail-style damage (none in snow).
"""
from __future__ import annotations

from ..calc.abilities import breaks

from ..calc.abilities import ATE_TYPE
from ..calc.field import defending_stat, is_grounded, modify, using
from . import forms

DEFAULT_TURNS = 5
EXTENDED_TURNS = 8
WEATHER_ROCK = {"sun": "heatrock", "rain": "damprock", "sand": "smoothrock", "snow": "icyrock"}
SAND_SAFE_TYPES = ("rock", "ground", "steel")
SAND_SAFE_ABILITIES = ("overcoat", "magicguard", "sandveil", "sandrush", "sandforce")
SPEED_ABILITIES = {"rain": "swiftswim", "sun": "chlorophyll", "sand": "sandrush", "snow": "slushrush"}
WEATHER_HEAL_ABILITIES = {"rain": "raindish", "snow": "icebody"}    # 1/16 max HP each turn
GRASSY_HEAL = 16
WEATHER_WORDS = {"sun": "harsh sunlight", "rain": "rain", "sand": "a sandstorm", "snow": "snow"}
# Short names for a UI (WEATHER_WORDS are the log's phrases).
WEATHER_NAMES = {"sun": "Harsh sunlight", "rain": "Rain", "sand": "Sandstorm", "snow": "Snow"}
TERRAIN_WORDS = {"electric": "Electric Terrain", "grassy": "Grassy Terrain", "misty": "Misty Terrain",
                 "psychic": "Psychic Terrain"}


def weather(battle):
    """The weather in force: none while anyone on the field has Cloud Nine, though it still counts down (053)."""
    kind = battle.arena.get("weather")
    return None if kind and any(m.ability == "cloudnine" for s in battle.sides for _, m in s.alive_active()) else kind


def weather_for(battle, mon):
    """The weather as `mon`'s moves see it: Mega Sol makes it sun for the user."""
    return "sun" if mon is not None and mon.ability == "megasol" else weather(battle)


def terrain(battle):
    return battle.arena.get("terrain")


def _turns(setter, rock):
    return EXTENDED_TURNS if setter is not None and using(setter) == rock else DEFAULT_TURNS


def set_weather(battle, kind, setter=None, cause=None):
    """Start `kind`. Returns False (and changes nothing) if that weather is already on."""
    if battle.arena.get("weather") == kind:
        return False
    n = _turns(setter, WEATHER_ROCK[kind])
    battle.arena["weather"], battle.arena["weather_turns"] = kind, n
    battle.log_event("field", effect="weather", which=kind, start=True, turns=n,
                     mon=setter.ref if setter else None, cause=cause)
    return True


def set_terrain(battle, kind, setter=None, cause=None):
    if terrain(battle) == kind:
        return False
    n = _turns(setter, "terrainextender")
    battle.arena["terrain"], battle.arena["terrain_turns"] = kind, n
    battle.log_event("field", effect="terrain", which=kind, start=True, turns=n,
                     mon=setter.ref if setter else None, cause=cause)
    return True


def end_terrain(battle, cause):
    kind = battle.arena.pop("terrain", None)
    battle.arena.pop("terrain_turns", None)
    if kind:
        battle.log_event("field", effect="terrain", which=kind, end=True, cause=cause)


def speed_multiplier(battle, mon):
    """x2 for the weather-speed abilities (Swift Swim, Chlorophyll, Sand Rush, Slush Rush) and Surge Surfer."""
    w = weather(battle)
    if w and SPEED_ABILITIES[w] == mon.ability:
        return 2
    if mon.ability == "surgesurfer" and terrain(battle) == "electric":
        return 2
    return 1


def blocks_status(battle, mon, status):
    """Reason a field effect stops `status` landing on `mon`, or None."""
    if status == "frz" and weather(battle) == "sun":
        return "sun"
    if status == "slp" and any("uproar" in m.volatiles for s in battle.sides for _, m in s.alive_active()):
        return "uproar"                                       # 053
    t = terrain(battle)
    if t == "misty" and is_grounded(mon):
        return "misty_terrain"
    if t == "electric" and status == "slp" and is_grounded(mon):
        return "electric_terrain"
    return None


def blocks_volatile(battle, mon, name):
    t = terrain(battle)
    if t == "misty" and name == "confusion" and is_grounded(mon):
        return "misty_terrain"
    if t == "electric" and name == "yawn" and is_grounded(mon):
        return "electric_terrain"
    if name == "yawn" and mon.ability == "leafguard" and weather_for(battle, mon) == "sun":
        return "leafguard"                                    # Leaf Guard: no Yawn in sun (037)
    if name == "yawn" and mon.ability == "insomnia":
        return "insomnia"                                     # 053
    return None


GUARDS = ("armortail", "queenlymajesty")          # abilities that stop priority moves at their side


def priority_block(battle, user, target, priority, pranked=False):
    """What stops a priority move aimed at a foe, or None: Psychic Terrain (for a grounded one), or Armor Tail or
    Queenly Majesty on its side. pranked: Prankster raised the move's priority, which those abilities count."""
    if target.side == user.side:
        return None
    if priority > 0 and terrain(battle) == "psychic" and is_grounded(target):
        return "psychic_terrain"
    if (priority > 0 or pranked) and (guard := next((m.ability for _, m in battle.sides[target.side].alive_active()
                                                     if m.ability in GUARDS and not breaks(user, m)), None)):
        return guard
    return None


def blocks_priority(battle, user, target, priority):
    return priority_block(battle, user, target, priority) is not None


WEATHER_BALL_TYPE = {"sun": "Fire", "rain": "Water", "sand": "Rock", "snow": "Ice"}


TARGET_POWER = ("weight_ratio", "target_hp", "target_hp_100", "faster", "slower", "hit_by_target", "target_hurt", "target_moved",
                "target_status", "target_poisoned")      # the power rules that need the target (`against`)


def marked(move, effects):
    """The move marked with what the calc reads from its effects: the weathers that halve its power (Solar Beam in rain)
    and `ignore_stages` (Darkest Lariat ignores the target's Defense and evasion stages)."""
    weak = effects.get("charge", {}).get("weak_in")
    out = {**move, "weak_in": weak} if weak else move
    marks = {k: True for k in ("ignore_stages", "weight_power", "stage_power", "knock_off", "freeze_dry",
                               "foul_play", "tracks", "flying_press", "side_arm", "sleep_use") if effects.get(k)}
    if effects.get("reaches"):
        marks["reaches"] = effects["reaches"]          # Earthquake reaches a Pokémon that used Dig, and so on (053)
    if effects.get("attack_stat"):
        marks["atk_stat"] = effects["attack_stat"]
    if effects.get("defense_stat"):
        marks["def_stat"] = effects["defense_stat"]
    if effects.get("power") in TARGET_POWER:
        marks["target_power"] = effects["power"]
    if marks.get("weight_power") or (marks.get("target_power") and not move["base_power"]):
        marks["base_power"] = 20                       # a placeholder: the real power comes with the target (`against`)
    if effects.get("fixed"):
        marks["fixed"] = effects["fixed"]              # Super Fang, Night Shade...: the calc's `fixed_damage`
    if effects.get("hits_back"):
        marks["fixed"], marks["answers"] = 0, effects["hits_back"]["last"]      # nobody hit it yet
    if "fixed" in marks or effects.get("beat_up"):
        marks["base_power"] = 1                        # damaging, with the damage or power set later (037)
    return {**out, **marks} if marks else out


TERRAIN_PULSE_TYPE = {"electric": "Electric", "grassy": "Grass", "misty": "Fairy", "psychic": "Psychic"}


def weight_power(kg):
    """Low Kick's power from the target's weight."""
    return 120 if kg >= 200 else 100 if kg >= 100 else 80 if kg >= 50 else 60 if kg >= 25 else 40 if kg >= 10 else 20


def priority_bonus(battle, user, move, effects):
    """Priority a move has now beyond its own: Grassy Glide on Grassy Terrain, Gale Wings at full HP."""
    kind = effects.get("terrain_priority")
    if kind and terrain(battle) == kind and is_grounded(user):
        return 1
    return 1 if user.ability == "galewings" and move["type"] == "Flying" and user.hp == user.max_hp else 0


def _user_power(battle, move, rule, user):
    """The power rules that need only the user and the field."""
    from . import items
    if rule == "user_hp":
        return {**move, "base_power": max(1, move["base_power"] * user.hp // user.max_hp)}
    if rule == "facade" and user.status and user.status != "slp":
        return {**move, "bp_mod": 8192}
    if rule == "acrobatics" and not user.item:
        return {**move, "base_power": move["base_power"] * 2}
    if rule == "last_respects":
        fainted = sum(1 for m in battle.sides[user.side].team if m.fainted)
        return {**move, "base_power": 50 + 50 * fainted}
    if rule == "rage_fist":
        return {**move, "base_power": min(350, 50 + 50 * user.times_attacked)}      # 037
    if rule == "misty_terrain" and terrain(battle) == "misty" and is_grounded(user):
        return {**move, "bp_mod": 6144}                        # Misty Explosion (051)
    if rule == "rising_voltage" and terrain(battle) == "electric":
        return {**move, "rising": True}
    # 053
    if rule == "low_hp":                                       # Flail, Reversal: in 48ths of the user's max HP
        left = max(1, user.hp * 48 // user.max_hp)
        return {**move, "base_power": next(bp for under, bp in LOW_HP_POWER if left < under)}
    if rule == "dropped" and user.facts.get("dropped"):
        return {**move, "bp_mod": 8192}                        # Lash Out
    if rule == "spit_up":                                      # 053, step 2
        return {**move, "base_power": 100 * stockpiled(user)}
    if rule == "fling":
        return {**move, "base_power": items.fling_power(user)}
    if rule == "round" and battle.arena.get("round") == [user.side, user.idx]:
        return {**move, "base_power": move["base_power"] * 2}
    return as_it_stands(battle, move)


def as_it_stands(battle, move):
    """Marks of the field as it is now: everyone's Speed, Trick Room or not (Electro Ball, Gyro Ball), and who is out of
    moves this turn, newcomers apart (Payback). Set when the move is used and again at each hit (053)."""
    from .turn import speed
    rule = move.get("target_power")
    if rule in ("faster", "slower"):
        return {**move, "speeds": {(m.side, m.idx): speed(battle, m) for s in battle.sides for _, m in s.alive_active()}}
    if rule == "target_moved" and "choices" in battle.arena:
        return {**move, "late": [(m.side, m.idx) for s in battle.sides for _, m in s.alive_active()
                                 if m.turns_out > 0 and not yet_to_move(battle, m)]}
    return move


LOW_HP_POWER = ((2, 200), (5, 150), (10, 100), (17, 80), (33, 40), (49, 20))


def stockpiled(mon):
    """Stockpile's layers, 0 to 3. The volatile holds them in two bits, then how many of them raised Defense, then Sp. Def (053)."""
    return mon.volatiles.get("stockpile", 0) & 3


def yet_to_move(battle, mon):
    """Has it a move it chose and hasn't used this turn?"""
    return (mon.side, mon.idx) in battle.arena.get("choices", {}) and mon.ref not in battle.arena.get("moved", ())


def _doubled(rule, move, user, target):
    """Does this move hit `target` with twice its base power (053)?"""
    if rule == "target_status":
        return bool(target.status)                             # Hex, Infernal Parade
    if rule == "target_hurt":
        return bool(target.facts.get("hurt"))                  # Assurance
    if rule == "hit_by_target":
        return [target.side, target.idx] in user.facts.get("by", ())      # Avalanche
    return rule == "target_moved" and (target.side, target.idx) in move.get("late", ())      # Payback


def _speed_power(rule, move, user, target):
    """Electro Ball grows as its user outruns the target, Gyro Ball as the target outruns its user (053)."""
    speeds = move.get("speeds", {})
    mine, theirs = (speeds.get((m.side, m.idx), m.stats["spe"]) for m in (user, target))
    if rule == "faster":
        return (40, 60, 80, 120, 150)[min(mine // theirs, 4)] if theirs else 40
    return min(150, 25 * theirs // mine + 1) if mine else 1


def side_arm(move, user, target, tie=False):
    """Shell Side Arm: a physical move that touches, if that would hurt `target` more by their stats and stages (053).
    tie: what to do when it is the same either way."""
    from ..calc.damage import _stat
    hit = lambda a, d: 22 * 90 * _stat(user.stats[a], user.stages[a]) // _stat(defending_stat(target, d), target.stages[d]) // 50
    physical, special = hit("atk", "def"), hit("spa", "spd")
    if physical > special or (physical == special and (tie() if callable(tie) else tie)):
        return {**move, "category": "Physical", "flags": [*move["flags"], "contact"]}
    return move


def _weight(mon):
    """In kg: after Transform, that of the Pokémon it became (053)."""
    from .teams import weight
    return weight(mon.volatiles.get("transformed", mon.species))


def against(move, user, target):
    """The move as it hits one target: Low Kick's power from the target's weight, Power Trip's from the user's raised
    stages, and Knock Off's x1.5 against an item that can be lost (`bp_mod`, in 4096ths, joins the power chain)."""
    from . import decisions, items
    if move.get("reaches") in ("under", "water") and decisions.hidden(target) == move["reaches"]:
        move = {**move, "hit_hidden": True}            # Earthquake at a Pokémon that used Dig, Surf at one that used Dive: x2 (053)
    if move.get("side_arm"):
        return side_arm(move, user, target)
    if move.get("target_power") == "weight_ratio":
        ratio = _weight(user) / _weight(target)
        return {**move, "base_power": 120 if ratio >= 5 else 100 if ratio >= 4 else 80 if ratio >= 3 else 60 if ratio >= 2 else 40}
    if move.get("target_power") in ("target_hp", "target_hp_100"):    # Crush Grip (to 120) and Hard Press (to 100), in Showdown's rounding
        part = target.hp * 4096 // target.max_hp
        most = 120 if move["target_power"] == "target_hp" else 100
        return {**move, "base_power": (most * (100 * part) + 2047) // 4096 // 100 or 1}
    rule = move.get("target_power")
    if rule in ("faster", "slower"):
        return {**move, "base_power": _speed_power(rule, move, user, target)}
    if rule == "target_poisoned":                              # Barb Barrage, Venoshock
        return {**move, "bp_mod": 8192} if target.status in ("psn", "tox") else move
    if rule and _doubled(rule, move, user, target):
        return {**move, "base_power": move["base_power"] * 2}
    if move.get("rising") and is_grounded(target):
        return {**move, "base_power": move["base_power"] * 2}
    if move.get("weight_power"):
        return {**move, "base_power": weight_power(_weight(target))}
    if move.get("stage_power"):
        return {**move, "base_power": 20 + 20 * sum(max(0, s) for s in user.stages.values())}
    if move.get("knock_off") and target.item and items.can_lose(target):
        return {**move, "bp_mod": 6144}
    return move


RAGING_BULL = {"tauros-paldea-combat-breed": "Fighting", "tauros-paldea-blaze-breed": "Fire", "tauros-paldea-aqua-breed": "Water"}


def adjust_move(battle, move, effects, user=None):
    """`_adjusted`, and Electric whatever it was if its user is electrified (053)."""
    move = _adjusted(battle, move, effects, user)
    if effects.get("struggle"):
        return {**move, "type": None}                        # Struggle has no type, whatever its data says (053)
    return {**move, "type": "Electric"} if user is not None and "electrify" in user.volatiles else move


def _adjusted(battle, move, effects, user):
    """The move as it is used right now. Weather Ball: 100 power and a weather type while weather is on.
    An -ate ability (Pixilate, Aerilate, Refrigerate, Dragonize) turns a damaging Normal move into its type; the
    calc then adds its x1.2 because of the `ate` mark."""
    move = marked(move, effects)
    if user is not None:
        if user.ability == "liquidvoice" and "sound" in move["flags"]:
            move = {**move, "type": "Water"}
        bonus = priority_bonus(battle, user, move, effects)
        if bonus:
            move = {**move, "priority": move["priority"] + bonus}
        move = _user_power(battle, move, effects.get("power"), user)
        if effects.get("hits_back") and (hit := user.facts.get(effects["hits_back"]["last"])):
            n, d = effects["hits_back"]["times"]
            move = {**move, "fixed": max(1, hit[2] * n // d)}          # Counter and the like (053)
        if effects.get("curse") and "ghost" not in user.types:
            move = {**move, "target": "self"}
        if effects.get("failed_power") and user.failed_last_turn:
            move = {**move, "base_power": move["base_power"] * 2}      # Stomping Tantrum after a failed move (034)
        if user.ability == "analytic" and moves_last(battle, user):
            move = {**move, "analytic": True}                          # x1.3 power when nobody moves after it (037)
    if effects.get("terrain_spread") and user is not None and terrain(battle) == effects["terrain_spread"] \
            and is_grounded(user):
        move = {**move, "target": "allAdjacentFoes", "bp_mod": 6144}     # Expanding Force: both foes, x1.5
    kind = weather_for(battle, user)
    if effects.get("weather_ball") and kind:
        return {**move, "type": WEATHER_BALL_TYPE[kind], "base_power": move["base_power"] * 2}
    ground = terrain(battle)
    if effects.get("terrain_pulse") and ground and user is not None and is_grounded(user):        # 051
        return {**move, "type": TERRAIN_PULSE_TYPE[ground], "base_power": move["base_power"] * 2}
    if effects.get("aura_wheel") and user is not None and forms.hangry(user):
        move = {**move, "type": "Dark"}
    if effects.get("raging_bull") and user is not None:
        move = {**move, "type": RAGING_BULL.get(user.species, move["type"])}
    if user is not None and user.ability in ATE_TYPE and move["type"] == "Normal" and move["base_power"]:
        return {**move, "type": ATE_TYPE[user.ability], "ate": True}
    return move


def moves_last(battle, user):
    """Analytic: no other Pokémon on the field still has a move to use this turn."""
    choices, moved = battle.arena.get("choices"), battle.arena.get("moved", ())
    if choices is None or "pending" not in battle.arena:
        return False                                          # outside a turn's actions
    return not any((m.side, m.idx) in choices and m.ref not in moved
                   for s in battle.sides for _, m in s.alive_active() if m is not user)


def accuracy_override(battle, effects, user=None, move_type=None):
    """Thunder, Hurricane, Blizzard: True (never misses) or a percent for the current weather, else None. Sheer Cold: 20% from
    a user that isn't an Ice type (053)."""
    if effects.get("fixed") == "ohko" and user is not None and "ice" not in user.types and move_type == "Ice":
        return 20
    return effects.get("weather_accuracy", {}).get(weather_for(battle, user))


def heal_amount(max_hp, kind):
    """Moonlight, Synthesis and Morning Sun: 1/2, 2/3 in sun (Showdown's 0.667), 1/4 in other weather.
    Each goes through Showdown's 4096ths rounding, so 1/4 rounds up when max HP leaves a remainder of 3."""
    return modify(max_hp, 2732 if kind == "sun" else 2048 if kind is None else 1024)


def _by_speed(battle):
    from .turn import speed
    mons = [m for s in battle.sides for _, m in s.alive_active()]
    mons.sort(key=lambda m: -speed(battle, m))
    return mons


def weather_residual(battle):
    """Start of the end-of-turn phase: count the weather down, then (if it lasted) its effect on each mon."""
    kind = battle.arena.get("weather")
    if not kind:
        return
    left = battle.arena.get("weather_turns", 0) - 1
    if left <= 0:
        battle.arena.pop("weather")
        battle.arena.pop("weather_turns", None)
        battle.log_event("field", effect="weather", which=kind, end=True, cause="expired")
        return
    battle.arena["weather_turns"] = left
    from . import decisions
    if not weather(battle):
        return                                                # Cloud Nine: it does nothing to anyone (053)
    for m in _by_speed(battle):
        if kind == "sun" and m.ability == "solarpower":
            m.take(max(1, m.max_hp // 8), cause="solarpower")
        elif kind == "sand" and not (any(t in SAND_SAFE_TYPES for t in m.types) or m.ability in SAND_SAFE_ABILITIES
                                    or decisions.hidden(m) in ("under", "water")):
            m.take(max(1, m.max_hp // 16), cause=kind)
        elif WEATHER_HEAL_ABILITIES.get(kind) == m.ability:
            m.heal(max(1, m.max_hp // 16), cause=m.ability)


def terrain_heal(battle):
    """Grassy Terrain heals every grounded mon 1/16 max HP (before status damage)."""
    if terrain(battle) != "grassy":
        return
    for m in _by_speed(battle):
        if is_grounded(m):
            m.heal(max(1, m.max_hp // GRASSY_HEAL), cause="grassy")


def terrain_tick(battle):
    """Very end of the turn: count the terrain down and end it at zero."""
    if not terrain(battle):
        return
    left = battle.arena.get("terrain_turns", 0) - 1
    if left <= 0:
        end_terrain(battle, "expired")
    else:
        battle.arena["terrain_turns"] = left
