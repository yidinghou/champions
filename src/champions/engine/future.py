"""Future Sight (053, step 3): it is aimed at a place, and hits whoever stands there two turns later, at the end of the turn.

State: `battle.sides[i].conditions["future0"]` or `["future1"]`, by the place: ten times who used it (six times its side
plus its team index), plus the ends of turn still to come. Showdown's rules (conditions.ts futuremove): it goes by its
user as it is when it lands, on the field or not; Protect doesn't stop it; a Dark type is immune.
"""
from __future__ import annotations

from . import arena
from .hooks import fire
from .teams import moves_data

MOVE, WAIT, PARTY = "futuresight", 3, 6
NAMES = ("future0", "future1")


def lay(ctx):
    """A stage of the move: what Future Sight does on the turn it is used is only this."""
    if not ctx.effects.get("future_sight"):
        return
    battle, user, target = ctx.battle, ctx.user, ctx.targets[0]
    side = battle.sides[target.side]
    name = NAMES[side.active.index(target.idx)]
    if name in side.conditions:
        battle.log_event("fail", mon=user.ref, move=ctx.move_id, reason="already_futuresight")
    else:
        side.conditions[name] = (user.side * PARTY + user.idx) * 10 + WAIT
        battle.log_event("field", effect="side", which=name, side=target.side, start=True, mon=user.ref, cause=MOVE)
    ctx.stop()


def strike(battle):
    """End of the turn, after the weather."""
    for i, side in enumerate(battle.sides):
        for slot in range(len(side.active)):
            held = side.conditions.get(NAMES[slot])
            if held is None:
                continue
            if held % 10 > 1:
                side.conditions[NAMES[slot]] = held - 1
                continue
            side.conditions.pop(NAMES[slot])
            mon = side.mon_at(slot)
            user = battle.sides[held // 10 // PARTY].team[held // 10 % PARTY]
            battle.log_event("field", effect="side", which=NAMES[slot], side=i, end=True, cause=MOVE, **({"mon": mon.ref} if mon else {}))
            if mon is not None and not mon.fainted and mon is not user:
                _land(battle, user, mon)


def _land(battle, user, target):
    from .pipeline import MoveContext, accuracy, berserk, commanding, hit, immunity
    target.volatiles.pop("endure", None)
    ctx = MoveContext(battle, user, MOVE, arena.adjust_move(battle, moves_data()[MOVE], {}, user), {})
    ctx.targets = [target]
    for stage in (commanding.check, immunity.check, accuracy.check):
        stage(ctx)
        if not ctx.targets:
            return
    hit.run(ctx)
    berserk(ctx)
    if battle.on_field(user) and not user.fainted:
        fire(battle, "on_after_all_hits", ctx, ["item:lifeorb"] if user.item == "lifeorb" and "magicroom" not in user.volatiles else [])
