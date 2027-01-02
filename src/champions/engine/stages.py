"""Stat stage changes, with the hook that lets abilities block or flip them.

cause: "self" (the mon's own move, e.g. Close Combat), "foe" (a foe's move, e.g. Snarl) or
"intimidate" (a foe's ability). Foe-blockers such as Clear Body ignore "self".
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from ..calc.abilities import breaks
from ..calc.field import using
from . import items
from .hooks import fire
from .status import veiled


@dataclass
class StatChange:
    mon: Any
    stat: str
    n: int
    source: Optional[Any] = None
    cause: str = "self"
    blocked: bool = False
    bounce_to: Optional[Any] = None             # Mirror Armor: the drop goes to this Pokémon instead

    @property
    def foe_caused(self):
        return self.cause != "self"


def change_stat(battle, mon, stat, n, source=None, cause="self"):
    """Apply a stage change through on_try_boost. Returns the change actually applied (0 if blocked)."""
    if mon.ability == "contrary":
        n = -n                                     # inverted before blockers look at it
    elif mon.ability == "simple":
        n *= 2                                     # 053
    ctx = StatChange(mon, stat, n, source, cause)
    # a change from another Pokemon's ability says whose it was: two of them back to back can't be told apart otherwise
    by = {"by": source.ref} if source is not None and cause not in ("self", "foe") else {}
    ignored = source is not None and cause != "stickyweb" and breaks(source, mon)            # Mold Breaker: Clear Body and friends do nothing
    fire(battle, "on_try_boost", ctx, [] if ignored else [f"ability:{mon.ability}"])
    if cause != "self" and ctx.n < 0 and not ignored and veiled(battle, mon):
        ctx.blocked = True
    if ctx.blocked or ctx.n == 0:
        battle.log_event("blocked", mon=mon.ref, stat=stat, cause=cause, ability=mon.ability, **by)
        if ctx.bounce_to is not None and not ctx.bounce_to.fainted:      # a fainted source: the drop just doesn't happen
            change_stat(battle, ctx.bounce_to, stat, n, source=mon, cause="mirrorarmor")
        if cause == "intimidate":
            _adrenaline(battle, mon)                              # even a blocked Intimidate sets it off
        return 0
    change = mon.boost(stat, ctx.n, cause=cause, **by)
    punish = {"defiant": ("atk", 2), "competitive": ("spa", 2)}.get(mon.ability)
    if change < 0 and cause != "self" and punish:        # a foe lowered a stat
        mon.boost(punish[0], punish[1], cause=mon.ability)
    if cause == "intimidate" and change:                          # nothing to a stat already at its limit
        _adrenaline(battle, mon)
    return change


def _adrenaline(battle, mon):
    """Adrenaline Orb: used up for +1 Speed when its holder is Intimidated."""
    if using(mon) == "adrenalineorb" and not mon.fainted and mon.stages["spe"] < 6:
        items.consume(battle, mon, cause="orb")
        change_stat(battle, mon, "spe", 1, source=mon)
