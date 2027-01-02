"""Stat stages, critical hits, raw stats and HP moved about: the handlers of 053, step 1. Showdown's rules, with Champions'
numbers. Power by the situation is in `arena`, fixed damage in the calc, and who a Counter hits in `decisions`."""
from ..hooks import on
from ..stages import change_stat
from ..state import STAT_KEYS
from ..volatiles import CRIT_UP
from .signature import _fail

CHARGED_STATS = ("def", "spd")


def copy_crit(mon, source):
    """Psych Up and Costar take Focus Energy and Dragon Cheer along with the stages."""
    for name in CRIT_UP:
        mon.remove_volatile(name)
        if name in source.volatiles:
            mon.add_volatile(name, source.volatiles[name])


@on("on_hit", "effect:curse")
def curse(battle, ctx):
    """From a Ghost: half its max HP, and the target loses a quarter of its own each turn. From anyone else: slower, stronger."""
    user, t = ctx.user, ctx.current
    if ctx.move["target"] == "self":
        changed = [change_stat(battle, user, stat, n, source=user, cause="self") for stat, n in (("spe", -1), ("atk", 1), ("def", 1))]
        return None if any(changed) else _fail(battle, ctx, "stats_maxed")
    if "curse" in t.volatiles:
        return _fail(battle, ctx, "already_curse")
    user.take(max(1, user.max_hp // 2), cause="curse_cost")
    t.add_volatile("curse")


@on("on_hit", "effect:clear_stages")
def clear_stages(battle, ctx):
    """Clear Smog."""
    for stat, stage in ctx.current.stages.items() if not ctx.current.fainted else ():
        if stage:
            ctx.current.boost(stat, -stage, cause="clearsmog")


@on("on_hit", "effect:invert_stages")
def invert_stages(battle, ctx):
    """Topsy-Turvy. It fails on a target with no stage changed."""
    changed = [(stat, stage) for stat, stage in ctx.current.stages.items() if stage]
    for stat, stage in changed:
        ctx.current.boost(stat, -2 * stage, cause="topsyturvy")
    if not changed:
        _fail(battle, ctx, "no_stages")


@on("on_hit", "effect:swap_stages")
def swap_stages(battle, ctx):
    """Power Swap, Guard Swap: the two trade those stages."""
    user, t = ctx.user, ctx.current
    for stat in ctx.effects["swap_stages"]:
        gap = t.stages[stat] - user.stages[stat]
        if gap:
            user.boost(stat, gap, cause=ctx.move_id)
            t.boost(stat, -gap, cause=ctx.move_id)


@on("on_hit", "effect:split_stats")
def split_stats(battle, ctx):
    """Power Split, Guard Split: both now have the average of those stats, stages aside."""
    user, t = ctx.user, ctx.current
    new = {stat: (user.stats[stat] + t.stats[stat]) // 2 for stat in ctx.effects["split_stats"]}
    for mon in (user, t):
        _restat(battle, mon, ctx.move_id, new)


@on("on_hit", "effect:power_trick")
def power_trick(battle, ctx):
    user = ctx.user
    _restat(battle, user, ctx.move_id, {"atk": user.stats["def"], "def": user.stats["atk"]})


def _restat(battle, mon, move_id, new):
    mon.restat(new)
    battle.log_event("restat", mon=mon.ref, move=move_id, stats=",".join(f"{k}:{v}" for k, v in new.items()))


@on("on_hit", "effect:crit_up")
def crit_up(battle, ctx):
    """Focus Energy: two crit stages. Dragon Cheer: one, or two for a Dragon."""
    two = ctx.move_id == "focusenergy" or "dragon" in ctx.current.types
    ctx.current.add_volatile(ctx.move_id, 2 if two else 1)


@on("on_hit", "effect:random_boost")
def random_boost(battle, ctx):
    """Acupressure: two stages of one stat not yet at +6, accuracy and evasion too."""
    t = ctx.current
    open_ = [stat for stat in STAT_KEYS if t.stages[stat] < 6]
    if not open_:
        return _fail(battle, ctx, "stats_maxed")
    change_stat(battle, t, battle.rng.choice(open_, "acupressure"), 2, source=ctx.user, cause="self")


@on("on_hit", "effect:no_retreat")
def no_retreat(battle, ctx):
    ctx.user.add_volatile("noretreat")


@on("on_hit", "effect:minimize")
def minimize(battle, ctx):
    if "minimize" not in ctx.user.volatiles:
        ctx.user.add_volatile("minimize")


@on("on_hit", "effect:octolock")
def octolock(battle, ctx):
    """The target can't leave, and loses Defense and Sp. Def each turn, while the user stays."""
    if "octolock" in ctx.current.volatiles:
        return _fail(battle, ctx, "already_octolock")
    ctx.current.add_volatile("octolock", {"by": ctx.user.ref, "turns": None, "dmg": False})


@on("on_hit", "effect:magnetic_flux")
def magnetic_flux(battle, ctx):
    """Defense and Sp. Def for whoever on the user's side has Plus or Minus."""
    from ...calc.abilities import CHARGED
    changed = [change_stat(battle, m, stat, 1, source=ctx.user, cause="self")
               for _, m in battle.sides[ctx.user.side].alive_active() if m.ability in CHARGED for stat in CHARGED_STATS]
    if not any(changed):
        _fail(battle, ctx, "nobody_to_charge" if not changed else "stats_maxed")


@on("on_hit", "effect:pain_split")
def pain_split(battle, ctx):
    """Both end on the average of their HP, each up to its own max. HP set so is neither damage nor healing."""
    user, t = ctx.user, ctx.current
    half = (user.hp + t.hp) // 2 or 1
    for mon in (t, user):
        if mon.hp > half:
            mon.take(mon.hp - half, cause="painsplit")
        else:
            mon.heal(half - mon.hp, cause="painsplit")


@on("on_after_all_hits", "effect:ko_boost")
def ko_boost(battle, ctx):
    """Fell Stinger: three stages of Attack if the hit knocked its target out."""
    if not ctx.user.fainted and any(t.fainted and ctx.damage.get(t.ref) for t in ctx.targets):
        for stat, n in ctx.effects["ko_boost"].items():
            change_stat(battle, ctx.user, stat, n, source=ctx.user, cause="self")


@on("on_switch_in", "ability:cloudnine")
def cloud_nine(battle, mon):
    battle.log_event("ability", mon=mon.ref, ability="cloudnine")
