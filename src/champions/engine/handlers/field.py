"""Field effects. Trick Room: lasts 5 turns counting the one it was used on; using it again ends it.
Weather and terrain (moves and abilities that set them, healing moves that read the weather) live in arena.py."""
from .. import arena, hazards, screens, wish
from ..hooks import on

TRICK_ROOM_TURNS = 5


@on("on_hit", "effect:trick_room")
def trick_room(battle, ctx):
    if battle.arena.get("trick_room"):
        battle.arena.pop("trick_room")
        battle.log_event("field", effect="trick_room", end=True, cause="reused", mon=ctx.user.ref)
    else:
        battle.arena["trick_room"] = TRICK_ROOM_TURNS
        battle.log_event("field", effect="trick_room", start=True, turns=TRICK_ROOM_TURNS, mon=ctx.user.ref)


def tick_field(battle):
    """End of turn: count Trick Room down and end it at zero."""
    left = battle.arena.get("trick_room", 0)
    if left:
        if left - 1 > 0:
            battle.arena["trick_room"] = left - 1
        else:
            battle.arena.pop("trick_room")
            battle.log_event("field", effect="trick_room", end=True, cause="expired")


@on("on_hit", "effect:weather")
def set_weather_move(battle, ctx):
    kind = ctx.effects["weather"]
    if not arena.set_weather(battle, kind, ctx.user, cause=ctx.move_id):
        battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason=f"already_{kind}")
        ctx.failed = True


@on("on_hit", "effect:terrain")
def set_terrain_move(battle, ctx):
    kind = ctx.effects["terrain"]
    if not arena.set_terrain(battle, kind, ctx.user, cause=ctx.move_id):
        battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason=f"already_{kind}")


@on("on_hit", "effect:weather_heal")
def weather_heal(battle, ctx):
    """Moonlight, Synthesis, Morning Sun: heal by the weather. Full HP is a failure, as for any heal."""
    user = ctx.user
    if user.hp == user.max_hp:
        battle.log_event("fail", mon=user.ref, move=ctx.move_id, reason="full_hp")
        return
    user.heal(arena.heal_amount(user.max_hp, arena.weather_for(battle, user)))


@on("on_hit", "effect:roost")
def roost(battle, ctx):
    """Heal half the max HP, and lose the Flying type until the end of the turn (a pure Flying type is Normal)."""
    user = ctx.user
    if user.hp == user.max_hp:
        battle.log_event("fail", mon=user.ref, move=ctx.move_id, reason="full_hp")
        ctx.failed = True
        return
    user.heal(arena.heal_amount(user.max_hp, None))
    if "flying" in user.types and "roost" not in user.volatiles:
        user.volatiles["roost"] = list(user.types)          # remembered so the end of the turn, or a switch, undoes it
        user.types = [t for t in user.types if t != "flying"] or ["normal"]


WEATHER_SETTERS = {"drizzle": "rain", "drought": "sun", "sandstream": "sand", "snowwarning": "snow"}
TERRAIN_SETTERS = {"electricsurge": "electric", "grassysurge": "grassy", "mistysurge": "misty",
                   "psychicsurge": "psychic"}


def _weather_setter(kind):
    def handler(battle, mon):
        arena.set_weather(battle, kind, mon, cause=mon.ability)      # already on: nothing happens, silently
    return handler


def _terrain_setter(kind):
    def handler(battle, mon):
        arena.set_terrain(battle, kind, mon, cause=mon.ability)
    return handler


for _ab, _kind in WEATHER_SETTERS.items():
    on("on_switch_in", f"ability:{_ab}")(_weather_setter(_kind))
for _ab, _kind in TERRAIN_SETTERS.items():
    on("on_switch_in", f"ability:{_ab}")(_terrain_setter(_kind))


@on("on_hit", "effect:redirect")
def redirect_move(battle, ctx):
    """Follow Me and Rage Powder: this turn the foes' single-target moves come to the user. The value orders them."""
    ctx.user.add_volatile(ctx.effects["redirect"], len(battle.arena.get("moved", ())) + 1)


@on("on_hit", "effect:side_condition")
def side_condition(battle, ctx):
    name = ctx.effects["side_condition"]
    reason = screens.set_condition(battle, ctx.user.side, name, ctx.user, cause=ctx.move_id)
    if reason:
        battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason=reason if reason == "no_snow" else f"already_{name}")


@on("on_hit", "effect:heal")
def heal(battle, ctx):
    t = ctx.current
    n, d = ctx.effects["heal"]
    if t.hp >= t.max_hp:
        battle.log_event("fail", mon=t.ref, move=ctx.move_id, reason="full_hp")
        ctx.failed = True
        return
    t.heal(max(1, t.max_hp * n // d), cause=ctx.move_id)


@on("on_hit", "effect:haze")
def haze(battle, ctx):
    for side in battle.sides:
        for _, m in side.alive_active():
            for stat, stage in m.stages.items():
                if stage:
                    m.boost(stat, -stage, cause="haze")


@on("on_hit", "effect:helping_hand")
def helping_hand(battle, ctx):
    t = ctx.current
    t.add_volatile("helpinghand", t.volatiles.get("helpinghand", 0) + 1)


@on("on_hit", "effect:hazard")
def hazard(battle, ctx):
    """Stealth Rock, Spikes, Toxic Spikes: a layer on the foes' side (038)."""
    name = ctx.effects["hazard"]
    if hazards.lay(battle, 1 - ctx.user.side, name, ctx.user, ctx.move_id):
        battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason="max_layers")


@on("on_hit", "effect:psych_up")
def psych_up(battle, ctx):
    from .situations import copy_crit
    """The user's stages become the target's (042)."""
    user, t = ctx.user, ctx.current
    for stat, stage in t.stages.items():
        if stage != user.stages[stat]:
            user.boost(stat, stage - user.stages[stat], cause="psychup")
    copy_crit(user, t)


@on("on_hit", "effect:ally_switch")
def ally_switch(battle, ctx):
    """The user and its ally trade places; whatever is aimed at a place now meets the other one. Used again on the next
    turn it works 1 time in 3, then 1 in 9, on a count of its own (042)."""
    user = ctx.user
    side = battle.sides[user.side]
    chain = user.volatiles.get("switch_chain", 0)
    battle.rng.aim(user)
    if not battle.rng.chance(100 / 3 ** chain, "protect:allyswitch"):
        battle.log_event("fail", mon=user.ref, move=ctx.move_id, reason="protect_chain")
        user.volatiles["switch_chain"] = 0
        return
    user.volatiles["switch_chain"] = chain + 1
    ally = next((m for _, m in side.alive_active() if m is not user), None)
    if ally is None:
        battle.log_event("fail", mon=user.ref, move=ctx.move_id, reason="no_ally")
        return
    side.active.reverse()
    side.order[0], side.order[1] = side.order[1], side.order[0]
    swapped = battle.arena.get("swapped", [])
    battle.arena["swapped"] = [s for s in swapped if s != user.side] if user.side in swapped else [*swapped, user.side]
    battle.log_event("swap", mon=user.ref, target=ally.ref)
    for m in (ally, user):
        wish.arrive(battle, m)                                # a Healing Wish waiting at the place it now has (051)
