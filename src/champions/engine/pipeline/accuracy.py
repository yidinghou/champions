"""Stage 5: accuracy roll. accuracy True always hits.

Final accuracy = move accuracy x stage multiplier, where the stage is the user's accuracy stage minus
the target's evasion stage (clamped to -6..+6): (3+s)/3 for s >= 0, 3/(3-s) below.
"""
from ...calc.abilities import breaks
from ...calc.field import modify, using
from ...calc.items import chain
from .. import arena, decisions


def multiplier(stage):
    return (3 + stage) / 3 if stage >= 0 else 3 / (3 - stage)


EVASION_WEATHER = {"sand": "sandveil", "snow": "snowcloak"}   # x0.8 accuracy (3277/4096) against the holder


def final_accuracy(user, target, base, weather=None, target_moved=False, ignore_eva=False):
    """Stage-adjusted accuracy, then the chained modifiers: Sand Veil/Snow Cloak (x0.8), Wide Lens (x1.1),
    Zoom Lens (x1.2, if the target already moved), Bright Powder on the target (x0.9)."""
    acc_stage = 0 if getattr(target, "ability", None) == "unaware" and not breaks(user, target) else user.stages["acc"]
    ignore_eva = ignore_eva or getattr(user, "ability", None) == "unaware"
    s = max(-6, min(6, acc_stage - (0 if ignore_eva else target.stages["eva"])))
    acc = int(base * multiplier(s))
    mod = 4096
    if "gravity" in getattr(target, "volatiles", ()):
        mod = chain(mod, 6840)                               # Gravity: x5/3 (053)
    if weather and EVASION_WEATHER.get(weather) == target.ability and not breaks(user, target):
        mod = chain(mod, 3277)
    if using(user) == "widelens":
        mod = chain(mod, 4505)
    if using(user) == "zoomlens" and target_moved:
        mod = chain(mod, 4915)
    if using(target) == "brightpowder":
        mod = chain(mod, 3686)
    return modify(acc, mod) if mod != 4096 else acc


def move_accuracy(ctx):
    """The move's accuracy now: True (or None) never misses."""
    acc = ctx.move["accuracy"]
    override = arena.accuracy_override(ctx.battle, ctx.effects, ctx.user, ctx.move["type"])
    return override if override is not None else acc


def lands(ctx, t, acc):
    """One accuracy roll against `t`: the accuracy stage's, and each later hit's of a move that rolls per hit (034)."""
    if t is ctx.user or "noguard" in (ctx.user.ability, t.ability) or "glaiverush" in t.volatiles or decisions.took_aim(ctx.user, t):
        return True
    if "minimize" in t.volatiles and "minimize" in ctx.move["flags"]:
        return True                                          # 053
    if ctx.move.get("fixed") == "ohko":
        return ctx.battle.rng.chance(acc, f"accuracy:{ctx.move_id}")      # no stage, item or field counts for Fissure and the like
    return ctx.battle.rng.chance(final_accuracy(ctx.user, t, acc, arena.weather(ctx.battle), t.ref in ctx.battle.arena.get("moved", ()),
                                                ctx.move.get("ignore_stages", False)), f"accuracy:{ctx.move_id}")


def check(ctx):
    acc = move_accuracy(ctx)
    if acc is True or acc is None:
        return
    kept = []
    for t in ctx.targets:
        ctx.battle.rng.aim(ctx.user, t)
        if lands(ctx, t, acc):
            kept.append(t)
        else:
            ctx.battle.log_event("missed", mon=t.ref, move=ctx.move_id)
    ctx.targets = kept
