"""Stage 1b: out of reach. A Tatsugiri inside its Dondozo (036) can't be touched: every move aimed at it misses, spread
moves and an ally's included, Helping Hand alone gets through. A Pokémon that vanished with Phantom Force (037) is the
same, No Guard aside. Showdown checks it first of all a target's checks (hitStepInvulnerabilityEvent)."""
from .. import decisions


def check(ctx):
    kept = []
    for t in ctx.targets:
        why = decisions.out_of_reach(ctx.user, ctx.move_id, t)
        if why:
            ctx.battle.log_event("missed", mon=t.ref, move=ctx.move_id, reason=why)
        else:
            kept.append(t)
    ctx.targets = kept
