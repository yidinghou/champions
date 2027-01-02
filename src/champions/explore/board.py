"""What the page draws: the board, the field and a slot's view of a choice. The one board builder.

The board's shape is the engine's (`engine/steps.py`, which the animation's boards use too): the turn recorder's
per-Pokemon record turned into what a card draws. This module adds what only the card and the page read.
"""
from __future__ import annotations

import base64
from pathlib import Path

from ..engine import decisions, labels, mega
from ..engine.actions import Switch
from ..engine.recorder import mon_record
from ..engine.steps import board_mon, move_view, species_name
from ..engine.teams import moves_data

ICONS = Path(__file__).resolve().parents[3] / "sources" / "icons"
TYPEICONS = ICONS.parent / "typeicons"
ITEM_ICONS = ICONS.parent / "itemicons"
SPREAD_FOES = ("allAdjacentFoes", "randomNormal")
PICKS_TARGET = ("normal", "any", "adjacentFoe", "adjacentAllyOrSelf")
STAT_KEYS = ("hp", "atk", "def", "spa", "spd", "spe")
SP_NAMES = ("hp", "attack", "defense", "special-attack", "special-defense", "speed")


def card_fields(mon):
    """What only the card and the set editor read."""
    return {"effects": labels.effect_labels(mon), "mega": mon.mega,
            "set": {"ability": mon.ability, "item": mon.item, "nature": mon.nature,
                    "sp": "/".join(str(mon.sp.get(k, 0)) for k in SP_NAMES)}}


def evolves(mon):
    """The Mega form the stone it holds makes of it, as a preview shows it: {species, name, ability, types}, or None."""
    form = mega.form_for(mon)
    return form and {"species": form, "name": species_name(form), "ability": labels.ability_name(mega.form_ability(form)),
                     "types": list(mega.form_types(form))}


def board(battle):
    """A list per side, in team order."""
    out = []
    for side in battle.sides:
        slots = {i: n for n, i in enumerate(side.active) if i is not None}
        out.append([{**board_mon(mon_record(m, slots.get(i), side.team)), **card_fields(m)} for i, m in enumerate(side.team)])
    return out


def field(battle):
    everywhere, sides = labels.field_chips(battle)
    return {"all": everywhere, "sides": sides}


def _living_active(battle, side):
    return [m for _, m in battle.sides[side].alive_active()]


def aimed_at(battle, choice):
    """[side, team index] of each Pokemon a move is aimed at, from the move data alone."""
    user = battle.mon(choice.side, choice.slot)
    kind = decisions.target_kind(battle, user, choice.move)
    foes = _living_active(battle, 1 - choice.side)
    partner = [m for m in _living_active(battle, choice.side) if m is not user]
    if kind in PICKS_TARGET or (kind == "randomNormal" and choice.target):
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
    kind = decisions.target_kind(battle, user, choice.move)
    hits = aimed_at(battle, choice)
    target = target_side = target_species = None
    if (kind in PICKS_TARGET or (kind == "randomNormal" and choice.target)) and hits:
        side, idx = hits[0]
        if len(_living_active(battle, side)) > 1:
            mon = battle.sides[side].team[idx]
            target, target_side, target_species = species_name(mon.species), side, mon.species
    elif kind == "allAdjacentFoes":
        target, target_side = "both foes", 1 - choice.side
    elif kind == "randomNormal":
        target, target_side = "a foe at random", 1 - choice.side
    elif kind == "allAdjacent":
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
                    if mon.get("look"):
                        self.add(mon["look"])                # a Mega or a stance (042)

    def mark(self):
        return len(self.cache)

    def since(self, mark):
        return dict(list(self.cache.items())[mark:])


def icons_version():
    """The newest icon file's time: /icon/ links carry it, so a replaced icon is fetched again, not taken from a
    browser's old copy."""
    return int(max((p.stat().st_mtime for p in ICONS.glob("*.png")), default=0))


def type_icons():
    return {p.stem: _data_uri(p, "image/png") for p in sorted(TYPEICONS.glob("*.png"))}
