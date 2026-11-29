"""What the page draws: the board, the field and a slot's view of a choice. The one board builder.

`mon_record` is the per-Pokemon record a board is drawn from; `board_mon` turns a record into what the card draws.
"""
from __future__ import annotations

import base64
from pathlib import Path

from ..engine import labels
from ..engine.actions import Switch
from ..engine.teams import moves_data

ICONS = Path(__file__).resolve().parents[3] / "sources" / "icons"
TYPEICONS = ICONS.parent / "typeicons"
SPREAD_FOES = ("allAdjacentFoes", "randomNormal")
PICKS_TARGET = ("normal", "any", "adjacentFoe", "adjacentAllyOrSelf")
STAT_KEYS = ("hp", "atk", "def", "spa", "spd", "spe")
SP_NAMES = ("hp", "attack", "defense", "special-attack", "special-defense", "speed")


def mon_record(mon, slot):
    """The plain facts about one Pokemon that a board is drawn from. slot: its field slot, None on the bench."""
    return {"ref": mon.ref, "species": mon.species, "types": list(mon.types), "ability": mon.ability, "item": mon.item,
            "moves": [{"id": m, "pp": mon.pp.get(m)} for m in mon.moves], "hp": mon.hp, "max_hp": mon.max_hp,
            "status": mon.status, "stages": {k: v for k, v in mon.stages.items() if v}, "slot": slot,
            "fainted": mon.fainted}


def species_name(species):
    return species.replace("-", " ").title()


def move_view(move_id, pp):
    data = moves_data()[move_id]
    return {"id": move_id, "move": labels.move_name(move_id), "type": (data["type"] or "").lower(),
            "cat": data["category"].lower(), "bp": data["base_power"], "pp": pp, "max": data["pp"]}


def board_mon(record):
    return {"name": species_name(record["species"]), "species": record["species"], "types": record["types"],
            "hp": record["hp"], "max": record["max_hp"], "status": record["status"],
            "active": record["slot"] is not None, "slot": record["slot"], "boosts": record["stages"],
            "ability": labels.ability_name(record["ability"]),
            "item": labels.item_name(record["item"]) if record["item"] else None,
            "moves": [move_view(m["id"], m["pp"]) for m in record["moves"]]}


def card_fields(mon):
    """What only the card and the set editor read."""
    return {"effects": labels.effect_labels(mon), "mega": mon.mega,
            "set": {"ability": mon.ability, "item": mon.item, "nature": mon.nature,
                    "sp": "/".join(str(mon.sp.get(k, 0)) for k in SP_NAMES)}}


def board(battle):
    """A list per side, in team order."""
    out = []
    for side in battle.sides:
        slots = {i: n for n, i in enumerate(side.active) if i is not None}
        out.append([{**board_mon(mon_record(m, slots.get(i))), **card_fields(m)} for i, m in enumerate(side.team)])
    return out


def field(battle):
    everywhere, sides = labels.field_chips(battle)
    return {"all": everywhere, "sides": sides}


def _living_active(battle, side):
    return [m for _, m in battle.sides[side].alive_active()]


def aimed_at(battle, choice):
    """[side, team index] of each Pokemon a move is aimed at, from the move data alone."""
    user = battle.mon(choice.side, choice.slot)
    kind = moves_data()[choice.move]["target"]
    foes = _living_active(battle, 1 - choice.side)
    partner = [m for m in _living_active(battle, choice.side) if m is not user]
    if kind in PICKS_TARGET:
        target = battle.mon(*choice.target) if choice.target else None
        hit = [target] if target is not None and not target.fainted else []
    elif kind in SPREAD_FOES:
        hit = foes
    elif kind == "allAdjacent":
        hit = foes + partner
    elif kind == "adjacentAlly":
        hit = partner
    else:
        hit = []                    # the user, its side, the field, or a target the battle picks
    return [[m.side, m.idx] for m in hit]


def slot_view(battle, choice):
    """One slot of a joint action as the page labels it."""
    user = battle.mon(choice.side, choice.slot)
    view = {"mon": species_name(user.species), "species": user.species, "user": user.idx}
    if isinstance(choice, Switch):
        coming = battle.sides[choice.side].team[choice.to]
        return {**view, "switch": species_name(coming.species), "to": coming.species}
    data = moves_data()[choice.move]
    hits = aimed_at(battle, choice)
    target = target_side = target_species = None
    if data["target"] in PICKS_TARGET and hits:
        side, idx = hits[0]
        if len(_living_active(battle, side)) > 1:
            mon = battle.sides[side].team[idx]
            target, target_side, target_species = species_name(mon.species), side, mon.species
    elif data["target"] == "allAdjacentFoes":
        target, target_side = "both foes", 1 - choice.side
    elif data["target"] == "allAdjacent":
        target = "everyone else"
    info = move_view(choice.move, None)
    return {**view, "move": info["move"], "type": info["type"], "cat": info["cat"], "bp": info["bp"],
            "mega": choice.mega, "hits": hits, "target": target, "target_side": target_side,
            "target_species": target_species}


def _data_uri(path, mime):
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


class Sprites:
    """A cache of species icons as data URIs. It holds no game state: `since` lets a reply carry only the sprites
    that entered the cache while it was being answered."""

    def __init__(self):
        self.cache = {}

    def add(self, species):
        if species in self.cache:
            return
        for name in (species, species.split("-")[0]):
            path = ICONS / f"{name}.png"
            if path.exists():
                self.cache[species] = _data_uri(path, "image/png")
                return

    def add_boards(self, *boards):
        for b in boards:
            for team in b or []:
                for mon in team:
                    self.add(mon["species"])

    def mark(self):
        return len(self.cache)

    def since(self, mark):
        return dict(list(self.cache.items())[mark:])


def type_icons():
    return {p.stem: _data_uri(p, "image/svg+xml") for p in sorted(TYPEICONS.glob("*.svg"))}
