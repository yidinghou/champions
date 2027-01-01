"""Weather and terrain: state in `battle.arena`, setting, end-of-turn effects, and the rules other code asks about.

State: arena["weather"] ("sun" | "rain" | "sand" | "snow") with arena["weather_turns"] left, and the same for
arena["terrain"] ("electric" | "grassy" | "misty" | "psychic"). Absent means none. Turns count the one it was set on
and, as in Showdown, the weather ends before its end-of-turn effect on the last turn.

Numbers are Showdown's gen 9 values (5 turns, 8 with the matching rock or Terrain Extender); Champions may
differ, so the catalogue flags them `verify`.
TODO(weather): Cloud Nine and Air Lock, Hydration, Dry Skin, Solar Power, Forecast, Hail-style damage (none in snow).
"""
from __future__ import annotations

from ..calc.abilities import breaks

from ..calc.abilities import ATE_TYPE
from ..calc.field import is_grounded, modify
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
    return battle.arena.get("weather")


def weather_for(battle, mon):
    """The weather as `mon`'s moves see it: Mega Sol makes it sun for the user."""
    return "sun" if mon is not None and mon.ability == "megasol" else weather(battle)


def terrain(battle):
    return battle.arena.get("terrain")


def _turns(setter, rock):
    return EXTENDED_TURNS if setter is not None and setter.item == rock else DEFAULT_TURNS


def set_weather(battle, kind, setter=None, cause=None):
    """Start `kind`. Returns False (and changes nothing) if that weather is already on."""
    if weather(battle) == kind:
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


def marked(move, effects):
    """The move marked with what the calc reads from its effects: the weathers that halve its power (Solar Beam in rain)
    and `ignore_stages` (Darkest Lariat ignores the target's Defense and evasion stages)."""
    weak = effects.get("charge", {}).get("weak_in")
    out = {**move, "weak_in": weak} if weak else move
    marks = {k: True for k in ("ignore_stages", "weight_power", "stage_power", "knock_off", "freeze_dry", "half_hp", "final_gambit",
                               "foul_play", "tracks") if effects.get(k)}
    if effects.get("attack_stat"):
        marks["atk_stat"] = effects["attack_stat"]
    if effects.get("defense_stat"):
        marks["def_stat"] = effects["defense_stat"]
    if effects.get("power") in ("weight_ratio", "target_hp", "target_hp_100"):
        marks["target_power"] = effects["power"]
    if marks.get("weight_power") or marks.get("target_power"):
        marks["base_power"] = 20                       # a placeholder: the real power comes with the target (`against`)
    if marks.get("half_hp") or marks.get("final_gambit") or effects.get("beat_up"):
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
    return move


def against(move, user, target):
    """The move as it hits one target: Low Kick's power from the target's weight, Power Trip's from the user's raised
    stages, and Knock Off's x1.5 against an item that can be lost (`bp_mod`, in 4096ths, joins the power chain)."""
    from . import items
    from .teams import weight
    if move.get("target_power") == "weight_ratio":
        ratio = weight(user.species) / weight(target.species)
        return {**move, "base_power": 120 if ratio >= 5 else 100 if ratio >= 4 else 80 if ratio >= 3 else 60 if ratio >= 2 else 40}
    if move.get("target_power") in ("target_hp", "target_hp_100"):    # Crush Grip (to 120) and Hard Press (to 100), in Showdown's rounding
        part = target.hp * 4096 // target.max_hp
        most = 120 if move["target_power"] == "target_hp" else 100
        return {**move, "base_power": (most * (100 * part) + 2047) // 4096 // 100 or 1}
    if move.get("rising") and is_grounded(target):
        return {**move, "base_power": move["base_power"] * 2}
    if move.get("weight_power"):
        return {**move, "base_power": weight_power(weight(target.species))}
    if move.get("stage_power"):
        return {**move, "base_power": 20 + 20 * sum(max(0, s) for s in user.stages.values())}
    if move.get("knock_off") and target.item and items.can_lose(target):
        return {**move, "bp_mod": 6144}
    return move


def adjust_move(battle, move, effects, user=None):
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


def accuracy_override(battle, effects, user=None):
    """Thunder, Hurricane, Blizzard: True (never misses) or a percent for the current weather, else None."""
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
    kind = weather(battle)
    if not kind:
        return
    left = battle.arena.get("weather_turns", 0) - 1
    if left <= 0:
        battle.arena.pop("weather")
        battle.arena.pop("weather_turns", None)
        battle.log_event("field", effect="weather", which=kind, end=True, cause="expired")
        return
    battle.arena["weather_turns"] = left
    for m in _by_speed(battle):
        if kind == "sun" and m.ability == "solarpower":
            m.take(max(1, m.max_hp // 8), cause="solarpower")
        elif kind == "sand" and not (any(t in SAND_SAFE_TYPES for t in m.types) or m.ability in SAND_SAFE_ABILITIES):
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
