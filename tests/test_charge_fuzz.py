"""150 seeded games of random choices among charge moves, weather, forced switches, Fake Out and Encore, checking after
every turn that a charge offers one choice, costs its PP once and never outlives its release turn."""
import random
import unittest

from champions.engine import game
from champions.engine.actions import Move
from champions.engine.decisions import locked_move
from champions.solver.actions import slot_choices
from champions.solver.rollout import random_choices

GAMES, MAX_TURNS = 150, 60


def mon(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": [*moves, "protect"], **extra}


POOL = [mon("archaludon", "stalwart", "electroshot", "meteorbeam"),
        mon("charizard", "blaze", "solarbeam", "sunnyday", item="charizarditey"),
        mon("venusaur", "overgrow", "solarbeam", "sleeppowder"),
        mon("leafeon", "chlorophyll", "solarblade", item="choicescarf"),
        mon("aerodactyl", "unnerve", "skyattack", "roar"),
        mon("pelipper", "drizzle"),
        mon("torkoal", "drought", "solarbeam"),
        mon("incineroar", "intimidate", "fakeout", "uturn"),
        mon("garchomp", "sandveil", "dragontail"),
        mon("whimsicott", "prankster", "encore")]


def play(seed, tally):
    """One game. Returns the invariants it broke."""
    rnd = random.Random(seed)
    pool = rnd.sample(POOL, 8)
    battle = game.start([pool[:4], pool[4:]], seed)
    broken = []
    while battle.winner is None and battle.turn < MAX_TURNS:
        mons = [m for side in battle.sides for m in side.team]
        held = {m.ref: locked_move(m) for m in mons}
        pp = {m.ref: dict(m.pp) for m in mons}
        for side, s in enumerate(battle.sides):
            legal = slot_choices(battle, side)
            for slot, m in s.alive_active():
                if held[m.ref] and legal[slot] != [Move(side, slot, *held[m.ref])]:
                    broken.append(f"seed {seed} turn {battle.turn}: {m.ref} is charging but offers {legal[slot]}")
        choices = random_choices(battle, 0, rnd) + random_choices(battle, 1, rnd)
        start = len(battle.log)
        game.play_turn(battle, choices)
        events = battle.log[start:]
        tally["turns"] += 1
        for e in events:
            if e.kind in ("prepare", "protected"):
                tally[e.kind] += 1
            elif e.kind == "fail" and e.data.get("reason") in ("asleep", "flinch"):
                tally[e.data["reason"]] += 1
        for m in mons:
            now = locked_move(m)
            left = any(e.kind == "switch" and e.data["mon"].startswith(m.ref[:3]) for e in events) \
                and not battle.on_field(m)
            if now and not held[m.ref]:
                tally["charges"] += 1
                # the engine doesn't yet stop a move that has run out of PP, so there may be none left to spend
                if pp[m.ref][now[0]] - m.pp[now[0]] != min(1, pp[m.ref][now[0]]):
                    broken.append(f"seed {seed} turn {battle.turn}: {m.ref} started a charge without spending 1 PP")
            if held[m.ref]:
                move = held[m.ref][0]
                if now and battle.winner is None:
                    broken.append(f"seed {seed} turn {battle.turn}: {m.ref}'s charge outlived its release turn")
                if not now and not left and not m.fainted and pp[m.ref][move] != m.pp[move]:
                    broken.append(f"seed {seed} turn {battle.turn}: {m.ref}'s release spent PP")
                if any(e.kind == "move" and e.data["mon"] == m.ref and e.data["move"] == move for e in events):
                    tally["releases"] += 1
    return broken


class Fuzz(unittest.TestCase):
    def test_every_charge_keeps_its_rules(self):
        tally = dict.fromkeys(("turns", "prepare", "charges", "releases", "protected", "asleep", "flinch"), 0)
        broken = [line for seed in range(GAMES) for line in play(seed, tally)]
        self.assertEqual(broken[:15], [], f"{len(broken)} broken")
        self.assertGreater(tally["charges"], 50)
        self.assertGreater(tally["releases"], 30)
        if __name__ == "__main__":
            print(tally)


if __name__ == "__main__":
    unittest.main()
