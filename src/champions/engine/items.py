"""Held items: which are modeled, using one up, and the checks the rest of the engine asks.

An item is `mon.item` (an id, or None once used). Items hook in through the registry as "item:<id>":
  on_update           holder, after every action and at the end of the turn (berries, herbs, seeds)
  on_residual         holder, end of turn (Leftovers)
  on_damaging_hit     holder was hit by a damaging move (Rocky Helmet, Air Balloon); ctx.user is the attacker
  on_user_hit         holder hit a target (King's Rock)
  on_after_all_hits   holder's move finished (Shell Bell, Life Orb)
  on_after_hit_target holder was hit and survived (Eject Button, Red Card)
Damage and accuracy items are read directly by the calc and the accuracy stage.
Numbers are Showdown's gen 9 values; Champions may differ (flagged `verify` in the catalogue).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

from ..calc.field import using
from ..calc.items import RESIST_BERRY, TYPE_BOOST
from .errors import Unsupported
from .hooks import fire

DATA = Path(__file__).resolve().parents[1] / "data"

STATUS_BERRIES = {"cheriberry": ("par",), "chestoberry": ("slp",), "pechaberry": ("psn", "tox"),
                  "rawstberry": ("brn",), "aspearberry": ("frz",)}
SEEDS = {"electricseed": ("electric", "def"), "grassyseed": ("grassy", "def"),
         "mistyseed": ("misty", "spd"), "psychicseed": ("psychic", "spd")}
MENTAL_HERB_CURES = ("taunt", "encore", "disable", "torment", "attract", "healblock")
EXTENDERS = {"heatrock", "damprock", "smoothrock", "icyrock", "terrainextender", "lightclay"}
MODELED_ITEMS = (set(TYPE_BOOST) | set(RESIST_BERRY) | set(STATUS_BERRIES) | set(SEEDS) | EXTENDERS | {
    "muscleband", "wiseglasses", "lifeorb", "expertbelt", "lightball", "choicescarf", "leftovers", "shellbell",
    "rockyhelmet", "focussash", "focusband", "kingsrock", "scopelens", "widelens", "zoomlens", "brightpowder",
    "bigroot", "bindingband", "shedshell", "ironball", "airballoon", "ejectbutton", "redcard", "mentalherb",
    "whiteherb", "sitrusberry", "oranberry", "lumberry", "persimberry", "leppaberry", "choiceband", "choicespecs",
    "assaultvest", "toxicorb", "flameorb", "weaknesspolicy", "adrenalineorb", "mirrorherb"})
CHOICE_ITEMS = ("choiceband", "choicespecs", "choicescarf")      # each locks its holder into one move
STATUS_ORBS = {"toxicorb": "tox", "flameorb": "brn"}              # give their holder the status at the end of a turn
# Held but with nothing to do: Mega Stones are added from the data (Mega is rejected at the choice, so the stone is
# only carried).
INERT_ITEMS = set()
# Known gaps: these raise Unsupported rather than being carried silently.
UNMODELED_ITEMS = {"leek", "metronome", "normalgem"}


# Fling (053): an item's power if it isn't 30, and what it does to whoever it hits. A berry is 10 and is eaten, a Mega Stone 80.
FLING_POWER = {item: power for power, items in {
    10: "airballoon bigroot brightpowder choiceband choicescarf choicespecs electricseed grassyseed mistyseed psychicseed expertbelt "
        "fairyfeather focusband focussash leftovers mentalherb muscleband redcard shedshell silkscarf silverpowder smoothrock softsand "
        "whiteherb widelens wiseglasses zoomlens", 40: "icyrock", 50: "sharpbeak",
    60: "damprock heatrock leek rockyhelmet terrainextender", 70: "dragonfang poisonbarb", 80: "assaultvest weaknesspolicy",
    100: "hardstone", 130: "ironball"}.items() for item in items.split()}
FLING_STATUS = {"flameorb": "brn", "lightball": "par", "poisonbarb": "psn", "toxicorb": "tox"}


@lru_cache(maxsize=None)
def _item_data():
    return json.loads((DATA / "items.json").read_text())["items"]


@lru_cache(maxsize=None)
def _mega_stones():
    return {k for k, v in _item_data().items() if "Mega Evolve" in (v.get("short_desc") or "")}


def item_name(item_id):
    return _item_data().get(item_id, {}).get("name") or item_id


def is_supported_item(item_id):
    """Non-raising check: is this item modeled, or known to do nothing here? None (no item) is fine."""
    return not item_id or item_id in MODELED_ITEMS or item_id in INERT_ITEMS or item_id in _mega_stones()


def check_item(item_id):
    if not is_supported_item(item_id):
        raise Unsupported(f"item not modeled: {item_id}")


def own_stone(species, item):
    """Is `item` the Mega Stone of `species` itself? It can't be taken from it, or given to it."""
    from . import mega
    return bool(item) and mega.form_for(SimpleNamespace(item=item, species=species)) is not None


def flings_for(item):
    """Fling's power with this item."""
    return 10 if item.endswith("berry") else 80 if item in _mega_stones() else FLING_POWER.get(item, 30)


def fling_power(mon):
    """Fling's power now: 0 with nothing to throw, in Magic Room, or with its own Mega Stone in hand."""
    return flings_for(mon.item) if using(mon) and can_lose(mon) else 0


def can_lose(mon):
    """Can the holder's item be taken from it (Knock Off, Trick)? Not a Mega Stone held by its own species."""
    return bool(mon.item) and not own_stone(mon.species, mon.item)


def can_get(mon, item):
    """Can `mon` be given `item` by Trick? Not its own species' Mega Stone."""
    return not own_stone(mon.species, item)


def left_empty(mon):
    """The holder's item is gone (used or taken): Unburden starts."""
    if mon.ability == "unburden" and "unburden" not in mon.volatiles:
        mon.volatiles["unburden"] = True


def consume(battle, mon, cause=None, **extra):
    """The holder uses its item up."""
    item, mon.item = mon.item, None
    battle.log_event("item", mon=mon.ref, item=item, cause=cause, **extra)
    left_empty(mon)
    if cause != "popped":
        remember(mon, item)
    if item and item.endswith("berry"):
        ate(mon)
    return item


def remember(mon, item):
    """What Recycle brings back (053). Noted only for a Pokémon that knows it."""
    if "recycle" in mon.moves:
        mon.volatiles["lastitem"] = item


def eat_up(battle, mon):
    """`mon` eats the berry it holds, whether it needs it or not (Teatime, Stuff Cheeks, 053)."""
    bite(battle, mon, consume(battle, mon, cause="eat"))


def ate(mon):
    """Belch works from now on, for the rest of the game (053). Noted only for a Pokémon that knows it."""
    if "belch" in mon.moves:
        mon.volatiles["ateberry"] = True


def take(battle, mon, cause, **extra):
    """An item leaves its holder without being used (Knock Off). Returns it."""
    item, mon.item = mon.item, None
    mon.volatiles.pop("choicelock", None)                  # a Choice item that left no longer locks its holder
    battle.log_event("item", mon=mon.ref, item=item, cause=cause, **extra)
    left_empty(mon)
    return item


def bite(battle, mon, item):
    """`mon` eats a berry it took from someone (Bug Bite, Pluck): its effect at once, whatever its own condition (051)."""
    from .teams import moves_data
    ate(mon)
    if item in ("sitrusberry", "oranberry"):
        mon.heal(max(1, mon.max_hp // 4) if item == "sitrusberry" else 10, cause=item)
    if mon.status in STATUS_BERRIES.get(item, ()) or (item == "lumberry" and mon.status):
        mon.cure_status()
    if item in ("lumberry", "persimberry"):
        mon.remove_volatile("confusion")
    if item == "leppaberry":
        full = {mv: moves_data()[mv]["pp"] for mv in mon.moves}
        mv = next((m for m in mon.moves if mon.pp[m] == 0), None) or next((m for m in mon.moves if mon.pp[m] < full[m]), None)
        if mv:
            mon.pp[mv] = min(full[mv], mon.pp[mv] + 10)


def can_eat(battle, mon):
    """Berries need an item and no foe with Unnerve on the field. (Herbs and seeds ignore Unnerve.)"""
    return bool(using(mon)) and not any(f.ability == "unnerve" for _, f in battle.sides[1 - mon.side].alive_active())


def forget_raises(battle):
    """Drop the notes of what was raised since the last update (Mirror Herb has had its look)."""
    for s in battle.sides:
        for m in s.team:
            for k in [k for k in m.volatiles if k.startswith("raised:")]:
                del m.volatiles[k]


def update_all(battle):
    """Showdown's Update event: a Tatsugiri goes into (or out of) its Dondozo (036), then every active mon may use a
    berry, herb or seed, in Speed order."""
    from . import commander, volatiles
    from .turn import speed
    commander.update(battle)
    volatiles.update(battle)
    mons = [m for s in battle.sides for _, m in s.alive_active() if using(m)]
    mons.sort(key=lambda m: -speed(battle, m))
    for m in mons:
        if m.item and not m.fainted:
            fire(battle, "on_update", m, [f"item:{m.item}"])
    forget_raises(battle)


def cap_damage(battle, target, dmg):
    """Focus Sash and Focus Band: a hit that would KO leaves 1 HP instead. Returns the damage to deal."""
    if dmg < target.hp:
        return dmg
    if using(target) == "focussash" and target.hp == target.max_hp:
        consume(battle, target, cause="survive")
        return target.hp - 1
    if using(target) == "focusband" and battle.rng.chance(10, "focusband"):
        battle.log_event("item", mon=target.ref, item="focusband", cause="survive")
        return target.hp - 1
    return dmg


def switch_candidates(battle, mon):
    s = battle.sides[mon.side]
    return [i for i, m in enumerate(s.team) if not m.fainted and i not in s.active]
