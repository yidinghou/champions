"""Redirection and absorbing: who a single-target move really hits, and abilities that eat a move's type.

In doubles a single-target move ("normal" or "any") can be pulled to another mon before anything else:
  1. Follow Me / Rage Powder: a foe that used it this turn takes the move. If several did, the last to use it wins.
     Rage Powder does not work on Grass types or Overcoat holders.
  2. Lightning Rod (Electric) / Storm Drain (Water): any other mon on the field that has it takes the move, even
     an ally's; the fastest holder wins.
Spread and self moves are never redirected. Following the same rule as Showdown, a redirected move can be one the
user aimed at its own ally.
Who a move is drawn to, and which abilities eat it, are decided in `decisions.py`; here the engine logs and acts.
Absorbing: an Electric, Water or Grass move at a holder of Lightning Rod, Storm Drain, Sap Sipper, Motor Drive,
Volt Absorb, Water Absorb or (Fire) Flash Fire does nothing and boosts or heals the holder. Numbers are Showdown's gen 9 values.
TODO(redirect): Stalwart and Propeller Tail, Snipe Shot, Spotlight, Mold Breaker, Wide Guard, Quick Guard.
"""
from __future__ import annotations

from . import decisions
from .stages import change_stat


def log_redirect(battle, redirector, original, move_id, cause):
    battle.log_event("redirect", mon=redirector.ref, was=original.ref, move=move_id, cause=cause)


def redirect_target(battle, user, move, move_id, target):
    """The mon a single-target move actually hits (`target` if nothing redirects it), logging a redirect."""
    mon, cause = decisions.redirected_to(battle, user, move, target)
    if cause:
        log_redirect(battle, mon, target, move_id, cause)
    return mon


def absorb(battle, target, move_id, effect):
    battle.log_event("immune", mon=target.ref, move=move_id, ability=target.ability)
    kind, arg = effect
    if kind == "boost":
        change_stat(battle, target, arg, 1, source=target, cause="self")
    elif kind == "heal":
        target.heal(max(1, target.max_hp // arg), cause=target.ability)
    else:
        target.volatiles[arg] = True                       # Flash Fire: boosts its Fire moves until it switches out
