"""Stage 1: can the user act at all? Sleep and freeze, then flinch, then Disable/Taunt/confusion."""
from .. import decisions, status, volatiles


def _stop(ctx, reason):
    ctx.battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason=reason)
    ctx.stop()
    return False


def check(ctx):
    user = ctx.user
    told = getattr(ctx.battle.rng, "able", None)             # a real game answers this itself (spec 023)
    talks = told is not None and user.status == "slp" and ctx.move.get("sleep_use")
    if talks:
        user.status_turns = max(1, user.status_turns - 1)    # a real game shows it asleep: what it uses says it still is (053)
    hindered = told is not None and not talks and (user.status in status.HINDERS or "confusion" in user.volatiles or "attract" in user.volatiles)
    if hindered:
        able = told(user, status.likely_able(user))
        reason = status.told_move(ctx.battle, user, able) or (None if able else volatiles.stuck(ctx.battle, user))
    else:
        reason = None if talks else status.before_move(ctx.battle, user, ctx.move)
    if reason:
        return _stop(ctx, reason)
    if "flinch" in user.volatiles and user.facts.get("focus") != "punch":
        return _stop(ctx, "flinch")
    if decisions.imprisoned(ctx.battle, user, ctx.move_id):
        return _stop(ctx, "imprison")                       # a foe's Imprison (037)
    reason = volatiles.before_move(ctx.battle, user, ctx.move_id, ctx.move, confusion=not hindered)
    if reason:
        return _stop(ctx, reason)
    if decisions.fails_not_first_turn(user, ctx.move_id):
        return _stop(ctx, "first_turn_only")
    if ctx.effects.get("focus") == "punch" and user.facts.get("focus") and user.facts.get("struck"):
        return _stop(ctx, "lost_focus")                     # 053
    if told is None and not decisions.locked_move(user) and user.pp.get(ctx.move_id, 1) <= 0:
        return _stop(ctx, "no_pp")                          # a Spite took the last of it this turn
    return True
