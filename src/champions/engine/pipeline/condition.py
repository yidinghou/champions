"""Stage 2: moves that fail unless the turn is going a certain way: Sucker Punch and Helping Hand."""
from .. import volatiles
from ..teams import moves_data


def _attacking(battle, mon):
    """Does `mon` still have a damaging move to make this turn?"""
    chosen = battle.arena.get("queued", {}).get(mon.ref)
    if chosen is None or mon.ref in battle.arena.get("moved", ()):
        return False
    return moves_data()[volatiles.forced_move(mon, chosen)]["category"] != "Status"


def check(ctx):
    reason = None
    if ctx.effects.get("sucker_punch") and not all(_attacking(ctx.battle, t) for t in ctx.targets):
        reason = "target_not_attacking"
    elif ctx.effects.get("helping_hand") and any(t.ref in ctx.battle.arena.get("moved", ()) for t in ctx.targets):
        reason = "ally_already_moved"
    if reason:
        ctx.battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason=reason)
        ctx.stop()
