"""Instruct, Transform and Struggle (053, step 3). Showdown's rules; the rest of the step is in locked.py, future.py and calls.py."""
from .. import calls, forms
from ..hooks import on
from .signature import _fail


@on("on_hit", "effect:instruct")
def instruct(battle, ctx):
    t = ctx.current
    reason = calls.cannot_repeat(t)
    if reason:
        return _fail(battle, ctx, reason)
    battle.arena["instructed"] = [t.side, t.idx]
    battle.log_event("order", mon=t.ref, move=ctx.move_id)


@on("on_hit", "effect:transform")
def transform(battle, ctx):
    if not forms.become(battle, ctx.user, ctx.current, move=ctx.move_id):
        _fail(battle, ctx, "cannot_transform")


@on("on_after_all_hits", "effect:struggle")
def struggle(battle, ctx):
    """A quarter of its user's max HP, which nothing prevents."""
    if any(ctx.hit_count.values()) and not ctx.user.fainted:
        ctx.user.take(max(1, (ctx.user.max_hp + 2) // 4), cause="struggle")
