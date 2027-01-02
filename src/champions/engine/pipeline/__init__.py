"""One move, as fixed stages. Each stage removes targets from ctx.targets or stops the move, and logs why.

can_move -> (a two-turn move's charge turn ends here) -> targets -> (Future Sight ends here) -> commanding -> condition -> protect -> (Uproar wakes everyone) -> terrain -> screens -> bounce -> absorb -> immunity -> accuracy -> substitute -> per hit: damage, on_hit -> on_after_all_hits.
A target removed by a stage gets no later stage: no damage, no effects, no self-drop.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .. import calls, charge, decisions, forms, future, locked, pivot
from ..effects_table import move_effects
from ..hooks import fire
from ...calc.field import using
from ..items import CHOICE_ITEMS
from ..teams import moves_data
from .. import arena
from . import absorb, accuracy, bounce, commanding, condition, substitute, can_move, hit, immunity, protect, screens, targets, terrain


@dataclass
class MoveContext:
    battle: Any
    user: Any
    move_id: str
    move: Dict[str, Any]            # moves.json entry
    effects: Dict[str, Any]         # effects_table entry
    chosen: Optional[tuple] = None  # (side, slot) the player picked
    pivot_to: Optional[int] = None  # the replacement the player named for a pivot move
    pranked: bool = False           # a status move whose priority Prankster raised (Dark foes are immune)
    bounced: bool = False           # this move was reflected by Magic Bounce (it cannot be reflected again)
    failed: bool = False            # a handler reported that the move did nothing (so a pivot does not follow)
    targets: List[Any] = field(default_factory=list)
    spread: bool = False   # aimed at two or more: the cut stays if one is then protected, immune or missed (042)
    absorbed: bool = False                                   # this hit went into a Disguise (042)
    damage: Dict[str, int] = field(default_factory=dict)   # target ref -> total damage dealt
    sub_damage: Dict[str, int] = field(default_factory=dict)  # target ref -> damage a Substitute took
    shed_hp: int = 0                                          # Shed Tail: HP of the substitute the replacement gets
    hit_count: Dict[str, int] = field(default_factory=dict)
    lost: int = 0                   # targets lost at the immunity and accuracy stages (034)
    used: bool = False              # it got as far as being used: its PP is spent (053)
    flung: Optional[str] = None     # the item Fling is throwing (053)
    smart: bool = False             # Dragon Darts aimed at both foes, one hit each (037)
    hitters: List[Any] = field(default_factory=list)   # Beat Up: the party members that hit, in team order (037)
    stopped: bool = False
    blind: bool = False             # nobody aimed it: Sleep Talk, Copycat or Instruct has it used (053)
    before: Optional[str] = None    # the last move used before this one, for Copycat (053)
    called: Any = None              # the context of the move this one used (053)
    current: Any = None

    def dealt_total(self):
        """Damage dealt to targets and to their Substitutes: what recoil, drain, Shell Bell and Life Orb go by."""
        return sum(self.damage.values()) + sum(self.sub_damage.values())

    def stop(self):
        self.stopped = True
        self.targets = []

    def sources(self, *mons):
        out = [f"effect:{k}" for k in self.effects]
        for m in mons:
            out.append(f"ability:{m.ability}")
        return out


STAGES = [targets.resolve, future.lay, commanding.check, condition.check, protect.check, locked.rouse, terrain.check, screens.check, bounce.check, absorb.check, immunity.check, accuracy.check, substitute.check]


def run_bounced(battle, holder, move_id, victim):
    """Magic Bounce: `holder` uses the reflected status move on `victim` (no PP, no choice, cannot bounce again)."""
    effects = move_effects(move_id)
    ctx = MoveContext(battle, holder, move_id, moves_data()[move_id], effects, None, bounced=True)
    ctx.targets = [victim]
    battle.log_event("move", mon=holder.ref, move=move_id, bounced=True)
    for stage in STAGES[2:]:
        stage(ctx)
        if ctx.stopped or not ctx.targets:
            return
    hit.run(ctx)


def run_move(battle, user, move_id, chosen=None, pivot_to=None, blind=False):
    """Use the move; then note whether it failed, as Stomping Tantrum reads it the next turn (034, decision 058): a
    failure logged during it (it couldn't move, no target, Fake Out late, Protect chained...), or every target lost at
    the immunity or accuracy stage, and no damage dealt. Protected, absorbed or bounced is no failure.
    blind: nobody aimed it now (Instruct)."""
    before = battle.fails
    ctx = top = _run_move(battle, user, move_id, chosen, pivot_to, blind=blind)
    if ctx.used:
        user.facts.pop("focus", None)
    while ctx:                                               # the move, then the one it used (053)
        spent(ctx)
        locked.after(ctx)
        ctx = ctx.called
    ctx = top.called or top
    if user.fainted:
        user.volatiles.pop("helpinghand", None)
    user.move_failed = not ctx.dealt_total() and (battle.fails > before or (ctx.lost > 0 and not ctx.targets))
    return top


def spent(ctx):
    """What a move uses up whether it lands or not (053): the item thrown, the stockpile spat, the charge behind an Electric move."""
    from ..handlers.conditions import release
    from ..handlers.held import throw
    user = ctx.user
    if user.fainted:
        return
    if ctx.flung:
        throw(ctx)
    if ctx.used and ctx.effects.get("power") == "spit_up":
        release(ctx.battle, user)
    if ctx.move["type"] == "Electric" and ctx.move_id != "charge" and decisions.CHARGING not in user.volatiles:
        user.volatiles.pop("charge", None)


SHEER_KEYS = ("secondary", "lays", "shackles", "cures_burn")       # the extra effects Sheer Force trades for power


def fell_short(ctx):
    """The move had a target and did nothing to it (missed, protected, immune): what that costs its user (051). High Jump
    Kick: half its max HP. Steel Beam pays its half hit or miss."""
    user = ctx.user
    if user.fainted or user.ability == "magicguard":
        return
    if ctx.effects.get("crash"):
        user.take(max(1, user.max_hp // 2), cause="crash")
    elif ctx.effects.get("half_recoil"):
        user.take((user.max_hp + 1) // 2, cause=ctx.move_id)


def _run_move(battle, user, move_id, chosen=None, pivot_to=None, blind=False, caller=None):
    """caller: the context of the Sleep Talk or Copycat that uses this move. It takes no PP, nothing stops its user any more,
    and it goes by its caller's priority and Prankster."""
    effects = move_effects(move_id)
    sheer = user.ability == "sheerforce" and any(effects.get(k) for k in SHEER_KEYS)
    user.remove_volatile("glaiverush")                       # it lasts until its user's next move, even one it can't make (051)
    if move_id != "destinybond":
        user.volatiles.pop("destinybond", None)              # so does this, except that using it again fails (053)
    if sheer:
        effects = {k: v for k, v in effects.items() if k not in SHEER_KEYS}      # extra effects traded for x1.3 power
    move = arena.adjust_move(battle, moves_data()[move_id], effects, user)   # Weather Ball takes the weather's type
    if sheer:
        move = {**move, "sheer": True}
    if caller:
        move = {**move, "priority": caller.move["priority"]}
    ctx = MoveContext(battle, user, move_id, move, effects, chosen, pivot_to, blind=blind or bool(caller))
    ctx.pranked = caller.pranked if caller else user.ability == "prankster" and move["category"] == "Status"
    held = None if caller else decisions.locked_move(user)
    releasing = bool(held) and held[0] == move_id
    if caller:
        if decisions.fails_not_first_turn(user, move_id):
            battle.log_event("fail", mon=user.ref, move=move_id, reason="first_turn_only")
            return ctx
    elif not can_move.check(ctx):
        if held:
            user.remove_volatile(decisions.CHARGING)         # a user that can't move loses its charge
        return ctx
    ctx.used = True
    forms.take_stance(battle, user, move_id, move)           # Aegislash (042)
    battle.log_event("move", mon=user.ref, move=move_id, **({"called": caller.move_id} if caller else {}))
    if not caller:
        user.last_move = move_id
    ctx.before = battle.arena.get("last_used")
    calls.note(battle, user, move_id, chosen, bool(caller))
    if user.ability == "protean" and "protean" not in user.volatiles and move["type"] and "calls" not in effects and "future_sight" not in effects:
        user.volatiles["protean"] = list(user.types)         # remembered so it can be undone on switch-out
        user.types = [move["type"].lower()]
        user.volatiles.pop("addedtype", None)
        battle.log_event("ability", mon=user.ref, ability="protean", types="/".join(user.types))
    if using(user) in CHOICE_ITEMS and "choicelock" not in user.volatiles and not caller and move_id != "struggle":
        user.add_volatile("choicelock", move_id)
    if ctx.blind:
        targets.at_random(ctx)
    if releasing:
        user.remove_volatile(decisions.CHARGING)             # its PP was spent on the charge turn
    else:
        if not caller and move_id in user.pp:
            user.pp[move_id] = max(0, user.pp[move_id] - 1)
        if "lastresort" in user.moves and move_id in user.moves and not caller:
            user.volatiles["used"] = user.volatiles.get("used", 0) | 1 << user.moves.index(move_id)      # 053
        if "charge" in effects and charge.charge_turn(ctx):
            return ctx                                       # nothing to stop it yet: targets come on the hit
    if effects.get("self_faint") == "always":                # before it has a target, so a miss or Protect saves nobody (051)
        if decisions.damped(battle, user):
            battle.log_event("fail", mon=user.ref, move=move_id, reason="damp")
            return ctx
        helped = user.volatiles.get("helpinghand")
        user.faint()
        if helped:
            user.volatiles["helpinghand"] = helped           # an ally's Helping Hand still counts for this move
    for stage in STAGES:
        had = len(ctx.targets)
        stage(ctx)
        if stage in (commanding.check, immunity.check, accuracy.check):
            ctx.lost += had - len(ctx.targets)
        if ctx.smart and len(ctx.targets) < 2:
            ctx.smart = False                         # Dragon Darts: one target lost, both hits go to the other
        if ctx.stopped or not ctx.targets:
            if stage is not targets.resolve:
                fell_short(ctx)
            return ctx
    if effects.get("calls"):
        other = calls.picked(ctx)                     # Sleep Talk, Copycat: the whole of it is another move (053)
        if other:
            ctx.called = _run_move(battle, user, other, caller=ctx)
        else:
            battle.log_event("fail", mon=user.ref, move=move_id, reason="nothing_to_use")
        return ctx
    hit.run(ctx)
    berserk(ctx)
    fire(battle, "on_after_all_hits", ctx, ctx.sources(user) + ([f"item:{user.item}"] if using(user) else []))
    if ctx.effects.get("force_switch"):
        pivot.force_out(ctx)                          # Dragon Tail and Roar act before any Eject Button
    if ctx.move["category"] != "Status" and not ctx.move.get("sheer"):      # Sheer Force gives these up too (055)
        for t in list(ctx.targets):                   # Eject Button and Red Card: the holder was hit and survived
            if t is not user and using(t) and not t.fainted and ctx.damage.get(t.ref) and battle.on_field(t):
                ctx.current = t
                fire(battle, "on_after_hit_target", ctx, [f"item:{t.item}"])
    if pivot.emergency_exit_after_move(ctx):
        return ctx                                    # Emergency Exit calls off a pivot (037)
    if ctx.effects.get("pivot"):
        pivot.pivot(ctx)
    return ctx


def berserk(ctx):
    """Berserk: a target pushed from above half HP to half or less by this move gets +1 Sp. Atk."""
    from ..stages import change_stat
    for t in ctx.targets:
        dealt = ctx.damage.get(t.ref, 0)
        if t.ability == "berserk" and dealt and not t.fainted and t.hp * 2 <= t.max_hp < (t.hp + dealt) * 2:
            change_stat(ctx.battle, t, "spa", 1, source=t, cause="self")
