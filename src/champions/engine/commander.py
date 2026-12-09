"""Commander (036): a Tatsugiri beside a Dondozo goes into its mouth.

Tatsugiri gets `commanding` and Dondozo `commanded`, each holding the other's team index, and Dondozo's Attack,
Defense, Sp. Atk, Sp. Def and Speed rise by 2. Inside, Tatsugiri has no choice, misses every move aimed at it and
can't leave; Dondozo can't leave either. Dondozo fainting lets Tatsugiri out; a Dondozo once commanded can't be
again. Checked on every update (Showdown's onUpdate), so after a switch-in's other abilities. Showdown's rules:
data/abilities.ts commander, data/conditions.ts commanded and commanding.
"""
from __future__ import annotations

from .stages import change_stat

COMMANDING, COMMANDED = "commanding", "commanded"
RAISED = ("atk", "spa", "spe", "def", "spd")        # Showdown's order: {atk, spa, spe, def, spd}


def held(mon):
    """Is `mon` a Tatsugiri inside a Dondozo, or a Dondozo with one inside: so it can't switch out or be forced out."""
    return COMMANDING in mon.volatiles or COMMANDED in mon.volatiles


def inside(mon):
    """Is `mon` a Tatsugiri inside a Dondozo: no choice, and every move aimed at it misses."""
    return COMMANDING in mon.volatiles


def update(battle):
    """Each living Tatsugiri with Commander goes in beside a living Dondozo, and comes out once there is none."""
    if battle.format != "doubles":
        return
    for side in battle.sides:
        for _, mon in side.alive_active():
            if mon.ability != "commander":
                continue
            allies = [m for _, m in side.alive_active() if m is not mon]
            ally = allies[0] if allies else None
            if ally is None or not mon.species.startswith("tatsugiri") or not ally.species.startswith("dondozo"):
                if COMMANDING in mon.volatiles:
                    mon.remove_volatile(COMMANDING)
                continue
            if COMMANDING in mon.volatiles or COMMANDED in ally.volatiles:
                continue                                 # already in; or this Dondozo was commanded once
            mon.add_volatile(COMMANDING, ally.idx)
            ally.add_volatile(COMMANDED, mon.idx)
            for stat in RAISED:
                change_stat(battle, ally, stat, 2, cause="commander")


def order_up_stat(battle, user):
    """The stat Order Up raises, by the form of the Tatsugiri inside `user`; None when none is."""
    idx = user.volatiles.get(COMMANDED)
    if idx is None:
        return None
    form = battle.sides[user.side].team[idx].species
    return "def" if "droopy" in form else "spe" if "stretchy" in form else "atk"
