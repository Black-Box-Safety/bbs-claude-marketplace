#!/usr/bin/env python3
"""Refresh the CA State Quote Desk's folder datasets and its "Accounts due for a touch" list.

The Quote Desk (a Claude Dashboard artifact) reads three folder datasets, rfqs.json,
rfq_lines.json and scan_report.rows.json, which the desktop scanner last built on
2026-11-02. A cloud routine cannot walk a synced folder, so this script works from what
the SharePoint connector can hand it: the previous datasets, and a scratch mirror of only
the deal folders whose RFQ.md changed since the last run. Every other row is carried
forward as it was. It also builds touch_list.json from Business Central invoice history.
It reads files and writes files; it calls no connector and writes nothing to SharePoint.

  folders --previous DIR --mirror DIR --out DIR [--now ISO]
      DIR --previous holds rfqs.json, rfq_lines.json, scan_report.rows.json as the page
      has them. --mirror is laid out like "All RFQ's by Agency": one folder per changed
      deal, at its path relative to the tree, holding its RFQ.md. Writes the three files
      to --out. A deal whose RFQ.md fails to parse keeps its previous row, and the failure
      is listed in the scan report; nothing is dropped.

  touch --invoices FILE --book FILE --out DIR [--quotes FILE] [--today YYYY-MM-DD]
      FILE --invoices is a JSON list of BC salesInvoices rows (number, postingDate,
      customerNumber, customerName, salesperson, shortcutDimension1Code,
      shortcutDimension2Code, totalAmountExcludingTax). --book is references/ca-book.json.
      --quotes, BC salesQuotes rows, holds back a customer who was quoted inside their
      usual gap. Writes touch_list.json: one row per in-book customer with three or more
      invoices in the last 365 days whose days since the last invoice reached their usual
      gap (the median gap between invoice dates). Customers the book cannot place are
      listed in touch_report.json, never guessed in or out.

Stage, sent and outcome come only from RFQ.md (stage_source "RFQ.md"); this script never
infers one. Emails, phone numbers and Grainger account numbers are removed from every
text it copies, as the page's own description promises. Stdlib only.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import statistics
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import quote_log  # noqa: E402
import rfq_record as rr  # noqa: E402

ROOT = "All RFQ's by Agency"
NOT_QUOTED = ("no bid", "parked")
_EMAIL = re.compile(r"[\w.+'-]+@[\w-]+(\.[\w-]+)+")
_PHONE = re.compile(r"\(?\b\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}\b")
_ACCOUNT = re.compile(r"\b0?88\d{7}\b")


def scrub(text):
    if not isinstance(text, str):
        return text
    return _ACCOUNT.sub("[account removed]", _PHONE.sub("[phone removed]", _EMAIL.sub("[email removed]", text)))


def display_path(folder):
    """The folder path with the buying account number taken off each segment, as the page shows it."""
    return "/".join(re.sub(r"\s*-?\s*0?88\d{7}\s*$", "", seg) for seg in folder.split("/"))


def _load(path, default):
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _dump(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=1, ensure_ascii=False, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


def _rows(data):
    return data["rows"] if isinstance(data, dict) and "rows" in data else data


# ---- folders ---------------------------------------------------------------

def mirror_deals(mirror):
    """Folder paths (relative, "/"-joined) under the mirror that hold an RFQ.md."""
    out = []
    for d, _dirs, files in os.walk(mirror):
        if "RFQ.md" in files:
            rel = os.path.relpath(d, mirror).replace(os.sep, "/")
            if rel != "." and not any(p.startswith((".", "_")) or p == "Claude outputs" for p in rel.split("/")):
                out.append(rel)
    return sorted(out)


def _num(text):
    try:
        return float((text or "").replace(",", "").strip())
    except ValueError:
        return None


def _date_only(text):
    return rr.parse_date((text or "").split(" via ")[0]) if text else None


def _header(rec, key):
    v = (rec.header.get(key) or "").strip()
    return None if not v or v.lower() in ("none", "n/a") or v.startswith("[") else scrub(v)


def _quote_value(rec):
    qty = {l.num: _num(l.qty) for l in rec.lines}
    rows = [p for p in rec.pricing if p.line_stage not in NOT_QUOTED]
    if not rows or any(p.sell is None or qty.get(p.num) is None for p in rows):
        return None
    return round(sum(p.sell * qty[p.num] for p in rows), 2)


def _place(parts):
    """(agency, institution, buyer, flag) for a new deal from its path alone. The tree is not
    regular (a record can sit in a buyer folder, or a facility folder can stand in for the
    buyer), so a deal folder with no date in its name is not placed below the agency."""
    parts = [p for p in parts if p != "RFQ's"]
    if len(parts) < 3 or quote_log.folder_date(parts[-1]) is None:
        return parts[0], None, None, "buyer not placed: the record's folder has no date in its name"
    return parts[0], (parts[1] if len(parts) > 3 else None), parts[-2], None


def deal_row(folder, rec, prev, reps, today):
    """One rfqs.json row from a parsed RFQ.md. Where the deal already had a row, its place in
    the tree, rep, evidence and id are kept; only what the record says is replaced."""
    shown = display_path(folder)
    parts = shown.split("/")
    st = rr.to_state(rec, shown)
    value = _quote_value(rec)
    prev = prev or {}
    agency, institution, buyer, place_flag = _place(parts)
    row = dict(prev)
    flags = [scrub(f) for f in st["flags"] if f.lower() != "none"]
    if not prev and place_flag:
        flags.append(place_flag)
    row.update({
        "deal_id": prev.get("deal_id") or "%s#%s" % (shown, hashlib.sha1(shown.encode("utf-8")).hexdigest()[:8]),
        "folder": shown,
        "agency": prev.get("agency") or agency,
        "institution": prev.get("institution") if prev else institution,
        "buyer": prev.get("buyer") or buyer,
        "rep": prev.get("rep") or _header(rec, "Rep") or reps.get("/".join(parts[:-1])) or reps.get(parts[0]),
        "grainger_account": None,
        "bc_customer": _header(rec, "BC customer"),
        "crm_rfq": _header(rec, "CRM RFQ"),
        "bc_quote": _header(rec, "BC quote"),
        "pc_quote": _header(rec, "PC quote"),
        "vehicle": _header(rec, "Vehicle"),
        "vehicle_kind": st["vehicle_kind"],
        "pricing_rule": _header(rec, "Pricing rule"),
        "received": _date_only(rec.header.get("Received")),
        "due": _date_only(rec.header.get("Due")),
        "stage": st["stage"],
        "stage_date": st["stage_date"],
        "stage_source": "RFQ.md",
        "status": st["status"],
        "applicable_stages": st["applicable_stages"],
        "lines_total": st["lines_total"],
        "lines_priced": st["lines_priced"],
        "lines_open": st["lines_open"],
        "quote_value": value,
        "quote_value_source": "RFQ.md Pricing" if value is not None else None,
        "flags": flags,
        "updated": today,
    })
    row.setdefault("evidence", [])
    row.setdefault("deal_date", None)
    for s in row["status"]:
        s["evidence"] = scrub(s["evidence"])
    return row


def line_rows(deal_id, rec):
    lines = {l.num: l for l in rec.lines}
    out = []
    if rec.pricing:
        for p in rec.pricing:
            l = lines.get(p.num)
            out.append({"deal_id": deal_id, "ln": p.num, "description": scrub(l.description) if l else "",
                        "qty": l.qty if l else "", "uom": l.uom if l else "", "lane": l.lane if l else "",
                        "vendor": p.vendor, "vendor_ref": scrub(p.vendor_ref), "cost": p.cost, "sell": p.sell,
                        "strategy": p.strategy, "lead": p.lead, "line_stage": p.line_stage,
                        "evidence": scrub(p.evidence), "source": "RFQ.md Pricing"})
    else:
        for l in rec.lines:
            out.append({"deal_id": deal_id, "ln": l.num, "description": scrub(l.description), "qty": l.qty,
                        "uom": l.uom, "lane": l.lane, "vendor": "", "vendor_ref": "", "cost": None, "sell": None,
                        "strategy": "", "lead": "", "line_stage": "", "evidence": "", "source": "RFQ.md Lines"})
    return out


def _counts(rows, key):
    out = {}
    for r in rows:
        k = r.get(key) or "none"
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))


def refresh_folders(previous, mirror, now):
    """(rfqs, lines, report) after folding the mirror's records into the previous datasets."""
    rfqs = list(_rows(_load(os.path.join(previous, "rfqs.json"), [])))
    lines = list(_rows(_load(os.path.join(previous, "rfq_lines.json"), [])))
    old_report = (_rows(_load(os.path.join(previous, "scan_report.rows.json"), [{}])) or [{}])[0]
    today = now[:10]
    by_folder = {r.get("folder"): i for i, r in enumerate(rfqs)}
    # The rep for a new deal: whoever the buyer's other deals belong to, else the agency's, when
    # the agency has only one. Never a guess between two.
    reps, by_agency = {}, {}
    for r in rfqs:
        if r.get("folder") and r.get("rep"):
            reps.setdefault(r["folder"].rsplit("/", 1)[0], r["rep"])
            by_agency.setdefault(r["folder"].split("/")[0], set()).add(r["rep"])
    reps.update({a: next(iter(v)) for a, v in by_agency.items() if len(v) == 1})
    refreshed, added, failures = [], [], []
    for folder in mirror_deals(mirror):
        path = os.path.join(mirror, *folder.split("/"), "RFQ.md")
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        if rr.is_v1(text):
            failures.append({"path": folder, "reason": "v1 record; run rfq_record.py migrate"})
            continue
        try:
            rec = rr.parse(text)
        except rr.RecordError as e:
            failures.append({"path": folder, "reason": "does not parse: %s" % e.problems[0]})
            continue
        probs = rr.validate(rec)
        if probs:
            failures.append({"path": folder, "reason": "does not validate: %s" % probs[0]})
            continue
        i = by_folder.get(display_path(folder))
        row = deal_row(folder, rec, rfqs[i] if i is not None else None, reps, today)
        if row.get("deal_date") is None:
            d = quote_log.folder_date(folder.rsplit("/", 1)[-1])
            row["deal_date"] = d.isoformat() if d else row.get("received")
        if i is None:
            rfqs.append(row)
            by_folder[row["folder"]] = len(rfqs) - 1
            added.append(row["folder"])
        else:
            rfqs[i] = row
            refreshed.append(row["folder"])
        lines = [l for l in lines if l.get("deal_id") != row["deal_id"]] + line_rows(row["deal_id"], rec)
    rfqs.sort(key=lambda r: (r.get("deal_date") or "", r.get("folder") or ""), reverse=True)
    report = dict(old_report)
    report.update({
        "generated_at": now,
        "deals_in_scope": len(rfqs),
        "lines_total": len(lines),
        "by_stage_source": _counts(rfqs, "stage_source"),
        "by_rep": _counts(rfqs, "rep"),
        "by_agency": _counts(rfqs, "agency"),
        "refresh": {
            "via": "quote_desk_refresh.py folders (SharePoint connector mirror)",
            "previous_scan": old_report.get("generated_at"),
            "refreshed": refreshed,
            "added": added,
            "failures": failures,
            "note": "Rows not named here are carried forward from the previous scan unchanged.",
        },
    })
    return rfqs, lines, report


# ---- touch list ------------------------------------------------------------

def _day(text):
    s = rr.parse_date(text or "")
    return dt.date.fromisoformat(s) if s else None


def classify(cust_rows, book):
    """'in', 'out' or 'ask: <why>' for one customer's invoices."""
    num = cust_rows[0].get("customerNumber")
    if num in book.get("customers_in", {}):
        return "in"
    if num in book.get("customers_out", {}):
        return "out"
    groups = {(r.get("shortcutDimension2Code") or "").strip() for r in cust_rows}
    contracts = {(r.get("shortcutDimension1Code") or "").strip() for r in cust_rows}
    if groups & set(book["group_out"]):
        return "out"
    if contracts and contracts <= set(book["contract_out"]):
        return "out"
    unknown = groups - set(book["group_in"])
    if unknown:
        return "ask: customer group %s is not ruled in or out" % "/".join(sorted(g or "(blank)" for g in unknown))
    return "in"


def build_touch(invoices, book, quotes, today):
    since = today - dt.timedelta(days=365)
    reps = book["salespeople"]
    by_cust = {}
    for r in invoices:
        d = _day(r.get("postingDate") or r.get("invoiceDate"))
        if d is None or d < since or d > today or r.get("salesperson") not in reps:
            continue
        r = dict(r, _d=d)
        by_cust.setdefault(r.get("customerNumber"), []).append(r)
    last_quote = {}
    for q in quotes or []:
        d = _day(q.get("documentDate"))
        if d and (q.get("customerNumber") not in last_quote or d > last_quote[q["customerNumber"]][0]):
            last_quote[q["customerNumber"]] = (d, q.get("number"))
    rows, ask, held = [], [], []
    for num, rs in sorted(by_cust.items(), key=lambda kv: kv[0] or ""):
        rs.sort(key=lambda r: r["_d"])
        verdict = classify(rs, book)
        name = rs[-1].get("customerName")
        if verdict == "out":
            continue
        if verdict != "in":
            ask.append({"customer": num, "name": name, "why": verdict[5:], "invoices_12m": len(rs)})
            continue
        days = sorted({r["_d"] for r in rs})
        if len(days) < 3:
            continue
        gap = statistics.median((b - a).days for a, b in zip(days, days[1:]))
        since_last = (today - days[-1]).days
        if since_last < gap:
            continue
        q = last_quote.get(num)
        if q and (today - q[0]).days < gap:
            held.append({"customer": num, "name": name, "quote": q[1], "quote_date": q[0].isoformat()})
            continue
        last = rs[-1]
        rows.append({
            "customer": num, "name": name, "rep": reps.get(last.get("salesperson")),
            "last_invoice": days[-1].isoformat(), "last_invoice_no": last.get("number"),
            "invoices_12m": len(rs), "usual_gap_days": int(round(gap)), "days_since": since_last,
            "spend_12m": round(sum(r.get("totalAmountExcludingTax") or 0 for r in rs), 2),
            "contract_not_set": sum(1 for r in rs if not (r.get("shortcutDimension1Code") or "").strip()),
            "status": "due" if since_last < 3 * gap else "lapsed",
        })
    rows.sort(key=lambda r: (r["status"] != "due", -r["spend_12m"]))
    report = {"generated_at": today.isoformat(), "window_from": since.isoformat(), "customers_due": len(rows),
              "needs_a_book_call": ask, "held_for_open_quote": held,
              "rule": "In-book customer, 3+ invoice dates in 365 days, days since the last invoice at or past "
                      "the median gap between them; 'lapsed' once past three gaps. Book: references/ca-book.json."}
    return rows, report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("folders")
    f.add_argument("--previous", required=True)
    f.add_argument("--mirror", required=True)
    f.add_argument("--out", required=True)
    f.add_argument("--now")
    t = sub.add_parser("touch")
    t.add_argument("--invoices", required=True)
    t.add_argument("--book", required=True)
    t.add_argument("--quotes")
    t.add_argument("--out", required=True)
    t.add_argument("--today")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    if a.cmd == "folders":
        for d in (a.previous, a.mirror):
            if not os.path.isdir(d):
                print("refused: not a folder: %s" % d, file=sys.stderr)
                return 2
        now = a.now or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rfqs, lines, report = refresh_folders(a.previous, a.mirror, now)
        _dump(os.path.join(a.out, "rfqs.json"), rfqs)
        _dump(os.path.join(a.out, "rfq_lines.json"), lines)
        _dump(os.path.join(a.out, "scan_report.rows.json"), {"rows": [report]})
        r = report["refresh"]
        print("deals %d (refreshed %d, added %d, failed %d), lines %d"
              % (len(rfqs), len(r["refreshed"]), len(r["added"]), len(r["failures"]), len(lines)))
        return 0
    today = _day(a.today) if a.today else dt.date.today()
    rows, report = build_touch(_rows(_load(a.invoices, [])), _load(a.book, None),
                               _rows(_load(a.quotes, [])) if a.quotes else [], today)
    _dump(os.path.join(a.out, "touch_list.json"), rows)
    _dump(os.path.join(a.out, "touch_report.json"), report)
    print("due %d, needs a book call %d, held for an open quote %d"
          % (len(rows), len(report["needs_a_book_call"]), len(report["held_for_open_quote"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
