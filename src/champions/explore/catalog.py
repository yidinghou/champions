"""What the set editor can offer and how common each choice is, for the page's start-up data.

What can be picked comes from the engine's own tables; how common it is comes from the usage priors the solver
already uses, read from the committed snapshots. The page draws from this; it decides no rule.
"""
from __future__ import annotations

import json
from functools import lru_cache
from types import SimpleNamespace

from .. import stats as stats_mod
from ..belief import reference
from ..belief.names import NameIndex
from ..belief.prior import load_priors
from ..engine import labels, mega
from ..engine.effects_table import check_ability, is_supported_ability, is_supported_move
from ..engine.errors import Unsupported
from ..engine.items import is_supported_item
from ..engine.steps import species_name
from ..engine.teams import DATA, key, moves_data
from ..sources import common
from . import board

NO_ABILITY = "noability"
SMALLEST_SHARE = .005
NATURES_KEPT, SPREADS_KEPT = 6, 10
POOL_MIN_USE, POOL_MIN_MOVES = 1.0, 2       # a random team's Pokemon: on 1% of teams, 2+ common moves we can play


def _top(shares, n=None):
    """{key: share} without the tiny ones, biggest first, at most n."""
    kept = sorted(((k, v) for k, v in shares.items() if k and v >= SMALLEST_SHARE), key=lambda t: -t[1])
    return {k: round(v, 4) for k, v in kept[:n]}


def _sum(pairs):
    out = {}
    for k, v in pairs:
        out[k] = out.get(k, 0.0) + v
    return out


def _description(entry):
    return entry.get("short_desc") or ""


def _stone_taken(species, stone):
    """Whether the engine takes this species' Mega Stone, or None if the stone isn't this species'."""
    form = mega.form_for(SimpleNamespace(item=stone, species=species))
    if not form:
        return None
    try:
        check_ability(mega.form_ability(form))
    except Unsupported:
        return False
    return True


def _species(table, learnsets, stones):
    out = []
    for name, entry in table.items():
        if entry["is_mega"]:
            continue
        abilities = list(entry["abilities"]) + ([entry["hidden_ability"]] if entry.get("hidden_ability") else [])
        taken = {stone: _stone_taken(name, stone) for stone in stones}
        out.append({"id": name, "name": species_name(name), "types": list(entry["types"]),
                    "abilities": list(dict.fromkeys(key(a) for a in abilities)),
                    "hp": stats_mod.level50(entry["stats"])["hp"], "icon": (board.ICONS / f"{name}.png").is_file(),
                    "stones": {s: ok for s, ok in taken.items() if ok is not None},
                    "learn": sorted(m for m in learnsets.get(name, ()) if m in moves_data())})
    return out


def _tail_source(names):
    """{species: its Pikalytics entry}: the longer move list and the share of tournament teams."""
    snapshot = common.load("pikalytics", "doubles") or {"pokemon": {}}
    out = {}
    for name, entry in snapshot["pokemon"].items():
        slug = names.resolve(name)
        if slug and "mega" not in name.lower().split("-"):
            out.setdefault(slug, entry)
    return out


def _usage(species, book, tails):
    out = {}
    for one in species:
        name = one["id"]
        prior, found = book.get(name), book.entry(name)
        if prior is None or found is None:
            continue
        source, entry = found
        tournament = tails.get(name) or {}
        moves = _top(_sum((m, p) for combo, p in prior.moves.items() for m in combo))
        playable = {m for m in one["learn"] if is_supported_move(m)}
        tail = {key(m): pct / 100 for m, pct in (tournament.get("moves") or {}).items()}
        out[name] = {"rank": entry.get("rank") if source == "munchstats" else None,
                     "use": tournament.get("usage") or 0, "src": source, "as_of": entry.get("as_of"), "moves": moves,
                     "tail": _top({m: p for m, p in tail.items() if m in playable and m not in moves}),
                     "items": _top(_sum((item, p) for (item, _, _), p in prior.ia.items())),
                     "abilities": _top({key(a): pct / 100 for a, pct in (entry.get("abilities") or {}).items()}),
                     "natures": _top(_sum((n, p) for (n, _), p in prior.ns.items()), NATURES_KEPT),
                     "spreads": _top(_sum((s, p) for (_, s), p in prior.ns.items()), SPREADS_KEPT)}
    return out


def _pool(species, usage):
    """[[species, weight]] Random team and the species die draw from, weighted by share of tournament teams."""
    learn = {s["id"]: set(s["learn"]) for s in species}
    out = []
    for name, u in usage.items():
        playable = [m for m in u["moves"] if m in learn[name] and is_supported_move(m)]
        if u["use"] >= POOL_MIN_USE and len(playable) >= POOL_MIN_MOVES:
            out.append([name, u["use"]])
    return out


def _natures():
    index = {name: n for n, name in enumerate(stats_mod.STATS)}
    shifted = {nature: [index[up], index[down]] for nature, (up, down) in stats_mod._UP_DOWN.items()}
    return {**shifted, **{nature: None for nature in sorted(stats_mod.NEUTRAL)}}     # None: raises and lowers nothing


@lru_cache(maxsize=1)
def catalog():
    """Built once per process."""
    names = NameIndex()
    book = load_priors(names=names)
    table, items = reference.species_table(), reference.items()
    stones = [i for i in items if reference.is_mega_stone(i)]
    species = _species(table, reference.learnsets(), stones)
    usage = _usage(species, book, _tail_source(names))
    ability_data = {key(k): v for k, v in json.loads((DATA / "abilities.json").read_text())["abilities"].items()}
    abilities = {a: {"name": labels.ability_name(a), "desc": _description(ability_data.get(a, {}))}
                 for a in sorted(set(ability_data) | {a for s in species for a in s["abilities"]})}
    abilities[NO_ABILITY] = {"name": "No ability", "desc": "Stands in for an ability the engine doesn't simulate."}
    moves = {}
    for m in sorted({m for s in species for m in s["learn"]}):
        data = moves_data()[m]
        moves[m] = {"move": labels.move_name(m), "type": (data["type"] or "").lower(), "cat": data["category"].lower(),
                    "bp": data["base_power"], "pp": data["pp"],
                    "acc": True if data["accuracy"] is True else data["accuracy"], "desc": _description(data)}
    return {"species": species, "usage": usage, "pool": _pool(species, usage), "warnings": book.warnings,
            "moves": moves, "abilities": abilities,
            "items": {i: {"name": labels.item_name(i), "desc": _description(v)} for i, v in items.items()},
            "can": {"moves": [m for m in moves if is_supported_move(m)],
                    "abilities": [a for a in abilities if a == NO_ABILITY or is_supported_ability(a)],
                    "items": [i for i in items if i not in stones and is_supported_item(i)]},
            "natures": _natures()}
