#!/usr/bin/env python3
"""Quote-desk buyer context, two events:

  SessionStart  cwd inside the desk tree: put that buyer's newest quote-log rows and open FLAGS
                entries in front of Claude before the first prompt. Separately, on any SessionStart
                whose cwd exists, whether or not it is inside a desk tree, if the desk registry
                could not be read (not found, unreadable, invalid JSON, schema error), one final
                line says so and that only the built-in California desk is active. This is the only
                hook that reports a broken registry; the others silently use the California desk.
  PostToolUse   first Write/Edit inside a dated deal folder (<Agency>/<Buyer>/<Item M.D.YY>/ or
                <Agency>/<Institution>/<Buyer>/<Item M.D.YY>/): the same rows and flags, the
                buyer's CLAUDE.md / quote-log.md / FLAGS.md named as the files to keep current,
                and the buyer's quote-log rows older than 30 days with no final outcome listed
                for close-out. Once per buyer per session (temp-dir marker keyed on session_id).
                Also, on the first Read, Write or Edit under a buyer's folder, that buyer's
                LEARNED.md chain from desk-memory.py's first_touch(), in this same process so a tool
                call never starts a second interpreter. desk-memory.py is loaded only when the
                path is inside the tree.

The Python half of desk-context.ps1: same output on every input, proven by
hooks/tests/parity.py. Change both or neither (invariant 3).

SessionStart prints plain text; PostToolUse prints hookSpecificOutput JSON. Silent when the folder
shape is unclear or nothing relevant is found. Always exits 0, never writes to stderr. Stdlib only.
BBS_TODAY=YYYY-MM-DD pins "today" for the tests.
"""
import datetime
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import desks as desk_registry  # noqa: E402  (path set just above)

BUYER_FILES = ("CLAUDE.md", "quote-log.md", "FLAGS.md")
# Absolute paths, because a rep session's Bash has no CLAUDE_PLUGIN_ROOT to resolve them from.
_SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
QUOTE_LOG_PY = os.path.join(_SCRIPTS, "quote_log.py")
RFQ_RECORD_PY = os.path.join(_SCRIPTS, "rfq_record.py")
STALE_DAYS = 30
DEAL_START = re.compile(r"^\s*[0-9]{1,2}\.[0-9]{1,2}\.(?:[0-9]{2}|[0-9]{4})(?![0-9])")
DEAL_END = re.compile(r"[ _-][0-9]{1,2}\.[0-9]{1,2}\.(?:[0-9]{2}|[0-9]{4})\s*$")
DEAL_ISO = re.compile(r"[ _-][0-9]{4}-[0-9]{2}-[0-9]{2}\s*$")
ISO = re.compile(r"^([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})$")
MDY = re.compile(r"^([0-9]{1,2})[./]([0-9]{1,2})[./]([0-9]{2}|[0-9]{4})$")
DATE_TOKEN = re.compile(r"(?<![0-9])([0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{1,2}\.[0-9]{1,2}\.(?:[0-9]{2}|[0-9]{4}))(?![0-9])")
SEPARATOR = re.compile(r"^\|[\s:|-]+$")
# The final outcomes, in the order of rfq_record.OUTCOMES (scripts/rfq_record.py), which is the one
# source; hooks/tests/parity.py fails if this list or the PowerShell twin drifts from it.
FINAL_OUTCOMES = ("won", "lost", "no answer", "no bid", "cancelled")
FINAL = re.compile(r"^(" + "|".join(FINAL_OUTCOMES) + r")\b", re.I)
CLOSED = re.compile(r"^(closed|resolved)\b", re.I)
BULLET = re.compile(r"^\s*[-*]\s+(.*)$")
BULLET_DONE = re.compile(r"^(\[x\]|~~|closed\b|resolved\b)", re.I)
LEAD_MARKUP = re.compile(r"^[`*_ ]+")


def split_lines(text):
    # Lines without their newlines; a final newline does not add an empty line.
    parts = re.split(r"\r\n|\n|\r", text)
    if parts and parts[-1] == "":
        parts.pop()
    return parts


def read_text(path):
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8-sig", "replace")


def read_lines(path):
    return split_lines(read_text(path))


def cells(line):
    t = line.strip()
    if not t.startswith("|"):
        return None
    t = t[1:]
    if t.endswith("|"):
        t = t[:-1]
    return [c.strip() for c in t.split("|")]


def parse_date(s):
    """(y, m, d) from ISO or M.D.YY / M/D/YYYY, or None."""
    m = ISO.match(s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = MDY.match(s)
        if not m:
            return None
        mo, d, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if len(m.group(3)) == 2:
            y += 2000
    try:
        datetime.date(y, mo, d)
    except ValueError:
        return None
    return (y, mo, d)


def date_key(t):
    return t[0] * 10000 + t[1] * 100 + t[2]


def today():
    raw = os.environ.get("BBS_TODAY", "")
    t = parse_date(raw) if raw else None
    return datetime.date(*t) if t else datetime.date.today()


def log_rows(lines):
    """(header line or None, rows). A row: idx, line, cells, key (0 when the date will not parse)."""
    header = None
    rows = []
    hist = False
    for i, l in enumerate(lines):
        if l.strip() == "## History":
            hist = True
            continue
        c = cells(l)
        if c is None or SEPARATOR.match(l.strip()) or not c[0]:
            continue
        if c[0].lower() == "date":
            if header is None:
                header = l
            continue
        d = parse_date(c[0])
        rows.append({"idx": i, "line": l, "cells": c, "d": d, "key": date_key(d) if d else 0, "hist": hist})
    return header, rows


def recent_rows(rows, n):
    # Newest first; ties keep file order.
    return sorted(rows, key=lambda r: r["key"] * 1000000 + (999999 - r["idx"]), reverse=True)[:n]


def stale_rows(rows):
    """Rows older than STALE_DAYS with no final outcome and no FLAG already written, oldest first."""
    out = []
    now = today()
    # A hand row under ## History whose Quote # is also in the rebuilt table is that deal's old
    # copy: its outcome is recorded in the RFQ.md, so it is not listed twice.
    rebuilt = {r["cells"][2] for r in rows if not r["hist"] and len(r["cells"]) > 2}
    for r in rows:
        if r["d"] is None or (now - datetime.date(*r["d"])).days <= STALE_DAYS:
            continue
        if r["hist"] and len(r["cells"]) > 2 and r["cells"][2] not in ("", "—", "-") and r["cells"][2] in rebuilt:
            continue
        c = r["cells"]
        outcome = LEAD_MARKUP.sub("", c[5]) if len(c) > 5 else ""
        if FINAL.match(outcome) or "[flag" in outcome.lower():
            continue
        out.append(r)
    return sorted(out, key=lambda r: r["key"] * 1000000 + r["idx"])


def flag_entries(lines, n):
    """Newest n open FLAGS entries: dated table rows and bullets, closed ones dropped."""
    ents = []
    for i, l in enumerate(lines):
        c = cells(l)
        if c is not None:
            if SEPARATOR.match(l.strip()) or not c[0]:
                continue
            d = parse_date(c[0])
            if d is None or CLOSED.match(c[-1]):
                continue
        else:
            m = BULLET.match(l)
            if not m or BULLET_DONE.match(m.group(1)):
                continue
            t = DATE_TOKEN.search(m.group(1))
            d = parse_date(t.group(1)) if t else None
        ents.append((( date_key(d) if d else 0) * 1000000 + i, l))
    ents.sort(key=lambda e: e[0], reverse=True)
    return [e[1] for e in ents[:n]]


def precedent_block(path):
    header, rows = log_rows(read_lines(path))
    pick = recent_rows(rows, 12)
    out = [f"PRECEDENT -- {path} (newest first; cite these before pricing):"]
    if header is not None and pick:
        out.append(header)
    out.extend(r["line"] for r in pick)
    return out


def flags_block(path):
    ents = flag_entries(read_lines(path), 5)
    if not ents:
        return []
    return [f"OPEN FLAGS -- {path} (latest; do not repeat these mistakes):"] + ents


def session_start(d, desks):
    if desk_registry.find(d, desks) is None:
        return []
    out = []
    for _ in range(5):
        if not d:
            break
        ql = os.path.join(d, "quote-log.md")
        fl = os.path.join(d, "FLAGS.md")
        if os.path.exists(ql):
            out.extend(precedent_block(ql))
        if os.path.exists(fl):
            out.extend(flags_block(fl))
        if out:
            break
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return out


def registry_error_line(err):
    """The one line SessionStart adds when the desk registry could not be read. The two loaders word
    their messages differently (parser text, schema detail), so only "<file> <kind>" is kept, with
    kind one of: not found, unreadable, invalid JSON, schema error."""
    reason = err
    tail = "; using built-in fallback"
    if reason.endswith(tail):
        reason = reason[:-len(tail)]
    reason = re.sub(r"(?s)^(.*? (?:not found|unreadable|invalid JSON|schema error)).*$", r"\1", reason)
    return f"bbs-sales: the desk registry could not be read ({reason}); only the built-in California desk is active."


def locate(path, desks):
    """(buyer_dir, buyer_rel, deal_name) when path is a file inside a dated deal folder, else None."""
    end = -1
    desk = None
    for m in desk_registry.find_all(path, desks):
        a, b = m.start, m.end
        if (a == 0 or path[a - 1] in "/\\") and b < len(path) and path[b] in "/\\":
            end = b
            desk = m.desk
            break
    if end < 0:
        return None
    lo, hi = desk["deal_depth"]
    sep = path[end]
    comps = [c for c in re.split(r"[\\/]+", path[end + 1:]) if c != ""]
    if len(comps) < lo + 2 or any(c.startswith(".") for c in comps):
        return None
    j = -1
    for k, c in enumerate(comps[:-1]):
        if DEAL_START.search(c) or DEAL_END.search(c) or DEAL_ISO.search(c):
            j = k
            break
    if j < lo or j > hi:
        return None             # no dated deal folder, deal at agency level, or too deep to be sure
    buyer_dir = path[:end] + sep + sep.join(comps[:j])
    if not os.path.isdir(buyer_dir):
        return None
    if not any(os.path.isfile(os.path.join(buyer_dir, f)) for f in BUYER_FILES):
        # An institution folder (buyers one level down) is not the buyer.
        try:
            for e in sorted(os.listdir(buyer_dir)):
                sub = os.path.join(buyer_dir, e)
                if os.path.isdir(sub) and any(os.path.isfile(os.path.join(sub, f)) for f in ("CLAUDE.md", "quote-log.md")):
                    return None
        except OSError:
            return None
    return buyer_dir, "/".join(comps[:j]), comps[j]


def safe(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s)


def closeout_text():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "desk-context", "outcome-closeout.md")
    text = "\n".join(split_lines(read_text(path)))
    return text.replace("{RFQ_RECORD}", RFQ_RECORD_PY).replace("{QUOTE_LOG}", QUOTE_LOG_PY)


def first_write(h, desks):
    ti = h.get("tool_input")
    p = ti.get("file_path") if isinstance(ti, dict) else None
    if not isinstance(p, str) or not p.strip():
        return None
    loc = locate(p, desks)
    if not loc:
        return None
    buyer_dir, rel, deal = loc

    sid = h.get("session_id")
    marker = None
    if isinstance(sid, str) and sid.strip():
        marker = os.path.join(tempfile.gettempdir(), "bbs-desk-buyer", safe(sid) + "--" + safe(rel))
        if os.path.exists(marker):
            return None

    out = [f"BUYER DESK -- first write in {deal} for {rel} (once per session). Keep this buyer's files current in {buyer_dir}:",
           "  CLAUDE.md -- how they buy, what we learned (add a line only when something surprised you)",
           f"  quote-log.md -- rebuilt from each deal's RFQ.md by {QUOTE_LOG_PY}; record outcomes in RFQ.md with {RFQ_RECORD_PY}",
           "  FLAGS.md -- one entry for anything that went wrong, caught before send or not"]
    missing = [f for f in BUYER_FILES if not os.path.isfile(os.path.join(buyer_dir, f))]
    if "quote-log.md" in missing:
        missing.remove("quote-log.md")
        out.append(f'MISSING: quote-log.md -- build it, never by hand: python3 "{QUOTE_LOG_PY}" build "{buyer_dir}" --write')
    if missing:
        out.append("MISSING: " + ", ".join(missing) + " -- create from the ca-rfq-intake skill's references/buyer-context-template.md "
                   "(FLAGS.md: bbs-foundations, bbs-claude-md-forge/references/flags-template.md).")
    ql = os.path.join(buyer_dir, "quote-log.md")
    fl = os.path.join(buyer_dir, "FLAGS.md")
    if os.path.isfile(ql):
        out.extend(precedent_block(ql))
        _, rows = log_rows(read_lines(ql))
        stale = stale_rows(rows)
        if stale:
            out.append(f"OUTCOMES TO CLOSE -- {len(stale)} quote-log rows older than {STALE_DAYS} days have no final outcome ({' / '.join(FINAL_OUTCOMES)}):")
            out.extend(r["line"] for r in stale[:10])
            if len(stale) > 10:
                out.append(f"(+{len(stale) - 10} more)")
            out.append(closeout_text())
    if os.path.isfile(fl):
        out.extend(flags_block(fl))

    if marker:
        try:
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            open(marker, "w").close()
        except OSError:
            pass                # no marker: the reminder repeats, it never blocks
    return out


def memory_first_touch(h, desks):
    """desk-memory.py's first_touch(h, desks), loaded only for a path inside a desk's tree."""
    ti = h.get("tool_input")
    p = ti.get("file_path") if isinstance(ti, dict) else None
    if not isinstance(p, str) or desk_registry.find(p, desks) is None:
        return []
    import importlib.util
    sys.dont_write_bytecode = True      # desk-memory.py is loaded by path and writes no .pyc (the top-level `import desks` can still write scripts/__pycache__)
    spec = importlib.util.spec_from_file_location(
        "bbs_desk_memory", os.path.join(os.path.dirname(os.path.abspath(__file__)), "desk-memory.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.first_touch(h, desks)


def emit(text):
    sys.stdout.flush()
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.buffer.flush()


def main():
    raw = sys.stdin.buffer.read().decode("utf-8-sig", "replace")
    if not raw.strip():
        return
    try:
        h = json.loads(raw)
    except ValueError:
        return
    if not isinstance(h, dict):
        return
    # Loaded once. Only SessionStart below reports a registry error; load() hands back the
    # built-in California desk on any problem, so every other event just works.
    desks, desks_err = desk_registry.load()

    if h.get("hook_event_name") == "PostToolUse":
        # The matcher includes Read for desk memory; the buyer-desk reminder is about writes only.
        out = [] if h.get("tool_name") == "Read" else (first_write(h, desks) or [])
        out += memory_first_touch(h, desks)
        if out:
            ctx = "\n".join(out)
            emit('{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":%s}}'
                 % json.dumps(ctx, ensure_ascii=True))
        return

    d = str(h.get("cwd") or "")
    if not d or not os.path.exists(d):
        return
    out = session_start(d, desks)
    if desks_err:
        out.append(registry_error_line(desks_err))
    if out:
        emit("\n".join(out) + "\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:  # noqa: BLE001 -- fail open, silently
        pass
    sys.exit(0)
