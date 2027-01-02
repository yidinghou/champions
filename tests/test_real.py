"""A real game (specs 021, 023, 024): watched, both sides told; the engine replays it, and the rest goes the likely way."""
import json
import unittest

from champions.engine.actions import Move
from champions.engine.recorder import frame_state, record_turn
from champions.engine.replay import restore
from champions.engine.rng import TellingRng
from champions.engine.steps import turn_steps
from champions.engine.teams import build_battle
from champions.explore import api, play, real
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

    def test_a_hit_count_is_told_once_for_a_move_that_rolls_each_hit(self):
        told = TellingRng({"hits:populationbomb|p2:a|p1:b|1": 3}).told
        acc = "accuracy:populationbomb|p2:a|p1:b|"
        self.assertEqual([told.get(acc + str(n)) for n in range(5)], [True, True, True, False, None])
        self.assertFalse(TellingRng({"hits:populationbomb|p2:a|p1:b|1": 0}).told[acc + "0"])       # 0: it missed

    def test_population_bomb_asks_how_many_hits_not_hit_for_each(self):
        from champions.engine import game
        from champions.engine.actions import Move
        mon = lambda sp, ab, *mv: {"species": sp, "ability": ab, "item": None, "nature": "serious", "sp": "0/0/0/0/0/0",
                                   "moves": list(mv)}
        b = game.start([[mon("snorlax", "thickfat", "bodyslam"), mon("dragonite", "innerfocus", "bodyslam")],
                        [mon("maushold-family-of-four", "technician", "populationbomb"), mon("whimsicott", "prankster", "protect")]],
                       1, "doubles")
        choices = [Move(0, 0, "bodyslam", (1, 1)), Move(0, 1, "bodyslam", (1, 1)), Move(1, 0, "populationbomb", (0, 1)),
                   Move(1, 1, "protect", None)]

        def asked(told):
            rng = TellingRng(told)
            reply = api.play(b, choices, 1, rng=rng, hold=0, fixes={})
            card = next(c for c in reply["cards"] if c["key"] == "1,0")
            ours = [d for d in rng.draws if d["key"] in card["draws"] and "populationbomb" in d["key"]]
            return reply, [d for d in real._hit_counts(card, ours, rng)]

        _, draws = asked({})
        self.assertEqual([(d["kind"], d["value"], d["min"], d["max"]) for d in draws], [("hits", 10, 0, 10)])
        reply, draws = asked({draws[0]["key"]: 4})
        self.assertIn("Dragonite (P1) was hit 4 times", reply["log"])
        self.assertEqual([(d["value"], d["told"]) for d in draws], [(4, True)])

    def test_other_draws_take_the_low_end_and_the_first_choice(self):
        rng = TellingRng()
        self.assertEqual(rng.randint(2, 5, "confusion_turns"), 2)
        self.assertEqual(rng.choice(["x", "y"], "trace"), "x")
        self.assertEqual(rng.draws, [])


def real_game(iterations=300):
    s = play.make_play(case="play-hint")
    s.iterations = iterations
    s.start({"seed": 1, "real": True})
    return s


class Survived(unittest.TestCase):
    def test_one_the_engine_had_fainted_but_i_say_survived_keeps_what_lasted_on_it(self):
        b = build_battle([[{"species": "gengar", "ability": "cursedbody", "moves": ["protect"], "volatiles": {"taunt": 3, "perishsong": 3}}],
                          [{"species": "garchomp", "ability": "roughskin", "moves": ["earthquake", "dragonclaw"]}]])
        mon = b.sides[0].team[0]
        mon.hp = 1
        said = [Move(0, 0, "struggle", (1, 0)), Move(1, 0, "dragonclaw", (0, 0))]
        fell, _, _ = record_turn(b, said, seed=1, order=[(1, 0), (0, 0)], fixes={})
        self.assertEqual(fell.sides[0].team[0].hp, 0)
        hit, _, _ = record_turn(b, said, seed=1, order=[(1, 0), (0, 0)], fixes={"1,0": {"0:0": {"hp": 60}}})
        mine = hit.sides[0].team[0]
        self.assertGreater(mine.hp, 0)
        self.assertEqual((mine.volatiles.get("taunt"), mine.volatiles.get("perishsong")), (2, 2))

    def test_one_i_say_survived_the_end_of_the_turn_has_a_turn_less_and_no_shield(self):
        b = build_battle([[{"species": "snorlax", "ability": "thickfat", "moves": ["protect"], "status": "psn", "volatiles": {"healblock": 2}}],
                          [{"species": "garchomp", "ability": "roughskin", "moves": ["protect"]}]])
        b.sides[0].team[0].hp = 1
        said = [Move(0, 0, "protect", None), Move(1, 0, "protect", None)]
        after, _, _ = record_turn(b, said, seed=1, fixes={"end": {"0:0": {"hp": 9}}})
        mine = after.sides[0].team[0]
        self.assertEqual((mine.hp, mine.volatiles.get("healblock"), "protect" in mine.volatiles), (9, 1, False))

    def test_the_hp_i_type_is_the_hit_even_once_a_red_card_has_sent_its_attacker_out(self):
        b = build_battle([[{"species": "garchomp", "ability": "sandveil", "moves": ["dragonclaw"]}, {"species": "incineroar", "ability": "intimidate", "moves": ["protect"]}],
                          [{"species": "archaludon", "ability": "sturdy", "item": "redcard", "moves": ["flashcannon"]}]], format="singles")
        full = b.sides[1].team[0].hp
        _, frames, groups = record_turn(b, [Move(0, 0, "dragonclaw", (1, 0)), Move(1, 0, "flashcannon", (0, 0))], seed=1,
                                        order=[(0, 0), (1, 0)], fixes={"0,0": {"1:0": {"hp": full - 20}}})
        steps = turn_steps(frame_state(b), frames, groups)
        sent = next(i for i, s in enumerate(steps) if s["k"] == "switch")
        self.assertEqual(steps[0]["hits"][0]["dmg"], 20)
        self.assertEqual({s["board"][1][0]["hp"] for s in steps[:sent + 2]}, {full - 20})
        self.assertFalse([s for s in steps if s.get("why") == "as seen"])


@needs_rust
class Flow(unittest.TestCase):
    def tearDown(self):
        self.s.drop()

    def open(self):
        self.s = real_game()
        return self.s.leads({"leads": [[1, 0], [0, 1]]})["game"]

    def said(self, side, slot, **wanted):
        """The option of side's slot whose view matches."""
        options = self.s._now_record()["menu"][side][str(slot)]
        return next(o["choice"] for o in options if not o.get("reveal") and all(o["view"].get(k) == v for k, v in wanted.items()))

    def turn(self, **extra):
        """Their Charizard burns my left Pokémon; everyone else plays their stand-in."""
        flame = self.said(1, 0, move="Flamethrower", target_side=0)
        return {"said": {"1,0": flame}, **extra}

    def card(self, reply, key):
        return next(c for c in reply["cards"] if c["key"] == key)

    def mon(self, card, side, slot):
        return next(m for m in card["mons"] if (m["side"], m["slot"]) == (side, slot))

    def test_a_start_needs_no_bring_and_asks_both_sides_leads(self):
        self.s = real_game()
        game = self.s.view(0)
        self.assertEqual((game["now"], game["nodes"]), ({"kind": "leads"}, []))
        with self.assertRaisesRegex(api.ApiError, "led with"):
            self.s.hint({})
        for bad in ([[0, 1]], [[0, 0], [0, 1]], [[0, 1], [0, 9]], None):
            with self.assertRaisesRegex(api.ApiError, "led with"):
                self.s.leads({"leads": bad})

    def test_both_sides_back_two_are_hidden_and_the_turn_is_asked_straight_away(self):
        game = self.open()
        for side in (0, 1):
            self.assertEqual([m["name"] for m in game["nodes"][0]["board"][side]][2:], ["?", "?"])
        self.assertEqual(game["unseen"], [[2, 3], [2, 3]])
        self.assertEqual((game["now"]["kind"], game["now"]["turn"]), ("record", 1))
        self.assertEqual([sorted(m) for m in game["now"]["menu"]], [["0", "1"], ["0", "1"]])
        with self.assertRaisesRegex(api.ApiError, "no lock-in"):
            self.s.lock({"picks": [0, 0]})
        self.assertIsNotNone(self.s.value({})["value"])                       # MCTS is thinking meanwhile

    def test_my_back_two_are_known_when_i_name_my_four(self):
        self.s = real_game()
        lead = lambda **kw: self.s.leads({"leads": [[1, 0], [0, 1]], **kw})["game"]
        game = lead(four=[1, 0, 5, 3])
        six = [m["species"] for m in self.s.team["team"]]
        self.assertEqual(game["unseen"], [[], [2, 3]])
        self.assertEqual([m["species"] for m in game["nodes"][0]["board"][0]], [six[i] for i in (1, 0, 5, 3)])
        switches = [o for o in game["now"]["menu"][0]["0"] if o["view"].get("switch")]
        self.assertEqual({(o["view"]["to"], o["choice"]["switch"]) for o in switches}, {(six[5], 2), (six[3], 3)})
        rows = [v for r in self.s.value({})["table"]["rows"] for v in r["view"] if v.get("switch")]
        self.assertNotIn("?", [v["switch"] for v in rows])
        self.assertEqual(self.s.release({"keep": [[], []]})["game"]["unseen"], [[], [2, 3]])        # still not a guess
        self.s.relead({})
        self.assertEqual(lead(four=[1, 2, 5, 3])["unseen"], [[2, 3], [2, 3]])      # I led with one not in it: who stayed home isn't known
        self.s.relead({})
        self.assertEqual(lead(four=[1, 0, 5])["unseen"], [[3], [2, 3]])
        self.s.relead({})
        for bad in ([1, 1], [9], "x", [0, 1, 2, 3, 4]):
            with self.assertRaisesRegex(api.ApiError, "my four"):
                lead(four=bad)

    def test_mcts_names_nobody_it_only_guesses(self):
        self.open()
        table = self.s.value({})["table"]
        hidden = self.s.game.unseen
        found = 0
        for pair in table["rows"] + table["cols"]:
            for choice, view in zip(pair["choices"], pair["view"]):
                if choice.get("switch") in hidden[choice["side"]]:
                    found += 1
                    self.assertEqual((view["switch"], view["to"]), ("?", None))
        masked = real.mask_pairs([{"choices": [{"side": 0, "slot": 0, "switch": 2}], "view": [{"switch": "Pelipper", "to": "pelipper"}]}], hidden)
        self.assertEqual(masked[0]["view"][0], {"switch": "?", "to": None})

    def test_a_switch_to_one_not_seen_is_offered_as_each_species_it_could_be(self):
        self.open()
        for side in (0, 1):
            options = self.s._now_record()["menu"][side]["0"]
            reveals = [o["reveal"] for o in options if o.get("reveal") and o["view"].get("switch")]
            self.assertEqual(len(reveals), 4, side)                            # six less the two leads
            self.assertFalse(any("switch" in o["choice"] for o in options))     # no guess among the switches

    def test_a_species_named_takes_a_guess_s_place_and_its_switch_can_then_be_said(self):
        self.open()
        before = [spec["species"] for spec in self.s.game.teams[0]]
        other = next(s["species"] for s in self.s.team["team"] if s["species"] not in before)
        reply = self.s.reveal({"side": 0, "species": other})
        index = reply["index"]
        self.assertEqual(self.s.game.teams[0][index]["species"], other)
        self.assertEqual(reply["game"]["unseen"][0], [i for i in (2, 3) if i != index])
        out = self.s.expect({"said": {"0,0": {"side": 0, "slot": 0, "switch": index}}})
        self.assertEqual(out["cards"][0]["key"], "0,0")
        with self.assertRaisesRegex(api.ApiError, "already been seen"):
            self.s.reveal({"side": 0, "species": other})
        with self.assertRaisesRegex(api.ApiError, "isn't one of their six"):
            self.s.reveal({"side": 1, "species": "mew"})

    def test_no_hp_numbers_reach_the_page(self):
        self.open()
        reply = self.s.expect(self.turn())
        words = [line for c in reply["cards"] for line in c["lines"]] + reply["log"]
        self.assertTrue(any("%" in line for line in words))
        self.assertFalse([line for line in words if "/" in line and "(P" in line and "damage" in line])
        self.assertEqual(real.in_percent("Grimmsnarl (P1) takes 81 damage (121/202)"), "Grimmsnarl (P1) is down to 60%")
        self.assertEqual(real.in_percent("A (P1) is hurt by recoil (78)"), "A (P1) is hurt by recoil")

    def test_expect_plays_nothing_and_what_i_say_changes_what_the_engine_has_happen(self):
        self.open()
        snap = self.s.game.snaps[-1]
        base = self.s.expect(self.turn())
        self.assertEqual(self.s.game.snaps[-1], snap)
        hit = next(d for d in base["draws"] if d["kind"] == "roll")
        told = self.s.expect(self.turn(told={hit["key"]: 85}))
        again = next(d for d in told["draws"] if d["key"] == hit["key"])
        self.assertEqual((hit["value"], again["value"], again["told"]), (93, 85, True))

    def test_each_action_has_a_card_that_marks_only_what_it_can_have_done(self):
        self.open()
        reply = self.s.expect(self.turn())
        keys = [c["key"] for c in reply["cards"]]
        self.assertEqual(keys, [f"{r['side']},{r['slot']}" for r in reply["order"]] + ["end"])
        card = self.card(reply, "1,0")
        hurt = [m for m in card["mons"] if m["hurt"]]
        self.assertEqual([m["can"] for m in hurt], [{"status": ["brn"], "stats": {}, "confused": False, "item": False}])

    def test_the_order_i_say_is_the_order_it_happens(self):
        self.open()
        ordered = [[r["side"], r["slot"]] for r in self.s.expect(self.turn())["order"]]
        flipped = list(reversed(ordered))
        after = self.s.expect(self.turn(order=flipped))["order"]
        self.assertEqual([[r["side"], r["slot"]] for r in after], flipped)

    def test_what_i_saw_replaces_what_the_engine_had_and_a_berry_it_sets_off_is_used(self):
        self.open()
        first = self.s.expect(self.turn())["cards"][0]["key"]
        fix = {"1:0": {"hp": 7, "status": "brn", "boosts": {"atk": -2}, "confused": True}, "1:1": {"hp": 40}}
        again = self.s.expect(self.turn(fixes={first: fix}))
        mons = {m["ref"]: m for m in again["cards"][0]["mons"]}
        foe = mons["1:0"]
        self.assertEqual((foe["hp"], foe["status"], foe["boosts"]["atk"], foe["confused"]), (7, "brn", -2, True))
        self.assertEqual((mons["1:1"]["hp"], mons["1:1"]["item"]), (40, None))            # her Sitrus Berry
        self.assertEqual({m["ref"]: m for m in again["cards"][1]["mons"]}["1:0"]["was"]["hp"], 7)

    def switch_draw(self, reply, key):
        return next((d for d in self.card(reply, key)["draws"] if d["kind"] == "switch"), None)

    def parting_shot(self):
        """My Grimmsnarl's Parting Shot at their Charizard, with nobody named to come in."""
        options = self.s._now_record()["menu"][0]["0"]
        choice = next(o["choice"] for o in options if o["view"].get("move") == "Parting Shot" and o["view"]["target_species"] == "charizard")
        return {k: v for k, v in choice.items() if k != "pivot_to"}

    def active(self, board, side):
        return {m["slot"]: m["species"] for m in board[side] if m.get("active")}

    def test_a_pivot_that_lands_asks_who_came_in_and_that_one_does(self):
        self.open()
        body = {"said": {"0,0": self.parting_shot()}}
        draw = self.switch_draw(self.s.expect(body), "0,0")
        self.assertEqual((draw["side"], draw["target"], draw["value"]), (0, "p1:grimmsnarl", None))
        self.assertEqual(len([o for o in draw["options"] if o.get("reveal")]), 4)
        species = draw["options"][-1]["reveal"]
        body["told"] = {draw["key"]: self.s.reveal({"side": 0, "species": species})["index"]}
        self.assertEqual(self.active(self.s.expect(body)["board"], 0)[0], species)
        self.s.record(body)
        self.assertEqual(self.active(self.s.game.nodes[-1]["board"], 0)[0], species)
        self.assertEqual(self.s.game.record["turns"][-1]["row"][0]["pivot_to"], body["told"][draw["key"]])
        self.assertEqual([r["state"] for r, _ in play.replay(self.s.game.record)], [self.s.game.snaps[-1]])
        self.assertEqual(self.s.reopen({"turn": 1})["record"]["told"], body["told"])

    def test_a_pivot_that_is_protected_against_switches_nobody(self):
        self.open()
        body = {"said": {"0,0": self.parting_shot(), "1,0": self.said(1, 0, move="Protect")}}
        reply = self.s.expect(body)
        self.assertIsNone(self.switch_draw(reply, "0,0"))
        self.assertEqual(self.active(reply["board"], 0)[0], "grimmsnarl")

    def test_a_move_that_drags_one_out_asks_who_not_the_first_on_the_bench(self):
        self.s = real_game()
        self.s.leads({"leads": [[1, 0], [3, 0]]})                              # their Garchomp has Dragon Tail
        first, second = (self.s.reveal({"side": 0, "species": s})["index"] for s in ("pelipper", "venusaur"))
        options = self.s._now_record()["menu"][1]["0"]
        tail = next(o["choice"] for o in options if o["view"].get("move") == "Dragon Tail" and o["view"]["target_species"] == "charizard")
        body = {"said": {"1,0": tail}}
        draw = self.switch_draw(self.s.expect(body), "1,0")
        self.assertEqual((draw["side"], draw["target"], sorted(o["to"] for o in draw["options"])), (0, "p1:charizard", sorted([first, second])))
        for index, species in ((first, "pelipper"), (second, "venusaur")):
            reply = self.s.expect({**body, "told": {draw["key"]: index}})
            self.assertEqual(self.active(reply["board"], 0)[1], species)

    def test_one_that_was_dragged_out_is_still_on_the_card_and_keeps_the_hp_i_type(self):
        self.s = real_game()
        self.s.leads({"leads": [[1, 0], [3, 0]]})
        self.s.reveal({"side": 0, "species": "pelipper"})
        options = self.s._now_record()["menu"][1]["0"]
        tail = next(o["choice"] for o in options if o["view"].get("move") == "Dragon Tail" and o["view"]["target_species"] == "charizard")
        body = {"said": {"1,0": tail}, "order": [[1, 0]]}
        mons = lambda reply: next(c for c in reply["cards"] if c["key"] == "1,0")["mons"]
        gone = next(m for m in mons(self.s.expect(body)) if m["out"] is not None)
        self.assertEqual((gone["species"], gone["slot"], gone["hurt"]), ("charizard", None, True))
        self.assertEqual(gone["can"]["stats"], {})                            # its drops going as it left aren't the move's
        after = mons(self.s.expect({**body, "fixes": {"1,0": {gone["ref"]: {"hp": 100}}}}))
        self.assertEqual(next(m["hp"] for m in after if m["ref"] == gone["ref"]), 100)
        self.assertTrue(all(m["hp"] == m["max"] for m in after if m["side"] == 0 and m["out"] is None))

    def test_one_not_yet_said_never_switches_or_mega_evolves(self):
        self.s = real_game()
        self.s.leads({"leads": [[4, 1], [0, 3]]})                              # my Basculegion has Flip Turn
        out = self.s.expect({})
        self.assertFalse([st for st in out["steps"] if st["k"] == "switch" or st.get("mega")])
        self.assertFalse([d for d in out["draws"] if d["kind"] == "switch"])

    def test_who_came_in_for_a_fainted_one_is_asked_as_the_next_turn_opens(self):
        for side in (0, 1):
            self.open()
            ref = self.mon(self.s.expect(self.turn())["cards"][0], side, 1)["ref"]
            body = self.turn(fixes={"end": {ref: {"hp": 0}}})
            game = self.s.record(body)["game"]
            now = game["now"]
            self.assertEqual((now["kind"], now["turn"], [(q["side"], q["slot"]) for q in now["sends"]]), ("sends", 2, [(side, 1)]))
            self.assertTrue(all(o.get("reveal") for o in now["sends"][0]["options"]))
            self.assertTrue(game["nodes"][-1]["board"][side][1]["active"])          # the fainted one still holds the slot
            with self.assertRaisesRegex(api.ApiError, "sent in for"):
                self.s.send({"sends": {}})
            with self.assertRaisesRegex(api.ApiError, "no turn of a real game"):
                self.s.expect({})
            index = self.s.reveal({"side": side, "species": now["sends"][0]["options"][0]["reveal"]})["index"]
            game = self.s.send({"sends": {f"{side},1": index}})["game"]
            self.assertEqual(game["now"]["kind"], "record")
            self.assertTrue(self.s.game.nodes[-1]["board"][side][index]["active"])
            self.assertEqual([r["state"] for r, _ in play.replay(self.s.game.record)], [self.s.game.snaps[-1]])
            self.assertEqual(self.s.reopen({"turn": 1})["record"]["sends"], {})      # a redone turn asks again
            self.s.drop()

    def test_a_game_can_be_ended_while_someone_is_still_to_come_in(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        from champions.explore import saved
        self.open()
        ref = self.mon(self.s.expect(self.turn())["cards"][0], 1, 1)["ref"]
        self.s.record(self.turn(fixes={"end": {ref: {"hp": 0}}}))
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(saved, "RUNS", Path(folder)):
            game = self.s.finish({"winner": 0})["game"]
            self.assertEqual((game["now"]["kind"], "at" in game["saved"]), ("over", True))
            self.assertEqual(self.s.finish({"resume": True})["game"]["now"]["kind"], "sends")

    def test_a_sleeping_pokemon_is_asked_whether_it_could_move(self):
        self.open()
        reply = self.s.expect(self.turn())
        first, second = reply["cards"][0]["key"], reply["cards"][1]["key"]
        side, slot = (int(x) for x in second.split(","))
        ref = self.mon(reply["cards"][0], side, slot)["ref"]
        asleep = self.turn(fixes={first: {ref: {"status": "slp"}}})
        card = self.card(self.s.expect(asleep), second)
        ask = next(d for d in card["draws"] if d["key"].startswith("able|"))
        self.assertFalse(ask["value"])
        woke = self.s.expect({**asleep, "told": {ask["key"]: True}})
        self.assertIsNone(next(m for m in self.card(woke, second)["mons"] if m["ref"] == ref)["status"])

    def test_a_hit_i_say_was_survived_still_does_what_it_does(self):
        from champions.engine import told as marks
        from champions.engine.actions import Move
        from champions.engine.replay import restore
        self.open()
        battle = restore(self.s.game.snaps[-1])
        engine = marks.snapshot(battle)
        engine["1:1"]["hp"] = 0
        battle.sides[1].team[1].hp = 0
        marks.survived(battle, Move(0, 0, "zapcannon", (1, 1)), engine, {"1:1": {"hp": 5}})
        self.assertEqual((battle.sides[1].team[1].hp, battle.sides[1].team[1].status), (5, "par"))

    def test_a_record_plays_the_turn_and_replays_to_the_same_end(self):
        self.open()
        body = self.turn(fixes={"end": {"0:0": {"status": "par"}}})
        game = self.s.record(body)["game"]
        node = game["nodes"][0]
        self.assertEqual((game["at"], node["turn"], node["engine"]["real"]), (1, 1, True))
        self.assertEqual(game["now"]["kind"], "record")
        self.assertTrue(self.s.game.record["turns"][0]["real"]["both"])
        self.assertEqual([r["state"] for r, _ in play.replay(self.s.game.record)], [self.s.game.snaps[-1]])

    def test_each_card_says_how_far_the_animation_has_got(self):
        self.open()
        reply = self.s.expect(self.turn())
        upto = [c["upto"] for c in reply["cards"]]
        self.assertEqual(upto, sorted(upto))
        self.assertGreater(upto[0], 0)
        self.assertEqual(upto[-1], len(reply["steps"]))

    def test_a_knock_out_i_correct_to_a_sliver_is_not_drawn_as_one(self):
        from champions.engine.replay import restore, snapshot
        self.open()
        flame = self.turn()
        first = self.card(self.s.expect(flame), "1,0")
        ref = next(m["ref"] for m in first["mons"] if m["hp"] < m["was"]["hp"])
        side, idx = (int(x) for x in ref.split(":"))
        battle = restore(self.s.game.snaps[-1])
        battle.sides[side].team[idx].hp = 2                     # now the hit knocks it out
        self.s.game.snaps[-1] = snapshot(battle)
        self.assertIn("faint", [st["k"] for st in self.s.expect(flame)["steps"]])
        fixed = self.s.expect({**flame, "fixes": {first["key"]: {ref: {"hp": 1}}}})
        upto = self.card(fixed, "1,0")["upto"]                    # the corrected action and what came before it
        mine = fixed["steps"][:upto]
        self.assertNotIn([side, idx], [st["mon"] for st in mine if st["k"] == "faint"])
        move = next(st for st in mine if st["k"] == "move" and st["user"][0] == 1)
        self.assertFalse(any(h.get("ko") for h in move["hits"] if h["mon"] == [side, idx]))
        self.assertEqual(move["board"][side][idx]["hp"], 1)

    def test_a_turn_can_be_reopened_with_what_was_entered_and_later_turns_dropped(self):
        self.open()
        start = self.s.game.snaps[-1]
        body = self.turn(fixes={"end": {"0:0": {"status": "par"}}})
        self.s.record(body)
        end = self.s.game.snaps[-1]
        self.s.record({})
        out = self.s.reopen({"turn": 1})
        self.assertEqual((out["game"]["now"]["turn"], len(self.s.game.nodes), self.s.game.record["turns"]), (1, 1, []))
        self.assertEqual(self.s.game.snaps[-1], start)
        self.assertEqual((out["record"]["said"], out["record"]["fixes"]), (body["said"], body["fixes"]))
        self.s.record(out["record"])
        self.assertEqual(self.s.game.snaps[-1], end)
        with self.assertRaisesRegex(api.ApiError, "hasn't been played"):
            self.s.reopen({"turn": 5})

    def test_a_name_given_by_mistake_can_be_taken_back(self):
        self.open()
        names = [spec["species"] for spec in self.s.game.teams[0]]
        other = next(s["species"] for s in self.s.team["team"] if s["species"] not in names)
        index = self.s.reveal({"side": 0, "species": other})["index"]
        self.assertEqual(self.s.release({"keep": [[index], []]})["game"]["unseen"][0], [i for i in (2, 3) if i != index])
        self.assertEqual(self.s.release({"keep": [[], []]})["game"]["unseen"], [[2, 3], [2, 3]])

    def test_a_game_ended_early_is_saved_and_can_be_taken_back(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        from champions.explore import saved
        self.open()
        with self.assertRaisesRegex(api.ApiError, "no turn to save"):
            self.s.finish({"winner": 0})
        self.s.record(self.turn())
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(saved, "RUNS", Path(folder)):
            files = lambda: sorted(p.name.rsplit("-", 1)[-1] for p in Path(folder).glob("*.json"))
            game = self.s.finish({"winner": None})["game"]
            self.assertEqual((game["now"]["kind"], game["now"]["early"], files()), ("over", True, ["unfinished.json"]))
            data = saved.load(folder)[0][1]
            self.assertEqual((data["play"]["result"], data["play"]["ended_early"], data["play"]["turns"]), ("unfinished", True, 1))
            with self.assertRaisesRegex(api.ApiError, "no turn of a real game"):
                self.s.expect({})
            self.assertEqual(self.s.finish({"resume": True})["game"]["now"]["kind"], "record")
            self.assertEqual(files(), [])
            self.s.finish({"winner": 1})
            self.assertEqual(files(), ["lost.json"])
            self.s.reopen({"turn": 1})                        # a redone turn: the next save replaces that file
            self.s.record(self.turn())
            self.s.finish({"winner": 0})
            self.assertEqual(files(), ["won.json"])

    def test_bad_answers_are_refused_in_words(self):
        self.open()
        with self.assertRaisesRegex(api.ApiError, "isn't one of its choices"):
            self.s.expect({"said": {"0,0": {"side": 0, "slot": 0, "move": "earthquake", "target": [1, 0]}}})
        for bad in ({"9,9": {}}, {"end": {"3:0": {"hp": 1}}}, {"end": {"1:0": {"hp": -1}}}, {"end": {"1:0": {"status": "sad"}}},
                    {"end": {"1:0": {"boosts": {"atk": 9}}}}, {"end": {"1:0": {"item": "nosuchitem"}}}):
            with self.assertRaisesRegex(api.ApiError, "a correction"):
                self.s.expect({"fixes": bad})


@needs_rust
class AtItsOwnAlly(unittest.TestCase):
    """Whimsicott's Beat Up at its own Armarouge, for Weak Armor: the owner met it and couldn't log it."""
    def setUp(self):
        self.s = play.make_play(case="play-log-ally-target")
        self.addCleanup(self.s.drop)
        self.s.iterations = 300
        self.s.start({"seed": 1, "real": True})
        self.s.leads({"leads": [[0, 1], [0, 1]]})

    def test_the_log_takes_it_and_the_search_weighs_it(self):
        offered = self.s._now_record()["menu"][1]["0"]
        beat_up = [o for o in offered if o["view"].get("move") == "Beat Up"]
        self.assertEqual([(o["view"]["target"], o.get("odd", False)) for o in beat_up],
                         [("Charizard", False), ("Farigiraf", False), ("Armarouge", False)])
        from champions.solver.actions import slot_choices
        battle = restore(self.s.game.snaps[-1])
        self.assertIn((1, 1), [c.target for c in slot_choices(battle, 1)[0] if getattr(c, "move", None) == "beatup"])
        game = self.s.record({"said": {"1,0": beat_up[2]["choice"]}})["game"]
        armarouge = game["nodes"][-1]["steps"][0]["board"][1][1]
        self.assertEqual((armarouge["boosts"]["def"], armarouge["boosts"]["spe"]), (-4, 6))

    def test_a_status_move_on_the_user_or_a_spread_move_gets_no_ally_line(self):
        menu = self.s._now_record()["menu"]
        odd = {o["view"]["move"] for slot in ("0", "1") for o in menu[1][slot] if o.get("odd")}
        self.assertIn("Moonblast", odd)                        # the log takes it; MCTS has no reason to weigh it
        self.assertFalse({"Beat Up", "Tailwind", "Protect", "Heat Wave"} & odd)

@needs_rust
class OutrageInTheLog(unittest.TestCase):
    """Outrage takes no target in play; a real game shows whom it hit, so the log asks (053)."""
    def test_it_is_logged_at_each_foe(self):
        for k, hit in enumerate(("Charizard", "Snorlax")):
            with self.subTest(hit):
                s = play.make_play(case="play-turn-rules")
                self.addCleanup(s.drop)
                s.iterations, s.case = 300, {**s.case, "preplay": []}           # from turn 1
                s.start({"seed": 1, "real": True})
                s.leads({"leads": [[0, 1], [0, 1]]})
                outrage = [o for o in s._now_record()["menu"][0]["1"] if o["view"].get("move") == "Outrage"]
                self.assertEqual([o["view"]["target"] for o in outrage], ["Charizard", "Snorlax"])
                s.record({"said": {"0,1": outrage[k]["choice"]}})
                steps = s.view(len(s.game.record["turns"]))["nodes"][-1]["steps"]
                went = next(x for x in steps if x["k"] == "move" and x["move"]["move"] == "Outrage")
                self.assertEqual([h["mon"] for h in went["hits"]], [[1, k]])
                menu = s._now_record()["menu"][0]["1"]                     # next turn it is in the middle of it
                self.assertEqual({o["view"].get("move") for o in menu}, {"Outrage"})


class OneLeftForTwo(unittest.TestCase):
    """Both of a side's Pokémon fainted and one is left: only the left slot asks who came in (the one left can't come in
    twice), so the page's single answer settles it."""
    def test_only_the_left_slot_asks(self):
        from champions.engine import game
        mon = lambda species, ability: {"species": species, "ability": ability, "moves": ["protect"]}
        b = game.start([[mon("snorlax", "thickfat"), mon("slowbro", "regenerator")],
                        [mon("sinistcha", "hospitality"), mon("sneasler", "unburden"), mon("eelektross", "levitate")]], 1)
        for m in b.sides[1].team[:2]:
            m.hp = 0
        b.told_sends, b.sends = {(1, 0): None, (1, 1): None}, []
        game.request_replacements_for(b, 1)
        self.assertEqual([(q["slot"], q["options"]) for q in b.sends], [(0, [2])])
        self.assertIsNone(b.sides[1].active[1])
        b.told_sends, b.sends = {(1, 0): 2}, []                # once told, Eelektross comes in on the left
        b.sides[1].active = [0, 1]
        game.request_replacements_for(b, 1)
        self.assertEqual(b.sides[1].active, [2, None])


if __name__ == "__main__":
    unittest.main()
