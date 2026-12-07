"""Stage 3b: priority moves aimed at a foe are stopped by Psychic Terrain (grounded foes) and by Armor Tail or
Queenly Majesty on the target's side."""
from ...calc.abilities import breaks
from .. import arena

GUARDS = ("armortail", "queenlymajesty")


def check(ctx):
    kept = []
    priority = ctx.move["priority"] + (1 if ctx.pranked else 0)
    for t in ctx.targets:
        if arena.blocks_priority(ctx.battle, ctx.user, t, ctx.move["priority"]):
            ctx.battle.log_event("blocked", mon=t.ref, move=ctx.move_id, reason="psychic_terrain")
            continue
        guard = next((m for _, m in ctx.battle.sides[t.side].alive_active()
                      if m.ability in GUARDS and not breaks(ctx.user, m)), None)
        if guard and priority > 0 and t.side != ctx.user.side:
            ctx.battle.log_event("blocked", mon=t.ref, move=ctx.move_id, reason=guard.ability)
            continue
        kept.append(t)
    ctx.targets = kept
