"""Healing, moves that hold one Pokémon in a condition, and moves about the whole field (053, step 2). Showdown's rules."""
from ...calc.field import held_down, modify, using
from .. import arena, charge, genders, hazards, rooms, screens, volatiles, wish
from ..hooks import on
from ..stages import change_stat
from .signature import _fail

STORED = ("def", "spd")               # what Stockpile raises; the volatile counts them in this order (`arena.stockpiled`)


@on("on_hit", "effect:wish")
def make_wish(battle, ctx):
    if not wish.make(battle, ctx.user):
        _fail(battle, ctx, "already_wish")


@on("on_hit", "effect:pollen_puff")
def pollen_puff(battle, ctx):
    """At an ally it gives half its max HP, through a Substitute, and does no damage (`hit.run`)."""
    t = ctx.current
    if t.side == ctx.user.side and not t.heal(t.max_hp // 2, cause=ctx.move_id):
        _fail(battle, ctx, "full_hp" if t.hp >= t.max_hp else "no_heal")


@on("on_after_all_hits", "effect:cures_burn")
def cures_burn(battle, ctx):
    """Sparkling Aria: whoever it hurt is burned no more."""
    for t in ctx.targets:
        if t is not ctx.user and not ctx.user.fainted and ctx.damage.get(t.ref) and not t.fainted and t.status == "brn":
            t.cure_status()


@on("on_hit", "effect:stockpile")
def stockpile(battle, ctx):
    """One more layer, up to three, and a stage of each defense, remembered so that they go when the layers do."""
    user = ctx.user
    layers, held = arena.stockpiled(user), user.volatiles.get("stockpile", 0)
    if layers >= 3:
        return _fail(battle, ctx, "already_three_layers")
    held += 1
    battle.log_event("volatile", mon=user.ref, add="stockpile", layers=layers + 1)
    user.volatiles["stockpile"] = held
    for i, stat in enumerate(STORED):
        if change_stat(battle, user, stat, 1, source=user, cause="self"):
            held += 1 << 2 + 2 * i
    user.volatiles["stockpile"] = held


def release(battle, user):
    """The layers are gone, and the stages that came with them."""
    held = user.volatiles.get("stockpile", 0)
    user.remove_volatile("stockpile")
    for i, stat in enumerate(STORED):
        if n := held >> 2 + 2 * i & 3:
            change_stat(battle, user, stat, -n, source=user, cause="self")


@on("on_hit", "effect:swallow")
def swallow(battle, ctx):
    user = ctx.user
    if not user.heal(modify(user.max_hp, 512 << arena.stockpiled(user)), cause=ctx.move_id):      # 1/4, 1/2, all of it
        _fail(battle, ctx, "full_hp" if user.hp >= user.max_hp else "no_heal")
    release(battle, user)


@on("on_hit", "effect:charge_up")
def charge_up(battle, ctx):
    """Charge: its next Electric move is twice as strong (calc/damage.py)."""
    ctx.user.add_volatile("charge")


@on("on_hit", "effect:lock_on")
def lock_on(battle, ctx):
    """Until the end of the next turn, everything the user does reaches and hits the target."""
    ctx.user.add_volatile("lockon", {"by": ctx.current.ref, "turns": 2, "dmg": False})


@on("on_hit", "effect:smack_down")
def smack_down(battle, ctx):
    """A target off the ground is on it until it leaves."""
    t = ctx.current
    if t.fainted or "smackdown" in t.volatiles:
        return
    up = ("flying" in t.types or t.ability in ("levitate", "eelevate")) and not held_down(t)
    if charge.bring_down(battle, t) or up or "magnetrise" in t.volatiles:
        t.remove_volatile("magnetrise")
        t.add_volatile("smackdown")


@on("on_hit", "effect:spite")
def spite(battle, ctx):
    if not volatiles.spite(battle, ctx.current, ctx.move_id, ctx.effects["spite"]):
        _fail(battle, ctx, "no_pp_to_lose")


@on("on_hit", "effect:attract")
def attract(battle, ctx):
    """Half the time the target doesn't move, while the user stays. Not if their genders are known and don't fit."""
    user, t = ctx.user, ctx.current
    if t.ability == "oblivious":
        battle.log_event("immune", mon=t.ref, move=ctx.move_id, ability="oblivious")
    elif "attract" in t.volatiles:
        _fail(battle, ctx, "already_attract")
    elif not genders.may_attract(user.species, t.species):
        _fail(battle, ctx, "genders")
    else:
        t.add_volatile("attract", {"by": user.ref, "turns": None, "dmg": False})


@on("on_hit", "effect:jaw_lock")
def jaw_lock(battle, ctx):
    """Neither can leave while the other stays. Nothing happens if either is a Ghost type or held already."""
    user, t = ctx.user, ctx.current
    if not any(m.fainted or "ghost" in m.types or "trapped" in m.volatiles for m in (user, t)):
        for mon, by in ((user, t), (t, user)):
            mon.add_volatile("trapped", {"by": by.ref, "turns": None, "dmg": False})


@on("on_hit", "effect:destiny_bond")
def destiny_bond(battle, ctx):
    """Until it moves again, a foe whose move knocks it out faints too (`hit.run`)."""
    ctx.user.add_volatile("destinybond")


# ---- the field

@on("on_hit", "effect:room")
def room(battle, ctx):
    """Gravity, Magic Room, Wonder Room, Fairy Lock."""
    name = ctx.effects["room"]
    if not rooms.start(battle, name, ctx.user, ctx.move_id):
        _fail(battle, ctx, f"already_{name}")


@on("on_hit", "effect:defog")
def defog(battle, ctx):
    """The target's evasion falls; its side loses its screens, both sides their hazards, the field its terrain."""
    user, t = ctx.user, ctx.current
    done = False
    if "substitute" not in t.volatiles or user.ability == "infiltrator":
        done = bool(change_stat(battle, t, "eva", -1, source=user, cause="foe"))
    for name in (*screens.SCREENS, "safeguard"):
        done |= screens.remove_condition(battle, t.side, name, ctx.move_id)
    for side in (t.side, 1 - t.side):
        done |= hazards.clear(battle, side, ctx.move_id, user)
    if arena.terrain(battle):
        arena.end_terrain(battle, ctx.move_id)
        done = True
    if not done:
        _fail(battle, ctx, "no_effect")


@on("on_hit", "effect:tidy_up")
def tidy_up(battle, ctx):
    """Every Substitute and every hazard goes; the user gains a stage of Attack and Speed."""
    user, done = ctx.user, False
    for side in battle.sides:
        for _, mon in side.alive_active():
            if "substitute" in mon.volatiles:
                mon.remove_volatile("substitute")
                done = True
    for side in (user.side, 1 - user.side):
        done |= hazards.clear(battle, side, ctx.move_id, user)
    for stat in ("atk", "spe"):
        done |= bool(change_stat(battle, user, stat, 1, source=user, cause="self"))
    if not done:
        _fail(battle, ctx, "no_effect")


SWAPPED = ("reflect", "lightscreen", "auroraveil", "safeguard", "tailwind", *hazards.HAZARDS)


@on("on_hit", "effect:court_change")
def court_change(battle, ctx):
    """The two sides trade their screens, Tailwind and hazards."""
    ours, theirs = (side.conditions for side in battle.sides)
    if not any(c.get(name) for c in (ours, theirs) for name in SWAPPED):
        return _fail(battle, ctx, "no_effect")
    for name in SWAPPED:
        a, b = ours.pop(name, None), theirs.pop(name, None)
        if a:
            theirs[name] = a
        if b:
            ours[name] = b
    battle.log_event("court", mon=ctx.user.ref, move=ctx.move_id)
