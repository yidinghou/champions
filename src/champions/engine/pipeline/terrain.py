"""Stage 3b: a priority move aimed at a foe is stopped by Psychic Terrain (a grounded foe), or by Armor Tail or
Queenly Majesty on the target's side (arena.priority_block)."""
from .. import arena


def check(ctx):
    kept = []
    for t in ctx.targets:
        reason = arena.priority_block(ctx.battle, ctx.user, t, ctx.move["priority"], ctx.pranked)
        if reason:
            ctx.battle.log_event("blocked", mon=t.ref, move=ctx.move_id, reason=reason)
        else:
            kept.append(t)
    ctx.targets = kept
