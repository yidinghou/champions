"""Abilities that react to a hit, an entry or the end of the turn: Trace, Thermal Exchange, Spicy Spray."""
from .. import volatiles
from ..game_hooks import copyable
from ..hooks import on
from ..stages import change_stat
from ..status import try_set_status


@on("on_damaging_hit", "ability:thermalexchange")
def thermal_exchange(battle, ctx):
    if ctx.move["type"] == "Fire":
        change_stat(battle, ctx.current, "atk", 1, source=ctx.current, cause="self")


@on("on_damaging_hit", "ability:watercompaction")
def water_compaction(battle, ctx):
    if ctx.move["type"] == "Water" and not ctx.current.fainted:
        change_stat(battle, ctx.current, "def", 2, source=ctx.current, cause="self")


@on("on_damaging_hit", "ability:roughskin")
def rough_skin(battle, ctx):
    if "contact" in ctx.move["flags"] and not ctx.user.fainted and ctx.user.ability != "magicguard":
        ctx.user.take(max(1, ctx.user.max_hp // 8), cause="roughskin")


@on("on_damaging_hit", "ability:spicyspray")
def spicy_spray(battle, ctx):
    if not ctx.user.fainted:
        try_set_status(battle, ctx.user, "brn", ctx.current, ctx.move_id, announce=False)


@on("on_switch_in", "ability:trace")
def trace(battle, mon):
    """Copy a random foe's ability (not Trace itself), and start it as if it had just entered."""
    from ..game import send_in_ability
    foes = [(slot, f) for slot, f in battle.sides[1 - mon.side].alive_active() if copyable(f.ability)]
    if not foes:
        return
    ask = getattr(battle.rng, "traced", None)               # a watched game: I saw whose it was (043)
    foe = ask(mon, foes) if ask and len(foes) > 1 else battle.rng.choice([f for _, f in foes], "trace")
    mon.borrow_ability(foe.ability)
    battle.log_event("ability", mon=mon.ref, ability=mon.ability, copied_from=foe.ref)
    send_in_ability(battle, mon)


@on("on_damaging_hit", "ability:justified")
def justified(battle, ctx):
    if ctx.move["type"] == "Dark" and not ctx.current.fainted:
        change_stat(battle, ctx.current, "atk", 1, source=ctx.current, cause="self")


@on("on_damaging_hit", "ability:stamina")
def stamina(battle, ctx):
    if not ctx.current.fainted:
        change_stat(battle, ctx.current, "def", 1, source=ctx.current, cause="self")


@on("on_damaging_hit", "ability:weakarmor")
def weak_armor(battle, ctx):
    if ctx.move["category"] == "Physical" and not ctx.current.fainted:
        change_stat(battle, ctx.current, "def", -1, source=ctx.current, cause="self")
        change_stat(battle, ctx.current, "spe", 2, source=ctx.current, cause="self")


@on("on_damaging_hit", "ability:flamebody")
def flame_body(battle, ctx):
    if "contact" in ctx.move["flags"] and not ctx.user.fainted:
        battle.rng.aim(ctx.current, ctx.user)
        if battle.rng.chance(30, "flamebody"):
            try_set_status(battle, ctx.user, "brn", ctx.current, ctx.move_id, announce=False)
        battle.rng.aim(ctx.user, ctx.current)


@on("on_damaging_hit", "ability:cursedbody")
def cursed_body(battle, ctx):
    """30%, for each hit, to disable the move that hit it, contact or not, even if it fainted (051)."""
    user = ctx.user
    if user.fainted or "disable" in user.volatiles:
        return
    battle.rng.aim(ctx.current, user)
    if battle.rng.chance(30, "cursedbody") and user.pp.get(ctx.move_id, 0):      # no PP left: nothing to disable
        user.add_volatile("disable", {"move": ctx.move_id, "turns": volatiles.DISABLE_TURNS})
    battle.rng.aim(user, ctx.current)
