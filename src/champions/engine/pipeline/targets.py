"""Stage 2: turn the move's target type plus the board into the list of mons it hits.

`decisions.targets` decides; this stage logs a redirect, or that there was no target.
Supported target kinds: normal, any, self, all, allyTeam, allAdjacentFoes, allAdjacent, adjacentAlly, allies, adjacentAllyOrSelf, randomNormal, scripted.
Anything else raises Unsupported. Adjacency is simplified: every slot is adjacent to every other.
"""
from .. import decisions, redirect

SPREAD = set(decisions.SPREAD)


def at_random(ctx):
    """Nobody aimed this move (Outrage, or one that Sleep Talk, Copycat or Instruct uses): it goes at a foe at random (053). A
    real game's record may have said which."""
    if ctx.chosen is None and ctx.move["target"] in decisions.ONE_TARGET:
        slots = [slot for slot, _ in ctx.battle.sides[1 - ctx.user.side].alive_active()]
        if slots:
            ctx.chosen = (1 - ctx.user.side, slots[0] if len(slots) == 1 else ctx.battle.rng.choice(slots, "random_target"))


def resolve(ctx):
    b, user = ctx.battle, ctx.user
    if ctx.move["target"] == "randomNormal":
        at_random(ctx)
    found = decisions.targets(b, user, ctx.chosen, ctx.move)
    if found.cause:
        redirect.log_redirect(b, found.mons[0], found.drawn_from, ctx.move_id, found.cause)
    ctx.targets = found.mons
    if ctx.effects.get("smart_target") and len(ctx.targets) == 1:
        partner = decisions.smart_partner(b, user, ctx.targets[0])
        if partner is not None:
            ctx.targets, ctx.smart = [ctx.targets[0], partner], True     # Dragon Darts: one hit at each (037)
    if not ctx.targets:
        b.log_event("fail", mon=user.ref, move=ctx.move_id, reason="not_hit_this_turn" if ctx.move["target"] == "scripted" else "no_target")
        return ctx.stop()
    ctx.spread = ctx.move["target"] in SPREAD and len(ctx.targets) > 1
    if ctx.effects.get("needs_attack") or ctx.effects.get("needs_priority"):
        ready = decisions.about_to_strike_first if ctx.effects.get("needs_priority") else decisions.about_to_attack
        works = ready(b, ctx.targets[0])
        ask = getattr(b.rng, "ask", None)                       # a real game says whether it worked (spec 023)
        if ask:
            works = ask(f"works|{user.ref}", "It worked?", works, user.ref)
        if not works:
            b.log_event("fail", mon=user.ref, move=ctx.move_id, reason="target_not_attacking")
            ctx.stop()
