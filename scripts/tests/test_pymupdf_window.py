#!/usr/bin/env python3
"""Every copy of the PyMuPDF window agrees with fill_ca_forms.PYMUPDF_SPEC.

Run: python3 scripts/tests/test_pymupdf_window.py   (or python3 -m unittest discover -s scripts/tests)

The California form fill is verified on PyMuPDF from PYMUPDF_FLOOR up to, not including,
PYMUPDF_CEILING (fill_ca_forms.py says why). The engine owns the two values. The rep
bootstraps, the Cursor agent install, CI's test matrix and every pip line in the repo
carry them too, because each runs where the engine is not importable or before it is
installed. These tests fail when any copy drifts, and run each bootstrap's own "already
installed?" check against stand-in packages, so a machine with 2.x is reinstalled rather
than reported [ok]. Stdlib only: PyMuPDF does not need to be installed.
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ENGINE = os.path.join(REPO, "plugins", "bbs-sales", "skills", "naspo-quote", "scripts",
                      "fill_ca_forms.py")
SETUP_SH = os.path.join(REPO, "scripts", "bbs-setup.sh")
SETUP_PS1 = os.path.join(REPO, "scripts", "bbs-setup.ps1")
CURSOR = os.path.join(REPO, ".cursor", "install.sh")
WORKFLOW = os.path.join(REPO, ".github", "workflows", "check-marketplace.yml")
TEXT = (".md", ".py", ".sh", ".ps1", ".yml", ".yaml", ".json", ".txt", ".toml", ".cfg")

spec = importlib.util.spec_from_file_location("fill_ca_forms_window", ENGINE)
fcf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fcf)   # imports without PyMuPDF: fitz is then None
FLOOR, CEILING, SPEC = fcf.PYMUPDF_FLOOR, fcf.PYMUPDF_CEILING, fcf.PYMUPDF_SPEC


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _logical_lines(text):
    """(first line number, line) with shell `\\` continuations joined, so a pip install
    split over several lines (as .cursor/install.sh writes one) is read as one command."""
    start, parts = None, []
    for n, line in enumerate(text.splitlines(), 1):
        start = start or n
        if line.rstrip().endswith("\\"):
            parts.append(line.rstrip()[:-1])
            continue
        yield start, " ".join(parts + [line])
        start, parts = None, []
    if parts:
        yield start, " ".join(parts)


def _inside(version):
    return fcf._version(FLOOR) <= fcf._version(version) < fcf._version(CEILING)


def _stand_ins(test, version):
    """A folder of empty packages the have-checks import, with pymupdf at `version`."""
    d = tempfile.mkdtemp(prefix="pymupdf-window-")
    test.addCleanup(shutil.rmtree, d, True)
    for name in ("pypdf", "openpyxl", "msal", "msal_extensions"):
        open(os.path.join(d, name + ".py"), "w").close()
    with open(os.path.join(d, "pymupdf.py"), "w") as fh:
        fh.write(f"VersionBind = {version!r}\n")
    return d


CASES = ((FLOOR, True), ("1.28.2", True), ("1.24.14", False), ("2.0", False), ("2.2", False))


class PyMuPDFWindow(unittest.TestCase):
    def test_engine_spec_is_built_from_floor_and_ceiling(self):
        self.assertEqual(SPEC, f"pymupdf>={FLOOR},<{CEILING}")
        self.assertIn(f'"{SPEC}"', fcf.PYMUPDF_INSTALL)

    def test_bash_bootstrap_holds_the_same_window(self):
        text = _read(SETUP_SH)
        self.assertIn(f'PYMUPDF_FLOOR="{FLOOR}"', text)
        self.assertIn(f'PYMUPDF_CEILING="{CEILING}"', text)
        self.assertIn("pymupdf>=$PYMUPDF_FLOOR,<$PYMUPDF_CEILING", text)

    def test_powershell_bootstrap_holds_the_same_window(self):
        text = _read(SETUP_PS1)
        self.assertIn(f"$pymupdfFloor = '{FLOOR}'", text)
        self.assertIn(f"$pymupdfCeiling = '{CEILING}'", text)
        self.assertIn('"pymupdf>=$pymupdfFloor,<$pymupdfCeiling"', text)

    def test_every_exact_pymupdf_pin_is_inside_the_window(self):
        # .cursor/install.sh pins the Cursor agent's copy; CI pins the floor.
        pins = []
        for root, dirs, files in os.walk(REPO):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "archive")]
            for name in files:
                if not name.endswith(TEXT):
                    continue
                path = os.path.join(root, name)
                for n, line in enumerate(_read(path).splitlines(), 1):
                    for version in re.findall(r"(?i)\bpymupdf==([0-9][0-9.]*)", line):
                        pins.append((os.path.relpath(path, REPO), n, version))
        self.assertTrue(any(p[0] == os.path.relpath(CURSOR, REPO) for p in pins), pins)
        bad = [p for p in pins if not _inside(p[2])]
        self.assertEqual(bad, [], f"pins outside {SPEC}")

    def test_every_pip_line_naming_pymupdf_names_the_window(self):
        # A bare "pip install pymupdf" on a page a rep reads installs 2.x today.
        # The CI matrix line takes its version from the matrix the next test checks.
        allowed = (SPEC, "{PYMUPDF_SPEC}", "$PY_PACKAGES", "$pyPackages", "${{ matrix.pymupdf }}")
        bad = []
        for root, dirs, files in os.walk(REPO):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "archive")]
            for name in files:
                if not name.endswith(TEXT) or os.path.join(root, name) == __file__:
                    continue
                path = os.path.join(root, name)
                for n, line in _logical_lines(_read(path)):
                    if (re.search(r"(?i)\bpip3?(\.exe)?\s+install\b", line)
                            and re.search(r"(?i)pymupdf", line)
                            and not re.search(r"(?i)pymupdf==", line)
                            and not any(a in line for a in allowed)):
                        bad.append(f"{os.path.relpath(path, REPO)}:{n}: {line.strip()}")
        self.assertEqual(bad, [])

    def test_ci_runs_the_skill_suite_at_both_ends_of_the_window(self):
        text = _read(WORKFLOW)
        self.assertIn(f"pymupdf=={FLOOR}", text)
        self.assertIn(f'"{SPEC}"', text)
        self.assertIn("python3 -m pytest -q plugins", text)

    def test_bash_have_check_reinstalls_outside_the_window(self):
        text = _read(SETUP_SH)
        block = re.search(r'^PYMUPDF_FLOOR=.*?\)\)\)\'\n', text, re.S | re.M)
        self.assertTrue(block, "PYMUPDF_FLOOR ... PY_HAVE block not found in bbs-setup.sh")
        call = 'python3 -c "$PY_HAVE" "$PYMUPDF_FLOOR" "$PYMUPDF_CEILING"'
        self.assertIn(f"elif {call} >/dev/null 2>&1; then", text)
        for version, ok in CASES:
            env = dict(os.environ, PYTHONPATH=_stand_ins(self, version))
            got = subprocess.run(["bash", "-c", block.group(0) + call.replace(
                "python3", f'"{sys.executable}"', 1)], env=env, capture_output=True, text=True)
            self.assertEqual(got.returncode == 0, ok, (version, got.stderr))

    def test_powershell_have_check_reinstalls_outside_the_window(self):
        # The Python the PowerShell string holds, unquoted the way PowerShell does ('' -> ').
        text = _read(SETUP_PS1)
        line = re.search(r"^\$pyHaveCheck = '((?:[^']|'')*)'$", text, re.M)
        self.assertTrue(line, "$pyHaveCheck = '...' not found in bbs-setup.ps1")
        self.assertIn("-c $pyHaveCheck $pymupdfFloor $pymupdfCeiling", text)
        code = line.group(1).replace("''", "'")
        for version, ok in CASES:
            env = dict(os.environ, PYTHONPATH=_stand_ins(self, version))
            got = subprocess.run([sys.executable, "-c", code, FLOOR, CEILING], env=env,
                                 capture_output=True, text=True)
            self.assertEqual(got.returncode == 0, ok, (version, got.stderr))


if __name__ == "__main__":
    unittest.main()
