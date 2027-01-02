"""Entry abilities. Initial version: Intimidate and the abilities that block it."""
from ...calc.damage import stage_multiplier
from ..hooks import on
from ..stages import change_stat

INTIMIDATE_IMMUNE = ("innerfocus", "oblivious", "owntempo", "scrappy")


@on("on_switch_in", "ability:intimidate")
def intimidate(battle, mon):
    """Each living adjacent foe's Attack drops by 1, except one behind a Substitute."""
    for _, foe in battle.sides[1 - mon.side].alive_active():
        if "substitute" in foe.volatiles:
            continue
        change_stat(battle, foe, "atk", -1, source=mon, cause="intimidate")


def _block_intimidate(battle, ctx):
    if ctx.cause == "intimidate":
        ctx.blocked = True


for _ab in INTIMIDATE_IMMUNE:
    on("on_try_boost", f"ability:{_ab}")(_block_intimidate)


@on("on_switch_in", "ability:specialorder")
def special_order(battle, mon):
    change_stat(battle, mon, "spa", 1, source=mon, cause="self")


@on("on_switch_in", "ability:slowstart")
def slow_start(battle, mon):
    mon.add_volatile("slowstart", 5)                       # end-of-turns left


@on("on_switch_in", "ability:download")
def download(battle, mon):
    """+1 Sp. Atk if the foes' Defense is no lower than their Sp. Def, else +1 Attack."""
    foes = [f for _, f in battle.sides[1 - mon.side].alive_active()]
    total = {k: sum(int(f.stats[k] * stage_multiplier(f.stages[k])) for f in foes) for k in ("def", "spd")}
    if foes:
        change_stat(battle, mon, "spa" if total["def"] >= total["spd"] else "atk", 1, source=mon, cause="self")


@on("on_switch_in", "ability:costar")
def costar(battle, mon):
    from .situations import copy_crit
    for _, ally in battle.sides[mon.side].alive_active():
        if ally is not mon:
            for stat, stage in ally.stages.items():
                if stage != mon.stages[stat]:
                    mon.boost(stat, stage - mon.stages[stat], cause="costar")
            copy_crit(mon, ally)


@on("on_switch_in", "ability:hospitality")
def hospitality(battle, mon):
    for _, ally in battle.sides[mon.side].alive_active():
        if ally is not mon and ally.hp < ally.max_hp:
            ally.heal(max(1, ally.max_hp // 4), cause="hospitality")
