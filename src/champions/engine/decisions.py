"""The engine's answers to "who does this move really hit, and what stops it?", as pure functions.

Nothing here logs, heals, boosts, rolls or changes any state. The engine's own move stages ask these and then act;
the solver, position scoring and the live page ask the same ones, so there is one copy of each rule.
"""
from __future__ import annotations

from collections import namedtuple

from ..calc.abilities import breaks
from ..calc.damage import damage
from ..calc.field import held_down, is_grounded, using
from ..calc.typechart import effectiveness, is_immune, move_effectiveness
from . import arena, forms
from .effects_table import move_effects
from .errors import Unsupported
from .teams import moves_data

SINGLE_TARGET = ("normal", "any", "adjacentFoe")                       # these retarget and can be drawn away
ONE_TARGET = (*SINGLE_TARGET, "randomNormal")           # and these, whoever picks it: Outrage and the like don't let the player (053)
SPREAD = ("allAdjacent", "allAdjacentFoes")             # these take the spread cut when they hit two or more
HITS_A_FOE = ONE_TARGET + SPREAD                     # the target kinds that can hit a chosen foe
REDIRECT_MOVES = ("followme", "ragepowder")
REDIRECT_ABILITY = {"Electric": "lightningrod", "Water": "stormdrain"}
ABSORB = {                         # ability -> (move type, what it does)
    "lightningrod": ("Electric", ("boost", "spa")), "stormdrain": ("Water", ("boost", "spa")),
    "sapsipper": ("Grass", ("boost", "atk")), "motordrive": ("Electric", ("boost", "spe")),
    "voltabsorb": ("Electric", ("heal", 4)), "waterabsorb": ("Water", ("heal", 4)),
    "flashfire": ("Fire", ("volatile", "flashfire")),
}
SCRAPPY_HITS = ("ghost",)
CHARGING = "charging"                                   # where a two-turn move's charge is held (see charge.py)

# mons: who the move is aimed at. drawn_from: who it was aimed at before something redirected it, else None.
Targets = namedtuple("Targets", "mons drawn_from cause")


def fails_not_first_turn(user, move_id):
    """True when the move works only on its user's first turn out and the user has already been out a full turn."""
    return bool(move_effects(move_id).get("first_turn_only")) and user.turns_out > 0


# move_effects(m)["protect"] for Protect, Detect, King's Shield, Spiky Shield and Baneful Bunker. Endure, Wide Guard and
# Quick Guard are not here: they do not simply block the turn.
SELF_SHIELDS = (True, "kingsshield", "spikyshield", "banefulbunker")


def about_to_attack(battle, target):
    """Sucker Punch: is `target` still to use a damaging move this turn (as Encore or a Choice lock has it)?"""
    from .volatiles import forced_move
    chosen = battle.arena.get("choices", {}).get((target.side, target.idx))
    if chosen is None or target.ref in battle.arena.get("moved", ()):
        return False
    return moves_data()[forced_move(target, chosen)]["category"] != "Status"


def about_to_strike_first(battle, target):
    """Upper Hand (042): is `target` still to use, this turn, an attack whose priority is above 0 now?"""
    from .turn import move_priority
    from .volatiles import forced_move
    if not about_to_attack(battle, target):
        return False
    return move_priority(battle, target, forced_move(target, battle.arena["choices"][(target.side, target.idx)])) > 0


def slot_now(battle, side, slot):
    """Where the Pokémon that chose from `slot` this turn stands now: Ally Switch trades a side's two places (042)."""
    return 1 - slot if side in battle.arena.get("swapped", ()) else slot


def locked_move(mon):
    """(move, target slot or None) if the Pokemon is charging and so must use that move there, or is in the middle of an
    Outrage or an Uproar (locked.py), else None."""
    held = mon.volatiles.get(CHARGING)
    if held:
        return held["move"], tuple(held["target"]) if held["target"] else None
    if "rampage" in mon.volatiles:
        return mon.volatiles["rampage"]["move"], None
    return ("uproar", None) if "uproar" in mon.volatiles else None


def move_used(battle, user, move_id):
    """The move's data as `user` would use it now: -ate abilities and Weather Ball have set its type."""
    return arena.adjust_move(battle, moves_data()[move_id], move_effects(move_id), user)


def target_kind(battle, user, move_id):
    """The move's target kind as `user` would use it now (Expanding Force hits both foes in Psychic Terrain)."""
    try:
        return move_used(battle, user, move_id)["target"]
    except Unsupported:                                     # a move the engine doesn't play: the data's own kind
        return moves_data()[move_id]["target"]


def ignore_for(user, move, target=None):
    """The type immunities this hit ignores."""
    if user.ability == "scrappy" and move["type"] in ("Normal", "Fighting"):
        return SCRAPPY_HITS
    if target is not None and move["type"] == "Ground" and held_down(target):
        return ("flying",)                                   # Iron Ball, Gravity...: a Flying type takes neutral Ground damage
    return ()


def absorbed_by(user, move, target):
    """What `target`'s ability does with this move if it eats it, as (kind, arg), else None."""
    if target is user or breaks(user, target):
        return None
    entry = ABSORB.get(target.ability)
    return entry[1] if entry and move["type"] == entry[0] else None


def good_as_gold(user, target):
    """Does Good as Gold keep `user`'s status moves, an ally's included, off `target` (051)?"""
    return target is not user and target.ability == "goodasgold" and not breaks(user, target)


def soundproof(user, target, move):
    """Does Soundproof keep this sound move, an ally's or a status one too, off `target` (053)?"""
    return target is not user and "sound" in move["flags"] and target.ability == "soundproof" and not breaks(user, target)


def immunity(user, move, target, effects=None):
    """Why `target` is immune to this move: "goodasgold", "soundproof", "powder", "overcoat", "bulletproof", "healthier",
    "sturdy", "telepathy", "ungrounded" or "type", else None. Good as Gold and powder apart, a status move is checked only if its effects say the type chart applies to it (Thunder Wave)."""
    if target is user:
        return None
    if move["category"] == "Status" and move["target"] != "foeSide" and good_as_gold(user, target):
        return "goodasgold"                   # not a hazard sent back by Magic Bounce: that lands on the side (051)
    if soundproof(user, target, move):
        return "soundproof"
    if move.get("fixed") == "endeavor" and user.hp >= target.hp:
        return "healthier"                    # Endeavor only brings a target down to its user's HP (053)
    if move.get("fixed") == "ohko":           # Fissure and the like (053)
        if target.ability == "sturdy" and not breaks(user, target):
            return "sturdy"
        if move["type"] == "Ice" and "ice" in target.types:
            return "type"
    if (effects or {}).get("octolock") and "ghost" in target.types:
        return "type"
    if "powder" in move["flags"]:
        if "grass" in target.types:
            return "powder"                   # Sleep Powder and the like do nothing to a Grass type (051)
        if target.ability == "overcoat" and not breaks(user, target):
            return "overcoat"
    if (move["category"] == "Status" or not move["base_power"]) and not (effects or {}).get("type_immunity"):
        return None
    broken = breaks(user, target)
    if target.ability == "bulletproof" and "bullet" in move["flags"] and not broken:
        return "bulletproof"
    if target.ability == "telepathy" and target.side == user.side and move["category"] != "Status" and not broken:
        return "telepathy"                    # Telepathy: an ally's attacks don't touch it (037)
    # Levitate (unless Mold Breaker) and Air Balloon lift; Iron Ball grounds
    if move["type"] == "Ground" and "flying" not in target.types \
            and not is_grounded(target, "noability" if broken else None):
        return "ungrounded"
    return "type" if is_immune(move["type"], target.types, ignore_for(user, move, target)) else None


def inside_commander(user, move_id, target):
    """Does a move miss `target` because it is a Tatsugiri inside its Dondozo (036)? Helping Hand gets through
    (as Showdown has it, though a Tatsugiri inside has nothing to help)."""
    return target is not user and "commanding" in target.volatiles and move_id != "helpinghand"


def hidden(mon):
    """Where `mon` is out of sight on the first turn of a move that hides it, or None: "gone" (Phantom Force, 037), "under"
    the ground, in the "water" or in the "sky" (Dig, Dive, Fly and Bounce, 053)."""
    held = mon.volatiles.get(CHARGING)
    return move_effects(held["move"])["charge"].get("hide") if held else None


def out_of_reach(user, move_id, target, move=None):
    """Why a move misses `target` before anything else is checked, or None: a Tatsugiri inside its Dondozo
    ("commanding", 036), or a Pokémon hidden by Phantom Force, Dig and the like ("vanished", 037; No Guard on either side reaches it,
    and so do a move its user took aim with and one that `reaches` where it is, 053)."""
    if took_aim(user, target):
        return None
    if inside_commander(user, move_id, target):
        return "commanding"
    if target is not user and CHARGING in target.volatiles and (where := hidden(target)) \
            and "noguard" not in (user.ability, target.ability) and (move or {}).get("reaches") != where:
        return "vanished"
    return None


def took_aim(user, target):
    """Lock-On (053): does everything `user` uses reach and hit `target`?"""
    return user.volatiles.get("lockon", {}).get("by") == target.ref


def smart_partner(battle, user, target):
    """Dragon Darts (037): the target's partner, whom the second dart hits, or None."""
    return next((m for _, m in battle.sides[target.side].alive_active() if m is not target and m is not user), None)


def imprisoned(battle, mon, move_id):
    """Imprison (037): a foe on the field that used it knows this move, so `mon` can't use it."""
    return any("imprison" in f.volatiles and move_id in f.moves for _, f in battle.sides[1 - mon.side].alive_active())


def damped(battle, user):
    """Damp (051): anyone on the field with it, an ally or the user itself too, stops Explosion and its like."""
    return any(m.ability == "damp" and not breaks(user, m) for s in battle.sides for _, m in s.alive_active())


def cannot_act(mon):
    """No choice to make this turn: inside its Dondozo (036), or recharging after Hyper Beam (037)."""
    return "commanding" in mon.volatiles or "mustrecharge" in mon.volatiles


def blocked(user, move, target, effects=None):
    """Why this move does nothing to `target`, or None. Out of reach first (inside its Dondozo, or vanished), then
    absorbing, then immunity, as in the engine's steps."""
    reach = out_of_reach(user, None, target, move)
    if reach:
        return reach
    if absorbed_by(user, move, target):
        return "absorbed"
    return immunity(user, move, target, effects)


def _powder_immune(user):
    return "grass" in user.types or user.ability == "overcoat"


def redirected_to(battle, user, move, target):
    """(who really takes a move aimed at `target`, what drew it or None)."""
    if battle.format != "doubles" or move["target"] not in (*ONE_TARGET, "scripted") or user.ability == "stalwart" or move.get("tracks"):
        return target, None
    foes = [m for _, m in battle.sides[1 - user.side].alive_active()]
    drawn = [(m.volatiles[k], k, m) for m in foes for k in REDIRECT_MOVES if k in m.volatiles]
    if "ragepowder" in {k for _, k, _ in drawn} and _powder_immune(user):
        drawn = [d for d in drawn if d[1] != "ragepowder"]
    if drawn:
        _, cause, mon = max(drawn, key=lambda d: d[0])          # the latest one to use it
    else:
        cause = REDIRECT_ABILITY.get(move["type"])
        holders = [m for s in battle.sides for _, m in s.alive_active() if m is not user and m.ability == cause]
        if not holders:
            return target, None
        from .turn import speed
        mon = max(holders, key=lambda m: speed(battle, m))
    return (mon, cause) if mon is not target else (target, None)


def targets(battle, user, chosen, move):
    """Who the move is aimed at, by its target kind. chosen: (side, slot) the player picked, or None. A fainted or
    empty choice retargets to a living foe, and a single-target move can then be redirected."""
    kind = move["target"]
    foes = [m for _, m in battle.sides[1 - user.side].alive_active()]
    ally = [m for _, m in battle.sides[user.side].alive_active() if m is not user]
    if kind in ONE_TARGET:
        target = battle.mon(*chosen) if chosen else None
        if chosen and chosen[0] == user.side and (target is None or target.fainted):
            return Targets([], None, None)  # a fainted ally isn't retargeted (Heal Pulse, 037)
        if target is user:                      # aimed at its ally, and Ally Switch has since put it there itself (042)
            if not ally:
                return Targets([], None, None)
            target = ally[0]
        if target is None or target.fainted:
            target = foes[0] if foes else None
        if target is None:
            return Targets([], None, None)
        mon, cause = redirected_to(battle, user, move, target)
        return Targets([mon], target if cause else None, cause)
    if kind == "scripted":                      # Counter and the like: whoever stands where the hit came from (053)
        hit = user.facts.get(move.get("answers"))
        target = battle.mon(hit[0], hit[1]) if hit else None
        if hit and (target is None or target.fainted) and move["answers"] == "last":
            target = foes[0] if foes else None  # Metal Burst and Comeuppance find another
        if target is None or target.fainted:
            return Targets([], None, None)
        mon, cause = redirected_to(battle, user, move, target)
        return Targets([mon], target if cause else None, cause)
    if kind == "adjacentAllyOrSelf":            # Acupressure (053)
        target = battle.mon(*chosen) if chosen and chosen[0] == user.side else user
        return Targets([target] if target is not None and not target.fainted else [], None, None)
    if kind == "self" or kind in ("allyTeam", "all", "allySide", "foeSide"):
        mons = [user]                      # the others act on the party, a side or the whole field, via their handlers
    elif kind == "allAdjacentFoes":
        mons = foes
    elif kind == "allAdjacent":
        mons = foes + ally
    elif kind == "adjacentAlly":
        mons = ally
    elif kind == "allies":
        mons = [user] + ally                # Life Dew (037)
    else:
        raise Unsupported(f"target kind not modeled: {kind}")
    return Targets(mons, None, None)


def landing(battle, user, move, mons, effects=None):
    """Those of `mons` the move really reaches, in the engine's step order: Psychic Terrain, absorb, immunity."""
    return [t for t in mons if not arena.blocks_priority(battle, user, t, move["priority"])
            and not blocked(user, move, t, effects)]


def type_multiplier(battle, user, move_id, target):
    """How effective `user`'s move is against `target` as the battle stands: the move's type as used now, and 0 when the
    target is immune or absorbs it. None for a move with no matchup (a status move)."""
    move = move_used(battle, user, move_id)
    if move["category"] == "Status" or not move["base_power"]:
        return None
    if blocked(user, move, target) is not None:
        return 0.0
    return move_effectiveness(move, target.types, ignore_for(user, move, target))


# A hit that raises the one it hits: ability -> (what of the move sets it off, None: any; the stat it raises) (087)
HIT_RAISES = {"weakarmor": (("category", "Physical"), "spe"), "justified": (("type", "Dark"), "atk"), "stamina": (None, "def"),
              "thermalexchange": (("type", "Fire"), "atk"), "watercompaction": (("type", "Water"), "def")}


def ally_hit_pays(battle, user, ally, move_id):
    """Is hitting its own ally a play worth weighing (087)? Yes if the hit raises the ally's stat (Beat Up into Weak Armor) or
    sets off its Weakness Policy, and at an average roll costs it no more than half the HP it has."""
    raises = HIT_RAISES.get(ally.ability)
    if raises and ally.stages[raises[1]] >= 6:
        raises = None
    if not raises and using(ally) != "weaknesspolicy" or move_effects(move_id).get("pollen_puff"):
        return False
    move = move_used(battle, user, move_id)
    if move["category"] == "Status" or not move["base_power"] or move["target"] not in SINGLE_TARGET:
        return False
    pays = raises and (raises[0] is None or move[raises[0][0]] == raises[0][1])
    if not pays and not (using(ally) == "weaknesspolicy" and move_effectiveness(move, ally.types, ignore_for(user, move, ally)) > 1):
        return False
    hits = move["multihit"]
    hits = 1 if hits is None else hits if isinstance(hits, int) else 5
    return 0 < hit_damage(user, ally, move, 92) * hits * 2 <= ally.hp


def hit_damage(user, target, move, roll, spread=False, weather=None, doubles=False):
    """The damage one hit does: 0 if the move is blocked, with Scrappy and Iron Ball applied. The one place the
    estimate, switch scoring, position scoring and the live calc get damage."""
    if blocked(user, move, target):
        return 0
    if forms.absorbs(user, target):
        return forms.bust_cost(target)                  # all an attack does to a Disguise (042)
    user = forms.as_attacker(user, move)
    return damage(user, target, arena.against(move, user, target), roll=roll, spread=spread,
                  ignore_immunity_to=ignore_for(user, move, target),
                  weather=weather, doubles=doubles)
