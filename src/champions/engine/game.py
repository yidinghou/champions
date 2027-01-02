"""The turn loop. A game is a function of (teams, seed, choices): same inputs, same log."""
from __future__ import annotations

import itertools

from . import handlers  # noqa: F401  (registers handlers)
from dataclasses import replace

from .actions import Move, Switch
from .decisions import locked_move
from .effects_table import check_ability, move_effects
from .pretty import move_name
from .items import check_item, update_all
from .game_hooks import replaceable
from .hooks import fire
from .pipeline import run_move
from . import calls, commander, decisions, forms, hazards, mega, pivot, rooms, volatiles, wish
from .teams import build_battle, moves_data
from .turn import order_actions, resort, run_residuals, speed

MAX_TURNS = 100


def validate_teams(battle):
    for side in battle.sides:
        for m in side.team:
            check_ability(m.ability)
            check_item(m.item)
            form = mega.form_for(m)
            if form:
                check_ability(mega.form_ability(form))      # a Mega form with an unmodeled ability is rejected up front
            for mv in m.moves:
                move_effects(mv)


def start(teams, seed=0, format="doubles", rng=None):
    b = build_battle(teams, seed, format, rng)
    validate_teams(b)
    open_battle(b, seed)
    return b


def open_battle(b, seed):
    """The leads come in: all of them are on the field, then what their arrival sets off, fastest first."""
    entering = [m for s in b.sides for _, m in s.alive_active()]
    for m in entering:
        forms.take_illusion(b, m)
    b.log_event("start", format=b.format, seed=seed)
    b.arena["moved"] = []
    for m in sorted(entering, key=lambda m: -speed(b, m)):   # TODO: random speed ties
        send_in(b, m)
    update_all(b)                                            # seeds, herbs and berries that are ready on entry
    forget_facts(b)


def send_in_ability(battle, mon):
    """The mon's ability starts (on entry, or when a Mega Evolution gives it a new one)."""
    fire(battle, "on_switch_in", mon, [f"ability:{mon.ability}"])


def send_in(battle, mon):
    mon.turns_out = 0
    rooms.arrive(battle, mon)
    wish.arrive(battle, mon)                                 # before the hazards (051)
    hazards.on_entry(battle, mon)                            # before its ability (038)
    if not mon.fainted and mon.ability == "imposter":
        forms.imposter(battle, mon)                          # not when Skill Swap gives it (053)
    elif not mon.fainted:
        send_in_ability(battle, mon)


def can_use(battle, mon, move_id):
    """May `mon` choose this move of its own now?"""
    return (volatiles.can_choose(mon, move_id, moves_data()[move_id]) and volatiles.choice_allows(mon, move_id)
            and not decisions.imprisoned(battle, mon, move_id))


def legal_choices(battle, side):
    """Every Move and Switch the side could choose, per active slot (simple: all foes as targets)."""
    out = []
    s = battle.sides[side]
    for slot, mon in s.alive_active():
        if decisions.cannot_act(mon):
            continue                                          # inside its Dondozo (036), or recharging (037)
        locked = locked_move(mon)
        if locked:
            out.append(Move(side, slot, *locked))            # the release is the only choice
            continue
        foes = [(1 - side, fslot) for fslot, _ in battle.sides[1 - side].alive_active()] or [(1 - side, 0)]
        allies = [(side, aslot) for aslot, m in s.alive_active() if m is not mon]
        open_ = [mv for mv in mon.moves if can_use(battle, mon, mv)]
        if not open_:
            out.append(Move(side, slot, "struggle"))         # 053
        for mv in open_:
            aims = allies if allies and move_effects(mv).get("aims_at_ally") else foes      # Heal Pulse: my ally (037)
            if moves_data()[mv]["target"] == "randomNormal":
                aims = [None]                                                                 # Outrage picks its own (053)
            elif moves_data()[mv]["target"] == "adjacentAllyOrSelf":
                aims = [(side, slot), *allies]                                                # Acupressure (053)
            elif aims is foes:
                aims = foes + [(side, a) for _, a in allies if move_effects(mv).get("pollen_puff")
                               or decisions.ally_hit_pays(battle, mon, s.mon_at(a), mv)]
            for aim in aims:
                bench = [i for i, m in enumerate(s.team) if not m.fainted and i not in s.active]
                named = bench if move_effects(mv).get("pivot") else \
                    [i for i, m in enumerate(s.team) if m.fainted] if move_effects(mv).get("revive") else []
                pivots = named if len(named) > 1 else [None]      # name the replacement, or whom to bring back (051)
                for pv in pivots:
                    out.append(Move(side, slot, mv, aim, pivot_to=pv))
                    if mega.can_evolve(battle, mon):
                        out.append(Move(side, slot, mv, aim, mega=True, pivot_to=pv))
        for i, m in enumerate(s.team):
            if not m.fainted and i not in s.active and not volatiles.is_trapped(mon, battle):
                out.append(Switch(side, slot, i))
    return out


def _releases(choice, move_id, target):
    """Is this choice the release of a charge: that move at that slot, with nothing else asked for?"""
    return (isinstance(choice, Move) and choice.move == move_id and not choice.mega and choice.pivot_to is None
            and (tuple(choice.target) if choice.target else None) == target)


def validate(battle, choices):
    seen = set()
    for c in choices:
        mon = battle.mon(c.side, c.slot)
        if mon is None or mon.fainted:
            raise ValueError(f"no active mon at side {c.side} slot {c.slot}")
        if (c.side, c.slot) in seen:
            raise ValueError(f"two choices for side {c.side} slot {c.slot}")
        seen.add((c.side, c.slot))
        if commander.inside(mon):
            raise ValueError(f"{mon.species.replace('-', ' ').title()} is inside Dondozo and can't act")
        if "mustrecharge" in mon.volatiles:
            raise ValueError(f"{mon.species.replace('-', ' ').title()} must recharge and can't act")
        locked = locked_move(mon)
        if locked and not _releases(c, *locked):
            move_id, target = locked
            how = "charging" if decisions.CHARGING in mon.volatiles else "in the middle of"
            raise ValueError(f"{mon.species.replace('-', ' ').title()} is {how} {move_name(move_id)} "
                             f"and must use it at {list(target) if target else 'no target'}")
        if isinstance(c, Switch):
            s = battle.sides[c.side]
            if not 0 <= c.to < len(s.team) or s.team[c.to].fainted or c.to in s.active:
                raise ValueError(f"illegal switch to {c.to}")
            if volatiles.is_trapped(mon, battle):
                raise ValueError(f"{mon.species} is trapped and cannot switch")
            continue
        if locked:
            continue                                      # maybe a move that Copycat used: it needn't know it (053)
        if c.move == "struggle":
            if any(can_use(battle, mon, mv) for mv in mon.moves):
                raise ValueError(f"{mon.species} can still use a move: no Struggle")
            continue
        if c.move not in mon.moves:
            raise ValueError(f"{mon.species} does not know {c.move}")
        move_effects(c.move)  # Unsupported if not modeled
        if c.pivot_to is not None:
            s = battle.sides[c.side]
            back = bool(move_effects(c.move).get("revive"))                     # Revival Blessing names one that fainted (051)
            if not 0 <= c.pivot_to < len(s.team) or s.team[c.pivot_to].fainted != back or (c.pivot_to in s.active and not back):
                raise ValueError(f"illegal pivot target {c.pivot_to}")
        if not volatiles.choice_allows(mon, c.move):
            raise ValueError(f"{mon.species} is locked into {mon.volatiles['choicelock']} by its Choice item")
    mega.check_choice(battle, choices)


def run_switch(battle, act, cause=None, passing=None):
    """Swap the mon in a slot. cause: the move that made it happen (log only). passing: Baton Pass's payload,
    {"stages": ..., "volatiles": ...}, given to the replacement before its entry effects run."""
    s = battle.sides[act.side]
    old = s.mon_at(act.slot)
    if old is not None:
        if old.ability == "regenerator" and not old.fainted:
            old.heal(old.max_hp // 3, cause="regenerator")
        if old.ability == "naturalcure" and old.status and not old.fainted:
            old.cure_status()
        forms.leave(old)
        old.clear_on_switch()
    come_in(battle, act, cause, passing)


def come_in(battle, act, cause=None, passing=None):
    """Someone takes a slot nobody stands in: the second half of a switch."""
    s = battle.sides[act.side]
    s.active[act.slot] = act.to
    s.came_in(act.slot, act.to)
    new = s.team[act.to]
    forms.take_illusion(battle, new)
    battle.log_event("switch", mon=new.ref, slot=act.slot, cause=cause)
    if passing:
        new.stages.update(passing["stages"])
        for name, value in passing["volatiles"].items():
            new.add_volatile(name, value)
        if "gastroacid" in passing["volatiles"]:             # the newcomer's ability is held down, if it can be (053)
            new.borrow_ability("noability") if replaceable(new.ability) else new.remove_volatile("gastroacid")
    send_in(battle, new)
    update_all(battle)


def run_action(battle, act):
    mon = battle.mon(act.side, act.slot)
    if isinstance(act, Switch):
        return run_switch(battle, act)
    told = getattr(battle, "after_action", None)
    if told and told.nothing(battle, mon):            # a real game's move the engine doesn't have, or one that failed (052)
        return
    target = tuple(act.target) if act.target else None
    move_id = act.move if locked_move(mon) else volatiles.forced_move(mon, act.move)     # a charge comes first
    ctx = run_move(battle, mon, move_id, target, getattr(act, "pivot_to", None))
    if "protect" not in move_effects(ctx.called.move_id if ctx.called else act.move):
        mon.volatiles.pop("protect_chain", None)      # the Protect chain breaks on any other move
    if "ally_switch" not in move_effects(act.move):
        mon.volatiles.pop("switch_chain", None)       # so does Ally Switch's (042)
    if battle.on_field(mon):                          # not if an Eject Button or Red Card moved it out
        mon.turns_out += 1
    battle.arena["moved"].append(mon.ref)


def check_winner(battle):
    alive = [s.has_living() for s in battle.sides]
    if all(alive):
        return None
    if any(alive):
        battle.winner = alive.index(True)
    else:                                             # both sides are out: whoever fainted last wins (051)
        last = max((m for s in battle.sides for m in s.team), key=lambda m: m.fell)
        battle.winner = last.side if last.fell else -1
    battle.log_event("win", side=battle.winner)
    return battle.winner


def _empty_slots(battle, side):
    """The slots of `side` whose Pokémon fainted this turn and that someone could fill."""
    s = battle.sides[side]
    waiting = [i for i, m in enumerate(s.team) if not m.fainted and i not in s.active]
    slots = [slot for slot, idx in enumerate(s.active) if idx is not None and s.team[idx].fainted]
    return slots, waiting


def waiting_options(battle, side):
    """What `side` can choose when its Pokémon have fainted and others wait on the bench: every way the waiting ones can
    fill the empty slots, each a list of Switch choices (slot order). A side with fewer waiting than empty slots fills
    the left slots only. None when there is nothing to choose: nobody fainted, or nobody waits."""
    slots, waiting = _empty_slots(battle, side)
    if not slots or not waiting:
        return None
    n = min(len(slots), len(waiting))
    return [[Switch(side, slot, to) for slot, to in zip(slots, picked)]
            for picked in itertools.permutations(waiting, n)]


def request_replacements(battle, hold=None):
    """KO'd actives are replaced by the first living bench mon. hold: a side that is to choose its own replacements:
    while it has someone to choose, nobody comes in; `finish_replacement` then sends in both sides'. With hold=None, or
    when the held side has nothing to choose, this is what it always was."""
    if hold is not None and waiting_options(battle, hold) is not None:
        return
    for si in range(len(battle.sides)):
        request_replacements_for(battle, si)


def request_replacements_for(battle, si):
    """One side's KO'd actives, replaced by the first living bench mon (or left empty when nobody is left)."""
    s = battle.sides[si]
    told = getattr(battle, "told_sends", None)                  # a real game says who was sent in: {(side, slot): index}
    waiting = 0                                                 # slots before this one still waiting to hear who came in
    for slot, idx in enumerate(s.active):
        if idx is not None and s.team[idx].fainted:
            bench = [i for i, m in enumerate(s.team) if not m.fainted and i not in s.active]
            if len(bench) <= waiting:
                bench = []                                      # the ones left are spoken for: the left slots fill first
            while bench:
                pick = bench[0]
                if told is not None:
                    battle.sends = [*getattr(battle, "sends", []), {"side": si, "slot": slot, "options": list(bench)}]
                    if (si, slot) in told and told[(si, slot)] is None:
                        waiting += 1
                        break                                         # not said yet: the slot waits
                    pick = told.get((si, slot)) if told.get((si, slot)) in bench else pick
                run_switch(battle, Switch(si, slot, pick))
                if not s.team[pick].fainted:
                    break
                bench = [i for i, m in enumerate(s.team) if not m.fainted and i not in s.active]   # fainted to a hazard
            else:
                s.active[slot] = None


def finish_replacement(battle, side, pick):
    """After a turn played with `hold=side`: send in `pick` (one of `waiting_options`) for that side and the next in
    bring order for the other, in the order the game always sends them (Player 1 first)."""
    if pick not in (waiting_options(battle, side) or []):
        raise ValueError("not a legal replacement")
    for si, s in enumerate(battle.sides):
        if si == side:
            for choice in pick:
                run_switch(battle, choice)
            request_replacements_for(battle, si)                  # nobody left to fill a slot, or one fainted to a hazard

        else:
            request_replacements_for(battle, si)
    check_winner(battle)
    forget_facts(battle)
    return battle


def forget_facts(battle):
    """The turn is over: what happened to each Pokémon during it no longer counts (053)."""
    for side in battle.sides:
        for m in side.team:
            m.facts = {}


def _end_order(battle):
    """Forget what only matters while the turn's actions run."""
    for name in ("pending", "choices", "swapped", "after_you", "quashed", "queue", "round", "instructed"):
        battle.arena.pop(name, None)


def get_ready(battle, queue, chosen_by):
    """After the switches and the Mega Evolutions, before the first move: whoever chose Focus Punch or Beak Blast shows it (053)."""
    for a in queue:
        mon = chosen_by[(a.choice.side, a.choice.slot)]
        kind = move_effects(a.choice.move).get("focus")
        if kind and not mon.fainted and battle.on_field(mon):
            mon.facts["focus"] = kind
            battle.log_event("focus", mon=mon.ref, move=a.choice.move)


def play_turn(battle, choices, hold=None):
    validate(battle, choices)                         # refuse bad choices before anything changes
    battle.turn += 1
    battle.arena["moved"] = []
    battle.log_event("turn", number=battle.turn)
    after_action = getattr(battle, "after_action", None)      # a real game's cards and corrections (spec 023)
    chosen_by = {(c.side, c.slot): battle.mon(c.side, c.slot) for c in choices}
    battle.arena["choices"] = {(c.side, chosen_by[(c.side, c.slot)].idx): c.move for c in choices if isinstance(c, Move)}   # by place: a Mega changes the name
    queue = order_actions(battle, choices)
    readied = False
    while queue:
        queue = resort(battle, queue, chosen_by)      # Speed is re-read after every action
        queue = [a for a in queue if not commander.inside(chosen_by[(a.choice.side, a.choice.slot)])]   # gone in: cancelled
        if not queue:
            break
        if queue[0].kind == 2 and not readied:
            readied = True
            get_ready(battle, queue, chosen_by)
        act = queue.pop(0)
        battle.arena["pending"] = sum(1 for a in queue if a.kind != 1)     # actions still to come (a Mega is not one)
        battle.arena["queue"] = [[a.choice.side, chosen_by[(a.choice.side, a.choice.slot)].idx] for a in queue if a.kind == 2]      # Round
        c = act.choice
        slot = decisions.slot_now(battle, c.side, c.slot)
        mon = battle.mon(c.side, slot)
        if mon is None or mon.fainted:
            continue                                  # KO'd earlier this turn: loses its action
        if mon is not chosen_by[(c.side, c.slot)]:
            continue                                  # switched out earlier this turn (Eject Button, Red Card): its choice lapses
        if act.kind == 2 and (mon.side, mon.idx) not in battle.arena["choices"]:
            continue                                  # it fainted, and Revival Blessing brought it back: no move this turn (051)
        if act.kind == 1:
            mega.evolve(battle, mon)
            update_all(battle)
            continue                                  # its move comes later in the queue
        if after_action:
            after_action.begins(battle, c)
        if battle.arena.get("after_you") == [mon.side, mon.idx]:
            battle.arena.pop("after_you")             # its turn has come (051)
        run_action(battle, c if slot == c.slot else replace(c, slot=slot))
        update_all(battle)
        if calls.again(battle):                           # Instruct (053)
            update_all(battle)
        if after_action:
            after_action(battle, c)
        if check_winner(battle) is not None:
            _end_order(battle)
            return battle
    _end_order(battle)
    hp_before = {m.ref: m.hp for s in battle.sides for _, m in s.alive_active()}
    run_residuals(battle)
    for s in battle.sides:                            # Emergency Exit after end-of-turn damage (037)
        for _, m in list(s.alive_active()):
            if pivot.exits(battle, m, hp_before.get(m.ref, 0)):
                pivot.emergency_exit(battle, m)
    for side in battle.sides:                         # this turn's failures are the turn before's now (034)
        for m in side.team:
            m.failed_last_turn, m.move_failed = m.move_failed, False
    update_all(battle)
    if after_action:
        after_action(battle, None)
    request_replacements(battle, hold)
    check_winner(battle)
    forget_facts(battle)
    return battle


def run_to_end(teams, seed, policy, format="doubles", max_turns=MAX_TURNS):
    b = start(teams, seed, format)
    while b.winner is None and b.turn < max_turns:
        play_turn(b, policy(b))
    return b
