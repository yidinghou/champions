"""Abilities that block or flip foe-caused stat drops. Self-caused drops (Close Combat) are ignored."""
from ..hooks import on


def _block_foe_drop(stats=None):
    def handler(battle, ctx):
        if ctx.foe_caused and ctx.n < 0 and (stats is None or ctx.stat in stats):
            ctx.blocked = True
    return handler


for _ab in ("clearbody", "whitesmoke"):
    on("on_try_boost", f"ability:{_ab}")(_block_foe_drop())
on("on_try_boost", "ability:hypercutter")(_block_foe_drop({"atk"}))
on("on_try_boost", "ability:illuminate")(_block_foe_drop({"acc"}))       # 037


@on("on_try_boost", "ability:mirrorarmor")
def mirror_armor(battle, ctx):
    """A drop another Pokémon would cause goes to that Pokémon instead. Not a drop the holder causes itself, one that
    Mirror Armor already sent back, or one on a stat already at -6 (that drop just fails)."""
    if ctx.foe_caused and ctx.n < 0 and ctx.cause != "mirrorarmor" and ctx.source is not None \
            and ctx.source is not ctx.mon and ctx.mon.stages[ctx.stat] > -6:
        ctx.bounce_to = ctx.source
        ctx.blocked = True


@on("on_try_boost", "ability:guarddog")
def guard_dog(battle, ctx):
    """Guard Dog turns Intimidate's drop into a +1 Attack boost."""
    if ctx.cause == "intimidate":
        ctx.n = 1
