"""Stage 2: a move that fails unless the turn is going a certain way: Helping Hand, once its ally has moved.
(Sucker Punch is decided with its target, in the targets stage: `needs_attack`.)
So are the moves that need something of their user, their target or the field (051): a type to spend, an item, a terrain,
a fainted party member, a Morpeko."""
from .. import arena, forms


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
    return None


def check(ctx):
    if ctx.effects.get("helping_hand") and any(t.ref in ctx.battle.arena.get("moved", ()) for t in ctx.targets):
        ctx.battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason="ally_already_moved")
        ctx.stop()
        return
    reason = unmet(ctx)
    if reason:
        ctx.battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason=reason)
        ctx.stop()
