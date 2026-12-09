"""Guaranteed self stat drops (Close Combat, Make It Rain). Run once after the hit loop, and only
if some target was actually hit: an immune, missed or protected target never reaches the hit loop."""
from .. import commander
from ..hooks import on
from ..stages import change_stat


@on("on_after_all_hits", "effect:self_drop")
def self_drop(battle, ctx):
    if not ctx.damage:
        return
    for stat, n in ctx.effects["self_drop"].items():
        change_stat(battle, ctx.user, stat, n, cause="self")


@on("on_after_all_hits", "effect:order_up")
def order_up(battle, ctx):
    """Order Up (036): once it hit, +1 to the stat the form of the Tatsugiri inside the user gives, if one is."""
    stat = commander.order_up_stat(battle, ctx.user)
    if stat and (ctx.damage or ctx.sub_damage) and not ctx.user.fainted:
        change_stat(battle, ctx.user, stat, 1, source=ctx.user, cause="self")
