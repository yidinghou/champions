"""Recoil and drain, from the damage actually dealt (capped by the target's remaining HP)."""
from ...calc.field import using
from ..hooks import on


def _dealt(ctx):
    return ctx.dealt_total()          # damage taken by a Substitute counts too


@on("on_after_all_hits", "effect:recoil")
def recoil(battle, ctx):
    total = _dealt(ctx)
    if total <= 0 or ctx.user.fainted:
        return
    if ctx.user.ability in ("rockhead", "magicguard"):
        return                                    # no recoil at all
    n, d = ctx.effects["recoil"]
    amount = max(1, (total * n * 2 + d) // (2 * d))        # the game rounds (Math.round), at least 1
    battle.log_event("recoil", mon=ctx.user.ref, amount=amount)
    ctx.user.take(amount, cause="recoil")


@on("on_after_all_hits", "effect:drain")
def drain(battle, ctx):
    total = _dealt(ctx)
    if total <= 0 or ctx.user.fainted:
        return                                    # a Destiny Bond or Rough Skin took it first (053)
    n, d = ctx.effects["drain"]
    amount = max(1, total * n // d)
    if using(ctx.user) == "bigroot":
        amount = amount * 5324 // 4096           # x1.3
    ctx.user.heal(amount, cause="drain")
