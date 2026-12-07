"""What is wrong with a team file's sets: the rules the play page's team screen shows as problems.

A set is {species, ability, item, nature, sp, moves}."""
from __future__ import annotations

from types import SimpleNamespace

from ..belief import reference
from ..engine.effects_table import check_ability, is_supported_move
from ..engine.errors import Unsupported
from ..engine.items import check_item
from ..engine.steps import move_view, species_name
from ..engine.teams import SP_ORDER, moves_data, parse_sp
from .. import stats as stats_mod

TEXT = ("species", "ability", "nature", "sp")


def set_of(mon):
    """A Pokemon's set as it is now."""
    return {"species": mon.species, "ability": mon.ability, "item": mon.item, "nature": mon.nature,
            "sp": "/".join(str(mon.sp.get(stat, 0)) for stat in SP_ORDER), "moves": list(mon.moves)}


def _same(a, b):
    """Whether two sets are the same one, however the stat points are written."""
    try:
        points = [parse_sp(x["sp"]) for x in (a, b)]
    except ValueError:
        return False
    keys = ("species", "ability", "item", "nature", "moves")
    return all(a[k] == b[k] for k in keys) and {k: v for k, v in points[0].items() if v} == \
        {k: v for k, v in points[1].items() if v}


def _unlearnable(mon, species, move):
    """Whether an edit would give `species` a move it can't learn. A move the Pokemon already has is left alone: a
    case may give it a made-up one."""
    held = mon.moves if species == mon.species else ()
    return move not in held and not reference.can_learn(species, move)


def _set_problems(mon, wanted):
    """What is wrong with one Pokemon's new set: [(text, whether it can't even be built)]."""
    moves = [m for m in wanted["moves"] if m is not None]
    if mon.mega:
        changed = not _same({**wanted, "moves": moves}, set_of(mon))
        return [(f"{species_name(mon.species)} has Mega Evolved, so its set can't change now", True)] if changed else []
    species = wanted["species"]
    if species not in reference.species_table() or reference.species_table()[species]["is_mega"]:
        return [(f"unknown species: {species}", True)]
    name, out = species_name(species), []
    if not moves:
        out.append((f"{name} has no moves", False))
    if len(set(moves)) < len(moves):
        out.append((f"{name} has the same move twice", False))
    unknown = [m for m in moves if m not in moves_data()]
    out += [(f"unknown move: {m}", True) for m in unknown]
    out += [(f"{name} can't learn {move_view(m, None)['move']}", False) for m in moves
            if m not in unknown and _unlearnable(mon, species, m)]
    try:
        check_ability(wanted["ability"])
        check_item(wanted["item"])
        for m in moves:
            if m not in unknown and not is_supported_move(m):
                raise Unsupported(f"move not modeled: {m}")
    except Unsupported as e:
        out.append((str(e), True))
    try:
        stats_mod.level50(reference.species_table()[species]["stats"], wanted["nature"], parse_sp(wanted["sp"]))
    except ValueError as e:
        out.append((str(e), True))
    return out


def set_problems(sets, held=()):
    """What is wrong with each of one side's sets, no battle needed: a list of texts per set, in the words `edit` uses.
    held: the sets as they are now, by position: a move a held set already has is left alone, as in a case that gave it
    a made-up one."""
    out, seen = [], set()
    for i, wanted in enumerate(sets):
        try:
            moves = [m for m in wanted["moves"] if m is not None]
            if not all(isinstance(wanted[k], str) for k in TEXT) or not (wanted["item"] is None or isinstance(wanted["item"], str)):
                raise TypeError
        except (KeyError, TypeError):
            out.append(["a set needs a species, ability, item, nature, sp and moves"])
            continue
        was = held[i] if i < len(held) and isinstance(held[i], dict) else {}
        stand_in = SimpleNamespace(mega=False, species=was.get("species", wanted["species"]), moves=was.get("moves", []))
        texts = [text for text, _ in _set_problems(stand_in, {**wanted, "moves": moves})]
        entry = reference.species_table().get(wanted["species"])
        if entry:
            if entry["species"] in seen:
                texts.append("a side can't have the same species twice")
            seen.add(entry["species"])
        out.append(texts)
    return out


def team_problems(sets, held=()):
    """Every refusal for one side's sets, in set order (see `set_problems`)."""
    return [text for texts in set_problems(sets, held) for text in texts]
