"""The set editor's rules, all of them: what `/api/edit` makes of a draft, what it refuses and what it previews.

A set is {species, ability, item, nature, sp, moves}. At turn 0 the game starts over with the new sets and the same
seed, so the leads come in again. Later, only the Pokemon whose set changed are rebuilt where they stand.
"""
from __future__ import annotations

from types import SimpleNamespace

from ..belief import reference
from ..engine import game
from ..engine.effects_table import check_ability, is_supported_move
from ..engine.errors import Unsupported
from ..engine.items import check_item
from ..engine.recorder import record_start
from ..engine.replay import restore, snapshot
from ..engine.steps import move_view, species_name
from ..engine.teams import SP_ORDER, build_mon, moves_data, parse_sp
from .. import stats as stats_mod
from . import api, board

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


def _teams(request, battle, preview):
    """The requested sets, checked for shape. In a preview a set may hold 4 slots, each a move id or null."""
    teams = request.get("teams")
    if not (isinstance(teams, list) and len(teams) == 2
            and all(isinstance(t, list) and len(t) == len(s.team) for t, s in zip(teams, battle.sides))):
        raise api.ApiError("send one set per Pokémon, both sides, in team order")
    out = []
    for team in teams:
        sets = []
        for wanted in team:
            moves = wanted.get("moves") if isinstance(wanted, dict) else None
            if not isinstance(moves, list) or len(moves) > 4 or not (preview or moves):
                raise api.ApiError("each Pokémon needs a set with 1 to 4 moves")
            item = wanted.get("item") or None
            if not all(isinstance(wanted.get(k), str) for k in TEXT) or not (item is None or isinstance(item, str)) \
                    or not all(isinstance(m, str) or (preview and m is None) for m in moves):
                raise api.ApiError("a set's species, ability, nature, sp and moves are strings")
            sets.append({**{k: wanted[k] for k in TEXT}, "item": item, "moves": list(moves)})
        out.append(sets)
    return out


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


def _problems(battle, teams):
    """(every refusal in board order, {(side, index)} of the sets that can't be built)."""
    texts, broken = [], set()
    for side, sets in enumerate(teams):
        seen = set()
        for i, wanted in enumerate(sets):
            for text, fatal in _set_problems(battle.sides[side].team[i], wanted):
                texts.append(text)
                if fatal:
                    broken.add((side, i))
            entry = reference.species_table().get(wanted["species"])
            if entry:
                if entry["species"] in seen:
                    texts.append("a side can't have the same species twice")
                seen.add(entry["species"])
    return texts, broken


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


def _hp_share(old, new_max):
    """The old HP's share of a new maximum: at least 1 unless it had fainted."""
    if old.fainted:
        return 0
    return old.hp if new_max == old.max_hp else max(1, round(old.hp / old.max_hp * new_max))


def _spec(wanted):
    return {**wanted, "moves": [m for m in wanted["moves"] if m is not None]}


def _start_over(battle, teams):
    """The game again from the start with these sets: the same seed and format, its opening recorded."""
    specs = []
    for side, sets in enumerate(teams):
        team = []
        for i, wanted in enumerate(sets):
            old, spec = battle.sides[side].team[i], _spec(wanted)
            if old.hp < old.max_hp:
                spec["hp"] = _hp_share(old, build_mon(spec, side, i).max_hp)
                if old.status and spec["species"] == old.species:
                    spec.update(status=old.status, status_turns=old.status_turns)
            team.append(spec)
        specs.append(team)
    return record_start(specs, battle.rng.seed, battle.format)


def _keep_effects(old, new):
    """The old effects that still make sense: none that names a move the new set lacks."""
    kept = dict(old.volatiles)
    lock = kept.get("choicelock")
    if lock is not None and (lock not in new.moves or new.item != old.item):
        del kept["choicelock"]
    for name in ("encore", "disable"):
        if name in kept and kept[name]["move"] not in new.moves:
            del kept[name]
    return kept


def _rebuild(battle, teams):
    """A copy of the battle with each changed Pokemon rebuilt in its place. Nothing happens on the field."""
    after = restore(snapshot(battle))
    for side, sets in enumerate(teams):
        for i, wanted in enumerate(sets):
            old = after.sides[side].team[i]
            if old.mega or _same(_spec(wanted), set_of(old)):
                continue
            new = build_mon(_spec(wanted), side, i)
            new.hp = _hp_share(old, new.max_hp)
            if new.species == old.species:
                new.status, new.status_turns = old.status, old.status_turns
                new.types, new.stages, new.turns_out = old.types, old.stages, old.turns_out
                new.volatiles = _keep_effects(old, new)
                new.last_move = old.last_move if old.last_move in new.moves else None
                new.pp.update({m: old.pp[m] for m in new.moves if m in old.pp})
            new._log = after.log_event
            after.sides[side].team[i] = new
    return after


def _made(battle, teams):
    """(the battle the sets make, its opening when the game started over)."""
    try:
        if battle.turn == 0:
            opening = _start_over(battle, teams)
            return opening.battle, opening
        after = _rebuild(battle, teams)
        game.validate_teams(after)
        return after, None
    except (Unsupported, KeyError, ValueError) as e:
        raise api.ApiError(str(e)) from None


def _preview(battle, teams, texts, broken):
    """The board the real edit would give. A set that can't be built shows as it is now."""
    buildable = [[set_of(battle.sides[s].team[i]) if (s, i) in broken else wanted for i, wanted in enumerate(sets)]
                 for s, sets in enumerate(teams)]
    try:
        after, _ = _made(battle, buildable)
    except api.ApiError as e:
        return {"board": board.board(battle), "field": board.field(battle), "problems": texts or [str(e)]}
    shown = board.board(after)
    for side, sets in enumerate(teams):
        for i, wanted in enumerate(sets):
            if (side, i) in broken:
                continue
            mon, built = battle.sides[side].team[i], {m["id"]: m for m in shown[side][i]["moves"]}
            shown[side][i]["moves"] = [              # a draft's slots stay where they are; an empty one is null
                None if m is None else {**built[m], "bad": True} if _unlearnable(mon, wanted["species"], m) else built[m]
                for m in wanted["moves"]]
    return {"board": shown, "field": board.field(after), "problems": texts}


def edit(request):
    preview = request.get("preview") is True
    battle = api.load(request)
    teams = _teams(request, battle, preview)
    texts, broken = _problems(battle, teams)
    if preview:
        return _preview(battle, teams, texts, broken)
    if texts:
        raise api.ApiError(texts[0])
    after, opening = _made(battle, teams)
    return api.start_node(opening) if opening else api.node(after, log=[])
