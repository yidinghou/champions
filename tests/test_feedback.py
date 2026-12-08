"""The page's feedback points: each one is added to the file, so none is lost to another point or another tab."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from champions.explore import server


class FeedbackTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(server, "FEEDBACK", Path(self.dir.name) / "ui-feedback.md")
        self.patch.start()
        self.app = server.Server.__new__(server.Server)

    def tearDown(self):
        self.patch.stop()
        self.dir.cleanup()

    def add(self, part, why, up=False):
        return self.app.post("/api/feedback", {"point": {"part": part, "up": up, "why": why}})["state"]

    def test_two_points_on_one_part_both_stay(self):
        self.add("turn log", "first")
        state = self.add("turn log", "second")
        self.assertEqual([p["why"] for p in state], ["first", "second"])
        md = server.FEEDBACK.read_text()
        self.assertIn("**turn log**: first", md)
        self.assertIn("**turn log**: second", md)

    def test_a_tab_that_never_saw_a_point_keeps_it(self):
        self.add("field", "from one tab")
        state = self.add("team screen", "from another")      # the second tab sends only its own point
        self.assertEqual(len(state), 2)

    def test_an_older_file_of_one_point_per_part_is_read(self):
        server.FEEDBACK.with_suffix(".json").write_text('{"team screen": {"up": false, "why": "icons"}}')
        self.assertEqual(self.app.feedback()["state"], [{"part": "team screen", "up": False, "why": "icons"}])
        self.assertEqual(len(self.add("field", "more")), 2)

    def test_clear_and_drop(self):
        self.add("a", "1"); self.add("b", "2")
        self.assertEqual([p["part"] for p in self.app.post("/api/feedback", {"drop": 0})["state"]], ["b"])
        self.assertEqual(self.app.post("/api/feedback", {"clear": True})["state"], [])


if __name__ == "__main__":
    unittest.main()
