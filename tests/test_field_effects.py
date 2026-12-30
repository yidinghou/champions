"""The field effects (spec 041): what a step tells the page for them and the plan of their timing."""
import json
import random
import shutil
import subprocess
import unittest
from pathlib import Path

from champions.engine import game
from champions.engine.actions import Move
from champions.engine.recorder import frame_state, record_start, record_turn
from champions.engine.steps import arena_view, board_view, turn_steps
from champions.explore.cases import DEFAULT_TEAMS
from champions.solver.rollout import random_choices

from .test_steps import dummy, idle, mon, of_kind, play

ROOT = Path(__file__).resolve().parent.parent


class WhatAStepTells(unittest.TestCase):
    def test_trick_room_is_part_of_the_arena_until_it_ends(self):
        battle = game.start([[mon("farigiraf", "noability", "trickroom", "protect"), dummy()], [dummy(), dummy("clefable")]], 1)
        battle, steps = play(battle, [Move(0, 0, "trickroom"), idle(0, 1), idle(1, 0), idle(1, 1)])
        cast = next(s for s in of_kind(steps, "move") if s["move"]["move"] == "Trick Room")
        self.assertEqual((cast["aim"], cast["arena"]["room"]), ("field", {"id": "trickroom", "name": "Trick Room", "left": 4}))
        for _ in range(4):                                  # 4 left: the turn's countdown lands on its last step
            battle, steps = play(battle, [idle(0, 0), idle(0, 1), idle(1, 0), idle(1, 1)])
        self.assertEqual([(s["over"], s["eot"], s["arena"]["room"]) for s in steps if s.get("over")], [(True, True, None)])

    def test_a_screen_is_aimed_at_the_users_side(self):
        battle = game.start([[mon("grimmsnarl", "noability", "reflect", "protect"), dummy()], [dummy(), dummy("clefable")]], 1)
        battle, steps = play(battle, [Move(0, 0, "reflect"), idle(0, 1), idle(1, 0), idle(1, 1)])
        self.assertEqual([s.get("aim") for s in of_kind(steps, "move") if s["move"]["move"] == "Reflect"], ["side"])
        left = lambda: arena_view(frame_state(battle)["arena"])["sides"]
        self.assertEqual(left(), [[{"id": "reflect", "name": "Reflect", "left": 4}], []])         # 5 turns, one gone
        self.assertEqual(steps[-1]["arena"]["sides"], left())
        for _ in range(3):
            battle, steps = play(battle, [idle(0, 0), idle(0, 1), idle(1, 0), idle(1, 1)])
        self.assertEqual([c["left"] for c in left()[0]], [1])
        battle, steps = play(battle, [idle(0, 0), idle(0, 1), idle(1, 0), idle(1, 1)])
        self.assertEqual((left(), steps[-1]["arena"]["sides"]), ([[], []], [[], []]))

    def test_a_focus_sash_goes_off_after_the_hit_it_survives(self):
        battle = game.start([[mon("garchomp", "sandveil", "dragonclaw"), dummy()],
                             [mon("venusaur", "noability", "protect", item="focussash"), dummy()]], 1)
        battle.sides[1].team[0].max_hp = battle.sides[1].team[0].hp = 20
        _, steps = play(battle, [Move(0, 0, "dragonclaw", (1, 0)), idle(0, 1), idle(1, 1)])
        used = [e for s in of_kind(steps, "move") for e in s["effects"] if e.get("used")]
        self.assertEqual([(e["used"], e["after"]) for e in used], [({"id": "focussash", "name": "Focus Sash"}, 1)])

    def test_an_item_knocked_off_is_not_used_up(self):
        battle = game.start([[mon("incineroar", "noability", "knockoff"), dummy()],
                             [mon("snorlax", "noability", "bodyslam", item="leftovers"), dummy("clefable")]], 1)
        _, steps = play(battle, [Move(0, 0, "knockoff", (1, 0)), idle(0, 1), Move(1, 0, "bodyslam", (0, 1)), idle(1, 1)])
        effects = [e for s in of_kind(steps, "move") for e in s["effects"] if "knocked off" in e["text"]]
        self.assertEqual(len(effects), 1)
        self.assertNotIn("used", effects[0])

    def test_an_ability_that_sets_the_weather_is_named(self):
        opening = record_start([[mon("pelipper", "drizzle", "protect"), dummy()], [dummy(), dummy("clefable")]], 1)
        steps = turn_steps(opening.before, opening.frames, opening.groups)
        self.assertEqual([s["ability"] for s in steps if s.get("ability")], ["Drizzle"])


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Plan(unittest.TestCase):
    def test_the_plan_ends_each_step_on_the_engines_board(self):
        turns, teams = [], [DEFAULT_TEAMS]
        meta = sorted((ROOT / "teams" / "meta").glob("*.json"))
        sets = [json.loads(p.read_text())["team"][:4] for p in meta]
        teams += [[a, b] for a, b in zip(sets, sets[1:])]
        for seed, pair in enumerate(teams):
            opening = record_start(pair, seed)
            turns.append({"before": board_view(opening.before), "arena_before": arena_view(opening.before["arena"]),
                          "steps": turn_steps(opening.before, opening.frames, opening.groups)})
            battle, dice = opening.battle, random.Random(seed)
            while battle.winner is None and battle.turn < 12:
                before = frame_state(battle)
                battle, frames, groups = record_turn(battle, random_choices(battle, 0, dice) + random_choices(battle, 1, dice), seed)
                turns.append({"before": board_view(before), "arena_before": arena_view(before["arena"]),
                              "steps": turn_steps(before, frames, groups)})
        out = subprocess.run(["node", str(ROOT / "tests/js/fxplan.test.mjs")], input=json.dumps(turns), capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr[-3000:])
        self.assertIn("checks passed", out.stdout)
        for cue in ("lunge", "shake", "status", "arrows", "item", "weather", "wash", "guard", "guardhit"):
            self.assertIn(cue, out.stdout)                       # the games reached it


if __name__ == "__main__":
    unittest.main()
