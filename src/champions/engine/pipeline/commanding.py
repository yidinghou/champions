"""Stage 1b: a Tatsugiri inside its Dondozo (036) can't be touched. Every move aimed at it misses, spread moves and an
ally's included; Helping Hand alone gets through. Showdown checks it first of all a target's checks
(hitStepInvulnerabilityEvent)."""
from .. import decisions


def check(ctx):
    kept = []
    for t in ctx.targets:
        if decisions.inside_commander(ctx.user, ctx.move_id, t):
            ctx.battle.log_event("missed", mon=t.ref, move=ctx.move_id, reason="commanding")
        else:
            kept.append(t)
    ctx.targets = kept
