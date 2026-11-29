"""Stage 3d: an ability that eats the move's type (Volt Absorb, Lightning Rod...) stops it, and boosts or heals."""
from .. import decisions, redirect


def check(ctx):
    kept = []
    for t in ctx.targets:
        effect = decisions.absorbed_by(ctx.user, ctx.move, t)
        if effect:
            redirect.absorb(ctx.battle, t, ctx.move_id, effect)
        else:
            kept.append(t)
    ctx.targets = kept
