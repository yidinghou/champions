"""Stage 2: a move that fails unless the turn is going a certain way: Helping Hand, once its ally has moved.
(Sucker Punch is decided with its target, in the targets stage: `needs_attack`.)
So are the moves that need something of their user, their target or the field (051): a type to spend, an item, a terrain,
a fainted party member, a Morpeko."""
from .. import arena, forms, items, volatiles


def unmet(ctx):
    """What this move needs and doesn't have, as a fail reason, or None."""
    fx, user = ctx.effects, ctx.user
    if fx.get("spends_type") and fx["spends_type"] not in user.types:
        return "no_type_left"
    if fx.get("needs_item") and not ctx.targets[0].item:
        return "target_has_no_item"
    if fx.get("needs_terrain") and not arena.terrain(ctx.battle):
        return "no_terrain"
    if fx.get("revive") and not any(m.fainted for m in ctx.battle.sides[user.side].team):
        return "nobody_has_fainted"
    if fx.get("aura_wheel") and user.species not in forms.HUNGER:
        return "only_morpeko_can"
    if fx.get("sleep_use") and user.status != "slp":                             # Sleep Talk, Snore
        return "not_asleep"
    if fx.get("needs_berry") and "ateberry" not in user.volatiles:               # 053
        return "no_berry_eaten"
    if fx.get("last_resort") and not volatiles.others_used(user):
        return "other_moves_first"
    if fx.get("no_retreat") and "noretreat" in user.volatiles:
        return "already_noretreat"
    if fx.get("crit_up") and any(v in ctx.targets[0].volatiles for v in volatiles.CRIT_UP):
        return "already_focusenergy"
    if fx.get("power") == "fling" and not items.fling_power(user):                # 053, step 2
        return "nothing_to_throw"
    if (fx.get("power") == "spit_up" or fx.get("swallow")) and not arena.stockpiled(user):
        return "nothing_stockpiled"
    if fx.get("stuff_cheeks") and not (user.item or "").endswith("berry"):
        return "no_berry"
    if fx.get("magnet_rise") and ("smackdown" in user.volatiles or "ingrain" in user.volatiles):
        return "held_down"
    if fx.get("lock_on") and "lockon" in user.volatiles:
        return "already_lockon"
    if fx.get("pollen_puff") and "healblock" in user.volatiles and ctx.targets[0].side == user.side:
        return "heal_block"
    if fx.get("destiny_bond") and user.volatiles.pop("destinybond", None):
        return "already_destinybond"
    return None


def sing_along(ctx):
    """Round: the next Pokémon waiting to use Round, on either side, uses it at once and twice as hard (053)."""
    arena_, choices = ctx.battle.arena, ctx.battle.arena.get("choices", {})
    waiting = next((p for p in arena_.get("queue", ()) if choices.get(tuple(p)) == "round"), None)
    if waiting:
        arena_["after_you"] = arena_["round"] = waiting
        mon = ctx.battle.sides[waiting[0]].team[waiting[1]]
        ctx.battle.log_event("order", mon=mon.ref, move="round")


def check(ctx):
    if ctx.effects.get("helping_hand") and any(t.ref in ctx.battle.arena.get("moved", ()) for t in ctx.targets):
        ctx.battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason="ally_already_moved")
        ctx.stop()
        return
    if ctx.effects.get("power") == "round":
        sing_along(ctx)
    if ctx.effects.get("side_arm"):
        toss = lambda: ctx.battle.rng.chance(50, "shellsidearm")
        ctx.move = {**arena.side_arm(ctx.move, ctx.user, ctx.targets[0], toss), "side_arm": None}
    reason = unmet(ctx)
    if reason:
        ctx.battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason=reason)
        ctx.stop()
    elif ctx.effects.get("power") == "fling":
        ctx.flung = ctx.user.item                                # gone whether it lands or not (053)
