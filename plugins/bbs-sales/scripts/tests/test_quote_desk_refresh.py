"""quote_desk_refresh.py: fold changed RFQ.md files into the Quote Desk datasets; the touch list.
Placeholder names and numbers only."""
import datetime as dt
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import quote_desk_refresh as qd  # noqa: E402

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
BOOK = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                    "references", "ca-book.json")
DEAL = "Example Agency - 880000001/Pat Example/10.27.26 - gloves"
SHOWN = "Example Agency/Pat Example/10.27.26 - gloves"


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8", newline="") as f:
        return f.read()


class Folders(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.prev = os.path.join(self.tmp, "prev")
        self.mirror = os.path.join(self.tmp, "mirror")
        self.out = os.path.join(self.tmp, "out")
        os.makedirs(self.prev)
        os.makedirs(self.mirror)
        old = {"deal_id": SHOWN + "#abcdef12", "folder": SHOWN, "agency": "Example Agency", "buyer": "Pat Example",
               "rep": "Kim Quezon", "stage": "logged", "stage_source": "inferred from files",
               "evidence": [{"kind": "rfq", "name": "RFQ.md", "mtime": "2026-10-27"}], "deal_date": "2026-10-27"}
        other = {"deal_id": "Other/Buyer/9.1.26#00000001", "folder": "Other/Buyer/9.1.26", "agency": "Other",
                 "rep": "Aanya Samarasinghe", "stage": "logged", "stage_source": "inferred from files",
                 "deal_date": "2026-09-01"}
        self.write(os.path.join(self.prev, "rfqs.json"), [old, other])
        self.write(os.path.join(self.prev, "rfq_lines.json"),
                   [{"deal_id": SHOWN + "#abcdef12", "ln": 9, "description": "stale line"},
                    {"deal_id": "Other/Buyer/9.1.26#00000001", "ln": 1, "description": "kept line"}])
        self.write(os.path.join(self.prev, "scan_report.rows.json"),
                   {"rows": [{"generated_at": "2026-11-02T20:56:09Z", "cutoff": "2026-09-05"}]})

    def write(self, path, data):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def deal(self, rel, text):
        d = os.path.join(self.mirror, *rel.split("/"))
        os.makedirs(d)
        with open(os.path.join(d, "RFQ.md"), "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def run_folders(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = qd.main(["folders", "--previous", self.prev, "--mirror", self.mirror, "--out", self.out,
                          "--now", "2026-12-04T15:00:00Z"])
        self.assertEqual(rc, 0)
        load = lambda n: json.load(open(os.path.join(self.out, n), encoding="utf-8"))
        return load("rfqs.json"), load("rfq_lines.json"), load("scan_report.rows.json")["rows"][0], out.getvalue()

    def test_a_changed_record_replaces_its_row_and_keeps_its_id(self):
        self.deal(DEAL, fixture("v2_naspo_full.md"))
        rfqs, lines, report, out = self.run_folders()
        row = next(r for r in rfqs if r["folder"] == SHOWN)
        self.assertEqual(row["deal_id"], SHOWN + "#abcdef12")
        self.assertEqual((row["stage"], row["stage_source"]), ("delivered to rep", "RFQ.md"))
        self.assertEqual((row["bc_quote"], row["pc_quote"], row["quote_value"]), ("SQ-900001", "Q 10001", 3033.5))
        self.assertEqual((row["received"], row["due"], row["vehicle_kind"]), ("2026-10-27", "2026-10-30", "naspo"))
        self.assertIsNone(row["grainger_account"])
        self.assertEqual(row["evidence"][0]["name"], "RFQ.md")
        self.assertEqual(report["refresh"]["refreshed"], [SHOWN])
        self.assertIn("refreshed 1", out)
        mine = [l for l in lines if l["deal_id"] == SHOWN + "#abcdef12"]
        self.assertEqual([l["ln"] for l in mine], [1, 2, 3])
        self.assertTrue(any(l["description"] == "kept line" for l in lines))

    def test_untouched_rows_carry_forward(self):
        self.deal(DEAL, fixture("v2_naspo_full.md"))
        rfqs, _, report, _ = self.run_folders()
        other = next(r for r in rfqs if r["folder"] == "Other/Buyer/9.1.26")
        self.assertEqual(other["stage_source"], "inferred from files")
        self.assertEqual(report["cutoff"], "2026-09-05")
        self.assertEqual(report["refresh"]["previous_scan"], "2026-11-02T20:56:09Z")

    def test_a_new_deal_gets_a_row_with_no_account_number(self):
        self.deal("New Agency - 880000002/Lee Sample/11.30.26 - cones", fixture("v2_naspo_full.md"))
        rfqs, _, report, _ = self.run_folders()
        row = next(r for r in rfqs if r["agency"] == "New Agency")
        self.assertNotIn("880000002", json.dumps(row))
        self.assertTrue(row["deal_id"].startswith("New Agency/Lee Sample/11.30.26 - cones#"))
        self.assertEqual((row["buyer"], row["deal_date"]), ("Lee Sample", "2026-11-30"))
        self.assertEqual(report["refresh"]["added"], ["New Agency/Lee Sample/11.30.26 - cones"])

    def test_an_undated_record_folder_is_not_placed_below_the_agency(self):
        self.deal("New Agency - 880000002/Facility/Lee Sample", fixture("v2_naspo_full.md"))
        rfqs, _, _, _ = self.run_folders()
        row = next(r for r in rfqs if r["agency"] == "New Agency")
        self.assertIsNone(row["buyer"])
        self.assertIn("buyer not placed: the record's folder has no date in its name", row["flags"])

    def test_an_account_number_without_a_dash_is_taken_off(self):
        self.assertEqual(qd.display_path("CDCR (ALL)/SATF - Substance Abuse Treatment Facility 887895131/JR/fan 11.17.26"),
                         "CDCR (ALL)/SATF - Substance Abuse Treatment Facility/JR/fan 11.17.26")

    def test_a_new_deal_takes_the_agencys_only_rep(self):
        self.deal("Other/Someone New/11.30.26 - cones", fixture("v2_naspo_full.md").replace("**Rep:** Kim Quezon", "**Rep:** [FLAG: not stated]"))
        rfqs, _, _, _ = self.run_folders()
        self.assertEqual(next(r for r in rfqs if r["folder"] == "Other/Someone New/11.30.26 - cones")["rep"],
                         "Aanya Samarasinghe")

    def test_a_broken_record_keeps_the_old_row_and_is_reported(self):
        self.deal(DEAL, fixture("broken_pricing_enum.md"))
        rfqs, lines, report, _ = self.run_folders()
        row = next(r for r in rfqs if r["folder"] == SHOWN)
        self.assertEqual(row["stage_source"], "inferred from files")
        self.assertTrue(any(l["description"] == "stale line" for l in lines))
        self.assertEqual(report["refresh"]["failures"][0]["path"], DEAL)

    def test_contact_details_are_scrubbed(self):
        t = fixture("v2_naspo_full.md").replace("## Flags\n\n- none\n",
                                                "## Flags\n\n- call pat.example@agency.ca.gov at (000) 000-0000, acct 880000001\n")
        self.deal(DEAL, t)
        rfqs, _, _, _ = self.run_folders()
        flags = next(r for r in rfqs if r["folder"] == SHOWN)["flags"]
        self.assertEqual(flags, ["call [email removed] at [phone removed], acct [account removed]"])

    def test_claude_outputs_copies_are_ignored(self):
        self.deal(DEAL + "/Claude outputs", fixture("v2_naspo_full.md"))
        _, _, report, _ = self.run_folders()
        self.assertEqual(report["refresh"]["refreshed"] + report["refresh"]["added"], [])


def inv(n, day, cust="C1", name="Example Facility", group="DCR", contract="NASPO", rep="KQUEZON", amt=100.0):
    return {"number": "INV-%d" % n, "postingDate": day, "customerNumber": cust, "customerName": name,
            "salesperson": rep, "shortcutDimension1Code": contract, "shortcutDimension2Code": group,
            "totalAmountExcludingTax": amt}


class Touch(unittest.TestCase):
    def setUp(self):
        with open(BOOK, encoding="utf-8") as f:
            self.book = json.load(f)
        self.today = dt.date(2026, 12, 4)

    def build(self, invoices, quotes=None):
        return qd.build_touch(invoices, self.book, quotes or [], self.today)

    def monthly(self, last, cust="C1", **kw):
        days = [dt.date(2026, m, 1) for m in range(last - 3, last + 1)]
        return [inv(i, d.isoformat(), cust=cust, **kw) for i, d in enumerate(days)]

    def test_due_when_past_the_usual_gap(self):
        rows, _ = self.build(self.monthly(10))
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["status"], rows[0]["rep"], rows[0]["days_since"]), ("due", "Kim Quezon", 64))

    def test_not_due_inside_the_gap(self):
        rows, _ = self.build(self.monthly(11) + [inv(9, "2026-11-20")])
        self.assertEqual(rows, [])

    def test_out_of_book_groups_and_contracts_are_left_out(self):
        rows, rep = self.build(self.monthly(9, cust="V", group="VA") + self.monthly(9, cust="B", contract="BA-CA"))
        self.assertEqual((rows, rep["needs_a_book_call"]), ([], []))

    def test_an_unruled_group_is_asked_not_guessed(self):
        rows, rep = self.build(self.monthly(9, cust="A", group="AGNCY"))
        self.assertEqual(rows, [])
        self.assertIn("AGNCY", rep["needs_a_book_call"][0]["why"])

    def test_a_customer_listed_in_the_book_overrides_its_group(self):
        self.book["customers_in"] = {"A": "California Example Board"}
        rows, _ = self.build(self.monthly(9, cust="A", group="AGNCY"))
        self.assertEqual([r["customer"] for r in rows], ["A"])

    def test_a_recent_quote_holds_the_touch(self):
        rows, rep = self.build(self.monthly(10), quotes=[{"number": "SQ-1", "customerNumber": "C1", "documentDate": "2026-11-25"}])
        self.assertEqual(rows, [])
        self.assertEqual(rep["held_for_open_quote"][0]["quote"], "SQ-1")

    def test_lapsed_after_three_gaps(self):
        rows, _ = self.build(self.monthly(6))
        self.assertEqual(rows[0]["status"], "lapsed")

    def test_other_salespeople_are_ignored(self):
        rows, _ = self.build(self.monthly(10, rep="SOMEONE"))
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
