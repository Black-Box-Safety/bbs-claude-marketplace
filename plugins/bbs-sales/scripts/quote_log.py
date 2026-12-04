#!/usr/bin/env python3
"""Rebuild a buyer's quote-log.md from the RFQ.md in each of their deal folders.

The quote-log is the buyer-level summary of every request. It used to be typed by hand, one
row per deal, and the shared file was the likeliest place for two reps' edits to cross. Now
each deal's RFQ.md is the record and this script writes the table from them (STEWARD,
2026-11-30, ruling 3). Rows typed by hand before the first rebuild are kept, as written,
under "## History". Nothing outside the buyer folder is read and nothing but quote-log.md
is written.

  build  BUYER_DIR [--write]
      Print the rebuilt quote-log.md, or with --write save it and print "written" or
      "unchanged". A rerun with no RFQ.md change is byte-identical, so a caller that
      uploads through the SharePoint connector only replaces the file when it changed.

  scan   BUYER_DIR
      Print JSON, one entry per deal folder: its record ("v2", "v1", "broken" or "none"),
      the deal date, and the first problem for a broken record. The folders marked "none"
      are the ones a back-fill must give an RFQ.md.

Through the connector there is no folder on disk: mirror the buyer folder into an empty
scratch folder first (the existing quote-log.md, and one subfolder per deal holding its
RFQ.md when it has one), run this there, then upload quote-log.md the way ca-rfq-intake
says: re-read, compare with the text first read, replace only if it has not moved.

Each row: Date (Received, else the logged date, else the date in the folder name) | Item
(from the RFQ.md title) | Quote # (BC quote, else the Provision Connect quote) | Vehicle |
Value (Sell x Qty over every line still being quoted, only when each has both; BC's sales
quote total is the record) | Outcome (the outcome row's evidence, "sent", or "open - <stage>")
| Deal (the folder name, the join key). Outcome sits in the sixth column, where the
desk-context hook reads it for close-out. Stdlib only.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import rfq_record as rr  # noqa: E402

MARK = "<!-- quote-log: rebuilt from each deal's RFQ.md by quote_log.py; change the RFQ.md, not this table -->"
HISTORY = "## History"
HEADER = "| Date | Item | Quote # | Vehicle | Value | Outcome | Deal |"
SEP = "|---|---|---|---|---|---|---|"
VEHICLE = {"naspo": "NASPO", "bpo": "DGS BPO", "competitive": "competitive"}
NOT_QUOTED = ("no bid", "parked")
# A deal folder name carries its date first ("11.30.26 - item") or last ("item 10.27.2026").
_DATE_FIRST = re.compile(r"^\s*(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})(?!\d)")
_DATE_LAST = re.compile(r"(?:^|[ _-])(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})\s*$")
_DATE_ISO = re.compile(r"(?:^|[ _-])(\d{4})-(\d{2})-(\d{2})\s*$")
_TITLE_DATE = re.compile(r",\s*\d{1,2}\.\d{1,2}\.\d{2,4}\s*(\(.*\))?\s*$")


def _ymd(y, m, d):
    y = int(y)
    y = y + 2000 if y < 100 else y
    try:
        return dt.date(y, int(m), int(d))
    except ValueError:
        return None


def folder_date(name):
    m = _DATE_FIRST.match(name) or _DATE_LAST.search(name)
    if m:
        return _ymd(m.group(3), m.group(1), m.group(2))
    m = _DATE_ISO.search(name)
    return _ymd(m.group(1), m.group(2), m.group(3)) if m else None


def _iso_date(text):
    s = rr.parse_date(text or "")
    return dt.date.fromisoformat(s) if s else None


def _short(d):
    return f"{d.month}.{d.day}.{d.year % 100:02d}"


def deal_folders(buyer_dir):
    out = []
    for n in sorted(os.listdir(buyer_dir)):
        p = os.path.join(buyer_dir, n)
        if os.path.isdir(p) and not n.startswith((".", "_")):
            out.append(n)
    return out


def read_deal(buyer_dir, name):
    """{folder, record, date, rec, problem} for one deal folder."""
    path = os.path.join(buyer_dir, name, "RFQ.md")
    info = {"folder": name, "record": "none", "date": folder_date(name), "rec": None, "problem": None}
    if not os.path.isfile(path):
        return info
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    if rr.is_v1(text):
        info.update(record="v1", problem="RFQ.md is the v1 format; run rfq_record.py migrate")
        return info
    try:
        rec = rr.parse(text)
    except rr.RecordError as e:
        info.update(record="broken", problem="RFQ.md does not parse: %s" % e.problems[0])
        return info
    problems = rr.validate(rec)
    if problems:
        info.update(record="broken", problem="RFQ.md does not validate: %s" % problems[0])
        return info
    info["record"], info["rec"] = "v2", rec
    logged = next((r.date for r in rec.status if r.stage == "logged" and r.date), None)
    info["date"] = _iso_date(rec.header.get("Received")) or _iso_date(logged) or info["date"]
    return info


def _item(rec, folder):
    title = rec.title
    if title.startswith("RFQ"):
        parts = re.split(r"\s+[—–-]\s+", title)
        title = parts[-1] if len(parts) > 1 else title
    title = _TITLE_DATE.sub("", title).strip()
    return title or folder


def _quote_no(rec):
    for key in ("BC quote", "PC quote"):
        v = (rec.header.get(key) or "").strip()
        if v and v.lower() not in ("none", "n/a") and not v.startswith("["):
            return v
    return "—"


def _qty(text):
    t = (text or "").replace(",", "").strip()
    try:
        return float(t)
    except ValueError:
        return None


def _value(rec):
    qty = {l.num: _qty(l.qty) for l in rec.lines}
    rows = [p for p in rec.pricing if p.line_stage not in NOT_QUOTED]
    if not rows or any(p.sell is None or qty.get(p.num) is None for p in rows):
        return "—"
    return rr._fmt_money(round(sum(p.sell * qty[p.num] for p in rows), 2))


def _outcome(rec):
    stage = rr.current_stage(rec)
    if stage == "outcome":
        row = next(r for r in rec.status if r.stage == "outcome")
        return row.evidence.strip()
    if stage == "sent":
        return "sent"
    return "open - %s" % stage


def row_for(info):
    if info["rec"] is None:
        cells = [_short(info["date"]) if info["date"] else "[FLAG: no date]", info["folder"],
                 "—", "—", "—", "[FLAG: %s]" % info["problem"], info["folder"]]
    else:
        rec = info["rec"]
        cells = [_short(info["date"]) if info["date"] else "[FLAG: no date in RFQ.md or folder name]",
                 _item(rec, info["folder"]), _quote_no(rec), VEHICLE[rr.vehicle_kind(rec)],
                 _value(rec), _outcome(rec), info["folder"]]
    return "| " + " | ".join(rr._esc_cell(c) for c in cells) + " |"


def _split_existing(text):
    """(title line or None, history block or "") from the current quote-log.md text."""
    lines = text.splitlines()
    ti = next((i for i, l in enumerate(lines) if l.startswith("# ")), None)
    title = lines[ti] if ti is not None else None
    if MARK in text:
        hi = next((i for i, l in enumerate(lines) if l.strip() == HISTORY), None)
        return title, "\n".join(lines[hi:]).rstrip() if hi is not None else ""
    body = lines[ti + 1:] if ti is not None else lines
    meaningful = [l for l in body if l.strip() and not l.lstrip().startswith("| Date")
                  and not re.match(r"^\s*\|[\s:|-]+\|?\s*$", l)]
    if not meaningful:
        return title, ""
    while body and not body[0].strip():
        body = body[1:]
    return title, "\n".join([HISTORY, "",
                             "Typed by hand before the log was rebuilt from RFQ.md; kept as written.",
                             ""] + body).rstrip()


def build(buyer_dir, existing=None):
    deals = [read_deal(buyer_dir, n) for n in deal_folders(buyer_dir)]
    shown = [d for d in deals if d["record"] != "none"]
    shown.sort(key=lambda d: (d["date"] or dt.date.min, d["folder"]), reverse=True)
    title, history = _split_existing(existing or "")
    if title is None:
        title = "# Quote log — %s" % os.path.basename(os.path.normpath(buyer_dir))
    out = [title, "", MARK, "", HEADER, SEP] + [row_for(d) for d in shown]
    missing = [d["folder"] for d in deals if d["record"] == "none"]
    if not shown:
        out.append("| [FLAG: no deal folder here has an RFQ.md yet] | | | | | | |")
    if missing:
        out += ["", "Deal folders with no RFQ.md, so not in the table: " + "; ".join(missing) + "."]
    if history:
        out += ["", history]
    return "\n".join(out) + "\n"


def scan(buyer_dir):
    out = []
    for n in deal_folders(buyer_dir):
        d = read_deal(buyer_dir, n)
        out.append({"folder": d["folder"], "record": d["record"],
                    "date": d["date"].isoformat() if d["date"] else None, "problem": d["problem"]})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("buyer_dir")
    b.add_argument("--write", action="store_true")
    s = sub.add_parser("scan")
    s.add_argument("buyer_dir")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.buyer_dir):
        print("refused: not a folder: %s" % a.buyer_dir, file=sys.stderr)
        return 2
    if a.cmd == "scan":
        print(json.dumps(scan(a.buyer_dir), indent=1))
        return 0
    path = os.path.join(a.buyer_dir, "quote-log.md")
    existing = None
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            existing = f.read()
    text = build(a.buyer_dir, existing)
    if not a.write:
        sys.stdout.write(text)
        return 0
    if existing is not None and existing.replace("\r\n", "\n") == text:
        print("unchanged")
        return 0
    rr._atomic_write(path, text, "\n")
    print("written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
