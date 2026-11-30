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

  check-new  --name TEXT --siblings FILE|-
      Compare a folder name Claude is about to create with the folders already in its parent.
      FILE is JSON: a list of names, or of {"name", "type"} objects as the connector lists them
      (files and dot-folders are ignored, as the guard ignores them). Prints JSON:
        {"verdict": "exists" | "near-duplicate" | "new", "match": <existing name or null>,
         "also": [<other near-duplicate siblings>]}
      Exit 0 for "exists" and "new", 3 for "near-duplicate" (stop and ask the rep). An "exists"
      with a non-empty "also" is a known twin pair: pick the live one from agency-tree.md.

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


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HOOKS, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


guard = _load("bbs_guard_tree", "guard-tree.py")
context = _load("bbs_desk_context", "desk-context.py")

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


def check_new(name, siblings):
    exact = [s for s in siblings if s.casefold() == name.casefold()]
    near = [s for s in siblings if s not in exact and guard.is_near_duplicate(name, s)]
    if exact:
        # Reuse it, but name any twin beside it ("CalTrans" and "Cal Trans (ALL)"): which one is
        # live is agency-tree.md's to say, not a guess made here.
        return {"verdict": "exists", "match": exact[0], "also": near}
    if near:
        return {"verdict": "near-duplicate", "match": near[0], "also": near[1:]}
    return {"verdict": "new", "match": None, "also": []}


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
    a = ap.parse_args(argv)
    try:
        if a.cmd == "deal-name":
            print(deal_name(a.date, a.item, a.solicitation))
            return 0
        text = sys.stdin.read() if a.siblings == "-" else open(a.siblings, encoding="utf-8").read()
        try:
            raw = json.loads(text)
        except ValueError as e:
            raise Refused("siblings is not JSON: %s" % e)
        if not isinstance(raw, list):
            raise Refused("siblings must be a JSON list")
        res = check_new(a.name, _names(raw))
        print(json.dumps(res))
        return 3 if res["verdict"] == "near-duplicate" else 0
    except Refused as e:
        print("refused: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
