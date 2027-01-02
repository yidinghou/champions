"""Secondary effects: a chance of an extra effect on a target that was hit and is still alive.

Supports volatiles (flinch), stat drops and major status. TODO(secondary-effect): Shield Dust, Sheer Force,
Substitute, flinch-adding items.
"""
from .. import volatiles
from ..hooks import on
from ..stages import change_stat
from ..status import try_set_status


@on("on_user_boost", "effect:secondary")
def own_boosts(battle, ctx):
    """The hit went into a Substitute: only what the move gives its own user still happens (051)."""
    battle.rng.aim(ctx.user, ctx.current)
    for sec in ctx.effects["secondary"]:
        if sec.get("self_boost") and not ctx.user.fainted and battle.rng.chance(sec["chance"], f"secondary:{ctx.move_id}"):
            for stat, n in sec["self_boost"].items():
                change_stat(battle, ctx.user, stat, n, source=ctx.user, cause="self")


@on("on_hit", "effect:secondary")
def secondary(battle, ctx):
    target = ctx.current
    if target is ctx.user:
        return
    battle.rng.aim(ctx.user, target)
    for sec in ctx.effects["secondary"]:
        if target.fainted and "self_boost" not in sec:
            continue                          # only the user's own boost outlives the target
        vol = sec.get("volatile")
        if vol == "flinch" and (target.ref in battle.arena.get("moved", ()) or target.ability == "innerfocus"):
            continue                          # too late to flinch it, or it cannot flinch
        if sec.get("if_rose") and not target.facts.get("rose"):
            continue                          # Alluring Voice, Burning Jealousy: only on one raised this turn (053)
        if not battle.rng.chance(sec["chance"], f"secondary:{ctx.move_id}"):
            continue
        if vol == "confusion":
            volatiles.apply(battle, target, vol, ctx.user, ctx.move_id, announce=False)
        elif vol in volatiles.TIMED:          # Throat Chop and Psychic Noise: two turns, not renewed
            if vol not in target.volatiles:
                target.add_volatile(vol, volatiles.TIMED[vol])
        elif vol == "syrupbomb":              # three turns of slowing (053)
            if vol not in target.volatiles:
                target.add_volatile(vol, {"by": ctx.user.ref, "turns": 3, "dmg": False})
        elif vol == "saltcure":
            if vol not in target.volatiles:
                target.add_volatile(vol)
        elif vol:
            target.add_volatile(vol, 2 if vol == "throatchop" else True)      # Throat Chop: end-of-turns left
        if sec.get("spite"):                  # Eerie Spell (053)
            volatiles.spite(battle, target, ctx.move_id, sec["spite"])
        status = sec.get("status")
        if sec.get("status_one_of"):
            status = battle.rng.choice(sec["status_one_of"], f"status_pick:{ctx.move_id}")     # one, picked evenly
        if status:
            try_set_status(battle, target, status, ctx.user, ctx.move_id, announce=False)
        for stat, n in sec.get("boost", {}).items():
            change_stat(battle, target, stat, n, source=ctx.user, cause="foe")
        for stat, n in sec.get("self_boost", {}).items():
            if not ctx.user.fainted:
                change_stat(battle, ctx.user, stat, n, source=ctx.user, cause="self")
