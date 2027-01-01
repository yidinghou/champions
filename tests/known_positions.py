"""Small positions where exactly one play is sure to win (spec 047), and the proof, by every outcome the engine allows."""
from champions.engine import game
from champions.engine.resolve import resolve, state_key
from champions.solver.actions import describe, joint_actions


def _mon(species, ability, *moves, hp=1, **more):
    return dict(species=species, ability=ability, moves=list(moves), hp=hp, **more)


def _start(mine, theirs, format="doubles"):
    return game.start([mine, theirs], seed=1, format=format)


# name: (what it takes, the only play sure to win, turns until that is settled, the position). Player 1 is to find it.
POSITIONS = {
    "protect": ("Extreme Speed would KO me; a turn behind Protect and the burn KOs them", "protect", 1, lambda: _start(
        [_mon("venusaur", "overgrow", "gigadrain", "protect")],
        [_mon("dragonite", "innerfocus", "extremespeed", status="brn")], "singles")),
    "coordinate": ("Earthquake KOs both foes, and Arcanine too unless it Protects; Weavile then beats Garchomp alone",
                   "Garchomp earthquake + Arcanine protect", 2, lambda: _start(
        [_mon("garchomp", "roughskin", "earthquake", "dragonclaw"), _mon("arcanine", "flashfire", "protect", "extremespeed")],
        [_mon("houndstone", "sandrush", "shadowball"), _mon("golurk", "ironfist", "shadowball"),
         _mon("weavile", "pressure", "icebeam")])),
    "double target": ("Torkoal's Heat Wave would KO both of mine, and it takes two hits to stop it",
                      "Garchomp dragonclaw->Torkoal + Salamence dragonclaw->Torkoal", 2, lambda: _start(
        [_mon("garchomp", "roughskin", "dragonclaw"), _mon("salamence", "intimidate", "dragonclaw")],
        [_mon("torkoal", "shellarmor", "heatwave", hp=70), _mon("pelipper", "keeneye", "tailwind")])),
    "set up first": ("Both foes outrun Mudsdale; it must Protect while Trick Room goes up, then move first",
                     "Mudsdale protect + Chimecho trickroom", 4, lambda: _start(
        [_mon("mudsdale", "owntempo", "earthquake", "protect"), _mon("chimecho", "levitate", "trickroom", "protect", hp=3)],
        [_mon("weavile", "pressure", "superfang"), _mon("sneasler", "unburden", "superfang")])),
    "switch": ("Garchomp would fall now but is needed for Raichu; Gyarados is immune to Weavile's only move",
               "switch to Gyarados", 4, lambda: _start(
        [_mon("garchomp", "shadowtag", "dragonclaw"), _mon("gyarados", "shadowtag", "waterfall")],
        [_mon("weavile", "pressure", "earthquake"), _mon("raichu", "lightningrod", "thunderbolt")], "singles")),
    "fake out": ("Raichu outruns Garchomp and would KO it; a flinch lets Earthquake land",
                 "Incineroar fakeout->Raichu + Garchomp earthquake", 2, lambda: _start(
        [_mon("incineroar", "blaze", "fakeout"), _mon("garchomp", "roughskin", "earthquake")],
        [_mon("raichu", "lightningrod", "icebeam", hp=60), _mon("torkoal", "whitesmoke", "sunnyday")])),
}
SURE = 1 - 1e-9


class Proof:
    """Bounds on what Player 1 can get, by playing out every choice and every chance outcome for a number of turns. A game
    not over by then counts as lost in the lower bound and as won in the upper one."""

    def __init__(self):
        self.seen = {}

    def _value(self, battle, turns, low):
        if battle.winner is not None:
            return {0: 1.0, 1: -1.0}.get(battle.winner, 0.0)
        if turns == 0:
            return -1.0 if low else 1.0
        key = (state_key(battle), turns, low)
        if key not in self.seen:
            mine, theirs = (joint_actions(battle, side) or [[]] for side in (0, 1))
            best = -1.0 if low else 1.0
            if low:         # I choose first, and they answer
                for row in mine:
                    best = max(best, self._worst(battle, row, theirs, turns, low, best))
                    if best >= SURE:
                        break
            else:           # they choose first, and I answer
                for col in theirs:
                    got = -1.0
                    for row in mine:
                        got = max(got, self._pair(battle, row, col, turns, low))
                        if got >= best:
                            break
                    best = min(best, got)
                    if best <= -SURE:
                        break
            self.seen[key] = best
        return self.seen[key]

    def _pair(self, battle, row, col, turns, low):
        return sum(p * self._value(after, turns - 1, low) for p, after in resolve(battle, row + col))

    def _worst(self, battle, row, theirs, turns, low, floor=-1.0):
        worst = 1.0
        for col in theirs:
            worst = min(worst, self._pair(battle, row, col, turns, low))
            if worst <= floor:
                break
        return worst

    def sure_to_win(self, battle, row, turns):
        """Whatever they do and however the dice fall, `row` wins within `turns`."""
        return self._worst(battle, row, joint_actions(battle, 1), turns, True) >= SURE

    def can_fail(self, battle, row, turns):
        """They have a play that keeps `row` from being sure to win, however well I go on."""
        return any(self._pair(battle, row, col, turns, False) < SURE for col in joint_actions(battle, 1))


def only_sure_win(battle, turns):
    """The plays sure to win within `turns`, and the plays not shown to be either sure or able to fail."""
    proof, sure, open_ = Proof(), [], []
    for row in joint_actions(battle, 0):
        if proof.sure_to_win(battle, row, turns):
            sure.append(describe(battle, row))
        elif not proof.can_fail(battle, row, turns):
            open_.append(describe(battle, row))
    return sure, open_
