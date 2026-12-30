"""The page's setup (spec 040): saved teams loaded as either six, and the key and click log."""
import json
import tempfile
import unittest
from pathlib import Path

from champions.explore import api, play
from champions.explore.server import Server
from tests.test_play import fresh


class SavedTeams(unittest.TestCase):
    def test_dd_is_first_and_every_folder_is_listed(self):
        saved = play.saved_teams()
        self.assertEqual(saved[0], {"path": "teams/dd.json", "name": "DD"})
        paths = [t["path"] for t in saved]
        self.assertTrue(any(p.startswith("teams/regmd/") for p in paths))
        self.assertTrue(any(p.startswith("teams/meta/") for p in paths))

    def test_the_page_data_carries_the_menu(self):
        self.assertEqual(fresh().page_data()["saved"], play.saved_teams())

    def test_loading_a_team_sets_that_side_and_ends_the_game(self):
        session = fresh()
        session.game = object.__new__(play.Game)        # stands in for an open game
        session.game.entry = None
        out = session.post("/api/play/team", {"side": 0, "path": "teams/dd.json"})
        self.assertIsNone(session.game)
        self.assertEqual(out["team"]["name"], "DD")
        self.assertEqual([s["species"] for s in out["team"]["sets"]][:2], ["blaziken", "latios"])
        out = session.post("/api/play/team", {"side": 1, "path": "teams/conner-pietrusinski.json"})
        self.assertEqual(out["vs"]["sets"][0]["species"], "froslass")
        self.assertEqual(out["team"]["name"], "DD")       # mine is kept

    def test_a_path_outside_teams_or_a_bad_side_is_refused(self):
        session = fresh()
        for body in ({"side": 0, "path": "cases/play-tour.json"}, {"side": 0, "path": "teams/../cases/play-tour.json"},
                     {"side": 0, "path": "teams/nowhere.json"}, {"side": 2, "path": "teams/dd.json"}, {"side": 0}):
            with self.assertRaises(api.ApiError, msg=body):
                session.load_team(body)


class StandIns(unittest.TestCase):
    def test_with_no_game_open_the_team_screen_shows_the_files_six_not_stand_ins(self):
        session = fresh()
        session.vs = {"name": "Opponent", "team": [dict(s, ability="noability") for s in session.vs_file["team"]]}
        self.assertEqual(session.page_data()["vs"]["sets"], session.vs_file["team"])


class KeyLog(unittest.TestCase):
    def test_events_are_appended_one_a_line_and_unknown_fields_dropped(self):
        app = Server(fresh())
        with tempfile.TemporaryDirectory() as d:
            app.add_keys({"log": "2026-12-29T13-14-06-ab12", "events": [
                {"t": 1, "screen": "team", "sheet": "closed", "key": "Tab"},
                {"t": 2, "act": "look", "label": "Dusk", "secret": "x"}]}, d)
            app.add_keys({"log": "2026-12-29T13-14-06-ab12", "events": [{"t": 3, "typed": True}]}, d)
            lines = [json.loads(x) for x in (Path(d) / "2026-12-29T13-14-06-ab12.jsonl").read_text().splitlines()]
        self.assertEqual([x["t"] for x in lines], [1, 2, 3])
        self.assertNotIn("secret", lines[1])
        self.assertEqual(lines[0]["key"], "Tab")

    def test_the_page_as_it_was_is_kept_with_the_menu_cut_to_16_short_names(self):
        app = Server(fresh())
        menu = [f"Tile {i}" for i in range(20)] + [3, {"x": 1}]
        with tempfile.TemporaryDirectory() as d:
            app.add_keys({"log": "g", "events": [
                {"t": 1, "kind": "click", "turn": 2, "want": "whom?", "box": "staraptor brave bird", "menu": menu,
                 "sel": "Farigiraf", "act": "recsay", "i": 1, "msg": "", "after": "x" * 400},
                {"t": 2, "kind": "line", "how": "logged", "text": "Staraptor Brave Bird → Farigiraf"},
                {"t": 3, "kind": "key", "key": "Tab", "menu": "not a list"}]}, d)
            lines = [json.loads(x) for x in (Path(d) / "g.jsonl").read_text().splitlines()]
        self.assertEqual(lines[0]["menu"], [f"Tile {i}" for i in range(16)])
        self.assertEqual((lines[0]["want"], lines[0]["i"], len(lines[0]["after"])), ("whom?", 1, 300))
        self.assertEqual(lines[1]["how"], "logged")
        self.assertNotIn("menu", lines[2])

    def test_a_bad_log_id_or_events_are_refused(self):
        app = Server(fresh())
        with tempfile.TemporaryDirectory() as d:
            for body in ({"log": "../x", "events": []}, {"log": "ok", "events": "no"}, {"log": "ok", "events": [1]}):
                with self.assertRaises(api.ApiError, msg=body):
                    app.add_keys(body, d)


if __name__ == "__main__":
    unittest.main()


class TypedWords(unittest.TestCase):
    def test_a_lines_words_are_appended_typed_to_meant(self):
        app = Server(fresh())
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "typed.jsonl").write_text('{"keep": 1}\n')
            app.add_typed({"line": {"t": 5, "turn": 1, "text": "blaziken rs", "words": [
                {"typed": "bl", "meant": "Blaziken", "how": "tab"}, {"typed": "rs", "meant": "Rock Slide", "how": "space", "was": "Rest", "x": 1}]}}, d)
            rows = [json.loads(x) for x in (Path(d) / "typed.jsonl").read_text().splitlines()]
        self.assertEqual(rows[0], {"keep": 1})                  # what was there is kept
        self.assertEqual(rows[1]["words"][1], {"typed": "rs", "meant": "Rock Slide", "how": "space", "was": "Rest"})

    def test_a_line_without_words_is_refused(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(api.ApiError):
            Server(fresh()).add_typed({"line": {"text": "x"}}, d)


class EntryNotes(unittest.TestCase):
    def test_a_note_is_kept_with_its_line_and_written_out_to_read(self):
        app = Server(fresh())
        with tempfile.TemporaryDirectory() as d:
            out = app.add_entry_note({"note": {"t": 1, "turn": 2, "typed": "ki 50", "read": "ki→King's Shield, 50→50%",
                                               "keys": 6, "tabs": 0, "want": "ki is Kingambit", "secret": "x"}}, d)
            note = json.loads((Path(d) / "entry.jsonl").read_text().splitlines()[0])
            md = (Path(d) / "entry.md").read_text()
        self.assertEqual(out["count"], 1)
        self.assertEqual((note["typed"], note["want"], note["keys"]), ("ki 50", "ki is Kingambit", 6))
        self.assertNotIn("secret", note)
        self.assertIn("typed `ki 50` → ki is Kingambit", md)

    def test_a_note_without_a_want_is_refused(self):
        app = Server(fresh())
        with tempfile.TemporaryDirectory() as d:
            for body in ({}, {"note": {"typed": "x"}}, {"note": {"want": "  "}}):
                with self.assertRaises(api.ApiError, msg=body):
                    app.add_entry_note(body, d)
