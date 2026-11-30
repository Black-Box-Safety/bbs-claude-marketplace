"""desk_paths.py: the connector-route intake checks (ca-rfq-intake). Placeholder names only."""
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "skills", "ca-rfq-intake", "scripts")))

import desk_paths as dp  # noqa: E402


def run(argv, stdin=None):
    out, err = io.StringIO(), io.StringIO()
    old = sys.stdin
    if stdin is not None:
        sys.stdin = io.StringIO(stdin)
    try:
        with redirect_stdout(out), redirect_stderr(err):
            rc = dp.main(argv)
    finally:
        sys.stdin = old
    return rc, out.getvalue(), err.getvalue()


class TestDealName(unittest.TestCase):
    def test_date_first_with_solicitation(self):
        self.assertEqual(dp.deal_name("2026-11-30", "Safety Cans", "6000100000"),
                         "11.30.26 - safety cans - 6000100000")

    def test_no_solicitation_and_whitespace(self):
        self.assertEqual(dp.deal_name("2026-01-05", "  hard   hats ", None), "1.5.26 - hard hats")

    def test_reads_as_dated_deal_folder_for_the_hooks(self):
        name = dp.deal_name("2026-12-01", "gloves", "RFQ 1")
        self.assertTrue(dp.context.DEAL_START.search(name))

    def test_refuses_bad_characters_and_dates(self):
        for args in (("2026-11-30", "a/b", None), ("2026-11-30", "gloves", "x:y"),
                     ("11/30/2026", "gloves", None), ("2026-11-30", " - ", None)):
            with self.assertRaises(dp.Refused):
                dp.deal_name(*args)

    def test_cli_exit_codes(self):
        self.assertEqual(run(["deal-name", "--date", "2026-11-30", "--item", "x"])[0], 0)
        self.assertEqual(run(["deal-name", "--date", "2026-11-30", "--item", "x|y"])[0], 2)


class TestCheckNew(unittest.TestCase):
    SIBS = ["Pat Example", "Robin Sample", "Cal Widgets (ALL)", "CalWidgets",
            {"name": "CLAUDE.md", "type": "file"}, ".claude"]

    def check(self, name):
        rc, out, _ = run(["check-new", "--name", name, "--siblings", "-"], json.dumps(self.SIBS))
        return rc, json.loads(out)

    def test_exact_reuse_ignores_case(self):
        rc, res = self.check("pat example")
        self.assertEqual((rc, res["verdict"], res["match"]), (0, "exists", "Pat Example"))

    def test_typo_is_near_duplicate(self):
        rc, res = self.check("Pat Exampel")
        self.assertEqual((rc, res["verdict"], res["match"]), (3, "near-duplicate", "Pat Example"))

    def test_twin_pair_named_on_exists(self):
        rc, res = self.check("CalWidgets")
        self.assertEqual(res["verdict"], "exists")
        self.assertIn("Cal Widgets (ALL)", res["also"])

    def test_distinct_name_is_new(self):
        rc, res = self.check("Jordan Placeholder")
        self.assertEqual((rc, res["verdict"]), (0, "new"))

    def test_files_and_dot_folders_ignored(self):
        self.assertEqual(self.check("CLAUDE.md")[1]["verdict"], "new")

    def test_bad_json_refused(self):
        self.assertEqual(run(["check-new", "--name", "x", "--siblings", "-"], "{")[0], 2)
        self.assertEqual(run(["check-new", "--name", "x", "--siblings", "-"], "{}")[0], 2)


if __name__ == "__main__":
    unittest.main()
