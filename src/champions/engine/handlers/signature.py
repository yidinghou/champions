"""Moves one Pokémon is built on, and others with a rule of their own (051, step 4). Showdown's rules, with Champions' numbers."""
from .. import forms, hazards, items, volatiles
from ..actions import Switch
from ..hooks import on
from ..stages import change_stat

# abilities Doodle can't give, and abilities it can't replace (Showdown's failroleplay and cantsuppress flags)
NOT_GIVEN = frozenset((
    "asoneglastrier", "asonespectrier", "battlebond", "comatose", "commander", "disguise", "embodyaspectcornerstone",
    "embodyaspecthearthflame", "embodyaspectteal", "embodyaspectwellspring", "flowergift", "forecast", "hungerswitch", "iceface",
    "illusion", "imposter", "multitype", "neutralizinggas", "poisonpuppeteer", "powerconstruct", "powerofalchemy",
    "protosynthesis", "quarkdrive", "receiver", "rkssystem", "schooling", "shieldsdown", "stancechange", "teraformzero",
    "terashell", "terashift", "trace", "wonderguard", "zenmode", "zerotohero"))
NOT_REPLACED = frozenset((
    "asoneglastrier", "asonespectrier", "battlebond", "comatose", "disguise", "gulpmissile", "iceface", "multitype",
    "powerconstruct", "rkssystem", "schooling", "shieldsdown", "stancechange", "terashift", "zenmode", "zerotohero"))


def _fail(battle, ctx, reason):
    battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason=reason)
    ctx.failed = True


def _landed(ctx):
    """It hit something, a Substitute too, and its user still stands."""
    return bool(ctx.damage or ctx.sub_damage) and not ctx.user.fainted


@on("on_after_all_hits", "effect:open_guard")
def open_guard(battle, ctx):
    """Glaive Rush: until its user's next move, everything aimed at it lands and does double damage."""
    if _landed(ctx):
        ctx.user.add_volatile("glaiverush")


@on("on_after_all_hits", "effect:spends_type")
def spends_type(battle, ctx):
    """Double Shock, Burn Up: once it hit, its user has lost that type."""
    if _landed(ctx):
        ctx.user.retype([t for t in ctx.user.types if t != ctx.effects["spends_type"]])


@on("on_after_all_hits", "effect:half_recoil")
def half_recoil(battle, ctx):
    """Steel Beam: half its user's max HP, rounded up. Rock Head doesn't help, Magic Guard does."""
    if ctx.dealt_total() > 0 and not ctx.user.fainted and ctx.user.ability != "magicguard":
        ctx.user.take((ctx.user.max_hp + 1) // 2, cause=ctx.move_id)


@on("on_after_all_hits", "effect:lays")
def lays(battle, ctx):
    """Stone Axe, Ceaseless Edge: once it hit, a layer on the foes' side."""
    if (any(ctx.damage.values()) or any(ctx.sub_damage.values())) and not ctx.user.fainted:
        hazards.lay(battle, 1 - ctx.user.side, ctx.effects["lays"], ctx.user, ctx.move_id)


@on("on_hit", "effect:shackles")
def shackles(battle, ctx):
    """Spirit Shackle: the target can't leave while the user stays. Ghost types can."""
    if "ghost" not in ctx.current.types:
        volatiles.trap(battle, ctx.current, ctx.user, ctx.move_id, None, False)


@on("on_hit", "effect:pays_hp")
def pays_hp(battle, ctx):
    """Clangorous Soul, Belly Drum: HP for stages. It fails without HP to spare, or if none of them can rise."""
    user, (n, d) = ctx.user, ctx.effects["pays_hp"]["part"]
    boost, cost = ctx.effects["pays_hp"]["boost"], user.max_hp * n // d
    if user.hp <= cost:
        return _fail(battle, ctx, "too_weak")
    if all(user.stages[s] <= -6 if user.ability == "contrary" else user.stages[s] >= 6 for s in boost):
        return _fail(battle, ctx, "stats_maxed")
    user.take(cost, cause=ctx.move_id)
    for stat, by in boost.items():
        change_stat(battle, user, stat, by, source=user, cause="self")


@on("on_hit", "effect:speed_swap")
def speed_swap(battle, ctx):
    """The two trade their Speed, not its stages, until they leave."""
    user, t = ctx.user, ctx.current
    mine, theirs = user.stats["spe"], t.stats["spe"]
    for mon, got in ((user, theirs), (t, mine)):
        mon.volatiles.setdefault("speedswap", mon.stats["spe"])
        mon.stats["spe"] = got
    battle.log_event("speedswap", mon=user.ref, target=t.ref, got=theirs, gave=mine)


@on("on_hit", "effect:soak")
def soak(battle, ctx):
    if ctx.current.types == ["water"]:
        return _fail(battle, ctx, "already_water")
    ctx.current.retype(["water"])


@on("on_hit", "effect:eat_berry")
def eat_berry(battle, ctx):
    """Bug Bite, Pluck: the user eats the target's berry, even one it has just knocked out."""
    t = ctx.current
    if not ctx.user.fainted and t.item and t.item.endswith("berry"):
        items.bite(battle, ctx.user, items.take(battle, t, "bitten", by=ctx.user.ref))


def _yet_to_move(battle, mon):
    return (mon.side, mon.idx) in battle.arena.get("choices", {}) and mon.ref not in battle.arena.get("moved", ())


@on("on_hit", "effect:moves_next")
def moves_next(battle, ctx):
    """After You: the target moves next. Quash: last. Either fails if it has moved, or in a single battle."""
    t, place = ctx.current, [ctx.current.side, ctx.current.idx]
    if battle.format != "doubles" or not _yet_to_move(battle, t):
        return _fail(battle, ctx, "target_already_moved")
    quashed = [p for p in battle.arena.get("quashed", []) if p != place]
    if ctx.effects["moves_next"]:
        battle.arena["after_you"] = place
    else:
        quashed.append(place)
        if battle.arena.get("after_you") == place:
            battle.arena.pop("after_you")
    battle.arena["quashed"] = quashed
    battle.log_event("order", mon=t.ref, move=ctx.move_id)


@on("on_hit", "effect:doodle")
def doodle(battle, ctx):
    """The user and its ally take the target's ability, which starts."""
    from ..game import send_in_ability
    ability, done = ctx.current.ability, False
    if ability not in NOT_GIVEN:
        for _, mon in battle.sides[ctx.user.side].alive_active():
            if mon.ability != ability and mon.ability not in NOT_REPLACED:
                mon.borrow_ability(ability)
                battle.log_event("ability", mon=mon.ref, ability=ability, copied_from=ctx.current.ref, move=ctx.move_id)
                send_in_ability(battle, mon)
                done = True
    if not done:
        _fail(battle, ctx, "cannot_copy")


@on("on_hit", "effect:revive")
def revive(battle, ctx):
    """Revival Blessing: one of the user's party that fainted is back with half its HP and no status. If its place on the
    field is still its own it stands there again at once, with no move this turn; an empty place is filled at the end of the turn."""
    from ..game import come_in
    side, user = battle.sides[ctx.user.side], ctx.user
    down = [i for i, m in enumerate(side.team) if m.fainted]
    to = ctx.pivot_to if ctx.pivot_to in down else down[0]
    mon = side.team[to]
    forms.leave(mon)
    mon.clear_on_switch()
    mon.status, mon.status_turns, mon.fell, mon.hp = None, 0, 0, max(1, mon.max_hp // 2)
    battle.log_event("revive", mon=mon.ref, by=user.ref, hp=f"{mon.hp}/{mon.max_hp}")
    battle.arena.get("choices", {}).pop((mon.side, to), None)
    for slot, idx in enumerate(side.active):
        if idx is None:
            side.active[slot] = side.order[slot]          # the one that fell there last
    if to in side.active:
        come_in(battle, Switch(user.side, side.active.index(to), to), cause=ctx.move_id)
