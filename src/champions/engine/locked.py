"""Moves that hold their user to them for some turns (053, step 3): Outrage, Thrash, Petal Dance and Raging Fury, then Uproar.

State: `volatiles["rampage"]` = {"move", "turns": turns of it still owed, "held": ends of turn the lock still lasts}, and
`volatiles["uproar"]` = ends of turn left. `decisions.locked_move` reads both. Showdown's rules (conditions.ts lockedmove,
moves.ts uproar): each hit holds the lock one turn more, and a rampage that runs its course leaves its user confused; one
cut short by a miss or Protect doesn't, unless it was on its last turn.
"""
from __future__ import annotations

from . import volatiles


def _stop(battle, mon):
    """The lock lets go."""
    held = mon.volatiles["rampage"]
    mon.remove_volatile("rampage")
    if held["turns"] <= 1:
        volatiles.apply(battle, mon, "confusion", mon, held["move"], announce=False)


def after(ctx):
    """After the move, whether it landed or not."""
    battle, user = ctx.battle, ctx.user
    if user.fainted or not ctx.used or not battle.on_field(user):
        return
    landed = any(ctx.hit_count.values())
    if ctx.effects.get("uproar") and landed and "uproar" not in user.volatiles:
        user.add_volatile("uproar", 3)
    if not ctx.effects.get("rampage"):
        return
    held = user.volatiles.get("rampage")
    if held is None:
        if landed:
            user.add_volatile("rampage", {"move": ctx.move_id, "turns": battle.rng.randint(2, 3, "rampage"), "held": 2})
        return
    if landed and held["turns"] >= 2:
        held["held"] = 2
    if held["held"] <= 1:
        _stop(battle, user)


def tick(battle, mon):
    """End of turn. Sleep ends a rampage with no confusion, Throat Chop an uproar."""
    held = mon.volatiles.get("rampage")
    if held:
        held["held"] -= 1
        if held["held"] <= 0:
            _stop(battle, mon)
        elif mon.status == "slp":
            mon.remove_volatile("rampage")
        else:
            held["turns"] -= 1
    if "uproar" in mon.volatiles:
        mon.volatiles["uproar"] -= 1
        if mon.volatiles["uproar"] <= 0 or "throatchop" in mon.volatiles:
            mon.remove_volatile("uproar")


def rouse(ctx):
    """Uproar wakes everyone on the field as it goes off."""
    if ctx.effects.get("uproar") and ctx.targets:
        for side in ctx.battle.sides:
            for _, mon in side.alive_active():
                if mon.status == "slp":
                    mon.cure_status()
