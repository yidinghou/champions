"""Secondary effects: a chance of an extra effect on a target that was hit and is still alive.

Supports volatiles (flinch), stat drops and major status. TODO(secondary-effect): Shield Dust, Sheer Force,
Substitute, flinch-adding items.
"""
from .. import volatiles
from ..hooks import on
from ..stages import change_stat
from ..status import try_set_status


@on("on_hit", "effect:secondary")
def secondary(battle, ctx):
    target = ctx.current
    if target is ctx.user:
        return
    battle.rng.aim(ctx.user, target)
    for sec in ctx.effects["secondary"]:
        if sec.get("self"):                   # Ancient Power: the user's boost, even if the target fainted
            if not ctx.user.fainted and battle.rng.chance(sec["chance"], f"secondary:{ctx.move_id}"):
                for stat, n in sec["boost"].items():
                    change_stat(battle, ctx.user, stat, n, source=ctx.user, cause="self")
            continue
        if target.fainted:
            continue
        vol = sec.get("volatile")
        if vol == "flinch" and (target.ref in battle.arena.get("moved", ()) or target.ability == "innerfocus"):
            continue                          # too late to flinch it, or it cannot flinch
        if not battle.rng.chance(sec["chance"], f"secondary:{ctx.move_id}"):
            continue
        if vol == "confusion":
            volatiles.apply(battle, target, vol, ctx.user, ctx.move_id, announce=False)
        elif vol in volatiles.TIMED:          # Throat Chop and Psychic Noise: two turns, not renewed
            if vol not in target.volatiles:
                target.add_volatile(vol, volatiles.TIMED[vol])
        elif vol:
            target.add_volatile(vol)
        status = sec.get("status")
        if sec.get("status_one_of"):
            status = battle.rng.choice(sec["status_one_of"], f"status_pick:{ctx.move_id}")     # one, picked evenly
        if status:
            try_set_status(battle, target, status, ctx.user, ctx.move_id, announce=False)
        for stat, n in sec.get("boost", {}).items():
            change_stat(battle, target, stat, n, source=ctx.user, cause="foe")
