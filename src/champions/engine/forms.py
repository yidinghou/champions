"""Pokémon that change form in battle, and Illusion (042).

- **Disguise** (Mimikyu): the first hit of an attack does nothing but bust it, and busting costs 1/8 of its max HP.
- **Stance Change** (Aegislash): Blade Forme as it uses an attack, Shield Forme as it uses King's Shield or leaves.
- **Illusion** (Zoroark): it comes in looking like the last standing member of its party, until an attack damages it.

- **Transform and Imposter** (Ditto, 053): it becomes another Pokémon until it leaves. None of the above works on it then.
- **Hunger Switch** (Morpeko, 051): it changes between Full Belly and Hangry at the end of every turn.

`Mon.form` is "busted", "blade", "shield", "fullbelly" or "hangry", or None for the form its species names. The species itself never changes,
so its name in the log and the record stays one name. The rules are Showdown's.
"""
from __future__ import annotations

from .. import stats as stats_mod
from ..calc.abilities import breaks
from .hooks import on
from .teams import SHORT, _species, moves_data
from .volatiles import CRIT_UP

TRANSFORM_PP = 5

DISGUISED = {"mimikyu-disguised": "mimikyu-busted", "mimikyu-totem-disguised": "mimikyu-totem-busted"}
HUNGER = {"morpeko-full-belly": "fullbelly", "morpeko-hangry": "hangry"}
STANCES = {"aegislash-shield": "shield", "aegislash-blade": "blade"}


def look(mon, team=()):
    """The species whose picture `mon` shows now: its Mega's, its other stance's, the one its Illusion copies, or its own.
    team: its party, for an Illusion."""
    if "transformed" in mon.volatiles:
        return mon.volatiles["transformed"]                 # 053
    if mon.mega:
        from .mega import form_for
        return form_for(mon) or mon.species
    if mon.form in ("blade", "shield"):
        return f"aegislash-{mon.form}"
    if mon.species in HUNGER:
        return "morpeko-hangry" if hangry(mon) else "morpeko-full-belly"
    if "illusion" in mon.volatiles and team:
        return look(team[mon.volatiles["illusion"]])
    return mon.species


def form_words(mon, team=()):
    """What a plate says of a form that isn't the one its species names, or None."""
    if "transformed" in mon.volatiles:
        from .pretty import species_name
        return f"is {species_name(mon.volatiles['transformed'])} now"
    if "illusion" in mon.volatiles and team:
        from .pretty import species_name
        return f"looks like {species_name(team[mon.volatiles['illusion']].species)}"
    return {"busted": "Busted", "blade": "Blade Forme", "shield": "Shield Forme",
            "fullbelly": "Full Belly", "hangry": "Hangry"}.get(mon.form)


# ---- Disguise ----

def disguised(mon):
    return mon.ability == "disguise" and mon.species in DISGUISED and mon.form != "busted"


def absorbs(user, target):
    """Does `target`'s Disguise take this hit for it? Not from Mold Breaker."""
    return disguised(target) and not breaks(user, target)


def bust_cost(mon):
    return max(1, mon.max_hp // 8)


def bust(battle, mon):
    mon.form = "busted"
    battle.log_event("form", mon=mon.ref, form=DISGUISED[mon.species], ability="disguise")


# ---- Stance Change ----

def stance(mon):
    """"shield" or "blade" for an Aegislash that can change, else None."""
    return (mon.form or STANCES[mon.species]) if mon.ability == "stancechange" and mon.species in STANCES else None


def stance_for(move_id, move):
    """The stance using this move takes, or None: it leaves the stance alone (a status move)."""
    if move_id == "kingsshield":
        return "shield"
    return "blade" if move["category"] != "Status" else None


def _wear(mon, name):
    new = stats_mod.level50(_species()[f"aegislash-{name}"]["stats"], mon.nature, mon.sp)
    for long, short in SHORT.items():
        if short != "hp":
            mon.stats[short] = new[long]
    mon.volatiles.pop("own_stats", None)                     # the stance's own stats stand (053)
    mon.form = None if STANCES[mon.species] == name else name


def take_stance(battle, mon, move_id, move):
    """As the move goes off, before it is announced."""
    now, want = stance(mon), stance_for(move_id, move)
    if now and want and now != want:
        _wear(mon, want)
        battle.log_event("form", mon=mon.ref, form=f"aegislash-{want}", ability="stancechange")


def leave(mon):
    """Off the field it goes back to the stance it came with. A busted Disguise stays busted."""
    if mon.form in ("blade", "shield"):
        _wear(mon, STANCES[mon.species])
    if mon.form in ("fullbelly", "hangry"):
        mon.form = None


def as_attacker(user, move):
    """`user` as it stands when its attack lands: an Aegislash in Shield Forme will be in Blade Forme by then."""
    if stance(user) != "shield" or move["category"] == "Status":
        return user
    out = user.clone()
    _wear(out, "blade")
    return out


# ---- Hunger Switch (051) ----

def hangry(mon):
    return (mon.form or HUNGER.get(mon.species)) == "hangry"


def hunger_switch(battle, mon):
    """End of the turn: the other form, which only Aura Wheel's type reads."""
    if mon.ability != "hungerswitch" or mon.species not in HUNGER or mon.fainted:
        return
    new = "fullbelly" if hangry(mon) else "hangry"
    mon.form = None if HUNGER[mon.species] == new else new
    battle.log_event("form", mon=mon.ref, form=look(mon), ability="hungerswitch")


# ---- Illusion ----

def take_illusion(battle, mon):
    """Coming in: it looks like the last member of its party still standing, unless that is itself. The party's order
    moves as Pokémon switch (`Side.order`)."""
    if mon.ability != "illusion" or mon.fainted:
        return
    side = battle.sides[mon.side]
    last = next((i for i in reversed(side.order) if not side.team[i].fainted), mon.idx)
    if last != mon.idx:
        mon.volatiles["illusion"] = last


@on("on_damaging_hit", "ability:illusion")
def broken(battle, ctx):
    """An attack that damages it shows who it is."""
    show_itself(battle, ctx.current)


def show_itself(battle, mon):
    if "illusion" in mon.volatiles:
        looked = battle.sides[mon.side].team[mon.volatiles.pop("illusion")]
        battle.log_event("illusion", mon=mon.ref, looked=looked.ref)


# ---- Transform and Imposter (053) ----

def become(battle, user, t, **how):
    """Until it leaves, `user` has `t`'s types, stats, stages, ability and moves (5 PP each), and its looks and weight.
    Its HP, its item and, in the log, its name stay its own. how: the move or the ability that did it. False: it can't."""
    from .game import send_in_ability
    if any(k in m.volatiles for m in (user, t) for k in ("transformed", "illusion")):
        return False
    user.volatiles["transformed"] = look(t)
    user.volatiles.setdefault("own_moves", {"moves": list(user.moves), "pp": dict(user.pp)})
    user.moves, user.pp = list(t.moves), {m: min(TRANSFORM_PP, moves_data()[m]["pp"]) for m in t.moves}
    for name in ("choicelock", "used", *CRIT_UP):
        user.volatiles.pop(name, None)
    battle.log_event("transform", mon=user.ref, target=t.ref)
    user.restat({k: t.stats[k] for k in ("atk", "def", "spa", "spd", "spe")})
    user.retype(t.volatiles.get("roost") or t.types)
    if "addedtype" in t.volatiles:
        user.volatiles["addedtype"] = t.volatiles["addedtype"]
    user.stages = dict(t.stages)
    user.times_attacked = t.times_attacked
    for name in CRIT_UP:
        if name in t.volatiles:
            user.volatiles[name] = t.volatiles[name]
    if t.ability != user.ability:
        user.borrow_ability(t.ability)
        battle.log_event("ability", mon=user.ref, ability=t.ability, **how, copied_from=t.ref)
        send_in_ability(battle, user)
    return True


def imposter(battle, mon):
    """Coming in, Ditto becomes the foe across from it: on the board, the one in the same column, which is the same slot.
    (Showdown counts each side's slots from that side's own left, so there it is the other number.) Only coming in does it:
    an Imposter got from Skill Swap waits for that. Nothing happens if nobody is there or a Substitute hides it."""
    slot = battle.sides[mon.side].active.index(mon.idx)
    t = battle.sides[1 - mon.side].mon_at(slot)
    if t is not None and not t.fainted and "substitute" not in t.volatiles:
        become(battle, mon, t, cause="imposter")
