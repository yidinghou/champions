"""A real game (spec 021): the engine replays what I said, forced, and what I haven't said goes the likely way."""
import json
import unittest

from champions.engine.rng import TellingRng
from champions.explore import api, play, real, saved
from tests.rust_support import needs_rust


class Dice(unittest.TestCase):
    def test_an_untold_chance_goes_its_likely_way(self):
        rng = TellingRng()
        rng.aim(type("M", (), {"ref": "p1:a"})(), type("M", (), {"ref": "p2:b"})())
        self.assertTrue(rng.chance(90, "accuracy:thunder"))
        self.assertFalse(rng.chance(10, "crit"))
        self.assertTrue(rng.chance(50, "secondary:x"))
        self.assertEqual(rng.randint(85, 100, "damage_roll"), 93)
        self.assertEqual(rng.randint(1, 100, "hit_count"), 36)         # 3 hits
        self.assertEqual([d["kind"] for d in rng.draws], ["chance", "chance", "chance", "roll", "hits"])
        self.assertEqual(rng.draws[0]["key"], "accuracy:thunder|p1:a|p2:b|0")

    def test_a_certain_chance_draws_nothing(self):
        rng = TellingRng()
        self.assertTrue(rng.chance(100, "accuracy:x"))
        self.assertEqual(rng.draws, [])

    def test_what_i_told_wins_and_the_same_draw_twice_has_its_own_key(self):
        a, b = type("M", (), {"ref": "p1:a"})(), type("M", (), {"ref": "p2:b"})()
        rng = TellingRng({"crit|p1:a|p2:b|1": True, "damage_roll|p1:a|p2:b|0": 88, "hit_count|p1:a|p2:b|0": 5})
        rng.aim(a, b)
        self.assertFalse(rng.chance(4, "crit"))
        self.assertTrue(rng.chance(4, "crit"))                              # the second hit's crit was told
        self.assertEqual(rng.randint(85, 100, "damage_roll"), 88)
        self.assertEqual(rng.randint(1, 100, "hit_count"), 86)              # 5 hits
        self.assertEqual([d["told"] for d in rng.draws], [False, True, True, True])

    def test_other_draws_take_the_low_end_and_the_first_choice(self):
        rng = TellingRng()
        self.assertEqual(rng.randint(2, 5, "confusion_turns"), 2)
        self.assertEqual(rng.choice(["x", "y"], "trace"), "x")
        self.assertEqual(rng.draws, [])


def real_game(iterations=300):
    s = play.make_play(case="play-hint")
    s.iterations = iterations
    s.start({"bring": [1, 0, 3, 4], "seed": 1, "real": True})
    return s


def lock(s):
    return s.lock({"picks": s.hint({})["options"][0]["picks"]})["game"]


@needs_rust
class Flow(unittest.TestCase):
    def tearDown(self):
        self.s.drop()

    def test_start_needs_only_my_four_and_asks_who_they_led_with(self):
        self.s = real_game()
        now = self.s.view(0)["now"]
        self.assertEqual(now["kind"], "leads")
        self.assertEqual(len(now["six"]), 6)
        self.assertEqual(self.s.view(0)["nodes"], [])
        with self.assertRaisesRegex(api.ApiError, "led with"):
            self.s.hint({})

    def test_their_back_two_are_a_question_mark_on_the_page_and_the_engine_plays_a_guess(self):
        self.s = real_game()
        game = self.s.leads({"leads": [0, 1]})["game"]
        board = game["nodes"][0]["board"][1]
        self.assertEqual([m["name"] for m in board], ["Charizard", "Farigiraf", "?", "?"])
        self.assertEqual(game["unseen"], [2, 3])
        engine = self.s.game.teams[1]
        self.assertEqual([m["species"] for m in engine], ["charizard", "farigiraf", "garchomp", "incineroar"])    # the file's bring
        self.assertTrue("garchomp" in json.dumps(self.s.game.snaps[0]))
        self.assertTrue("garchomp" not in json.dumps(game).lower() and "incineroar" not in json.dumps(game).lower())
        self.assertEqual(game["now"]["kind"], "choose")

    def test_a_bad_leads_answer_is_refused_in_words(self):
        self.s = real_game()
        for bad in ([0], [0, 0], [0, 9], "01", None):
            with self.assertRaisesRegex(api.ApiError, "which two"):
                self.s.leads({"leads": bad})

    def test_lock_in_plays_nothing_and_asks_what_they_did(self):
        self.s = real_game()
        self.s.leads({"leads": [0, 1]})
        turn = self.s.game.nodes[-1]["turn"]
        game = lock(self.s)
        self.assertEqual(game["now"]["kind"], "record")
        self.assertEqual(self.s.game.nodes[-1]["turn"], turn)
        self.assertEqual(len(game["now"]["menu"]), 2)
        self.assertTrue(any(o["view"].get("unseen") for o in game["now"]["menu"][1]))          # a Pokémon not seen yet
        self.assertTrue("garchomp" not in json.dumps(game["now"]).lower())
        with self.assertRaisesRegex(api.ApiError, "unlock"):
            self.s.lock({"picks": [0, 0]})
        self.assertEqual(self.s.unlock({})["game"]["now"]["kind"], "choose")

    def test_expect_plays_nothing_and_what_i_say_changes_what_the_engine_has_happen(self):
        self.s = real_game()
        self.s.leads({"leads": [0, 1]})
        lock(self.s)
        snap = self.s.game.snaps[-1]
        base = self.s.expect({"theirs": [0, 0]})
        self.assertEqual(self.s.game.snaps[-1], snap)
        hit = next(d for d in base["draws"] if d["kind"] == "roll")
        self.assertEqual(hit["value"], 93)
        self.assertFalse(hit["told"])
        told = self.s.expect({"theirs": [0, 0], "told": {hit["key"]: 85}})
        again = next(d for d in told["draws"] if d["key"] == hit["key"])
        self.assertEqual((again["value"], again["told"]), (85, True))
        self.assertNotEqual(told["log"], base["log"])

    def test_the_slider_leaves_less_hp_for_a_bigger_roll(self):
        self.s = real_game()
        self.s.leads({"leads": [0, 1]})
        lock(self.s)
        base = self.s.expect({"theirs": [0, 0]})
        roll = next(d for d in base["draws"] if d["kind"] == "roll")
        rolls = self.s.expect({"theirs": [0, 0], "slider": roll["key"]})["rolls"]
        self.assertEqual([r["roll"] for r in rolls], list(range(85, 101)))
        hp = [r["hp"] for r in rolls]
        self.assertEqual(hp, sorted(hp, reverse=True))
        self.assertGreater(hp[0], hp[-1])

    def test_the_order_i_say_is_the_order_it_happens(self):
        self.s = real_game()
        self.s.leads({"leads": [0, 1]})
        lock(self.s)
        first = self.s.expect({"theirs": [0, 0]})["order"]
        ordered = [[row["side"], row["slot"]] for row in first]
        flipped = list(reversed(ordered))
        after = self.s.expect({"theirs": [0, 0], "order": flipped})["order"]
        self.assertEqual([[r["side"], r["slot"]] for r in after], flipped)

    def test_a_record_plays_the_turn_and_replays_to_the_same_end(self):
        self.s = real_game()
        self.s.leads({"leads": [0, 1]})
        lock(self.s)
        game = self.s.record({"theirs": [0, 0], "told": {}})["game"]
        node = game["nodes"][0]
        self.assertEqual((game["at"], node["turn"], node["engine"]["real"]), (1, 1, True))
        self.assertEqual(game["now"]["kind"], "choose")
        record = self.s.game.record
        self.assertEqual([t["real"]["sends"] for t in record["turns"]], [{}])
        again = list(play.replay(record))
        self.assertEqual([r["state"] for r, _ in again], [self.s.game.snaps[-1]])

    def test_reveal_swaps_the_last_unseen_guess_for_another_of_their_six(self):
        self.s = real_game()
        self.s.leads({"leads": [0, 1]})
        game = self.s.reveal({"species": "venusaur"})["game"]
        self.assertEqual([m["species"] for m in self.s.game.teams[1]], ["charizard", "farigiraf", "garchomp", "venusaur"])
        self.assertEqual(game["unseen"], [2])
        self.assertEqual(game["now"]["kind"], "choose")                      # the turn opened again
        with self.assertRaisesRegex(api.ApiError, "isn't one of their six"):
            self.s.reveal({"species": "mew"})
        self.assertEqual(self.s.reveal({"species": "garchomp"})["game"]["unseen"], [])
        with self.assertRaisesRegex(api.ApiError, "all four"):
            self.s.reveal({"species": "sylveon"})

    def test_a_finished_real_game_saves_as_a_real_opponent(self):
        self.s = real_game()
        self.s.leads({"leads": [0, 1]})
        self.assertIn("real", self.s.view(0))

    def _locked(self):
        self.s = real_game()
        self.s.leads({"leads": [0, 1]})
        lock(self.s)
        return self.s.expect({"theirs": [0, 0]})

    def test_each_action_has_a_card_and_the_turn_has_one_for_its_end(self):
        reply = self._locked()
        keys = [c["key"] for c in reply["cards"]]
        self.assertEqual(keys, [f"{r['side']},{r['slot']}" for r in reply["order"]] + ["end"])
        self.assertEqual([(m["side"], m["slot"]) for m in reply["cards"][0]["mons"]], [(0, 0), (0, 1), (1, 0), (1, 1)])

    def test_a_card_marks_only_what_its_move_can_have_done(self):
        reply = self._locked()
        card = next(c for c in reply["cards"] if any("used Flamethrower" in line for line in c["lines"]) and c["key"][0] == "1")
        hurt = [m for m in card["mons"] if m["hurt"]]
        self.assertEqual(len(hurt), 1)
        self.assertEqual(hurt[0]["can"], {"status": ["brn"], "stats": {}, "confused": False, "item": False})
        for m in card["mons"]:
            if m is not hurt[0]:
                self.assertEqual(m["can"], {"status": [], "stats": {}, "confused": False, "item": False})

    def test_what_i_saw_replaces_what_the_engine_had_from_that_card_on(self):
        reply = self._locked()
        first = reply["cards"][0]["key"]
        fix = {"1:0": {"hp": 7, "status": "brn", "boosts": {"atk": -2}, "confused": True}, "0:1": {"item": False}}
        again = self.s.expect({"theirs": [0, 0], "fixes": {first: fix}})
        mons = {m["ref"]: m for m in again["cards"][0]["mons"]}
        foe = mons["1:0"]
        self.assertEqual((foe["hp"], foe["status"], foe["boosts"]["atk"], foe["confused"]), (7, "brn", -2, True))
        self.assertNotEqual(foe["engine"]["hp"], 7)
        self.assertIsNone(mons["0:1"]["item"])
        later = {m["ref"]: m for m in again["cards"][1]["mons"]}
        self.assertEqual(later["1:0"]["was"]["hp"], 7)

    def test_a_pokemon_i_say_fainted_does_not_move_and_one_i_say_survived_does(self):
        reply = self._locked()
        first, second = reply["cards"][0]["key"], reply["cards"][1]["key"]
        side, slot = (int(x) for x in second.split(","))
        ref = next(m["ref"] for m in reply["cards"][0]["mons"] if (m["side"], m["slot"]) == (side, slot))
        down = self.s.expect({"theirs": [0, 0], "fixes": {first: {ref: {"hp": 0}}}})
        self.assertNotIn(second, [c["key"] for c in down["cards"]])
        up = self.s.expect({"theirs": [0, 0], "fixes": {first: {ref: {"hp": 1}}}})
        self.assertIn(second, [c["key"] for c in up["cards"]])

    def test_a_berry_my_number_sets_off_is_used_on_that_card_and_my_number_stands(self):
        reply = self._locked()
        first = reply["cards"][0]["key"]
        farigiraf = next(m for m in reply["cards"][0]["mons"] if m["species"] == "farigiraf")
        self.assertEqual(farigiraf["item"], "sitrusberry")
        again = self.s.expect({"theirs": [0, 0], "fixes": {first: {farigiraf["ref"]: {"hp": 40}}}})
        after = next(m for m in again["cards"][0]["mons"] if m["ref"] == farigiraf["ref"])
        self.assertEqual((after["hp"], after["item"]), (40, None))

    def test_corrections_are_saved_and_replay_to_the_same_end(self):
        reply = self._locked()
        self.s.record({"theirs": [0, 0], "fixes": {reply["cards"][0]["key"]: {"1:0": {"hp": 7}}, "end": {"0:0": {"status": "par"}}}})
        state = self.s.game.snaps[-1]
        self.assertEqual([r["state"] for r, _ in play.replay(self.s.game.record)], [state])

    def test_a_bad_correction_is_refused_in_words(self):
        self._locked()
        for bad in ({"9,9": {}}, {"end": {"3:0": {"hp": 1}}}, {"end": {"1:0": {"hp": -1}}}, {"end": {"1:0": {"status": "sad"}}},
                    {"end": {"1:0": {"boosts": {"atk": 9}}}}, {"end": {"1:0": {"item": "leftovers"}}}):
            with self.assertRaisesRegex(api.ApiError, "a correction"):
                self.s.expect({"theirs": [0, 0], "fixes": bad})

    def test_a_sleeping_pokemon_is_asked_whether_it_could_move(self):
        reply = self._locked()
        first, second = reply["cards"][0]["key"], reply["cards"][1]["key"]
        side, slot = (int(x) for x in second.split(","))
        ref = next(m["ref"] for m in reply["cards"][0]["mons"] if (m["side"], m["slot"]) == (side, slot))
        asleep = {"theirs": [0, 0], "fixes": {first: {ref: {"status": "slp"}}}}
        card = next(c for c in self.s.expect(asleep)["cards"] if c["key"] == second)
        ask = next(d for d in card["draws"] if d["key"].startswith("able|"))
        self.assertFalse(ask["value"])
        woke = self.s.expect({**asleep, "told": {ask["key"]: True}})
        card = next(c for c in woke["cards"] if c["key"] == second)
        self.assertIsNone(next(m for m in card["mons"] if m["ref"] == ref)["status"])

    def test_a_hit_i_say_was_survived_still_does_what_it_does(self):
        from champions.engine import told as marks
        from champions.engine.actions import Move
        from champions.engine.replay import restore
        self._locked()
        battle = restore(self.s.game.snaps[-1])
        engine = marks.snapshot(battle)
        engine["1:1"]["hp"] = 0
        battle.sides[1].team[1].hp = 0
        marks.survived(battle, Move(0, 0, "zapcannon", (1, 1)), engine, {"1:1": {"hp": 5}})
        self.assertEqual((battle.sides[1].team[1].hp, battle.sides[1].team[1].status), (5, "par"))


if __name__ == "__main__":
    unittest.main()
