#!/usr/bin/env python3
"""Path checks for California state intake that do not need the folder on disk.

The guard hooks protect the State of CA Agencies tree only when Claude writes to a synced
folder. Through the SharePoint connector no hook fires, so intake runs these checks itself on
the folder listing the connector returned. Same rules, same code: the near-duplicate test is
imported from hooks/guard-tree.py and the deal-folder date test from hooks/desk-context.py,
never restated here (invariant 2).

  deal-name  --date YYYY-MM-DD --item TEXT [--solicitation TEXT]
      Print the deal folder name, date first: "11.30.26 - safety cans - 6000139900".
      Refuses an item or solicitation that would make a name SharePoint rejects or the desk
      hooks cannot read as a dated deal folder.

  check-new  --name TEXT --siblings FILE|- [--level folder|deal] [--all-pages]
      Compare a folder name Claude is about to create with the folders already in its parent.
      FILE is JSON: a list of names, or of {"name", "type"} objects as the connector lists them
      (files and dot-folders are ignored, as the guard ignores them). Prints JSON:
        {"verdict": "exists" | "near-duplicate" | "new", "match": <name or null>,
         "also": [<other near-duplicate siblings>]}
      Exit 0 for "exists" and "new", 3 for "near-duplicate" (stop and ask the rep). An "exists"
      with a non-empty "also" is a known twin pair: pick the live one from agency-tree.md.
      --level deal compares exactly only: date-first deal names of one buyer differ by a digit
      or two by design ("12.1.26 - gloves", "12.8.26 - gloves"), so the fuzzy test would stop
      every reorder. Agency, institution and buyer folders (the default) get the fuzzy test.
      The connector lists a folder 200 entries per page; a listing whose length is a multiple
      of 200 is refused unless --all-pages says every page was read.

  set-deal-path  STATE_JSON --rel "<Agency>/[<Institution>/]<Buyer>/<deal folder>"
      Rewrite deal_path in an rfq-state.json compiled from a scratch copy, so every session
      records the same path, starting at "All RFQ's by Agency/", whoever's computer ran it.

Stdlib only.
"""
import argparse
import datetime as dt
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOOKS = os.path.normpath(os.path.join(HERE, "..", "..", "..", "hooks"))
DESK_ROOT = "All RFQ's by Agency"
PAGE = 200

NOT_INSTALLED = ("The bbs-sales plugin is not installed in this session, so the intake checks "
                 "cannot run. File from your synced folder, or ask Parker to install bbs-sales here.")


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HOOKS, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


try:
    guard = _load("bbs_guard_tree", "guard-tree.py")
    context = _load("bbs_desk_context", "desk-context.py")
except (OSError, ImportError, AttributeError, SyntaxError):
    print(NOT_INSTALLED, file=sys.stderr)
    sys.exit(4)

# Characters SharePoint and OneDrive refuse in a file or folder name.
BAD_CHARS = re.compile(r'["*:<>?/\\|]')


class Refused(Exception):
    pass


def deal_name(date, item, solicitation=None):
    try:
        d = dt.date.fromisoformat(date)
    except ValueError:
        raise Refused("--date must be YYYY-MM-DD, the day the request arrived: %r" % date)
    parts = [f"{d.month}.{d.day}.{d.year % 100:02d}"]
    for label, value in (("item", item), ("solicitation", solicitation)):
        if value is None:
            continue
        v = re.sub(r"\s+", " ", value).strip(" .-")
        if not v:
            if label == "item":
                raise Refused("--item is empty")
            continue
        if BAD_CHARS.search(v):
            raise Refused(f"--{label} holds a character SharePoint refuses in a folder name "
                          f'(" * : < > ? / \\ |): {value!r}')
        parts.append(v.lower() if label == "item" else v)
    name = " - ".join(parts)
    if len(name) > 120:
        raise Refused("deal folder name is over 120 characters; shorten --item: %r" % name)
    if not context.DEAL_START.search(name):
        raise Refused("internal: %r would not read as a dated deal folder" % name)
    return name


def _names(raw):
    out = []
    for e in raw:
        if isinstance(e, str):
            n, kind = e, "folder"
        elif isinstance(e, dict) and isinstance(e.get("name"), str):
            n, kind = e["name"], str(e.get("type", "folder")).lower()
        else:
            raise Refused("siblings must be a JSON list of names or of {name, type} objects")
        if kind == "folder" and not n.startswith("."):
            out.append(n)
    return out


def check_new(name, siblings, level="folder"):
    exact = [s for s in siblings if s.casefold() == name.casefold()]
    if level == "deal":
        return {"verdict": "exists" if exact else "new", "match": exact[0] if exact else None,
                "also": []}
    near = [s for s in siblings if s not in exact and guard.is_near_duplicate(name, s)]
    if exact:
        # Reuse it, but name any twin beside it ("CalTrans" and "Cal Trans (ALL)"): which one is
        # live is agency-tree.md's to say, not a guess made here.
        return {"verdict": "exists", "match": exact[0], "also": near}
    if near:
        return {"verdict": "near-duplicate", "match": near[0], "also": near[1:]}
    return {"verdict": "new", "match": None, "also": []}


def set_deal_path(state_path, rel):
    parts = [p for p in re.split(r"[\\/]+", rel.strip()) if p]
    if parts and parts[0].casefold() == DESK_ROOT.casefold():
        parts = parts[1:]
    if len(parts) < 2 or any(p in (".", "..") for p in parts):
        raise Refused("--rel must name at least <Agency>/<deal folder> below %s: %r" % (DESK_ROOT, rel))
    try:
        with open(state_path, encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError) as e:
        raise Refused("cannot read %s: %s" % (state_path, e))
    if not isinstance(state, dict) or "deal_path" not in state:
        raise Refused("%s is not an rfq-state.json (no deal_path)" % state_path)
    state["deal_path"] = "/".join([DESK_ROOT] + parts)
    text = json.dumps(state, indent=1, ensure_ascii=False, sort_keys=True) + "\n"
    with open(state_path, "w", encoding="utf-8") as f:
        f.write(text)
    return state["deal_path"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("deal-name")
    sp.add_argument("--date", required=True)
    sp.add_argument("--item", required=True)
    sp.add_argument("--solicitation")
    sp = sub.add_parser("check-new")
    sp.add_argument("--name", required=True)
    sp.add_argument("--siblings", required=True, help="JSON file, or - for stdin")
    sp.add_argument("--level", choices=("folder", "deal"), default="folder")
    sp.add_argument("--all-pages", action="store_true")
    sp = sub.add_parser("set-deal-path")
    sp.add_argument("state")
    sp.add_argument("--rel", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "deal-name":
            print(deal_name(a.date, a.item, a.solicitation))
            return 0
        if a.cmd == "set-deal-path":
            print(set_deal_path(a.state, a.rel))
            return 0
        text = sys.stdin.read() if a.siblings == "-" else open(a.siblings, encoding="utf-8").read()
        try:
            raw = json.loads(text)
        except ValueError as e:
            raise Refused("siblings is not JSON: %s" % e)
        if not isinstance(raw, list):
            raise Refused("siblings must be a JSON list")
        if raw and len(raw) % PAGE == 0 and not a.all_pages:
            raise Refused("the listing has exactly %d entries, a full connector page: read every "
                          "page of the folder, then pass --all-pages" % len(raw))
        res = check_new(a.name, _names(raw), a.level)
        print(json.dumps(res))
        return 3 if res["verdict"] == "near-duplicate" else 0
    except Refused as e:
        print("refused: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
