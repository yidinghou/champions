"""Stage 4: type immunity, and what else makes a target immune. Status moves skip it unless the move says
`type_immunity` (Thunder Wave)."""
from .. import decisions


def check(ctx):
    if ctx.pranked:                                   # a Prankster-boosted status move does nothing to a Dark foe
        kept = []
        for t in ctx.targets:
            if t.side != ctx.user.side and "dark" in t.types:
                ctx.battle.log_event("immune", mon=t.ref, move=ctx.move_id, ability="prankster")
            else:
                kept.append(t)
        ctx.targets = kept
    kept = []
    for t in ctx.targets:
        why = decisions.immunity(ctx.user, ctx.move, t, ctx.effects)
        if why:
            ability = {"ability": t.ability} if why in ("goodasgold", "soundproof", "overcoat", "bulletproof", "telepathy", "sturdy") else {}
            ctx.battle.log_event("immune", mon=t.ref, move=ctx.move_id, **ability)
        else:
            kept.append(t)
    ctx.targets = kept
