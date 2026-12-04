"""Tests for ca-rfq-intake/scripts/classify_vehicle.py, the NASPO / BPO / competitive reader.

The bar Parker set (2026-11-30): zero wrong calls; "unknown, ask the rep" is allowed. Every
case below is a wording seen in a real request or a real hazard found while testing on past deals.
"""
import importlib.util
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "..", "skills", "ca-rfq-intake", "scripts", "classify_vehicle.py")
spec = importlib.util.spec_from_file_location("classify_vehicle", SCRIPT)
cv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cv)


class TestClassifyVehicle(unittest.TestCase):
    def test_built_in_cases(self):
        for text, want in cv.CASES:
            self.assertEqual(cv.classify(text)["vehicle"], want, text)

    def test_real_request_wordings(self):
        cases = [
            ("Requesting a quote, please return within 1 business day. NASPO Contract #7-25-51-02.03", "naspo"),
            ("This email is on behalf of the CA Military Department, offering an opportunity to provide an "
             "LPA statewide contract #7-25-51-02 for Faucets.", "naspo"),
            # "an LPA" names no contract on its own (the state has many); the rep confirms it.
            ("Hello can I get a price for these items please. It will be an LPA purchase. Thank you.", "unknown"),
            ("Procurement Method: Non IT Goods – Fair and Reasonable Due Date: COB, Thursday", "competitive"),
            ("Subject: Competitive bid request", "competitive"),
            ("Solicitation Method SB/DVBE Option", "competitive"),
            ("Please quote the attached list. Thanks!", "unknown"),
        ]
        for text, want in cases:
            self.assertEqual(cv.classify(text)["vehicle"], want, text)

    def test_bbs_signature_is_not_a_signal(self):
        # Every BBS signature carries the LPA line; a forwarded thread must not read as NASPO.
        sig = ("Jackson Dalton, President\nBlack Box Safety, Inc.\n"
               "California MRO Statewide Contract: LPA # 7-25-51-02.03<https://caleprocure.ca.gov/PSRelay/"
               "ZZ_PO.ZZ_CTR_SUP_CMP.GBL?Page=ZZ_CTR_SUP_PG&Action=U&SETID=STATE&CNTRCT_ID=7-25-51-02.03>\n"
               "California Body Armor Statewide Contract: LPA # 1-23-84-07\n")
        self.assertEqual(cv.classify(sig + "Please quote these items.")["vehicle"], "unknown")
        self.assertEqual(cv.classify(sig + "Non IT Goods - Fair and Reasonable")["vehicle"], "competitive")

    def test_conflict_is_unknown_with_both_quotes(self):
        r = cv.classify("Fair and Reasonable. Order on LPA 7-25-51-02.03.")
        self.assertEqual(r["vehicle"], "unknown")
        self.assertEqual({e["points_to"] for e in r["evidence"]}, {"naspo", "competitive"})

    def test_every_answer_carries_its_words(self):
        r = cv.classify("NASPO: 07-25-51-02.03")
        self.assertEqual(r["vehicle"], "naspo")
        self.assertTrue(all(e["quote"] for e in r["evidence"]))

    def test_vendor_profile_missing_is_one_plain_line(self):
        import shutil, tempfile
        d = tempfile.mkdtemp()
        try:
            dst = os.path.join(d, "a", "b", "scripts")
            os.makedirs(dst)
            shutil.copy(SCRIPT, dst)
            r = subprocess.run([sys.executable, os.path.join(dst, "classify_vehicle.py"), "-"], input="x",
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("cannot read BBS's vendor profile", r.stderr)
            self.assertNotIn("Traceback", r.stderr)
        finally:
            shutil.rmtree(d)

    def test_cli_reads_stdin(self):
        out = subprocess.run([sys.executable, SCRIPT, "-"], input="Informal Competitive", capture_output=True,
                             text=True, check=True).stdout
        self.assertIn('"vehicle": "competitive"', out)


if __name__ == "__main__":
    unittest.main()
