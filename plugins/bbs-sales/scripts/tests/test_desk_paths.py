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

    def test_deal_level_is_exact_only(self):
        sibs = ["12.1.26 - nitrile gloves"]
        rc, out, _ = run(["check-new", "--name", "12.8.26 - nitrile gloves", "--level", "deal",
                          "--siblings", "-"], json.dumps(sibs))
        self.assertEqual((rc, json.loads(out)["verdict"]), (0, "new"))
        rc, out, _ = run(["check-new", "--name", "12.1.26 - Nitrile Gloves", "--level", "deal",
                          "--siblings", "-"], json.dumps(sibs))
        self.assertEqual(json.loads(out)["verdict"], "exists")

    def test_full_page_refused_without_all_pages(self):
        sibs = ["Folder %03d" % i for i in range(200)]
        self.assertEqual(run(["check-new", "--name", "x", "--siblings", "-"], json.dumps(sibs))[0], 2)
        rc, out, _ = run(["check-new", "--name", "Brand New Buyer", "--all-pages", "--siblings", "-"],
                         json.dumps(sibs))
        self.assertEqual((rc, json.loads(out)["verdict"]), (0, "new"))

    def test_bad_json_refused(self):
        self.assertEqual(run(["check-new", "--name", "x", "--siblings", "-"], "{")[0], 2)
        self.assertEqual(run(["check-new", "--name", "x", "--siblings", "-"], "{}")[0], 2)


class TestSetDealPath(unittest.TestCase):
    def test_rewrites_to_desk_relative(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "rfq-state.json")
            with open(f, "w") as fh:
                json.dump({"deal_path": "/tmp/whoever/x", "stage": "logged"}, fh)
            rc, out, _ = run(["set-deal-path", f, "--rel", "Agency A/Pat Example/11.30.26 - widgets"])
            self.assertEqual(rc, 0)
            with open(f) as fh:
                st = json.load(fh)
            self.assertEqual(st["deal_path"], dp.DESK_ROOT + "/Agency A/Pat Example/11.30.26 - widgets")
            self.assertEqual(st["stage"], "logged")

    def test_refuses_bad_rel_and_non_state(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "x.json")
            with open(f, "w") as fh:
                json.dump({"a": 1}, fh)
            self.assertEqual(run(["set-deal-path", f, "--rel", "A/B"])[0], 2)
            self.assertEqual(run(["set-deal-path", f, "--rel", "../B"])[0], 2)


if __name__ == "__main__":
    unittest.main()
