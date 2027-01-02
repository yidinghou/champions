import random
import unittest

from champions.engine import game
from champions.engine.replay import snapshot
from champions.engine.actions import Move, Switch
from champions.engine.recorder import frame_state, record_start, record_turn
from champions.engine.steps import arena_view, board_view, turn_steps
from champions.explore.cases import DEFAULT_TEAMS
from champions.solver.rollout import greedy_choices, random_choices


def mon(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


def dummy(species="snorlax", **extra):
    return mon(species, "noability", "protect", **extra)


def play(battle, choices, seed=1):
    """(the battle after, the steps)."""
    after, frames, groups = record_turn(battle, choices, seed)
    return after, turn_steps(frame_state(battle), frames, groups)


def idle(side, slot):
    return Move(side, slot, "protect")


def named(step):
    """The Pokemon a step names."""
    out = [step.get("mon"), step.get("user")] + [h["mon"] for h in step.get("hits", [])]
    out += [b[0] for b in step.get("boosts", [])] + step.get("blocked", [])
    if step["k"] == "switch":
        out += [[step["side"], step[k]] for k in ("in", "out") if step[k] is not None]
    return {tuple(m) for m in out if m}


def of_kind(steps, kind):
    return [s for s in steps if s["k"] == kind]


class TurnSteps(unittest.TestCase):
    def test_a_spread_move_is_one_step_naming_every_outcome(self):
        battle = game.start([[mon("blastoise", "noability", "surf"), mon("garchomp", "sandveil", "protect")],
                             [mon("snorlax", "noability", "nightslash"), mon("clefable", "noability", "nightslash")]], 1)
        _, steps = play(battle, [Move(0, 0, "surf"), idle(0, 1), Move(1, 0, "nightslash", (0, 0)), Move(1, 1, "nightslash", (0, 0))])
        surfs = [s for s in of_kind(steps, "move") if s["move"]["move"] == "Surf"]
        self.assertEqual(len(surfs), 1)
        surf = surfs[0]
        outcomes = {tuple(h["mon"]): h for h in surf["hits"]}
        self.assertEqual(set(outcomes), {(0, 1), (1, 0), (1, 1)})
        self.assertEqual(outcomes[(0, 1)]["out"], "protected")
        self.assertTrue(all(outcomes[k]["out"] == "hit" and outcomes[k]["dmg"] > 0 for k in ((1, 0), (1, 1))))

    def test_a_move_that_could_miss_says_it_hit(self):
        foes = [mon("snorlax", "noability", "nightslash"), mon("clefable", "noability", "nightslash")]
        battle = game.start([[mon("latios", "noability", "dracometeor", "icebeam"), dummy()], foes], 1)
        def hits(move, seed):
            _, steps = play(battle, [Move(0, 0, move, (1, 0)), idle(0, 1), Move(1, 0, "nightslash", (0, 1)), Move(1, 1, "nightslash", (0, 1))], seed)
            return next(s for s in of_kind(steps, "move") if s["user"] == [0, 0])["hits"][0]
        meteors = [hits("dracometeor", seed) for seed in range(1, 41)]
        self.assertEqual({h["out"] for h in meteors}, {"hit", "missed"})
        self.assertTrue(all(h["rolled"] for h in meteors))
        self.assertNotIn("rolled", hits("icebeam", 1))                      # 100%: it can't miss

    def test_burn_is_its_own_step_after_the_last_move(self):
        battle = game.start([[dummy(status="brn"), dummy("clefable")], [dummy(), dummy("clefable")]], 1)
        after, steps = play(battle, [idle(0, 0), idle(0, 1), idle(1, 0), idle(1, 1)])
        self.assertEqual([s["k"] for s in steps], ["move"] * 4 + ["residual"])
        self.assertEqual((steps[-1]["mon"], steps[-1]["why"]), ([0, 0], "burn"))
        self.assertEqual(steps[-1]["dmg"], after.sides[0].team[0].max_hp // 16)

    def test_future_sight_names_its_own_damage(self):
        b = game.start([[mon("espeon", "noability", "futuresight", "protect"), dummy()], [dummy(), dummy()]], seed=1)
        for first in (Move(0, 0, "futuresight", (1, 0)), idle(0, 0), idle(0, 0)):
            b, steps = play(b, [first, idle(0, 1), idle(1, 0), idle(1, 1)])
        self.assertEqual([s["why"] for s in of_kind(steps, "residual")], ["Future Sight"])

    def test_recoil_goes_to_the_moves_self(self):
        battle = game.start([[mon("tauros", "noability", "doubleedge"), dummy()],
                             [mon("clefable", "noability", "protect", "nightslash"), dummy()]], 1)
        _, steps = play(battle, [Move(0, 0, "doubleedge", (1, 0)), idle(0, 1),
                                 Move(1, 0, "nightslash", (0, 1)), idle(1, 1)])
        edge = next(s for s in of_kind(steps, "move") if s["move"]["move"] == "Double-Edge")
        self.assertEqual([e["why"] for e in edge["self"]], ["recoil"])
        self.assertEqual([h["mon"] for h in edge["hits"]], [[1, 0]])

    def test_life_orb_and_leftovers_are_named(self):
        battle = game.start([[mon("tauros", "noability", "nightslash", item="lifeorb"),
                              dummy(item="leftovers", hp=100)],
                             [mon("clefable", "noability", "nightslash"), dummy()]], 1)
        _, steps = play(battle, [Move(0, 0, "nightslash", (1, 0)), idle(0, 1), Move(1, 0, "nightslash", (0, 0)), idle(1, 1)])
        tackle = next(s for s in of_kind(steps, "move") if s["user"] == [0, 0])
        self.assertEqual([e["why"] for e in tackle["self"]], ["life orb"])
        healed = of_kind(steps, "residual")
        self.assertEqual([(s["mon"], s["why"], "heal" in s) for s in healed], [([0, 1], "leftovers", True)])

    def test_a_berry_after_a_hit_is_its_own_effect_with_its_heal(self):
        battle = game.start([[mon("garchomp", "sandveil", "dragonclaw"), mon("garchomp", "sandveil", "dragonclaw")],
                             [mon("blastoise", "noability", "bodyslam", item="sitrusberry"), dummy()]], 1)
        _, steps = play(battle, [Move(0, 0, "dragonclaw", (1, 0)), Move(0, 1, "dragonclaw", (1, 0)),
                                 Move(1, 0, "bodyslam", (0, 0)), idle(1, 1)])
        eaten = [(s["user"], e) for s in of_kind(steps, "move") for e in s["effects"]]
        self.assertEqual(len(eaten), 1)
        user, effect = eaten[0]
        holder = next(i for i, m in enumerate(battle.sides[1].team) if m.item == "sitrusberry")
        self.assertEqual((tuple(effect["mon"]), "heal" in effect), ((1, holder), True))
        self.assertIn("Sitrus Berry", effect["text"])
        self.assertTrue(all("heal" not in h for s in of_kind(steps, "move") for h in s["hits"]))

    def test_a_knockout_then_the_faint_then_the_replacement(self):
        battle = game.start([[mon("garchomp", "sandveil", "dragonclaw"), dummy()],
                             [dummy(hp=1), dummy("clefable"), dummy("blastoise")]], 1)
        _, steps = play(battle, [Move(0, 0, "dragonclaw", (1, 0)), idle(0, 1), idle(1, 1)])
        claw = next(i for i, s in enumerate(steps) if s["k"] == "move" and s["user"] == [0, 0])
        self.assertTrue(steps[claw]["hits"][0]["ko"])
        self.assertEqual((steps[claw + 1]["k"], steps[claw + 1]["mon"]), ("faint", [1, 0]))
        switch = of_kind(steps, "switch")
        self.assertEqual([(s["side"], s["slot"], s["out"], s["in"], s["replace"]) for s in switch], [(1, 0, 0, 2, True)])
        self.assertIs(steps[-1], switch[0])

    def test_intimidate_is_one_step_right_after_the_switch(self):
        battle = game.start([[dummy(), dummy("clefable"), mon("incineroar", "intimidate", "protect")],
                             [dummy(), dummy("clefable")]], 1)
        _, steps = play(battle, [Switch(0, 0, 2), idle(0, 1), idle(1, 0), idle(1, 1)])
        self.assertEqual([s["k"] for s in steps[:2]], ["switch", "ability"])
        self.assertFalse(steps[0]["replace"])
        ability = steps[1]
        self.assertEqual((ability["mon"], ability["ability"]), ([0, 2], "Intimidate"))
        self.assertEqual(ability["boosts"], [[[1, 0], "atk", -1], [[1, 1], "atk", -1]])
        self.assertEqual(len(of_kind(steps, "ability")), 1)

    def test_a_flinched_pokemons_move_never_appears(self):
        battle = game.start([[mon("incineroar", "blaze", "fakeout"), dummy()],
                             [mon("garchomp", "sandveil", "dragonclaw"), dummy()]], 1)
        _, steps = play(battle, [Move(0, 0, "fakeout", (1, 0)), idle(0, 1), Move(1, 0, "dragonclaw", (0, 0)), idle(1, 1)])
        self.assertEqual([(s["mon"], s["why"]) for s in of_kind(steps, "cant")], [([1, 0], "flinch")])
        self.assertNotIn("Dragon Claw", [s["move"]["move"] for s in of_kind(steps, "move")])

    def test_weather_and_terrain_show_from_the_step_that_sets_them(self):
        battle = game.start([[mon("garchomp", "sandveil", "electricterrain"), mon("incineroar", "blaze", "sandstorm")],
                             [mon("snorlax", "noability", "raindance"), mon("clefable", "noability", "dragonclaw")]], 1)
        before = arena_view(frame_state(battle)["arena"])
        self.assertEqual(before, {"weather": None, "terrain": None, "room": None, "rooms": [], "sides": [[], []]})
        _, steps = play(battle, [Move(0, 0, "electricterrain"), Move(0, 1, "sandstorm"),
                                 Move(1, 0, "raindance"), Move(1, 1, "dragonclaw", (0, 1))])
        self.assertEqual([s["move"]["move"] for s in steps],
                         ["Electric Terrain", "Sandstorm", "Dragon Claw", "Rain Dance"])
        read = [((s["arena"]["weather"] or {}).get("id"), (s["arena"]["terrain"] or {}).get("left")) for s in steps]
        self.assertEqual(read, [(None, 5), ("sand", 5), ("sand", 5), ("rain", 4)])
        self.assertEqual(steps[-1]["arena"]["weather"], {"id": "rain", "name": "Rain", "left": 4})
        self.assertEqual(steps[-1]["arena"]["terrain"]["name"], "Electric Terrain")

    def test_random_games_name_every_hp_change_and_end_on_the_engines_board(self):
        turns = 0
        for seed in range(30):
            rnd = random.Random(seed)
            policy = random_choices if seed % 2 else greedy_choices
            battle = game.start(DEFAULT_TEAMS, seed)
            for _ in range(10):
                if battle.winner is not None:
                    break
                choices = policy(battle, 0, rnd) + policy(battle, 1, rnd)
                before = frame_state(battle)
                after, frames, groups = record_turn(battle, choices)
                steps = turn_steps(before, frames, groups)
                board = board_view(before)
                for n, step in enumerate(steps):
                    changed = {(s, i) for s, team in enumerate(step["board"]) for i, m in enumerate(team)
                               if m["hp"] != board[s][i]["hp"]}
                    self.assertLessEqual(changed, named(step), f"seed {seed} turn {after.turn} step {n}: {step}")
                    board = step["board"]
                self.assertEqual(board, board_view(frame_state(after)), f"seed {seed} turn {after.turn}")
                battle, turns = after, turns + 1
        self.assertGreater(turns, 100)


def opening(teams, seed=1):
    recorded = record_start(teams, seed)
    return recorded, turn_steps(recorded.before, recorded.frames, recorded.groups)


def intimidates(steps):
    return [(s["mon"], [(b[0], b[2]) for b in s["boosts"]]) for s in of_kind(steps, "ability")]


class OpeningSteps(unittest.TestCase):
    def test_recording_the_opening_starts_the_same_battle(self):
        for seed in range(30):
            recorded = record_start(DEFAULT_TEAMS, seed)
            plain = game.start(DEFAULT_TEAMS, seed)
            self.assertEqual(snapshot(recorded.battle), snapshot(plain))
            self.assertEqual([str(e) for e in recorded.battle.log], [str(e) for e in plain.log])
            self.assertNotIn("log_event", vars(recorded.battle))

    def test_the_leads_come_in_together_onto_an_empty_field(self):
        for seed in range(30):
            recorded, steps = opening(DEFAULT_TEAMS, seed)
            self.assertFalse([m for team in board_view(recorded.before) for m in team if m["active"]])
            self.assertEqual((steps[0]["k"], steps[0]["mons"]), ("leads", [[0, 0], [0, 1], [1, 0], [1, 1]]))
            self.assertEqual(len(of_kind(steps, "leads")), 1)
            self.assertEqual(steps[-1]["board"], board_view(frame_state(recorded.battle)))

    def test_two_intimidates_on_one_side_are_two_steps(self):
        _, steps = opening([[mon("arcanine", "intimidate", "protect"), mon("gyarados", "intimidate", "protect")],
                            [dummy(), dummy("clefable")]])
        self.assertEqual(intimidates(steps), [([0, 0], [([1, 0], -1), ([1, 1], -1)]),
                                              ([0, 1], [([1, 0], -1), ([1, 1], -1)])])

    def test_intimidates_facing_each_other_are_two_steps(self):
        _, steps = opening([[mon("arcanine", "intimidate", "protect"), dummy()],
                            [mon("gyarados", "intimidate", "protect"), dummy("clefable")]])
        self.assertEqual([s["mon"] for s in of_kind(steps, "ability")], [[0, 0], [1, 0]])

    def test_a_blocked_intimidate_names_its_holder(self):
        _, steps = opening([[mon("arcanine", "intimidate", "protect"), mon("gyarados", "intimidate", "protect")],
                            [mon("dragonite", "innerfocus", "protect"), mon("gengar", "innerfocus", "protect")]])
        self.assertEqual([(s["mon"], s["blocked"]) for s in of_kind(steps, "ability")],
                         [([0, 0], [[1, 0], [1, 1]]), ([0, 1], [[1, 0], [1, 1]])])

    def test_the_slower_weather_lead_wins(self):
        recorded, steps = opening([[dummy(), dummy("clefable")],
                                   [mon("pelipper", "drizzle", "protect"), mon("torkoal", "drought", "protect")]])
        self.assertEqual([s["arena"]["weather"] and s["arena"]["weather"]["id"] for s in steps], [None, "rain", "sun"])
        self.assertEqual(recorded.battle.arena["weather"], "sun")


if __name__ == "__main__":
    unittest.main()
