"""Moves about held items (053, step 2): thieves, Fling, Recycle and the ones that make berries be eaten. Showdown's rules."""
from .. import decisions, items
from ..hooks import on
from ..stages import change_stat
from ..status import try_set_status
from .signature import _fail


def _berry(mon):
    return bool(mon.item) and mon.item.endswith("berry")


@on("on_after_all_hits", "effect:steals")
def steals(battle, ctx):
    """Thief, Covet: an item for a user that holds none, even from a target the hit knocked out. Not through a Substitute."""
    user = ctx.user
    for t in ctx.targets:
        if user.fainted or user.item or not ctx.damage.get(t.ref):
            return
        if items.can_lose(t) and items.can_get(user, t.item):
            user.item = items.take(battle, t, "thief", by=user.ref)
            battle.log_event("item", mon=user.ref, item=user.item, cause="thief_got", by=t.ref)


def throw(ctx):
    """Fling's item has left its user's hand, whatever became of the move. Returns it."""
    item, user, ctx.flung = ctx.flung, ctx.user, None
    user.item = None
    user.volatiles.pop("choicelock", None)
    ctx.battle.log_event("item", mon=user.ref, item=item, cause="flung")
    items.left_empty(user)
    items.remember(user, item)
    return item


@on("on_hit", "effect:flings")
def flings(battle, ctx):
    """Whoever it hits eats a berry, and has what some other items do done to it."""
    item, t = throw(ctx), ctx.current
    if t.fainted:
        return
    if item.endswith("berry"):
        items.bite(battle, t, item)
    elif item in items.FLING_STATUS:
        try_set_status(battle, t, items.FLING_STATUS[item], ctx.user, ctx.move_id, announce=False)
    elif item == "kingsrock":
        if t.ref not in battle.arena.get("moved", ()) and t.ability != "innerfocus":
            t.add_volatile("flinch")
    elif item == "mentalherb":
        for name in items.MENTAL_HERB_CURES:
            t.remove_volatile(name)
    elif item == "whiteherb":
        for stat, stage in t.stages.items():
            if stage < 0:
                t.stages[stat] = 0


@on("on_hit", "effect:recycle")
def recycle(battle, ctx):
    """The last item it used is in its hands again. Not one that was knocked off or stolen."""
    user = ctx.user
    if user.item or "lastitem" not in user.volatiles:
        return _fail(battle, ctx, "nothing_to_recycle")
    user.item = user.volatiles.pop("lastitem")
    battle.log_event("item", mon=user.ref, item=user.item, cause="recycled")


@on("on_hit", "effect:corrosive_gas")
def corrosive_gas(battle, ctx):
    """Each target's item is gone."""
    if not items.can_lose(ctx.current):
        battle.log_event("fail", mon=ctx.current.ref, move=ctx.move_id, reason="no_item_to_lose")
        return
    items.take(battle, ctx.current, "corroded", by=ctx.user.ref)


@on("on_hit", "effect:teatime")
def teatime(battle, ctx):
    """Everyone on the field that holds a berry eats it, Unnerve or not."""
    eating = []
    for side in battle.sides:
        for _, mon in side.alive_active():
            if not _berry(mon):
                continue
            why = decisions.out_of_reach(ctx.user, ctx.move_id, mon)
            if why:
                battle.log_event("missed", mon=mon.ref, move=ctx.move_id, reason=why)
            elif decisions.good_as_gold(ctx.user, mon):
                battle.log_event("immune", mon=mon.ref, move=ctx.move_id, ability=mon.ability)
            else:
                eating.append(mon)
    if not eating:
        return _fail(battle, ctx, "no_berry")
    for mon in eating:
        items.eat_up(battle, mon)


@on("on_hit", "effect:stuff_cheeks")
def stuff_cheeks(battle, ctx):
    """Two stages of Defense, then its berry. It keeps the berry if Defense can't change."""
    if not change_stat(battle, ctx.user, "def", 2, source=ctx.user, cause="self"):
        return _fail(battle, ctx, "stats_maxed")
    items.eat_up(battle, ctx.user)
