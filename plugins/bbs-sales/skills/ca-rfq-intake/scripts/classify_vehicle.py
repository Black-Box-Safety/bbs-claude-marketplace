#!/usr/bin/env python3
"""Classify a California state request as NASPO, DGS BPO, competitive, or unknown.

Reads the text of what the agency sent (the email body, the worksheet or RFQ PDF converted to
text) and looks only for fixed signals. It never guesses: no signal, a signal in doubt, or
signals that point two ways is `unknown`, and an unknown vehicle stops the run until the rep
names it (/ca-rfq Gate 1). The bar (Parker, 2026-11-30) is zero wrong calls; unknown is allowed.

    classify_vehicle.py <text file> [<text file> ...]      # prints JSON
    classify_vehicle.py -                                    # reads the text from stdin
    classify_vehicle.py --self-test                          # runs the built-in cases

Output: {"vehicle": "naspo|bpo|competitive|unknown", "evidence": [{"signal", "points_to",
"quote"}], "reason": "..."}. Every signal carries the words it matched, so the call can be
checked against the document in one look and written to RFQ.md as the evidence for the
Vehicle line.

What the signals mean, and why each is where it is:

- The NASPO MRO LPA number (7-25-51-02, with or without .03 / a leading zero) is the strongest
  signal BBS has. "NASPO" counts when it names a contract, order or price ("NASPO contract",
  "NASPO: ...", "NASPO pricing"). Any other mention ("NASPO (fire hose) contract", an option
  list "NASPO / Fair and Reasonable") makes the request unknown. "LPA" or "Leveraged Procurement
  Agreement" counts too, but only when no other statewide contract number is in the text: the
  state has many LPAs, and BBS holds only the MRO one here.
- Any other statewide contract number (n-nn-nn-nn, with or without a letter suffix, such as the
  body armor LPA 1-23-84-07) makes the request unknown. It is not BBS's MRO LPA, and the rep decides.
- A DGS blanket purchase order: "BPO" in capitals as its own word, "blanket purchase order" or
  "blanket PO".
- Competitive: the SB/DVBE Option (OBS 4007(A)), Fair and Reasonable, informal competitive, a
  competitive bid or solicitation, open market, "lowest responsible". A bare adjective is not a
  method: "your most competitive quote" says nothing. "Non-Competitive" is a sole-source method
  and is not a signal either.
- A signal in a clause with a negation ("not", "no", "n/a", "instead", "rather", "expired",
  "unavailable") makes the whole request unknown: "NASPO pricing does not apply" must never read
  as NASPO. The clause runs to the next full stop, semicolon or line end, so a negation several
  words away still counts. So does a signal in doubt: a condition ("if", "whether"), the past
  ("previously", "last time") or a reference price ("for reference"). A signal in a question or
  in a form field still to be answered (a checkbox, a "____" blank, "if applicable") is no answer
  either way and is dropped; the rest of the request must still decide on its own.
- Text that is not the agency's is removed first: every message in a thread sent by BBS (a
  From: line with a BBS person or mail domain, read from vendor_profile.json), a message under an
  "Original/Forwarded Message" line whose sender is not shown, any paragraph carrying BBS's own
  certification or GSA number (its signature block), BBS's own lines (every BBS signature carries
  "California MRO Statewide Contract: LPA # 7-25-51-02.03"), quoted reply lines ("> ..."), and
  form boilerplate that names every method so the buyer can pick one (the STD 65-style
  purchase list's LPA instruction; the OBS 4007(C) title "Fair and Reasonable / Exempt - Price
  Request", which CDCR also uses for LPA orders; its confidentiality clause about "a
  competitive solicitation"). OBS 4007(B) "Packet B" is used both ways and is not a signal.
- Two vehicles at once is a conflict, not a vote: unknown, with both quotes shown.
- An all-Grainger item list is NOT a vehicle signal. The vehicle routes the request (forms,
  DVBE incentive, a BPO to Brenda); each line's price method is set per line (Parker,
  2026-11-30).

Pass the agency's own message where you can, not the whole back-and-forth. Stdlib only.
"""
import json
import re
import sys
from pathlib import Path

MRO_LPA = r"\b0?7\s*-\s*25\s*-\s*51\s*-\s*02(?:\.0?3)?\b"
# A letter suffix ("1-19-65-62A") is part of the number, so it can never pass for the MRO LPA.
ANY_STATEWIDE_NUMBER = re.compile(r"\b\d{1,2}\s*-\s*\d{2}\s*-\s*\d{2}\s*-\s*\d{2}(?:\.\d+)?[A-Za-z]?\b")

SIGNALS = [
    # (name, points_to, regex)
    ("LPA number", "naspo", re.compile(MRO_LPA)),
    ("NASPO named", "naspo", re.compile(
        r"\bNASPO\b(?:\s+ValuePoint)?(?=\s*(?:MRO\b|contract\b|LPA\b|#|no\.|number\b|pric\w*|purchase\b"
        r"|order\b|quote\b|request\b|:|0?7\s*-\s*25))", re.I)),
    ("LPA named", "naspo", re.compile(r"(?<![\w-])LPA(?![\w-])", re.I)),
    ("LPA spelled out", "naspo", re.compile(r"\bleveraged\s+procurement\s+agreements?\b", re.I)),
    ("DGS BPO", "bpo", re.compile(r"(?<![\w-])BPO(?![\w-])|\b(?i:blanket\s+(?:purchase\s+order|P\.?O\.?))(?!\w)")),
    ("SB/DVBE Option", "competitive", re.compile(r"\b(?:SB\s*/\s*)?DVBE\s+Option\b|4007\s*\(\s*A\s*\)", re.I)),
    ("Fair and Reasonable", "competitive", re.compile(r"\bfair\s*(?:and|&)\s*reasonable\b", re.I)),
    ("Informal competitive", "competitive", re.compile(
        r"\binformal\s+competitive\b|(?<!most )(?<!your )(?<!our )(?<!a )(?<!an )(?<!more )(?<!very )(?<!best )"
        r"\bcompetitive\s+(?:bid|bidding|solicitation|procurement)s?\b", re.I)),
    ("Open market", "competitive", re.compile(r"\bopen[\s-]+market\b", re.I)),
    ("Lowest responsible", "competitive", re.compile(r"\blowest\s+responsi(?:ble|ve)\b", re.I)),
]
# "NASPO" that is not one of the forms above ("NASPO Fire contract", an option list "NASPO / Fair
# and Reasonable", "NASPO   SB/DVBE Option") names no contract BBS can quote on: unknown.
NASPO_MENTION = re.compile(r"\bNASPO\b", re.I)
# Signals that only say "an LPA", which the state has many of.
GENERIC_LPA = {"LPA named", "LPA spelled out"}

DASHES = re.compile("[‐‑‒–—―−­]")
NONCOMP = re.compile(r"\bnon\W{0,3}competitive\b", re.I)
# BBS's own words: its signature (the LPA line and the caleprocure link it carries), its name,
# and quoted reply lines. Agency wording such as "an LPA statewide contract #7-25-51-02" has no
# colon after "contract" and no BBS name, and is kept.
NOT_AGENCY = re.compile(
    r"^.*(?:statewide\s+contract:\s*LPA\s*#|CNTRCT_ID=|black\s*box\s*safety|blackboxsafety|\bBBS\b).*$"
    r"|^\s*>.*$", re.I | re.M)
VENDOR_PROFILE = Path(__file__).resolve().parents[3] / "references" / "vendor_profile.json"


def _bbs_identity():
    """BBS's people, mail domain and identifiers, read from vendor_profile.json (the one place
    they live). A message from one of them, or a paragraph carrying one of BBS's own numbers
    (its signature block), is BBS talking, not the agency."""
    vp = json.loads(VENDOR_PROFILE.read_text(encoding="utf-8"))
    people = [r["name"] for r in vp["authorized_representatives"] if r.get("name")]
    emails = [e for r in vp["authorized_representatives"] for e in [r.get("email")] + r.get("aliases", []) if e]
    domains = sorted({e.split("@", 1)[1].lower() for e in emails if "@" in e})
    ids = [str(vp["certifications"]["sb_dvbe"]["osds_ref_number"]), vp["certifications"]["federal"]["gsa_mas"]]
    return people, domains, ids


BBS_PEOPLE, BBS_DOMAINS, BBS_IDS = _bbs_identity()
FROM_LINE = re.compile(r"^\s*(?:From|De)\s*:.*$", re.I | re.M)
ORIGINAL_MESSAGE = re.compile(r"^\s*-{2,}\s*(?:Original|Forwarded)\s+Message\s*-{2,}.*$", re.I | re.M)


def _drop_bbs_messages(text):
    """Cut an email thread at its From: headers and drop every message BBS sent. A message
    below an "Original Message" line with no sender shown is dropped too: whose it is cannot
    be told, and reading it could make BBS's own words the agency's."""
    marks = [(0, "agency")]
    for m in sorted(list(FROM_LINE.finditer(text)) + list(ORIGINAL_MESSAGE.finditer(text)),
                    key=lambda m: m.start()):
        low = m.group(0).lower()
        if m.re is ORIGINAL_MESSAGE:
            owner = "unknown"
        elif any(d in low for d in BBS_DOMAINS) or any(n.lower() in low for n in BBS_PEOPLE):
            owner = "bbs"
        else:
            owner = "agency"
        marks.append((m.start(), owner))
    bounds = [start for start, _ in marks[1:]] + [len(text)]
    return "".join(text[start:end] for (start, owner), end in zip(marks, bounds) if owner == "agency")


def _drop_bbs_paragraphs(text):
    paras = re.split(r"(\n\s*\n)", text)
    return "".join(p for p in paras if not any(i in p for i in BBS_IDS))


# Form text that names every method so the buyer can pick one, or that every copy of a form
# carries whatever the method.
BOILERPLATE = re.compile(
    r"For\s+(?:leveraged\s+procurement\s+agreements?|LPAs?)\b[^.]*\breferenced\s+LPA\."
    r"|fair\s*(?:and|&)\s*reasonable\s*/\s*exempt\s*-?\s*price\s+request"
    r"|[^.]*\bin\s+response\s+to\s+a\s+competitive\s+solicitation\b[^.]*\.", re.I)

CLAUSE_END = re.compile(r"[!?;\n|]|\.(?!\d)")
NEGATION = re.compile(
    r"\b(?:not|n/a|without|outside|neither|nor|none|never|cannot|can't|isn't|aren't|doesn't|don't"
    r"|won't|wasn't|excluding|except|instead|rather|unavailable|expired?|inapplicable|discontinued|unless"
    r"|avoid)\b|\bother\s+than\b|\bno\b(?![.#]|\s*\d|\s*:\s*\d)|\bnon\W{0,3}(?:naspo|lpa|contract)",
    re.I)
# A signal in doubt: a question, a condition, the past, a reference price. The request does not
# say this is the vehicle now, so the answer is unknown.
HEDGE = re.compile(
    r"\b(?:if|whether|previously|prior|last\s+time|in\s+the\s+past|reference|for\s+comparison|"
    r"maybe|possibly|probably|likely|tbd|to\s+be\s+determined)\b", re.I)
OPEN_FIELD = re.compile(r"_{3,}|[☐☑☒□■]|\bif\s+applicable\b|\byes\s*/\s*no\b", re.I)


def agency_text(text):
    text = DASHES.sub("-", text)
    text = _drop_bbs_messages(text)                  # before the wrap join, which eats "----\n"
    text = _drop_bbs_paragraphs(text)
    text = re.sub(r"(?<=\w)-[ \t]*\n\s*", "-", text)  # a word split across a PDF line wrap
    text = NOT_AGENCY.sub("", text)
    text = BOILERPLATE.sub(" ", text)
    return NONCOMP.sub("NONCOMPETITIVE-METHOD", text)


def _clause(text, m):
    a = 0
    for e in CLAUSE_END.finditer(text, 0, m.start()):
        a = e.end()
    e = CLAUSE_END.search(text, m.end())
    b = e.start() if e else len(text)
    return text[a:b], (e.group(0) if e else ""), a, b


def _quote(text, m):
    a, b = max(0, m.start() - 40), min(len(text), m.end() + 40)
    return " ".join(text[a:b].split())


def classify(text):
    text = agency_text(text)
    evidence, seen, negated, doubt = [], set(), False, False
    for name, points, rx in SIGNALS:
        for m in rx.finditer(text):
            clause, end, a, b = _clause(text, m)
            if NEGATION.search(clause):
                negated = True
                evidence.append({"signal": name + " (negated)", "points_to": "unknown", "quote": _quote(text, m)})
                continue
            if end == "?" or OPEN_FIELD.search(clause):
                continue                              # a question or a blank field: no answer either way
            if HEDGE.search(clause):
                doubt = True
                evidence.append({"signal": name + " (in doubt)", "points_to": "unknown", "quote": _quote(text, m)})
                continue
            if name in seen:
                continue
            seen.add(name)
            evidence.append({"signal": name, "points_to": points, "quote": _quote(text, m)})
    others = sorted({re.sub(r"\s", "", m.group(0)) for m in ANY_STATEWIDE_NUMBER.finditer(text)
                     if not re.fullmatch(MRO_LPA, m.group(0))})
    for n in others:
        evidence.append({"signal": "other statewide contract " + n, "points_to": "unknown", "quote": n})
    named = {m.start() for name, _, rx in SIGNALS if name == "NASPO named" for m in rx.finditer(text)}
    bare = [m for m in NASPO_MENTION.finditer(text) if m.start() not in named]
    for m in bare[:3]:
        evidence.append({"signal": "NASPO mentioned, no contract named", "points_to": "unknown", "quote": _quote(text, m)})
    positive = {e["points_to"] for e in evidence if e["points_to"] != "unknown"}
    if negated:
        return {"vehicle": "unknown", "evidence": evidence,
                "reason": "a vehicle word is negated in the request; ask the rep"}
    if doubt:
        return {"vehicle": "unknown", "evidence": evidence,
                "reason": "a vehicle word sits in a condition, the past or a reference price; ask the rep"}
    if bare:
        return {"vehicle": "unknown", "evidence": evidence,
                "reason": "names NASPO without naming the MRO contract (an option list, or another NASPO contract); ask the rep"}
    if others:
        return {"vehicle": "unknown", "evidence": evidence,
                "reason": "names a statewide contract other than the MRO LPA (%s); ask the rep" % ", ".join(others)}
    if not positive:
        return {"vehicle": "unknown", "evidence": evidence,
                "reason": "no vehicle signal in the request; ask the rep"}
    if len(positive) > 1:
        return {"vehicle": "unknown", "evidence": evidence,
                "reason": "signals point to more than one vehicle: %s; ask the rep" % ", ".join(sorted(positive))}
    return {"vehicle": positive.pop(), "evidence": evidence, "reason": "fixed signal"}


CASES = [
    # Real request wordings, 2026-10/11.
    ("NASPO: 7-25-51-02.03 Line-Item Cost Worksheet", "naspo"),
    ("RFQ Packet LPA 7-25-51-02, OBS 4007(C) front page", "naspo"),
    ("Please provide the LPA number on your quote", "naspo"),
    ("California Men's Colony would like to utilize the NASPO Contract 07-25-51-02.03", "naspo"),
    ("offering an opportunity to provide an LPA statewide contract #7-25-51-02 for Faucets", "naspo"),
    ("REQUEST FOR QUOTE-LEVERAGED PROCUREMENT AGREEMENT ASD/CPGB-396", "naspo"),
    ("Hello can I get a price for these items please. It will be an LPA purchase. Thank you.", "naspo"),
    ("Non-IT Goods, Fair and Reasonable", "competitive"),
    ("OBS 4007(A) SB/DVBE Option", "competitive"),
    ("Informal Competitive, award to lowest responsible bidder", "competitive"),
    ("Subject: Competitive bid request", "competitive"),
    ("Order against DGS BPO 12345 for the State Library", "bpo"),
    # No signal, a conflict, or a signal in doubt.
    ("Please quote the attached Grainger items", "unknown"),
    ("Fair and Reasonable. NASPO 7-25-51-02", "unknown"),
    ("competitive, not NASPO", "unknown"),
    ("no NASPO or other contract number cited", "unknown"),
    ("CA Body Armor LPA 1-23-84-07", "unknown"),
    ("Non-Competitive Bid Request", "unknown"),
    ("Non–Competitive Bid", "unknown"),
    ("Non-\nCompetitive Bid", "unknown"),
    ("Please provide your most competitive quote", "unknown"),
    ("NASPO pricing does not apply", "unknown"),
    ("We are NOT using NASPO for this one", "unknown"),
    ("LPA Number: N/A", "unknown"),
    ("Is this an LPA purchase? No", "unknown"),
    ("Purchased under LPA?  Yes ☐  No ☒", "unknown"),
    ("LPA # (if applicable): ____", "unknown"),
    ("These items are not on the DGS BPO.", "unknown"),
    ("No BPO covers these items", "unknown"),
    ("This is not an informal competitive solicitation.", "unknown"),
    ("attn Bpo team, please quote", "unknown"),
    ("LPA 7-25-70-04", "unknown"),
    ("Leveraged Procurement Agreement 1-23-84-07 body armor", "unknown"),
    ("NASPO Fire contract for hose", "unknown"),
    ("Ref: CDCR-LPA-2025", "unknown"),
    ("OBS 4007 (C) (Rev. 03/2025)\nFair and Reasonable / Exempt - Price Request\nSolicitation Number: 5600012345", "unknown"),
    # Second review, 2026-12-01: each read as a vehicle before.
    ("Please quote this instead of using NASPO.", "unknown"),
    ("Please quote these items rather than NASPO pricing", "unknown"),
    ("NASPO contract pricing is unavailable for this request.", "unknown"),
    ("The NASPO contract has expired for these items.", "unknown"),
    ("We will not be using the previously discussed and quoted NASPO contract", "unknown"),
    ("NASPO pricing for these items will, per our policy memo dated last week, not apply", "unknown"),
    ("Method (select one): NASPO / Fair and Reasonable", "unknown"),
    ("Purchase Type:  NASPO   SB/DVBE Option   Fair and Reasonable", "unknown"),
    ("Acquisition Type: [ NASPO v ] options: NASPO / Fair and Reasonable / SB/DVBE Option", "unknown"),
    ("NASPO (fire hose) contract", "unknown"),
    ("LPA 1-19-65-62A", "unknown"),
    ("Leveraged Procurement Agreement 1-22-75-15A", "unknown"),
    ("Can you tell me if you have a NASPO contract", "unknown"),
    ("Previously purchased on NASPO. Please quote.", "unknown"),
    ("SB/DVBE Option, NASPO prices for reference only", "unknown"),
    ("Purchase method: LPA\nBlanket PO # 4500012", "unknown"),
    ("Fair and Reasonable purchase. Unit prices must not exceed NASPO contract pricing.", "unknown"),
    # Not the agency's words.
    ("Please quote the attached.\n\nFrom: Kim Quezon <kim@blackboxsafety.com>\nSent: Monday\n"
     "Subject: RE: gloves\n\nThanks, we can quote this on NASPO.", "unknown"),
    ("Kim Quezon\nAccount Manager\nNASPO ValuePoint MRO LPA 7-25-51-02.03\nDVBE 2009473\n\nPlease quote these.", "unknown"),
    ("From: Jackson Dalton <jackson@blackboxsafety.com>\nFYI below.\n---------- Forwarded message ----------\n"
     "From: Buyer <buyer@cdcr.ca.gov>\nPlease quote on NASPO Contract 7-25-51-02.03.", "naspo"),
    ("Please quote.\nCalifornia MRO Statewide Contract: LPA # 7-25-51-02.03<https://caleprocure.ca.gov/x?CNTRCT_ID=7-25-51-02.03>", "unknown"),
    ("> Thanks, we can quote this on NASPO.\nOK go ahead", "unknown"),
    ("Black Box Safety | NASPO MRO LPA 7-25-51-02.03", "unknown"),
    ("For leveraged procurement agreements established by DGS, enter the unit price stated in the "
     "referenced LPA. For other acquisitions, enter the unit price contained in the supplier's bid.", "unknown"),
]


def self_test():
    bad = 0
    for text, want in CASES:
        got = classify(text)["vehicle"]
        if got != want:
            bad += 1
            print("FAIL %-60r want %-11s got %s" % (text[:60], want, got))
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
