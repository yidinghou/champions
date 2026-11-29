"""Stage 2: turn the move's target type plus the board into the list of mons it hits.

`decisions.targets` decides; this stage logs a redirect, or that there was no target.
Supported target kinds: normal, any, self, all, allyTeam, allAdjacentFoes, allAdjacent, adjacentAlly.
Anything else raises Unsupported. Adjacency is simplified: every slot is adjacent to every other.
"""
from .. import decisions, redirect

SPREAD = set(decisions.SPREAD)


def resolve(ctx):
    b, user = ctx.battle, ctx.user
    found = decisions.targets(b, user, ctx.chosen, ctx.move)
    if found.cause:
        redirect.log_redirect(b, found.mons[0], found.drawn_from, ctx.move_id, found.cause)
    ctx.targets = found.mons
    if not ctx.targets:
        b.log_event("fail", mon=user.ref, move=ctx.move_id, reason="no_target")
        return ctx.stop()
    ctx.spread = ctx.move["target"] in SPREAD and len(ctx.targets) > 1
