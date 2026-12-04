"""quote_log.py: the buyer quote-log rebuilt from each deal's RFQ.md. Placeholder names only."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import quote_log as ql  # noqa: E402

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
HAND = ("# Quote log — Pat Example\n\n"
        "| Date | Item | Quote # | Vehicle | Value | Outcome |\n|---|---|---|---|---|---|\n"
        "| 8.27.26 | Metal detectors | SQ-000001 | NASPO | $2,630.40 | sent |\n")


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8", newline="") as f:
        return f.read()


class Buyer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.buyer = os.path.join(self.tmp, "Pat Example")
        os.mkdir(self.buyer)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def deal(self, name, text=None):
        d = os.path.join(self.buyer, name)
        os.mkdir(d)
        if text is not None:
            with open(os.path.join(d, "RFQ.md"), "w", encoding="utf-8", newline="") as f:
                f.write(text)
        return d

    def log(self, text=None):
        p = os.path.join(self.buyer, "quote-log.md")
        if text is not None:
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
        with open(p, encoding="utf-8") as f:
            return f.read()

    def run_cli(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = ql.main(list(argv))
        return rc, out.getvalue()


class TestRows(Buyer):
    def test_row_from_a_v2_record(self):
        self.deal("10.27.26 - gloves", fixture("v2_naspo_full.md"))
        text = ql.build(self.buyer)
        self.assertIn("| 10.27.26 | gloves and cones | SQ-900001 | NASPO | $3,033.50 | "
                      "open - delivered to rep | 10.27.26 - gloves |", text)

    def test_sent_and_outcome(self):
        sent = fixture("v2_naspo_full.md").replace("| sent | | |", "| sent | 2026-10-29 | rep stated |")
        won = sent.replace("| outcome | | |", "| outcome | 2026-11-05 | won - SO 000001 per BC 2026-11-05 |")
        self.deal("10.27.26 - a", sent)
        self.deal("10.28.26 - b", won)
        text = ql.build(self.buyer)
        self.assertIn("| sent | 10.27.26 - a |", text)
        self.assertIn("| won - SO 000001 per BC 2026-11-05 | 10.28.26 - b |", text)

    def test_value_blank_when_a_line_has_no_sell(self):
        t = fixture("v2_naspo_full.md").replace("| $18.75 | $18.75 |", "| $18.75 | [FLAG: no price] |")
        self.deal("10.27.26 - gloves", t)
        row = [l for l in ql.build(self.buyer).splitlines() if l.endswith("| 10.27.26 - gloves |")][0]
        self.assertEqual(row.split(" | ")[4], "—")

    def test_newest_first(self):
        self.deal("9.1.26 - old", fixture("v2_naspo_full.md").replace("2026-10-27 via", "2026-09-01 via"))
        self.deal("10.27.26 - new", fixture("v2_naspo_full.md"))
        rows = [l for l in ql.build(self.buyer).splitlines() if l.startswith("| ") and "Deal" not in l]
        self.assertTrue(rows[0].endswith("10.27.26 - new |"))

    def test_v1_and_broken_are_flagged_not_dropped(self):
        self.deal("10.1.26 - hvac", fixture("v1_cmd_hvac.md"))
        self.deal("10.2.26 - bad", fixture("broken_pricing_enum.md"))
        text = ql.build(self.buyer)
        self.assertIn("[FLAG: RFQ.md is the v1 format; run rfq_record.py migrate] | 10.1.26 - hvac |", text)
        self.assertIn("[FLAG: RFQ.md does not validate:", text)

    def test_folders_without_a_record_are_named(self):
        self.deal("11.2.26 - cones")
        self.deal(".claude")
        self.deal("_Legacy Loose Files")
        text = ql.build(self.buyer)
        self.assertIn("Deal folders with no RFQ.md, so not in the table: 11.2.26 - cones.", text)
        self.assertNotIn(".claude", text)
        self.assertIn("[FLAG: no deal folder here has an RFQ.md yet]", text)


    def test_outcome_flag_in_the_record_reaches_the_row(self):
        t = fixture("v2_naspo_full.md").replace("## Flags\n\n- none\n",
                                                "## Flags\n\n- outcome: [FLAG: no SQ in BC; ask the rep]\n")
        self.deal("10.27.26 - gloves", t)
        self.assertIn("| open - delivered to rep - [FLAG: no SQ in BC; ask the rep] | 10.27.26 - gloves |",
                      ql.build(self.buyer))

    def test_a_pipe_in_the_title_does_not_shift_columns(self):
        t = fixture("v2_naspo_full.md").replace("gloves and cones", "gloves | cones")
        self.deal("10.27.26 - gloves", t)
        row = [l for l in ql.build(self.buyer).splitlines() if l.endswith("| 10.27.26 - gloves |")][0]
        self.assertIn("| gloves / cones |", row)

    def test_no_records_flag_is_not_a_table_row(self):
        self.deal("11.2.26 - cones")
        lines = ql.build(self.buyer).splitlines()
        self.assertIn(ql.NO_RECORDS, lines)


class TestHistory(Buyer):
    def test_hand_rows_move_under_history_once(self):
        self.deal("10.27.26 - gloves", fixture("v2_naspo_full.md"))
        self.log(HAND)
        self.assertEqual(self.run_cli("build", self.buyer, "--write"), (0, "written\n"))
        first = self.log()
        self.assertTrue(first.startswith("# Quote log — Pat Example\n"))
        self.assertIn(ql.MARK, first)
        hist = first[first.index(ql.HISTORY):]
        self.assertIn("| 8.27.26 | Metal detectors | SQ-000001 | NASPO | $2,630.40 | sent |", hist)
        self.assertEqual(first.count("Metal detectors"), 1)
        # A rerun with nothing changed writes nothing.
        self.assertEqual(self.run_cli("build", self.buyer, "--write"), (0, "unchanged\n"))
        # A new deal refreshes the table and leaves History exactly as it was.
        self.deal("11.30.26 - cones", fixture("v2_naspo_full.md").replace("2026-10-27 via", "2026-11-30 via"))
        self.assertEqual(self.run_cli("build", self.buyer, "--write"), (0, "written\n"))
        second = self.log()
        self.assertEqual(second[second.index(ql.HISTORY):], hist)
        self.assertIn("| 11.30.26 - cones |", second)

    def test_empty_hand_template_leaves_no_history(self):
        self.log("# Quote log — Pat Example\n\n| Date | Item | Quote # | Vehicle | Value | Outcome |\n|---|---|---|---|---|---|\n")
        self.deal("10.27.26 - gloves", fixture("v2_naspo_full.md"))
        self.assertNotIn(ql.HISTORY, ql.build(self.buyer, self.log()))

    def test_crlf_file_compares_as_unchanged(self):
        self.deal("10.27.26 - gloves", fixture("v2_naspo_full.md"))
        self.run_cli("build", self.buyer, "--write")
        p = os.path.join(self.buyer, "quote-log.md")
        with open(p, encoding="utf-8") as f:
            t = f.read()
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(t.replace("\n", "\r\n"))
        self.assertEqual(self.run_cli("build", self.buyer, "--write"), (0, "unchanged\n"))

    def test_a_hand_edit_to_the_rebuilt_table_refuses(self):
        self.deal("10.27.26 - gloves", fixture("v2_naspo_full.md"))
        self.run_cli("build", self.buyer, "--write")
        typed = self.log().replace(ql.SEP + "\n", ql.SEP + "\n| 11.1.26 | typed row | — | NASPO | — | sent | x |\n")
        self.log(typed)
        err = io.StringIO()
        with redirect_stderr(err):
            rc, out = self.run_cli("build", self.buyer, "--write")
        self.assertEqual((rc, out), (3, ""))
        self.assertIn("typed row", err.getvalue())
        self.assertNotIn("10.27.26 - gloves", err.getvalue())
        self.assertEqual(self.log(), typed)
        # Removing the check line is how a person accepts the rebuild.
        self.log("\n".join(l for l in typed.splitlines() if "table check" not in l) + "\n")
        self.assertEqual(self.run_cli("build", self.buyer, "--write"), (0, "written\n"))
        self.assertNotIn("typed row", self.log())

    def test_a_history_edit_is_fine(self):
        self.deal("10.27.26 - gloves", fixture("v2_naspo_full.md"))
        self.log(HAND)
        self.run_cli("build", self.buyer, "--write")
        self.log(self.log() + "| 9.1.26 | Cones | SQ-000002 | NASPO | $10.00 | won - per rep |\n")
        self.assertEqual(self.run_cli("build", self.buyer, "--write"), (0, "unchanged\n"))

    def test_bom_keeps_the_title(self):
        self.deal("10.27.26 - gloves", fixture("v2_naspo_full.md"))
        self.log("\ufeff" + HAND)
        text = ql.build(self.buyer, self.log())
        self.assertTrue(text.startswith("# Quote log — Pat Example\n"))
        self.assertEqual(text.count("# Quote log"), 1)

    def test_print_without_write_changes_nothing(self):
        self.deal("10.27.26 - gloves", fixture("v2_naspo_full.md"))
        self.log(HAND)
        rc, out = self.run_cli("build", self.buyer)
        self.assertEqual(rc, 0)
        self.assertIn(ql.MARK, out)
        self.assertEqual(self.log(), HAND)


class TestScan(Buyer):
    def test_scan_lists_every_deal_folder(self):
        self.deal("10.27.26 - gloves", fixture("v2_naspo_full.md"))
        self.deal("hvac filters 10.1.2026", fixture("v1_cmd_hvac.md"))
        self.deal("lumber")
        rc, out = self.run_cli("scan", self.buyer)
        res = {d["folder"]: d for d in json.loads(out)}
        self.assertEqual(rc, 0)
        self.assertEqual(res["10.27.26 - gloves"]["record"], "v2")
        self.assertEqual((res["hvac filters 10.1.2026"]["record"], res["hvac filters 10.1.2026"]["date"]),
                         ("v1", "2026-10-01"))
        self.assertEqual((res["lumber"]["record"], res["lumber"]["date"]), ("none", None))

    def test_refuses_a_missing_folder(self):
        self.assertEqual(ql.main(["scan", os.path.join(self.tmp, "nope")]), 2)


class TestFolderDate(unittest.TestCase):
    def test_shapes(self):
        import datetime as dt
        self.assertEqual(ql.folder_date("11.30.26 - safety cans - 6000100000"), dt.date(2026, 11, 30))
        self.assertEqual(ql.folder_date("HVAC Filters 10.27.2026"), dt.date(2026, 10, 27))
        self.assertEqual(ql.folder_date("widgets 2026-10-05"), dt.date(2026, 10, 5))
        self.assertIsNone(ql.folder_date("truck-storage"))


if __name__ == "__main__":
    unittest.main()
