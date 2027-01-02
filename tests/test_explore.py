"""The board the play page draws, and the cases it opens."""
import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from champions.engine.recorder import frame_state, record_start, record_turn
from champions.engine import game, labels
from champions.engine.actions import Move
from champions.engine.replay import restore, snapshot
from champions.engine.steps import turn_steps
from champions.engine.teams import build_battle
from champions.explore import api, board, cases, play
from tests.rust_support import needs_rust, why_not

BUDGET = 0.2


def spec(species, ability, moves, **extra):
    return {"species": species, "ability": ability, "moves": moves, **extra}


class AimedAt(unittest.TestCase):
    def setUp(self):
        moves = ["dragonclaw", "rockslide", "earthquake", "helpinghand", "protect", "tailwind", "raindance", "counter"]
        self.b = build_battle([[spec("garchomp", "sandveil", moves), spec("dragonite", "innerfocus", ["protect"])],
                               [spec("gengar", "cursedbody", ["protect"]), spec("gyarados", "intimidate", ["protect"])]])

    def aimed(self, move, target=(1, 0)):
        return board.aimed_at(self.b, Move(0, 0, move, target))

    def test_a_single_target_is_the_chosen_one_partner_included(self):
        self.assertEqual(self.aimed("dragonclaw", (1, 1)), [[1, 1]])
        self.assertEqual(self.aimed("dragonclaw", (0, 1)), [[0, 1]])

    def test_spread_moves_reach_every_living_foe_and_earthquake_the_partner(self):
        self.assertEqual(self.aimed("rockslide"), [[1, 0], [1, 1]])
        self.assertEqual(self.aimed("earthquake"), [[1, 0], [1, 1], [0, 1]])
        self.b.sides[1].team[0].hp = 0
        self.assertEqual(self.aimed("rockslide"), [[1, 1]])

    def test_helping_hand_points_at_the_partner(self):
        self.assertEqual(self.aimed("helpinghand"), [[0, 1]])

    def test_moves_on_the_user_its_side_or_the_field_point_at_nobody(self):
        for move in ("protect", "tailwind", "raindance", "counter"):
            with self.subTest(move):
                self.assertEqual(self.aimed(move), [])

    def test_user_is_a_team_index_whatever_the_field_slot(self):
        self.b.sides[0].active = [1, 0]
        view = board.slot_view(self.b, Move(0, 1, "dragonclaw", (1, 0)))
        self.assertEqual((view["user"], view["mon"], view["target"]), (0, "Garchomp", "Gengar"))

    def test_the_target_name_shows_only_when_there_is_a_choice(self):
        self.b.sides[1].team[1].hp = 0
        self.assertIsNone(board.slot_view(self.b, Move(0, 0, "dragonclaw", (1, 0)))["target"])


class Movesets(unittest.TestCase):
    def test_the_board_names_ability_and_item_and_counts_pp_down(self):
        b = game.start([[spec("garchomp", "sandveil", ["dragonclaw"], item="sitrusberry")],
                        [spec("gengar", "cursedbody", ["protect"])]], 1)
        mon = board.board(b)[0][0]
        self.assertEqual((mon["ability"], mon["item"]), ("Sand Veil", "Sitrus Berry"))
        full = mon["moves"][0]["pp"]
        game.play_turn(b, [Move(0, 0, "dragonclaw", (1, 0)), Move(1, 0, "protect", None)])
        move = board.board(b)[0][0]["moves"][0]
        self.assertEqual((move["pp"], move["max"]), (full - 1, full))
        self.assertEqual(mon["set"]["sp"], "0/0/0/0/0/0")


class FieldAndEffects(unittest.TestCase):
    def test_rain_tailwind_and_taunt_show_their_turns_and_one_turn_effects_do_not(self):
        b = build_battle([[spec("garchomp", "sandveil", ["protect"],
                                volatiles={"taunt": 2, "protect": True, "flinch": True, "followme": 1})],
                          [spec("gengar", "cursedbody", ["protect"])]])
        b.arena.update(weather="rain", weather_turns=4)
        b.sides[0].conditions["tailwind"] = 3
        self.assertEqual(board.board(b)[0][0]["effects"], ["Taunted · 2 left"])
        field = board.field(b)
        self.assertEqual(field["all"], [{"name": "Rain", "left": 4}])
        self.assertEqual(field["sides"], [[{"name": "Tailwind", "left": 3}], []])

    def test_lasting_effects_are_on_the_boards_a_turn_plays_back_on(self):
        b = build_battle([[spec("whimsicott", "prankster", ["taunt"])], [spec("garchomp", "sandveil", ["dragonclaw"])]])
        after, frames, groups = record_turn(b, [Move(0, 0, "taunt", (1, 0)), Move(1, 0, "dragonclaw", (0, 0))], seed=1)
        boards = [st["board"][1][0]["effects"] for st in turn_steps(frame_state(b), frames, groups)]
        self.assertEqual((boards[0], boards[-1]), (["Taunted · 3 left"], ["Taunted · 2 left"]))
        self.assertEqual(boards[-1], board.board(after)[1][0]["effects"])              # the same words when it comes to rest

    def test_labels_come_from_the_engine_tables(self):
        b = build_battle([[spec("garchomp", "sandveil", ["protect"])], [spec("gengar", "cursedbody", ["protect"])]])
        for kind, name in labels.WEATHER_NAMES.items():
            b.arena.update(weather=kind, weather_turns=2)
            self.assertEqual(board.field(b)["all"][0]["name"], name)
        b.arena = {}
        for kind, name in labels.TERRAIN_WORDS.items():
            b.arena.update(terrain=kind, terrain_turns=2)
            self.assertEqual(board.field(b)["all"][0]["name"], name)
        b.arena = {"trick_room": 3}
        self.assertEqual(board.field(b)["all"], [{"name": labels.TRICK_ROOM_NAME, "left": 3}])
        for kind, name in labels.SIDE_WORDS.items():
            b.sides[1].conditions = {kind: 1}
            left = None if kind in labels.LASTING else 1                 # a hazard or Healing Wish has no turns to show
            self.assertEqual(board.field(b)["sides"][1], [{"name": name, "left": left}])
        for kind, name in labels.EFFECT_NAMES.items():
            mon = b.sides[0].team[0]
            mon.item = "choicescarf"
            mon.volatiles = {kind: {"move": "protect", "turns": 2, "hp": 9} if kind in ("encore", "disable", "substitute", "rampage")
                             else "protect" if kind == "choicelock" else 2}
            self.assertTrue(board.board(b)[0][0]["effects"][0].startswith(name), kind)

    def test_the_explorer_defines_no_labels_of_its_own(self):
        here = Path(api.__file__).parent
        source = "".join(p.read_text() for p in [*here.glob("*.py"), *here.glob("static/*.js")])
        for name in [*labels.WEATHER_NAMES.values(), *labels.TERRAIN_WORDS.values(), *labels.SIDE_WORDS.values(),
                     "Taunted", "Confused"]:
            self.assertNotRegex(source, f'["\']{name}["\']')


class SeededCases(unittest.TestCase):
    def test_every_case_opens(self):
        self.assertIn("explorer-tour", cases.names())
        for name in cases.names():
            if play.is_play_case(name):
                self.assertTrue(play.load_case(name)["look_for"])
                continue                                    # opened by champions play
            with self.subTest(name):
                case, opening = cases.load_case(name, record_start)
                self.assertTrue(case["title"] and case["look_for"])
                self.assertIn(f"  1. {case['look_for'][0]}", cases.describe(case))

    def test_an_unknown_name_lists_the_cases(self):
        with self.assertRaises(cases.CaseError) as c:
            cases.load_case("nope")
        self.assertEqual(str(c.exception), f"no case 'nope'; cases: {', '.join(cases.names())}")

    def test_a_bad_case_names_the_file_and_the_problem(self):
        good = {"title": "t", "look_for": ["x"], "teams": [[spec("garchomp", "sandveil", ["protect"])]] * 2}
        mon = spec("garchomp", "sandveil", ["protect"])
        bad = {"no teams": ({"title": "t", "look_for": []}, "teams"),
               "species": ({**good, "teams": [[{**mon, "species": "agumon"}], [mon]]}, "agumon"),
               "move": ({**good, "teams": [[{**mon, "moves": ["splashattack"]}], [mon]]}, "splashattack"),
               "ability": ({**good, "teams": [[{**mon, "ability": "nope"}], [mon]]}, "nope"),
               "item": ({**good, "teams": [[{**mon, "item": "nopeberry"}], [mon]]}, "nopeberry"),
               "turns": ({**good, "turns": [[]]}, "turns"),
               "not json": ("{", "JSON")}
        with tempfile.TemporaryDirectory() as tmp:
            for label, (content, word) in bad.items():
                path = Path(tmp) / "bad.json"
                path.write_text(content if isinstance(content, str) else json.dumps(content))
                with self.subTest(label), self.assertRaises(cases.CaseError) as c:
                    cases.load_case(str(path))
                self.assertIn(str(path), str(c.exception))
                self.assertIn(word, str(c.exception))


if __name__ == "__main__":
    unittest.main()
