"""Cheap 'likely move' ranking, used to cut each side's actions BEFORE building a payoff matrix.

Each Pokemon's actions are scored without simulating anything: a damaging move is worth the fraction of each
target's HP it is expected to remove (the engine says who it really reaches and what stops it, `engine/decisions.py`) (damage at an average roll x accuracy, capped at a KO), a switch is worth the
incoming Pokemon's best attack minus the best attack aimed at it, and a status move gets a small flat score.
We keep the top few moves, the best status move and the best switch per slot. It is a heuristic: it can drop
a move that only pays off later, so measure its error against an unfiltered solve.
"""
import itertools

from ..engine import decisions
from ..engine.actions import Move, Switch
from ..engine.effects_table import move_effects
from ..engine.pipeline.accuracy import final_accuracy
from ..engine.teams import moves_data
from .actions import slot_choices

AVG_ROLL = 92
STATUS_SCORE = 0.10
PRIORITY_BONUS = 0.10
# move_effects(m)["protect"] for Protect, Detect, King's Shield, Spiky Shield and Baneful Bunker. Endure, Wide Guard and
# Quick Guard are not here: they do not simply block the turn.
SELF_SHIELDS = (True, "kingsshield", "spikyshield", "banefulbunker")


def reach(battle, user, choice):
    """(the move as used, the Pokemon it would really reach, whether it takes the spread cut)."""
    move = decisions.move_used(battle, user, choice.move)
    aimed = decisions.targets(battle, user, choice.target, move).mons
    landed = decisions.landing(battle, user, move, aimed)
    return move, landed, move["target"] in decisions.SPREAD and len(landed) > 1


def pressure(battle, user, choice):
    """Expected damage, as a fraction of target HP, of a move choice. Allies hit by a spread move count against it.
    None for a status move."""
    data = moves_data()[choice.move]
    if data["category"] == "Status" or not data["base_power"]:
        return None
    move, landed, spread = reach(battle, user, choice)
    total = 0.0
    for t in landed:
        acc = move["accuracy"]
        hit = 1.0 if acc is True or acc is None else min(1.0, final_accuracy(user, t, acc, ignore_eva=move.get("ignore_stages", False)) / 100)
        frac = min(1.0, decisions.hit_damage(user, t, move, AVG_ROLL, spread) / max(1, t.hp)) * hit
        total += -frac if t.side == user.side else frac
    return total + (PRIORITY_BONUS if data["priority"] > 0 and landed else 0.0)


def _best_attack(battle, user, foes):
    """The biggest fraction of a foe's HP any of user's moves removes. It does not redirect: for a Pokemon about to
    switch in, who holds what on the field would be wrong."""
    best = 0.0
    for mv in user.moves:
        data = moves_data()[mv]
        if data["category"] == "Status" or not data["base_power"] or data["target"] not in decisions.HITS_A_FOE:
            continue
        move = decisions.move_used(battle, user, mv)
        for t in foes:
            best = max(best, min(1.0, decisions.hit_damage(user, t, move, AVG_ROLL) / max(1, t.hp)))
    return best


def _switch_score(battle, side, choice):
    me = battle.sides[side].team[choice.to]
    foes = [m for _, m in battle.sides[1 - side].alive_active()]
    threat = max((_best_attack(battle, f, [me]) for f in foes), default=0.0)
    return _best_attack(battle, me, foes) - threat


def is_protect(choice):
    """True for a Move that shields its user (Protect, Detect, King's Shield, Spiky Shield, Baneful Bunker)."""
    return isinstance(choice, Move) and move_effects(choice.move).get("protect") in SELF_SHIELDS


def candidate_slot_choices(battle, side, moves=2, status=1, switches=1, protect=0):
    """{slot: [choices]}: the top `moves` damaging moves, the best `status` status moves and the best `switches`
    switches per slot. protect=n keeps the first n Protect choices whatever `status` is; with protect=0 they rank with
    the other status moves. Slots with no damaging or status candidate keep all their choices."""
    out = {}
    for slot, choices in slot_choices(battle, side).items():
        user = battle.sides[side].mon_at(slot)
        dmg, stat, shield, sw = [], [], [], []
        for c in choices:
            if isinstance(c, Switch):
                sw.append((_switch_score(battle, side, c), c))
            elif protect and is_protect(c):
                shield.append((STATUS_SCORE, c))
            else:
                p = pressure(battle, user, c)
                (stat if p is None else dmg).append((STATUS_SCORE if p is None else p, c))
        rank = lambda items, n: [c for _, c in sorted(items, key=lambda t: -t[0])[:n]]
        picked = rank(dmg, moves) + rank(stat, status) + rank(shield, protect) + rank(sw, switches)
        out[slot] = picked or choices
    return out


def candidate_joint_actions(battle, side, **kw):
    """Joint actions built from candidate_slot_choices (two slots may not switch to the same Pokemon)."""
    per_slot = candidate_slot_choices(battle, side, **kw)
    out = []
    for combo in itertools.product(*per_slot.values()):
        targets = [c.to for c in combo if isinstance(c, Switch)]
        if len(targets) == len(set(targets)) and sum(1 for c in combo if isinstance(c, Move) and c.mega) <= 1:
            out.append(list(combo))
    return out
