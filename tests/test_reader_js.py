"""The turn reader (spec 040): its Node checks, one typed line per row of the owner's gap table."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Reader(unittest.TestCase):
    def test_every_typed_line_reads_as_the_owner_logs_it(self):
        out = subprocess.run(["node", str(ROOT / "tests/js/reader.test.mjs")], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        self.assertIn("checks passed", out.stdout)

    def test_a_typed_choice_against_the_engine_names_the_menus_option(self):
        out = subprocess.run(["node", str(ROOT / "tests/js/choosing.test.mjs")], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        self.assertIn("choosing: ok", out.stdout)

    def test_a_walks_check_says_what_the_page_lacks(self):
        out = subprocess.run(["node", str(ROOT / "tests/js/walk.test.mjs")], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        self.assertIn("walk: ok", out.stdout)

    def test_the_closed_sheets_picker_lists_everyone_who_fits(self):
        out = subprocess.run(["node", str(ROOT / "tests/js/closed.test.mjs")], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        self.assertIn("closed: ok", out.stdout)
