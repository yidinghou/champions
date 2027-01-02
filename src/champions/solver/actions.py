"""Joint actions: one choice per active slot, for a whole side."""
import itertools
from dataclasses import replace

from ..engine import decisions, game
from ..engine.actions import Move, Switch
from ..engine.teams import moves_data

CHOOSES_TARGET = {*decisions.SINGLE_TARGET, "adjacentAllyOrSelf"}     # the other target kinds (self, spread, field) ignore the chosen target


def slot_choices(battle, side):
    """{slot: [choices]}: the options every solver path considers. They are the engine's legal choices without the
    duplicates (the engine lists a move once per foe even when it hits no chosen target: self, spread, field) and
    without any move the engine says is sure to fail, unless that would leave the slot with nothing."""
    per_slot, seen = {}, set()
    for c in game.legal_choices(battle, side):
        if isinstance(c, Move) and decisions.target_kind(battle, battle.sides[side].mon_at(c.slot), c.move) not in CHOOSES_TARGET:
            key = (c.slot, c.move, c.mega, c.pivot_to)            # who comes in, or back, is a choice of its own (051)
            if key in seen:
                continue
            seen.add(key)
        per_slot.setdefault(c.slot, []).append(c)
    for slot, choices in per_slot.items():
        user = battle.sides[side].mon_at(slot)
        can_work = [c for c in choices if not (isinstance(c, Move) and decisions.fails_not_first_turn(user, c.move))]
        per_slot[slot] = can_work or choices
    return per_slot


def at_anyone(battle, side, options):
    """One slot's single-target moves aimed where `options` don't aim them: at its own ally (Beat Up at a Weak Armor
    Armarouge), or a foe for a move meant for an ally. Legal, and real players do it, so a real game's log takes them; the
    search doesn't weigh them."""
    out = []
    for c in options:
        mon = battle.sides[side].mon_at(c.slot)
        if isinstance(c, Move) and not c.target and moves_data()[c.move]["target"] == "randomNormal":
            out += [replace(c, target=(1 - side, slot)) for slot, _ in battle.sides[1 - side].alive_active()]      # which foe Outrage went for (053)
            continue
        if not (isinstance(c, Move) and c.target):
            continue
        if decisions.locked_move(mon) or decisions.target_kind(battle, mon, c.move) not in decisions.SINGLE_TARGET:
            continue
        for s in (1 - side, side):
            for slot, m in battle.sides[s].alive_active():
                other = replace(c, target=(s, slot))
                if m is not mon and other not in options and other not in out:
                    out.append(other)
    return out


def refusal(battle, combo):
    """Why `combo` (one choice per slot, one side) isn't a legal joint action, in words; None if it is. The one rule
    for joint actions: `joint_actions` and the play page's lock-in both use it."""
    targets = [c.to for c in combo if isinstance(c, Switch)]
    for to in targets:
        if targets.count(to) > 1:
            mon = battle.sides[combo[0].side].team[to]
            return f"Both can't switch to {mon.species.replace('-', ' ').title()}"
    if sum(1 for c in combo if isinstance(c, Move) and c.mega) > 1:
        return "Only one Pokémon can Mega Evolve a turn"
    return None


def joint_actions(battle, side):
    """Every legal combination of per-slot choices for `side` (two slots may not switch to the same mon)."""
    per_slot = slot_choices(battle, side)
    return [list(combo) for combo in itertools.product(*per_slot.values()) if refusal(battle, combo) is None]


def _name(species, base_names):
    """Display name; with base_names a Mega form shows as its base species (labels that must match across games)."""
    if base_names:
        from ..belief.reference import species_table
        species = species_table().get(species, {}).get("species", species)
    return species.title()


def describe(battle, combo, base_names=False):
    """Readable label for a joint action. One slot: 'earthquake'. Two slots: 'Garchomp earthquake + Incineroar fakeout->Gengar'
    (names are added only when needed to tell the slots apart, targets only when there is a choice of foe)."""
    parts = []
    for c in combo:
        mon = battle.sides[c.side].mon_at(c.slot)
        name = _name(mon.species, base_names) + " " if len(combo) > 1 else ""
        if isinstance(c, Switch):
            parts.append(f"{name}switch to {battle.sides[c.side].team[c.to].species.title()}")
            continue
        text = c.move
        if decisions.target_kind(battle, mon, c.move) in CHOOSES_TARGET and len(battle.sides[c.target[0]].alive_active()) > 1:
            foe = battle.mon(*c.target)
            text += "->" + (_name(foe.species, base_names) if foe else "?")
        parts.append(name + text)
    return " + ".join(parts)
