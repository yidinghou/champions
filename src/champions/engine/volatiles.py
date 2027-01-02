"""Volatile status: confusion, Taunt, Encore, Disable, Leech Seed and trapping.

They live in `mon.volatiles` (name -> JSON-safe value), are separate from the major status slot, and are
cleared when the mon leaves the field or faints. Re-applying one that is already there changes nothing.
The numbers are Showdown's; Champions may differ (flagged `verify` in the catalogue).
"""
from __future__ import annotations

from ..calc.damage import damage
from ..calc.field import modify, using
from . import arena, forms
from .effects_table import is_supported_move, move_effects
from .items import CHOICE_ITEMS, item_name
from .teams import moves_data

CONFUSION_TURNS = (2, 5)
CONFUSION_SELF_HIT_PCT = 100 / 3
TAUNT_TURNS = 3
ENCORE_TURNS = 3
DISABLE_TURNS = 4
CRIT_UP = ("focusenergy", "dragoncheer")     # each holds the crit stages it adds (053)
PLAIN = {"torment": True, "aquaring": True, "ingrain": True, "magnetrise": 5}      # laid with no more ado, and their value (053)
TIMED = {"throatchop": 2, "healblock": 2}     # turns, counting the one it lands on
ONE_TURN = ("helpinghand", "flinch", "protect", "endure", "followme", "ragepowder", "electrify")      # gone as the turn ends
SELF_HIT = {"base_power": 40, "category": "Physical", "type": None}     # typeless, never a crit


def fail(battle, mon, move_id, reason):
    battle.log_event("fail", mon=mon.ref, move=move_id, reason=reason)
    return False


def apply(battle, target, name, user, move_id, announce=True):
    """Put a volatile on `target`. Returns True if it took hold; logs a `fail`/`immune` otherwise (if announce)."""
    if target.fainted:
        return False
    if name in target.volatiles:
        return announce and fail(battle, target, move_id, f"already_{name}")
    if name == "confusion" and user is not None and user is not target \
            and battle.sides[target.side].conditions.get("safeguard") and user.ability != "infiltrator":
        return announce and fail(battle, target, move_id, "safeguard")
    reason = arena.blocks_volatile(battle, target, name)
    if reason:
        return announce and fail(battle, target, move_id, reason)
    if name == "confusion":
        target.add_volatile(name, battle.rng.randint(*CONFUSION_TURNS, "confusion_turns"))
    elif name in PLAIN:
        target.add_volatile(name, PLAIN[name])
    elif name == "taunt":
        target.add_volatile(name, TAUNT_TURNS)
    elif name in ("encore", "disable"):
        if not target.last_move:
            return fail(battle, target, move_id, "no_last_move")
        if target.last_move == "struggle" or (name == "encore" and "failencore" in moves_data()[target.last_move]["flags"]):
            return fail(battle, target, move_id, f"cannot_{name}")                 # Sleep Talk, Copycat, Transform (053)
        target.add_volatile(name, {"move": target.last_move,
                                   "turns": ENCORE_TURNS if name == "encore" else DISABLE_TURNS})
    elif name == "leechseed":
        if "grass" in target.types:
            battle.log_event("immune", mon=target.ref, move=move_id)
            return False
        target.add_volatile(name, {"by": [user.side, battle.sides[user.side].active.index(user.idx)]})
    else:
        raise ValueError(f"unknown volatile {name!r}")
    return True


def trap(battle, target, user, move_id, turns, dmg):
    """Fire Spin (4-5 turns, 1/8 per turn) and Mean Look (no timer, no damage). Ghost types are immune."""
    if target.fainted or "trapped" in target.volatiles:
        return False
    if "ghost" in target.types:
        if not dmg:                       # Mean Look says so; a damaging trap move just does not trap
            battle.log_event("immune", mon=target.ref, move=move_id)
        return False
    n = battle.rng.randint(*turns, "trap_turns") if turns else None
    info = {"by": user.ref, "turns": n, "dmg": dmg}
    if using(user) == "bindingband":
        info["band"] = True                  # 1/6 max HP a turn instead of 1/8
    target.add_volatile("trapped", info)
    return True


def self_hit(battle, mon):
    """Confusion's hit on its own user. Returns why the mon didn't act."""
    roll = battle.rng.randint(85, 100, "damage_roll")
    if forms.disguised(mon):                                  # a Disguise takes this hit too (042)
        forms.bust(battle, mon)
        mon.take(forms.bust_cost(mon), cause="disguise")
    else:
        mon.take(damage(mon, mon, SELF_HIT, crit=False, roll=roll), cause="confusion")
    return "confused"


def spite(battle, mon, move_id, n):
    """Spite, Eerie Spell: up to `n` PP off the last move `mon` used. Returns what was lost (053)."""
    last = mon.last_move
    lost = min(n, mon.pp.get(last, 0)) if last else 0
    if lost:
        mon.pp[last] -= lost
        battle.log_event("pp", mon=mon.ref, move=move_id, of=last, lost=lost, left=mon.pp[last])
    return lost


def stuck(battle, mon):
    """A real game says it didn't move and no status explains it: confusion, or infatuation if that's all it has (053)."""
    return self_hit(battle, mon) if "confusion" in mon.volatiles else "in_love"


def before_move(battle, mon, move_id, move, confusion=True):
    """Disable, Gravity, Taunt, confusion and infatuation can stop a move. Returns a reason if the mon cannot act, else None.
    confusion: False when a real game has already said whether those last two stopped it."""
    dis = mon.volatiles.get("disable")
    if dis and dis["move"] == move_id:
        return "disabled"
    if "gravity" in mon.volatiles and "gravity" in move["flags"]:
        return "gravity"
    if mon.volatiles.get("taunt") and move["category"] == "Status":
        return "taunted"
    if mon.volatiles.get("throatchop") and "sound" in move["flags"]:
        return "throat_chop"
    if mon.volatiles.get("healblock") and "heal" in move["flags"]:
        return "heal_block"
    if confusion and "confusion" in mon.volatiles:
        mon.volatiles["confusion"] -= 1
        if mon.volatiles["confusion"] <= 0:
            mon.remove_volatile("confusion")           # snaps out of it and acts
        elif battle.rng.chance(CONFUSION_SELF_HIT_PCT, "confusion_hit"):
            return self_hit(battle, mon)
    if confusion and "attract" in mon.volatiles and _trapper_present(battle, mon.volatiles["attract"]["by"]) \
            and battle.rng.chance(50, "attract"):
        return "in_love"
    return None


def forced_move(mon, move_id):
    """Encore overrides the chosen move with the last one used, but not a Struggle."""
    enc = mon.volatiles.get("encore")
    return enc["move"] if enc and move_id != "struggle" else move_id


def choice_allows(mon, move_id):
    """A Choice item locks the holder into the first move it uses (until it switches out or loses the item)."""
    lock = mon.volatiles.get("choicelock")
    return not (lock and using(mon) in CHOICE_ITEMS and move_id != lock)


def _cant_choose(mon, move_id, move):
    if mon.pp.get(move_id, 1) <= 0:
        return "No PP left"                                        # 053
    enc = mon.volatiles.get("encore")
    if enc and move_id != enc["move"]:
        return f"Encore: it can only use {enc['move'].replace('-', ' ').title()}"
    dis = mon.volatiles.get("disable")
    if dis and dis["move"] == move_id:
        return "Disable: this move is disabled"
    if "gravity" in mon.volatiles and "gravity" in move["flags"]:
        return "Gravity: it can't be used"
    if "torment" in mon.volatiles and mon.last_move == move_id:
        return "Torment: it can't use the same move twice in a row"
    if move_id == "stuffcheeks" and not (mon.item or "").endswith("berry"):
        return "It needs a berry to eat"
    if mon.volatiles.get("taunt") and move["category"] == "Status":
        return "Taunt: it can't use status moves"
    if mon.last_move == move_id and is_supported_move(move_id) and move_effects(move_id).get("not_twice"):
        return "It can't be used twice in a row"
    if move_id == "lastresort" and not others_used(mon):
        return "It must use all its other moves first"
    if using(mon) == "assaultvest" and move["category"] == "Status":
        return "Assault Vest: it can't use status moves"
    if mon.volatiles.get("throatchop") and "sound" in move["flags"]:
        return "Throat Chop: it can't use sound moves"
    if mon.volatiles.get("healblock") and "heal" in move["flags"]:
        return "Heal Block: it can't use healing moves"
    return None


def others_used(mon):
    """Last Resort: has it used every other move it knows since it came in, and does it know another (053)?
    `used` has a bit for each of its moves, kept only for a Pokémon that knows Last Resort."""
    rest = [i for i, mv in enumerate(mon.moves) if mv != "lastresort"]
    return bool(rest) and all(mon.volatiles.get("used", 0) >> i & 1 for i in rest)


def can_choose(mon, move_id, move):
    """Would the engine let this mon use this move now? (Used for legal choices, not for validation.)"""
    return _cant_choose(mon, move_id, move) is None


def refusal(mon, move_id, move):
    """Why the engine won't let this mon choose this move now, in words, or None: the one rule `can_choose`,
    `choice_allows` and the play page's greyed-out moves share."""
    if not choice_allows(mon, move_id):
        return f"{item_name(mon.item)}: locked into {mon.volatiles['choicelock'].replace('-', ' ').title()}"
    return _cant_choose(mon, move_id, move)


def is_trapped(mon, battle=None):
    """Can't switch out: trapped by a move, or a foe's Shadow Tag. Ghost types and Shed Shell holders get out, but
    not out of Commander (036)."""
    from .commander import held
    if held(mon):
        return True
    if "ghost" in mon.types or using(mon) == "shedshell":
        return False
    if any(v in mon.volatiles for v in ("trapped", "octolock", "noretreat", "ingrain")) or (battle and "fairylock" in battle.arena):
        return True
    return bool(battle and mon.ability != "shadowtag"
                and any(f.ability == "shadowtag" for _, f in battle.sides[1 - mon.side].alive_active()))


def _trapper_present(battle, ref):
    for side in battle.sides:
        for slot, i in enumerate(side.active):
            if i is not None and side.team[i].ref == ref and not side.team[i].fainted:
                return True
    return False


def update(battle):
    """After every action (053): infatuation ends once its cause has gone, and Insomnia wakes its holder."""
    for side in battle.sides:
        for _, mon in side.alive_active():
            if "attract" in mon.volatiles and not _trapper_present(battle, mon.volatiles["attract"]["by"]):
                mon.remove_volatile("attract")
            if mon.ability == "insomnia" and mon.status == "slp":
                mon.cure_status()


def soak_up(battle, mon):
    """End of turn: Aqua Ring and Ingrain each give 1/16 of max HP, more with a Big Root (053)."""
    for name in ("aquaring", "ingrain"):
        if name in mon.volatiles and not mon.fainted:
            amount = max(1, mon.max_hp // 16)
            mon.heal(modify(amount, 5324) if using(mon) == "bigroot" else amount, cause=name)


def _wears_down(battle, mon):
    """Octolock: Defense and Sp. Def drop each turn. Syrup Bomb: Speed drops, three times. Both end when their user leaves (053)."""
    from .stages import change_stat
    for name, stats in (("octolock", ("def", "spd")), ("syrupbomb", ("spe",))):
        held = mon.volatiles.get(name)
        if not held or mon.fainted:
            continue
        user = next((m for s in battle.sides for _, m in s.alive_active() if m.ref == held["by"]), None)
        if user is None:
            mon.remove_volatile(name)
            continue
        for stat in stats:
            change_stat(battle, mon, stat, -1, source=user, cause="foe")
        if held["turns"] is not None:
            held["turns"] -= 1
            if held["turns"] <= 0:
                mon.remove_volatile(name)


def residual(battle, mon):
    """End of turn: Leech Seed drain, a Curse, trapping damage, then the Taunt/Encore/Disable timers."""
    seed = mon.volatiles.get("leechseed")
    if seed and not mon.fainted:
        dealt = mon.take(max(1, mon.max_hp // 8), cause="leechseed")
        side, slot = seed["by"]
        seeder = battle.mon(side, slot)
        if seeder is not None and not seeder.fainted:
            seeder.heal(dealt * 5324 // 4096 if using(seeder) == "bigroot" else dealt, cause="leechseed")
    if "curse" in mon.volatiles and not mon.fainted and mon.ability != "magicguard":
        mon.take(max(1, mon.max_hp // 4), cause="curse")
    tr = mon.volatiles.get("trapped")
    if tr and not mon.fainted:
        if not _trapper_present(battle, tr["by"]):
            mon.remove_volatile("trapped")
        else:
            if tr["dmg"]:
                mon.take(max(1, mon.max_hp // (6 if tr.get("band") else 8)), cause="trapped")
            if tr["turns"] is not None and not mon.fainted:
                tr["turns"] -= 1
                if tr["turns"] <= 0:
                    mon.remove_volatile("trapped")
    if "saltcure" in mon.volatiles and not mon.fainted and mon.ability != "magicguard":
        weak = "water" in mon.types or "steel" in mon.types
        mon.take(max(1, mon.max_hp // (8 if weak else 16)), cause="saltcure")          # Champions' numbers (051)
    _wears_down(battle, mon)
    from . import locked
    locked.tick(battle, mon)
    enc = mon.volatiles.get("encore")
    if enc and mon.pp.get(enc["move"], 1) <= 0 and not mon.fainted:
        mon.remove_volatile("encore")                              # nothing left of the move it was held to (053)
    count_down(mon)


def count_down(mon):
    """One turn off what lasts a number of turns: Taunt, Encore, Disable and the like."""
    for name in ("taunt", "encore", "disable", "throatchop", "healblock", "magnetrise", "lockon"):
        v = mon.volatiles.get(name)
        if v is None or mon.fainted:
            continue
        if isinstance(v, dict):
            v["turns"] -= 1
            done = v["turns"] <= 0
        else:
            mon.volatiles[name] = v - 1
            done = v - 1 <= 0
        if done:
            mon.remove_volatile(name)
