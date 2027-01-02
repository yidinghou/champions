"""Moves that use another move (053, step 3): Sleep Talk and Copycat, and Instruct, which has another Pokémon use one again.

What Copycat copies is `battle.arena["last_used"]`, the last move anyone used; where Instruct sends a move again is
`volatiles["lastaim"]`. Both are kept only while someone in the battle knows the move that reads them. Showdown's rules.
"""
from __future__ import annotations

from .teams import moves_data


def _known(battle, move_id):
    return any(move_id in m.moves for s in battle.sides for m in s.team)


def note(battle, user, move_id, chosen, called):
    """`user` uses this move: remember what Copycat and Instruct will ask."""
    if _known(battle, "copycat"):
        battle.arena["last_used"] = move_id
    if not called and _known(battle, "instruct"):
        if chosen:
            user.volatiles["lastaim"] = list(chosen)
        else:
            user.volatiles.pop("lastaim", None)


def picked(ctx):
    """The move Sleep Talk or Copycat uses, or None."""
    if ctx.effects["calls"] == "sleeptalk":
        open_ = [m for m in ctx.user.moves if not {"nosleeptalk", "charge"} & set(moves_data()[m]["flags"])]
        return ctx.battle.rng.choice(open_, "sleeptalk") if open_ else None
    last = ctx.before                                         # the last move used before this Copycat
    return last if last and "failcopycat" not in moves_data()[last]["flags"] else None


def cannot_repeat(target):
    """Why Instruct can't have `target` use its last move again, or None."""
    last = target.last_move
    if not last:
        return "no_last_move"
    if {"failinstruct", "charge", "recharge"} & set(moves_data()[last]["flags"]) or target.facts.get("focus"):
        return "cannot_repeat"
    return "no_pp" if last in target.moves and target.pp.get(last, 0) <= 0 else None


def again(battle):
    """After an instructed action's turn in the order: the Pokémon Instruct pointed at uses its last move at once. What it
    chose for this turn still comes in its own time. Returns True if it acted."""
    from . import decisions, volatiles
    from .pipeline import run_move
    place = battle.arena.pop("instructed", None)
    if not place or not all(s.has_living() for s in battle.sides):
        return False
    mon = battle.sides[place[0]].team[place[1]]
    if mon.fainted or not battle.on_field(mon) or decisions.cannot_act(mon):
        return False
    aim = mon.volatiles.get("lastaim")
    run_move(battle, mon, volatiles.forced_move(mon, mon.last_move), tuple(aim) if aim else None, blind=True)
    return True
