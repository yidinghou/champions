"""Moves that take or swap a held item: Knock Off and Trick. Which item can leave a holder, and which can go to which,
is decided in `items` (can_lose, can_get), once."""
from .. import items
from ..hooks import on


@on("on_after_all_hits", "effect:knock_off")
def knock_off(battle, ctx):
    """After the hit (and after Rocky Helmet or Rough Skin had their say): if the user is still standing, a target it
    damaged loses its item, unless it is a Mega Stone held by its own species. A hit on a Substitute removes nothing."""
    user = ctx.user
    for target in ctx.targets:
        if user.fainted:
            return
        if ctx.damage.get(target.ref) and not target.fainted and items.can_lose(target):
            items.take(battle, target, "knockoff", by=user.ref)


@on("on_hit", "effect:trick")
def trick(battle, ctx):
    """The user's item and the target's swap. It fails if neither holds one, if either can't be lost, or if either can't
    go to its new holder."""
    user, target = ctx.user, ctx.current
    if target is user or target.fainted:
        return
    if not user.item and not target.item:
        battle.log_event("fail", mon=user.ref, move=ctx.move_id, reason="no_items")
        ctx.failed = True
        return
    ok = (not user.item or items.can_lose(user)) and (not target.item or items.can_lose(target)) \
        and (not target.item or items.can_get(user, target.item)) and (not user.item or items.can_get(target, user.item))
    if not ok:
        battle.log_event("fail", mon=user.ref, move=ctx.move_id, reason="cannot_swap")
        ctx.failed = True
        return
    mine, theirs = user.item, target.item
    user.item, target.item = theirs, mine
    for mon, got, gave in ((user, theirs, mine), (target, mine, theirs)):
        battle.log_event("item", mon=mon.ref, item=got or gave, cause="trick" if got else "trick_gave")
        if not mon.item:
            items.left_empty(mon)
    choicelock_reset(user, target)


def choicelock_reset(*mons):
    """A Pokémon that lost its Choice Scarf is free to pick any move; one that got it locks on its next move."""
    for mon in mons:
        if mon.item != "choicescarf":
            mon.volatiles.pop("choicelock", None)
