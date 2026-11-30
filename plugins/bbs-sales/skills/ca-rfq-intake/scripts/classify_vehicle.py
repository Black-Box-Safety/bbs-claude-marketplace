#!/usr/bin/env python3
"""Classify a California state request as NASPO, DGS BPO, competitive, or unknown.

Reads the text of what the agency sent (the email body, the worksheet or RFQ PDF converted to
text) and looks only for fixed signals. It never guesses: no signal, or signals that point two
ways, is `unknown`, and an unknown vehicle stops the run until the rep names it (/ca-rfq Gate 1).

    classify_vehicle.py <text file> [<text file> ...]      # prints JSON
    classify_vehicle.py -                                    # reads the text from stdin
    classify_vehicle.py --self-test                          # runs the built-in cases

Output: {"vehicle": "naspo|bpo|competitive|unknown", "evidence": [{"signal", "points_to",
"quote"}], "reason": "..."}. Every signal carries the words it matched, so the call can be
checked against the document in one look and written to RFQ.md as the evidence for the
Vehicle line.

What the signals mean, and why each is where it is:

- The NASPO MRO LPA number (7-25-51-02, with or without .03 / .3) is the strongest signal BBS
  has: an agency that names the LPA is ordering against it. "NASPO" or "LPA" written on its own
  counts too, unless it is negated ("not NASPO", "no NASPO", "non-NASPO").
- A DGS blanket purchase order is named as such.
- Competitive language: the SB/DVBE Option (OBS 4007(A)), Fair and Reasonable, Informal
  Competitive, an open-market request, "lowest responsible". OBS 4007(C) is NOT a competitive
  signal on its own: it is also the front page of an LPA order (canonical-facts, ruled
  2026-10-01). OBS 4007(B) "Packet B" is used both ways and is not a signal either.
- Two vehicles at once is a conflict, not a vote: unknown, with both quotes shown.
- BBS's own email signature carries "California MRO Statewide Contract: LPA # 7-25-51-02.03"
  (bbs-voice-template signature-template.html), so any thread that quotes a BBS reply would read
  as NASPO. Those signature lines, and caleprocure links carrying CNTRCT_ID=, are removed before
  matching. Pass the agency's own message where you can, not the whole back-and-forth.
- An all-Grainger item list is NOT a vehicle signal. Past NASPO calls made from it were the
  rep's, and the rep still makes it: this script reports unknown and the rep answers.

Stdlib only.
"""
import json
import re
import sys

NEG = r"(?:not|no|non|without|isn't|is\s+not|n/a)[\s\-:]*(?:a\s+|an\s+|the\s+|other\s+)?"
# "Non-Competitive Bid" is a sole-source method, not a competitive signal (seen on the DSH 2010
# solicitation template's method list).
NONCOMP = r"(?<!non-)(?<!non )(?<!non)"

SIGNALS = [
    # (name, points_to, regex)
    ("LPA number", "naspo", re.compile(r"\b0?7\s*-\s*25\s*-\s*51\s*-\s*02(?:\.0?3)?\b")),
    ("NASPO named", "naspo", re.compile(r"\bNASPO\b", re.I)),
    ("LPA named", "naspo", re.compile(r"\bLPA\b(?!\s*#?\s*1\s*-\s*23)", re.I)),
    ("LPA spelled out", "naspo", re.compile(r"\bleveraged\s+procurement\s+agreement\b", re.I)),
    ("DGS BPO", "bpo", re.compile(r"\bblanket\s+purchase\s+order\b|\bBPO\b", re.I)),
    ("SB/DVBE Option", "competitive", re.compile(r"\b(?:SB\s*/\s*)?DVBE\s+Option\b|4007\s*\(\s*A\s*\)", re.I)),
    ("Fair and Reasonable", "competitive", re.compile(r"\bfair\s*(?:and|&)\s*reasonable\b", re.I)),
    ("Informal competitive", "competitive", re.compile(r"\binformal\s+competitive\b|" + NONCOMP + r"\bcompetitive\s+(?:bid|solicitation|quote|quotation)s?\b", re.I)),
    ("Competitive named", "competitive", re.compile(NONCOMP + r"\bcompetitive(?!\s+pric)\b", re.I)),
    ("Open market", "competitive", re.compile(r"\bopen[\s\-]+market\b", re.I)),
    ("Lowest responsible", "competitive", re.compile(r"\blowest\s+responsible\b", re.I)),
]


# BBS's signature block, and the caleprocure link it carries. Agency wording such as "an LPA
# statewide contract #7-25-51-02" has no colon after "contract" and is kept.
BBS_SIGNATURE = re.compile(r"^.*(?:statewide\s+contract:\s*LPA\s*#|CNTRCT_ID=).*$", re.I | re.M)
# Form instructions that name every method so the buyer can pick one; they say nothing about
# which one this request is. The STD 65-style purchase list: "For leveraged procurement
# agreements established by DGS, enter the unit price stated in the referenced LPA."
BOILERPLATE = re.compile(r"For\s+(?:leveraged\s+procurement\s+agreements?|LPAs?)\b[^.]*\breferenced\s+LPA\.", re.I)


def strip_bbs_signature(text):
    return BOILERPLATE.sub("", BBS_SIGNATURE.sub("", text))


def _negated(text, start):
    before = text[max(0, start - 24):start]
    return re.search(NEG + r"$", before, re.I) is not None


def _quote(text, m):
    a, b = max(0, m.start() - 40), min(len(text), m.end() + 40)
    return " ".join(text[a:b].split())


def classify(text):
    text = strip_bbs_signature(text)
    evidence = []
    seen = set()
    for name, points, rx in SIGNALS:
        for m in rx.finditer(text):
            if points == "naspo" and _negated(text, m.start()):
                evidence.append({"signal": name + " (negated)", "points_to": "competitive",
                                 "quote": _quote(text, m)})
                continue
            if name in seen:
                continue
            seen.add(name)
            evidence.append({"signal": name, "points_to": points, "quote": _quote(text, m)})
    kinds = {e["points_to"] for e in evidence}
    # A negated NASPO alone ("no NASPO number cited") says what it is not, not what it is.
    positive = {e["points_to"] for e in evidence if "(negated)" not in e["signal"]}
    if not positive:
        return {"vehicle": "unknown", "evidence": evidence,
                "reason": "no vehicle signal in the request; ask the rep"}
    if len(positive) > 1 or (kinds - positive and "naspo" in positive):
        return {"vehicle": "unknown", "evidence": evidence,
                "reason": "signals point to more than one vehicle: %s; ask the rep" % ", ".join(sorted(kinds))}
    return {"vehicle": positive.pop(), "evidence": evidence, "reason": "fixed signal"}


CASES = [
    ("NASPO: 7-25-51-02.03 Line-Item Cost Worksheet", "naspo"),
    ("RFQ Packet LPA 7-25-51-02, OBS 4007(C) front page", "naspo"),
    ("Please provide the LPA number on your quote", "naspo"),
    ("Non-IT Goods, Fair and Reasonable", "competitive"),
    ("OBS 4007(A) SB/DVBE Option", "competitive"),
    ("Informal Competitive, award to lowest responsible bidder", "competitive"),
    ("competitive, not NASPO", "competitive"),
    ("no NASPO or other contract number cited", "unknown"),
    ("Please quote the attached Grainger items", "unknown"),
    ("Fair and Reasonable. NASPO 7-25-51-02", "unknown"),
    ("Order against DGS BPO 12345 for the State Library", "bpo"),
    ("CA Body Armor LPA 1-23-84-07", "unknown"),
    ("Non-Competitive Bid Request", "unknown"),
    ("California Men's Colony would like to utilize the NASPO Contract 07-25-51-02.03", "naspo"),
    ("Please quote.\nCalifornia MRO Statewide Contract: LPA # 7-25-51-02.03<https://caleprocure.ca.gov/x?CNTRCT_ID=7-25-51-02.03>", "unknown"),
    ("offering an opportunity to provide an LPA statewide contract #7-25-51-02 for Faucets", "naspo"),
    ("REQUEST FOR QUOTE-LEVERAGED PROCUREMENT AGREEMENT ASD/CPGB-396", "naspo"),
    ("For leveraged procurement agreements established by DGS, enter the unit price stated in the "
     "referenced LPA. For other acquisitions, enter the unit price contained in the supplier's bid.", "unknown"),
]


def self_test():
    bad = 0
    for text, want in CASES:
        got = classify(text)["vehicle"]
        if got != want:
            bad += 1
            print("FAIL %-60s want %-11s got %s" % (text[:60], want, got))
    print("%d of %d cases pass" % (len(CASES) - bad, len(CASES)))
    return 1 if bad else 0


def main(argv):
    if argv[1:] == ["--self-test"]:
        return self_test()
    if len(argv) < 2:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    text = "\n".join(sys.stdin.read() if p == "-" else open(p, encoding="utf-8", errors="replace").read()
                     for p in argv[1:])
    print(json.dumps(classify(text), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
