"""Stage 2: a move that fails unless the turn is going a certain way: Helping Hand, once its ally has moved.
(Sucker Punch is decided with its target, in the targets stage: `needs_attack`.)"""


def check(ctx):
    if ctx.effects.get("helping_hand") and any(t.ref in ctx.battle.arena.get("moved", ()) for t in ctx.targets):
        ctx.battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason="ally_already_moved")
        ctx.stop()
