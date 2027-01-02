"""Moves that change who is on the field: pivots and forced switches.

Pivot (U-turn, Volt Switch, Flip Turn, Parting Shot, Chilly Reception, Baton Pass): once the move has done its
work the user switches out for a bench mon. The player's choice can name the replacement (`Move.pivot_to`, a team
index); without one the first living bench mon comes in. It happens only if the move got as far as hitting (so not
if it missed, was Protected or was immune), the user is still standing, and there is a bench. Baton Pass hands the
stat stages, confusion and Leech Seed to the replacement before its entry effects run.
Forced switch (Dragon Tail, Circle Throw, Roar, Whirlwind): after the move the target, if it is alive and has a
bench, is swapped for a random bench mon (seeded RNG, label "forceswitch"). It happens before an Eject Button or
Red Card could react.
Numbers and rules are Showdown's gen 9; Champions may differ.
"""
from __future__ import annotations

from .actions import Switch
from .commander import held
from .items import switch_candidates

BATON_VOLATILES = ("confusion", "leechseed", "substitute", "curse", "focusenergy", "dragoncheer", "octolock", "aquaring", "ingrain", "magnetrise", "charge", "gastroacid")


def on_field(battle, mon):
    return mon.idx in battle.sides[mon.side].active


def _slot(battle, mon):
    return battle.sides[mon.side].active.index(mon.idx)


def pivot(ctx):
    """The user switches out after its move (U-turn and friends)."""
    from .game import run_switch
    b, user = ctx.battle, ctx.user
    if user.fainted or ctx.failed or not on_field(b, user) or held(user):
        return
    bench = switch_candidates(b, user)
    if not bench:
        return
    to = b.rng.send(user, bench, ctx.pivot_to if ctx.pivot_to in bench else bench[0])
    passing = None
    if ctx.effects["pivot"] == "baton":
        passing = {"stages": dict(user.stages),
                   "volatiles": {k: (dict(v) if isinstance(v, dict) else v)
                                 for k, v in user.volatiles.items() if k in BATON_VOLATILES}}
    elif ctx.effects["pivot"] == "shed":                 # Shed Tail: the replacement gets a substitute, nothing else
        passing = {"stages": {}, "volatiles": {"substitute": {"hp": ctx.shed_hp}}}
    run_switch(b, Switch(user.side, _slot(b, user), to), cause=ctx.move_id, passing=passing)


def force_out(ctx):
    """Dragon Tail, Circle Throw, Roar, Whirlwind: each surviving target is replaced by a random bench mon."""
    from .game import run_switch
    b = ctx.battle
    for t in list(ctx.targets):
        if t is ctx.user or t.fainted or not on_field(b, t) or held(t):
            continue
        bench = switch_candidates(b, t)
        if bench and "ingrain" in t.volatiles:
            b.log_event("blocked", mon=t.ref, move=ctx.move_id, reason="ingrain")      # rooted to the spot (053)
        elif bench:
            to = b.rng.send(t, bench, b.rng.choice(bench, "forceswitch"))
            run_switch(b, Switch(t.side, _slot(b, t), to), cause=ctx.move_id)


def exits(battle, mon, hp_before):
    """Emergency Exit (037): `mon` went from above half HP to half or less and can leave: it holds the ability, still
    stands on the field, isn't held in by Commander, and has someone to send in."""
    return (mon.ability == "emergencyexit" and not mon.fainted and on_field(battle, mon) and not held(mon)
            and mon.hp * 2 <= mon.max_hp < hp_before * 2 and bool(switch_candidates(battle, mon)))


def emergency_exit(battle, mon, cause="emergencyexit"):
    """It switches out at once, for the first on the bench (the engine doesn't ask who)."""
    from .game import run_switch
    battle.log_event("ability", mon=mon.ref, ability="emergencyexit")
    bench = switch_candidates(battle, mon)
    to = battle.rng.send(mon, bench, bench[0])
    run_switch(battle, Switch(mon.side, _slot(battle, mon), to), cause=cause)


def emergency_exit_after_move(ctx):
    """After a move, its last target that Emergency Exit sends out goes (as Showdown's switch flags leave it). Not
    after a Sheer Force move with its effects traded away. Returns True if one went, which calls off the user's pivot."""
    b = ctx.battle
    if ctx.move.get("sheer"):
        return False
    going = [t for t in ctx.targets if t is not ctx.user and ctx.damage.get(t.ref)
             and exits(b, t, t.hp + ctx.damage[t.ref])]
    if not going:
        return False
    emergency_exit(b, going[-1])
    return True
