"""The moves and abilities of 037 that need a handler of their own: Strength Sap, Heal Pulse, Ice Spinner, Magician."""
from ...calc.damage import _stat
from ...calc.field import modify, using
from .. import arena, hazards, items, wish
from ..hooks import on
from ..stages import change_stat


@on("on_hit", "effect:strength_sap")
def strength_sap(battle, ctx):
    """The user heals by the target's Attack as it stands (its stage counted, nothing else), then the target's
    Attack drops by 1. It fails at -6, and when neither happens."""
    user, t = ctx.user, ctx.current
    if t.stages["atk"] == -6:
        battle.log_event("fail", mon=t.ref, move=ctx.move_id, reason="stat_min")
        ctx.failed = True
        return
    atk = _stat(t.stats["atk"], t.stages["atk"])
    dropped = change_stat(battle, t, "atk", -1, source=user, cause="foe")
    amount = modify(atk, 5324) if using(user) == "bigroot" else atk
    healed = user.heal(amount, cause="strengthsap") if not user.fainted else 0
    if not dropped and not healed:
        battle.log_event("fail", mon=user.ref, move=ctx.move_id, reason="no_effect")
        ctx.failed = True


@on("on_hit", "effect:heal_pulse")
def heal_pulse(battle, ctx):
    """Half the target's max HP, rounded up; 3/4 with Mega Launcher. It fails on a full or Heal Blocked target."""
    user, t = ctx.user, ctx.current
    amount = modify(t.max_hp, 3072) if user.ability == "megalauncher" else (t.max_hp + 1) // 2
    if t.fainted or not t.heal(amount, cause=ctx.move_id):
        battle.log_event("fail", mon=t.ref, move=ctx.move_id, reason="full_hp" if t.hp >= t.max_hp else "no_heal")
        ctx.failed = True


@on("on_after_all_hits", "effect:clear_terrain")
def clear_terrain(battle, ctx):
    """Ice Spinner: once it hit, the terrain ends. A hit on a Substitute counts only if the user still stands."""
    if any(ctx.damage.values()) or (any(ctx.sub_damage.values()) and not ctx.user.fainted):
        arena.end_terrain(battle, ctx.move_id)


@on("on_after_all_hits", "ability:magician")
def magician(battle, ctx):
    """Magician: an attack that hit takes the item of the first Pokémon it hit, fastest first, if the user holds none.
    Not with Sheer Force on, and not with a status move."""
    from ..turn import speed
    user = ctx.user
    if user.fainted or user.item or ctx.move["category"] == "Status" or ctx.move.get("sheer"):
        return
    hit = [t for t in ctx.targets if t is not user and (t.ref in ctx.damage or t.ref in ctx.sub_damage)]
    for t in sorted(hit, key=lambda m: -speed(battle, m)):
        if items.can_lose(t):
            item = items.take(battle, t, "magician", by=user.ref)
            user.item = item
            battle.log_event("item", mon=user.ref, item=item, cause="magician_got", by=t.ref)
            return


@on("on_after_all_hits", "effect:recharge")
def recharge(battle, ctx):
    """Hyper Beam: once it hit, the user must recharge, and has nothing to choose, next turn."""
    if (ctx.damage or ctx.sub_damage) and not ctx.user.fainted:
        ctx.user.add_volatile("mustrecharge", battle.turn)


@on("on_hit", "effect:imprison")
def imprison(battle, ctx):
    """Foes can't use any move the user knows while it is on the field. It fails if already in force."""
    if "imprison" in ctx.user.volatiles:
        battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason="already_imprison")
        ctx.failed = True
        return
    ctx.user.add_volatile("imprison")


@on("on_hit", "effect:perish_song")
def perish_song(battle, ctx):
    """Every Pokémon on the field not already counting starts at 3 (4 here, counted down at the end of this turn):
    out of reach (inside a Dondozo, vanished) it is missed, and Good as Gold is immune. It fails if nobody was touched."""
    from .. import decisions
    touched = False
    for s in battle.sides:
        for _, m in s.alive_active():
            why = decisions.out_of_reach(ctx.user, ctx.move_id, m)
            if why:
                battle.log_event("missed", mon=m.ref, move=ctx.move_id, reason=why)
                touched = True
            elif decisions.good_as_gold(ctx.user, m) or decisions.soundproof(ctx.user, m, ctx.move):
                battle.log_event("immune", mon=m.ref, move=ctx.move_id, ability=m.ability)
                touched = True
            elif "perishsong" not in m.volatiles:
                m.add_volatile("perishsong", 4)
                touched = True
    if not touched:
        battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason="already_perishsong")
        ctx.failed = True


NO_SWAP = ("noability", "battlebond", "commander", "illusion", "multitype", "neutralizinggas", "powerconstruct", "protosynthesis",
           "quarkdrive", "schooling", "shieldsdown", "stancechange", "wonderguard", "zenmode", "zerotohero",
           "disguise", "iceface", "comatose", "rkssystem", "hungerswitch", "asoneglastrier", "asonespectrier",
           "poisonpuppeteer", "terashift", "terashell", "teraformzero", "embodyaspectcornerstone",
           "embodyaspecthearthflame", "embodyaspectteal", "embodyaspectwellspring")


@on("on_hit", "effect:skill_swap")
def skill_swap(battle, ctx):
    """The user and the target trade abilities; the target's new one starts, then the user's. It fails if either
    can't be traded."""
    from ..game import send_in_ability
    user, t = ctx.user, ctx.current
    if t.fainted or user.fainted or user.ability in NO_SWAP or t.ability in NO_SWAP:
        battle.log_event("fail", mon=user.ref, move=ctx.move_id, reason="cannot_swap")
        ctx.failed = True
        return
    mine, theirs = user.ability, t.ability
    user.borrow_ability(theirs)
    t.borrow_ability(mine)
    battle.log_event("skillswap", mon=user.ref, target=t.ref, gave=t.ability, got=user.ability)
    send_in_ability(battle, t)
    send_in_ability(battle, user)


@on("on_damaging_hit", "ability:toxicdebris")
def toxic_debris(battle, ctx):
    """Toxic Debris (038): hit by a physical attack, its holder lays Toxic Spikes on its foes' side, up to 2 layers.
    It works even if the hit knocked the holder out."""
    if ctx.move["category"] == "Physical":
        hazards.lay(battle, 1 - ctx.current.side, "toxicspikes", ctx.current, "toxicdebris")


@on("on_after_all_hits", "effect:mortal_spin")
def mortal_spin(battle, ctx):
    """Mortal Spin (038), Rapid Spin (053): once it hit, the user's side loses its hazards, and the user its Leech Seed and binding.
    Not with Sheer Force. A hit on a Substitute counts only if the user still stands."""
    user = ctx.user
    if ctx.move.get("sheer") or not (any(ctx.damage.values()) or (any(ctx.sub_damage.values()) and not user.fainted)):
        return
    user.remove_volatile("leechseed")
    hazards.clear(battle, user.side, ctx.move_id, user)
    if (user.volatiles.get("trapped") or {}).get("dmg"):
        user.remove_volatile("trapped")


@on("on_hit", "effect:self_faint")
def self_faint(battle, ctx):
    """Memento: once it reached its target, its user faints, even if no stat could drop. Explosion's fainted already (051)."""
    if ctx.effects["self_faint"] == "if_hit":
        ctx.user.faint()


@on("on_hit", "effect:healing_wish")
def healing_wish(battle, ctx):
    """Healing Wish: fails with nobody to come in; else the user leaves a wish at its place and faints (051)."""
    if not items.switch_candidates(battle, ctx.user):
        battle.log_event("fail", mon=ctx.user.ref, move=ctx.move_id, reason="no_bench")
        ctx.failed = True
        return
    wish.leave(battle, ctx.user)
    ctx.user.faint()
