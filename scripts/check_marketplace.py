#!/usr/bin/env python3
"""check_marketplace.py — structural invariants for the BBS marketplace.

Written for whoever maintains this repo, human or agent. It checks the things
that fail *silently*: a skill that never loads, a description truncated through
its own guardrail, a cross-reference to a skill or a slash command that no longer
exists, a path that only resolves on one person's machine, a model ID that went
stale.

None of these throw an error at runtime. They just quietly produce a wrong
answer on a bid.

Usage:
    python3 scripts/check_marketplace.py [--json]

Exit 0 = no FAIL. Exit 1 = at least one FAIL. WARN never changes the exit code.

Deliberately stdlib + PyYAML only, so it runs anywhere the repo is cloned.
Model IDs are read from the forge's references/models.json rather than being
copied here — a checker carrying its own copy of a fact is a second source of
truth waiting to drift.
"""
import argparse
import json
import os
import re
import subprocess
import sys

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is required: pip install pyyaml")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGINS = os.path.join(ROOT, "plugins")
MODELS_JSON = os.path.join(PLUGINS, "bbs-foundations", "skills", "bbs-claude-md-forge",
                           "references", "models.json")
FORM_RULES = os.path.join(PLUGINS, "bbs-sales", "references", "ca-form-rules.md")
VENDOR_PROFILE = os.path.join(PLUGINS, "bbs-sales", "references", "vendor_profile.json")

DESC_LIMIT = 1024

# Paths that resolve on one machine or only inside a hosted Claude session.
# ${CLAUDE_PLUGIN_ROOT} and $SKILL_DIR are the portable forms.
NONPORTABLE = [
    (re.compile(r"/mnt/skills/"), "sandbox path; exists only inside a Claude session"),
    (re.compile(r"/Users/[A-Za-z0-9._-]+/"), "absolute path to one person's home directory"),
    (re.compile(r"[Cc]:\\\\?Users\\\\?"), "absolute Windows path to one person's profile"),
    (re.compile(r"~/\.bbs/vendor_profile\.json"), "per-machine copy of the vendor profile; "
     "read ${CLAUDE_PLUGIN_ROOT}/references/vendor_profile.json instead"),
]

# Documentation that records history rather than instructing a skill.
ARCHIVE_DIRS = ("docs/superpowers/", "docs/archive/", "docs/assessments/", "docs/evals/results-")

# Session and cutover records. Their job is to describe defects — naming a bad
# path or a retired skill is the content, not a bug. Exempted from the scans
# that look for those, consistently, rather than by piling special-case words
# into the counter-example regex.
NARRATIVE = ("HANDOFF.md", "docs/SESSION-HANDOFF", "docs/archive/session-handoffs/")


def is_narrative(path):
    r = rel(path)
    return r == "HANDOFF.md" or r.startswith(("docs/SESSION-HANDOFF", "docs/archive/session-handoffs/"))

# A line that names a bad value in order to warn about it is correct content, not
# a defect. Without this the checker flags its own fixes and gets ignored, which
# is worse than having no checker.
#
# Bare "not" used to be in this list and it defeated every scan that calls here:
# "The rep does not need to attach the worksheet" two lines above a stale model
# ID silently exempted the ID. An ordinary negation is not a warning about the
# value beside it. "do not" / "don't" now have to be negating a verb of *use*
# ("do not write", "don't copy"), which is what a real counter-example says.
COUNTER_EXAMPLE = re.compile(
    r"\b(never|no longer|stale|superseded|retired?|deprecated|counter-example|"
    r"earlier revisions?|used to|rather than|instead of|which is how|avoid|became|"
    r"flag it|wrong|replaced?|exists only|exists to prevent|prevent|uninstall|"
    # Vocabulary this repo's own cutover records use to name a dead thing.
    r"merged (?:away|into)|orphans?|contradictions?|contradictory|"
    r"(?:do not|don't|does not|doesn't|cannot|can't)\s+"
    r"(?:use|write|call|follow|ship|copy|cite|reference|point|route|read|run|"
    r"substitute|search|check|guess|apply|resolve|exist|works?)"
    r")\b", re.I)

CONTEXT_LINES = 2
# How far the qualifying phrase may sit from the value it is warning about,
# measured in whitespace-collapsed characters. The ±2-line window on its own
# was too generous: any qualifying word anywhere in a 5-line neighbourhood
# exempted the match. The warning has to be near the thing it warns about.
PROXIMITY = 200


def _collapse(s):
    """Whitespace-collapsed copy of s, plus orig index -> collapsed index."""
    out = []
    pos = [0] * (len(s) + 1)
    prev_space = False
    for i, ch in enumerate(s):
        pos[i] = len(out)
        if ch.isspace():
            if not prev_space:
                out.append(" ")
            prev_space = True
        else:
            out.append(ch)
            prev_space = False
    pos[len(s)] = len(out)
    return "".join(out), pos


def is_counter_example(text, pos):
    """True if the match sits in prose that is warning about the value.

    Looks at a few lines either side with whitespace collapsed, because the
    qualifying phrase routinely wraps ("Earlier revisions of this skill called\n
    a wrapper under /mnt/skills/...") and a line-at-a-time check misses it.
    The phrase must also land within PROXIMITY characters of the match, so a
    qualifier belonging to an unrelated sentence elsewhere in the window does
    not exempt it.
    """
    lines = text.splitlines(keepends=True)
    idx = text[:pos].count("\n")
    lo = max(0, idx - CONTEXT_LINES)
    hi = min(len(lines), idx + CONTEXT_LINES + 1)
    start = sum(len(ln) for ln in lines[:lo])
    window = text[start:start + sum(len(ln) for ln in lines[lo:hi])]
    collapsed, cmap = _collapse(window)
    here = cmap[min(max(pos - start, 0), len(window))]
    for m in COUNTER_EXAMPLE.finditer(collapsed):
        if m.end() <= here:
            dist = here - m.end()
        elif m.start() >= here:
            dist = m.start() - here
        else:
            dist = 0
        if dist <= PROXIMITY:
            return True
    return False


def is_counter_example_in_sentence(text, pos):
    """Stricter form: the qualifying phrase must sit in the same sentence as the match.

    The proximity test above lets "Never guess a price. Then run /<retired>:onboard to
    finish." pass, because "Never" is within 200 characters. For a scan whose whole job
    is to stop a retired name creeping back into an instruction, the warning has to be
    the sentence the name is in. A sentence ends at . ! or ? followed by whitespace or
    the end of the text — the dot inside `skill-bus.json` or `~/.claude/` is not a
    full stop. A heading with no full stop runs into the sentence after it, which is
    the known cost of not parsing markdown.
    """
    return _sentence_matches(text, pos, COUNTER_EXAMPLE)


def _sentence_matches(text, pos, pattern):
    """True if pattern occurs in the sentence holding text[pos]."""
    lines = text.splitlines(keepends=True)
    idx = text[:pos].count("\n")
    lo = max(0, idx - CONTEXT_LINES)
    hi = min(len(lines), idx + CONTEXT_LINES + 1)
    start = sum(len(ln) for ln in lines[:lo])
    window = text[start:start + sum(len(ln) for ln in lines[lo:hi])]
    collapsed, cmap = _collapse(window)
    here = cmap[min(max(pos - start, 0), len(window))]
    bounds = [m.end() for m in SENTENCE_END.finditer(collapsed)]
    s_start = max([b for b in bounds if b <= here], default=0)
    s_end = min([b for b in bounds if b > here], default=len(collapsed))
    return bool(pattern.search(collapsed[s_start:s_end]))


SENTENCE_END = re.compile(r"[.!?](?=\s|$)")


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def is_archive(path):
    r = rel(path)
    return any(r.startswith(a) for a in ARCHIVE_DIRS)


def walk(root, suffixes):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in
                       {".git", "node_modules", "__pycache__", ".venv", "venv"}]
        for fn in filenames:
            if fn.endswith(suffixes):
                yield os.path.join(dirpath, fn)


def load_skills():
    """Return ({name: {plugin, dir, meta, body}}, duplicates) for every SKILL.md.

    Keyed on the bare folder name because that is what the doctrine subscription
    tables (hooks/doctrine/subscriptions.json, matched on plugin:skill) and
    cross-references use. That makes a name reused in two plugins a silent data
    loss — the second load overwrote the first and the first vanished from every
    check — so collisions are collected and reported rather than swallowed.
    """
    out, dupes = {}, []
    if not os.path.isdir(PLUGINS):
        return out, dupes
    for plugin in sorted(os.listdir(PLUGINS)):
        sdir = os.path.join(PLUGINS, plugin, "skills")
        if not os.path.isdir(sdir):
            continue
        for name in sorted(os.listdir(sdir)):
            path = os.path.join(sdir, name, "SKILL.md")
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            parts = text.split("---", 2)
            meta, body = {}, text
            if len(parts) >= 3:
                try:
                    loaded = yaml.safe_load(parts[1])
                except yaml.YAMLError as exc:
                    loaded = {"__yaml_error__": str(exc)}
                if loaded is None:
                    loaded = {}
                elif not isinstance(loaded, dict):
                    # There is no frontmatter block at all: the split landed on
                    # two `---` horizontal rules in the body, so safe_load was
                    # handed ordinary markdown and returned a str (or a list).
                    # Record it rather than letting the first meta.get() abort
                    # the run over every other skill.
                    loaded = {"__not_mapping__": type(loaded).__name__}
                meta = loaded
                body = parts[2]
            entry = {"plugin": plugin, "dir": os.path.join(sdir, name),
                     "path": path, "meta": meta, "body": body, "folder": name}
            if name in out:
                dupes.append((name, out[name]["plugin"], plugin))
                continue          # keep the first; never silently replace it
            out[name] = entry
    return out, dupes


def check(findings):
    def F(code, where, msg):
        findings.append({"level": "FAIL", "code": code, "where": where, "msg": msg})

    def W(code, where, msg):
        findings.append({"level": "WARN", "code": code, "where": where, "msg": msg})

    skills, dupes = load_skills()
    for name, first, second in dupes:
        F("duplicate_skill_name", f"plugins/{second}/skills/{name}/SKILL.md",
          f"skill folder {name!r} also exists in {first!r}. Skills are keyed on the bare "
          f"name — the doctrine hooks match on plugin:skill and cross-references name it — so one "
          f"of the two disappears from every check. Rename one, or finish the move")
    if not skills:
        F("no_skills", "plugins/", "no SKILL.md found; is this the marketplace root?")
        return skills

    # --- 1. Every skill loads, and its description survives selection ----------
    for name, s in skills.items():
        where = rel(s["path"])
        meta = s["meta"]
        if "__not_mapping__" in meta:
            F("no_name", where,
              f"no YAML frontmatter: the leading `---` block is missing, so the "
              f"text between the first two `---` parsed as {meta['__not_mapping__']}, "
              f"not a mapping. The skill has no name: and never loads")
            continue
        if "__yaml_error__" in meta:
            F("frontmatter_unparseable", where,
              f"YAML will not parse, so the skill never loads: {meta['__yaml_error__']}. "
              f"Quote a description containing a colon, or use a >- block scalar")
            continue
        if not meta.get("name"):
            F("no_name", where, "frontmatter has no name:")
        elif meta["name"] != s["folder"]:
            F("name_folder_mismatch", where,
              f"frontmatter name {meta['name']!r} != folder {s['folder']!r}; "
              f"the doctrine hooks match subscriptions on plugin:skill, so this silently "
              f"stops doctrine firing")
        desc = " ".join((meta.get("description") or "").split())
        if not desc:
            F("no_description", where, "no description:; a skill is selected by it")
        elif len(desc) > DESC_LIMIT:
            over = len(desc) - DESC_LIMIT
            tail = desc[DESC_LIMIT:][:60]
            F("description_truncated", where,
              f"description is {len(desc)} chars, {over} over the {DESC_LIMIT} limit. "
              f"Everything past the limit is dropped at selection time, starting: {tail!r}")
        elif len(desc) > DESC_LIMIT * 0.95:
            W("description_near_limit", where,
              f"description is {len(desc)} chars, within 5% of the {DESC_LIMIT} limit")

    # --- 2. Nothing still points at a retired skill or a replaced practice ------
    # Scanned repo-wide, not just in skills: a rep is far more likely to read a
    # README or a runbook than a SKILL.md, and a doc describing the old way is a
    # contradictory instruction, not a stale comment.
    known = set(skills)
    live = live_commands()
    for path in walk(ROOT, (".md", ".json", ".py")):
        r = rel(path)
        if is_archive(path) or r.startswith("scripts/check_marketplace.py"):
            continue
        if is_narrative(path):
            continue          # session records; they describe what changed
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        for m in re.finditer(r"`?\b([a-z][a-z0-9]*(?:-[a-z0-9]+){1,4})\b`?", text):
            token = m.group(1)
            if token in RETIRED_SKILLS and token not in known:
                if is_counter_example(text, m.start()):
                    continue
                line = text[:m.start()].count("\n") + 1
                F("retired_skill_ref", f"{r}:{line}",
                  f"points at `{token}`, which no longer exists — "
                  f"{RETIRED_SKILLS[token]}")
            if token in RETIRED_COMMANDS and token not in live:
                if is_counter_example(text, m.start()):
                    continue
                line = text[:m.start()].count("\n") + 1
                F("retired_command_ref", f"{r}:{line}",
                  f"tells a reader to run `/{token}`, which no longer exists — "
                  f"{RETIRED_COMMANDS[token]}")
        for pat, truth in SUPERSEDED_PRACTICE:
            for m in pat.finditer(text):
                if is_counter_example(text, m.start()):
                    continue
                line = text[:m.start()].count("\n") + 1
                F("superseded_practice", f"{r}:{line}",
                  f"{m.group(0)!r} describes a replaced practice — {truth}")

    # --- 3. Portability -------------------------------------------------------
    for path in walk(ROOT, (".md", ".py", ".json", ".js")):
        if (is_archive(path) or is_narrative(path)
                or rel(path).startswith("scripts/check_marketplace.py")):
            continue
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        for pat, msg in NONPORTABLE:
            for m in pat.finditer(text):
                if is_counter_example(text, m.start()):
                    continue
                line = text[:m.start()].count("\n") + 1
                F("nonportable_path", f"{rel(path)}:{line}", f"{m.group(0)!r} — {msg}")

    # --- 4. Model IDs ---------------------------------------------------------
    current, superseded = load_models(findings)
    if current:
        stale_re = re.compile("|".join(re.escape(s) for s in superseded)) if superseded else None
        for path in walk(ROOT, (".md", ".json", ".py")):
            if is_archive(path) or rel(path) == "scripts/check_marketplace.py":
                continue
            r = rel(path)
            # The forge's own reference files name superseded IDs deliberately,
            # as counter-examples.
            if r.endswith(("canonical-facts.md", "checklist.md", "models.json",
                           "check_claude_md.py", "refresh_models.py")):
                continue
            if is_narrative(path):
                continue
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            if stale_re:
                for m in stale_re.finditer(text):
                    if is_counter_example(text, m.start()):
                        continue
                    line = text[:m.start()].count("\n") + 1
                    F("stale_model_id", f"{r}:{line}",
                      f"{m.group(0)} is superseded; current is {' / '.join(sorted(current))}")

    # --- 5. Form IDs referenced by the form skill exist in the shared rules ----
    check_form_ids(findings, skills)

    # --- 6. Vendor-profile keys referenced actually exist ----------------------
    check_vendor_profile_keys(findings, skills)

    # --- 7. Every skill declares the external systems it needs ----------------
    check_dependencies(findings, skills)

    # --- 8. Doctrine hooks: subscriptions resolve, files exist, hooks parse -----
    check_doctrine_hooks(findings, skills)

    # --- 8b. The retired injection plugin has not crept back ------------------
    check_retired_plugin_refs(findings)

    # --- 8c. Nothing read mid-run points at a file that does not ship ---------
    check_repo_only_pointers(findings)

    # --- 9. marketplace.json lists the plugins that exist ---------------------
    check_marketplace_manifest(findings)

    # --- 10. Counts written down match what is on disk ------------------------
    check_counts(findings, skills)

    # --- 10. Contracts that ship their own validator get it run here ----------
    check_packet_profiles(findings)

    # --- 11. The shipped BC connection file: four keys, well-formed GUIDs, no secret ---
    check_bc_connection(findings)

    # --- 12. Nothing shaped like an Entra client secret anywhere in plugins/ ----
    check_entra_secret_shapes(findings)

    # --- 13. The desk registry stays the one home of the tree name ---
    check_desk_registry(findings)

    return skills


DESK_LITERAL = "All RFQ's by Agency"


def _bracket_form(token):
    """The case-insensitive glob hooks/desk-post.sh must carry for a prefilter token."""
    return "".join(f"[{c.upper()}{c.lower()}]" if c.isalpha() else ("\\ " if c == " " else c)
                   for c in token)


def check_desk_registry(findings, base=None):
    """The desk registry (references/desks.json) must stay the one home of the tree name.

    1. desks.json passes desks.load()'s strict schema (imported by path: one home for the rules).
    2. The literal tree name appears in no hook or script that is meant to read the registry.
    3. desks.FALLBACK and Desks.ps1's $FALLBACK_JSON both equal the ca-state registry entry.
    4. Every root carries a PREFILTER-TOKENS token (case-insensitive); desk-post.sh carries each
       token's bracket form; desk-memory's marker token (.py and .ps1) is one of the tokens.
    """
    import glob
    import importlib.util
    base = base or os.path.join(PLUGINS, "bbs-sales")

    def F(code, where, msg):
        findings.append({"level": "FAIL", "code": code, "where": where, "msg": msg})

    def read(path):
        with open(path, encoding="utf-8", newline="") as fh:
            return fh.read()

    registry = os.path.join(base, "references", "desks.json")
    desks_py = os.path.join(base, "scripts", "desks.py")
    desks_ps = os.path.join(base, "scripts", "Desks.ps1")
    post = os.path.join(base, "hooks", "desk-post.sh")
    if not all(os.path.isfile(p) for p in (registry, desks_py, desks_ps, post)):
        F("desk_registry_missing", rel(base), "references/desks.json, scripts/desks.py, "
          "scripts/Desks.ps1 and hooks/desk-post.sh must all exist")
        return

    # 2. literal exclusion
    scan = (glob.glob(os.path.join(base, "hooks", "*.py")) + glob.glob(os.path.join(base, "hooks", "*.ps1"))
            + [os.path.join(base, "scripts", "rfq_record.py"),
               os.path.join(base, "skills", "desk-remember", "scripts", "desk_memory.py")])
    for path in sorted(scan):
        if os.path.isfile(path) and DESK_LITERAL in read(path):
            F("desk_literal", rel(path), f"contains the literal {DESK_LITERAL!r}; read the tree name "
              "from references/desks.json through the loader (desks.py / Desks.ps1)")

    # 1. schema, through the loader's own rules, on the strict json module
    spec = importlib.util.spec_from_file_location("bbs_desks_under_check", desks_py)
    desks = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(desks)
    try:
        with open(registry, encoding="utf-8") as fh:
            data = json.load(fh, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    except (OSError, ValueError) as exc:
        F("desk_registry_schema", rel(registry), f"not strict JSON: {exc}")
        return
    _, err = desks.load(registry)
    if err:
        F("desk_registry_schema", rel(registry), err)
        return
    ca = [d for d in data["desks"] if d.get("desk_id") == "ca-state"]
    if not ca:
        F("desk_fallback_py", rel(registry), "no ca-state entry to compare the built-in fallbacks to")
        return

    # 3. fallbacks
    if desks.FALLBACK != ca:
        F("desk_fallback_py", rel(desks_py), "FALLBACK differs from the ca-state entry in references/desks.json")
    m = re.search(r"\$FALLBACK_JSON\s*=\s*'((?:[^']|'')*)'", read(desks_ps))
    if not m:
        F("desk_fallback_ps", rel(desks_ps), "no single-quoted $FALLBACK_JSON literal found")
    else:
        try:
            ps_fb = json.loads(m.group(1).replace("''", "'"))
        except ValueError as exc:
            ps_fb = None
            F("desk_fallback_ps", rel(desks_ps), f"$FALLBACK_JSON is not JSON: {exc}")
        if ps_fb is not None and ps_fb != ca:
            F("desk_fallback_ps", rel(desks_ps), "$FALLBACK_JSON differs from the ca-state entry in "
              "references/desks.json")

    # 4. prefilter tokens
    ptext = read(post)
    tm = re.search(r"^#\s*PREFILTER-TOKENS:\s*(.+?)\s*$", ptext, re.M)
    if not tm:
        F("desk_prefilter_tokens", rel(post), "no '# PREFILTER-TOKENS: ...' line")
        return
    tokens = [t.strip() for t in tm.group(1).split(",") if t.strip()]
    for d in data["desks"]:
        for root in d["roots"]:
            if not any(t.lower() in root.lower() for t in tokens):
                F("desk_prefilter_root", rel(registry), f"root {root!r} (desk {d['desk_id']}) contains "
                  f"none of the PREFILTER-TOKENS {tokens} in hooks/desk-post.sh, so the shell would "
                  "exit before any interpreter saw it")
    for t in tokens:
        if _bracket_form(t) not in ptext:
            F("desk_prefilter_bracket", rel(post), f"bracket form {_bracket_form(t)} of token {t!r} "
              "is missing")
    lower = {t.lower() for t in tokens}
    markers = [
        (os.path.join(base, "hooks", "desk-memory.py"), r"^BY_AGENCY\s*=\s*re\.compile\(r?[\"']([^\"']+)[\"']"),
        (os.path.join(base, "hooks", "desk-memory.ps1"), r"function Get-DirMarker.*?\[regex\]::Match\(\$p,\s*'([^']+)'"),
    ]
    for path, rx in markers:
        mm = re.search(rx, read(path), re.M | re.S) if os.path.isfile(path) else None
        if not mm:
            F("desk_marker_token", rel(path), "could not find the dir-marker token")
        elif mm.group(1).lower() not in lower:
            F("desk_marker_token", rel(path), f"dir-marker token {mm.group(1)!r} is not one of the "
              f"PREFILTER-TOKENS {tokens}")


def check_packet_profiles(findings):
    """Run any packet-profile validator a skill ships, as part of this gate.

    Invariant 3: a fact with a checker is inseparable from its checker. The
    packet-profile contract arrived with a thorough `--validate`, and nothing
    outside its own skill directory ever invoked it — so a profile that matches
    every PDF, one whose front matter does not parse, a `rules:` pointer aimed
    somewhere else and a `fill.script` naming a file that does not exist all
    passed the repo's only structural gate.

    Deliberately a subprocess rather than an import: the validator is the
    skill's own, versioned with the profiles it checks, and this stays a thin
    caller that does not need to know the contract.
    """
    for script in sorted(walk(PLUGINS, (".py",))):
        if os.path.basename(script) != "packet_profile.py":
            continue
        try:
            out = subprocess.run([sys.executable, script, "--validate", "--json"],
                                 capture_output=True, timeout=60)
            data = json.loads(out.stdout.decode("utf-8", "replace"))
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            findings.append({"level": "FAIL", "code": "packet_profile_unrunnable",
                             "where": rel(script),
                             "msg": f"the packet-profile validator would not run "
                                    f"({exc}); the profile contract is unchecked"})
            continue
        for failure in data.get("failures", []):
            findings.append({"level": "FAIL", "code": "packet_profile_invalid",
                             "where": rel(script), "msg": failure})


# Practices this repo replaced. A live file still describing the old one is not a
# typo — it is a second, contradictory instruction that a rep or an agent may
# follow. Each entry is (pattern, what is true now).
SUPERSEDED_PRACTICE = [
    # Only the unambiguous endpoint. "punchout" on its own is a standard
    # procurement term — a buyer's eProcurement system linking out to a
    # supplier's catalog, cart returning by cXML — and BBS uses it in that
    # sense in grainger-promo-page. Flagging the bare word would fight correct
    # content, and a check that cannot tell two meanings apart should not guess.
    (re.compile(r"\bb2b\.blackboxsafety\.com\b", re.I),
     "BBS's own Grainger punch-out at this endpoint is retired; pricing goes "
     "through the Grainger MCP (grainger-pricing). This does not apply to "
     "punchout catalogs in the general procurement sense"),
]

# Skills removed by consolidation, and where their job went. A reference to one
# of these in a live file is a dangling pointer a rep will follow.
RETIRED_SKILLS = {
    "grainger-cart-info": "merged into rfq-item-extract",
    "grainger-screenshot": "merged into rfq-item-extract",
    "dwr-pdf-info": "merged into rfq-item-extract",
    "obs-form-filler": "merged into ca-form-filler as its OBS 4007(B) path",
    "bbs-b2b-pricing": "replaced by grainger-pricing on the Grainger MCP",
}

# Commands removed by consolidation, keyed without the leading slash so the same
# token scan that finds retired skills finds these too, in `/ca-rfq-log`, in a bare
# mention and in a JSON string. A skill that no longer exists simply never fires; a
# *command* that no longer exists is worse, because the line telling a rep to type
# it reads like an instruction and they will type it. Counter-example awareness is
# the shared one: prose naming a retired command in order to say it is retired is
# correct content, which is what the notes in docs/STEWARD.md and at the foot of
# commands/ca-rfq.md are. The live_commands() guard is the mirror of `known` — a
# name that exists on disk again is not dangling, whatever this map says.
RETIRED_COMMANDS = {
    "ca-rfq-log": "retired with slice 2; /ca-rfq carries intake as its first gate",
    "ca-rfq-quote": "retired with slice 2; /ca-rfq carries pricing through delivery",
}


def live_commands():
    """Command names that actually exist, across every local plugin.

    The mirror of `known` in the retired-skill scan: a name is only dangling if
    nothing on disk answers to it. Re-adding a command retires its entry here
    without anyone having to remember to edit the map.
    """
    out = set()
    if not os.path.isdir(PLUGINS):
        return out
    for plugin in os.listdir(PLUGINS):
        cdir = os.path.join(PLUGINS, plugin, "commands")
        if os.path.isdir(cdir):
            out |= {fn[:-3] for fn in os.listdir(cdir) if fn.endswith(".md")}
    return out


# ---------------------------------------------------------------------------
# External systems a skill can depend on, and how to *prove* it uses one.
#
# Signals are ENUMERATED IDENTIFIERS, never brand names. That is the whole
# lesson of this check. Two scans of these same 27 skills, differing only in
# regex phrasing, disagreed by five skills (20 vs 25) because they scanned for
# "Business Central" and "Grainger" — words that name a record or a part number
# at least as often as they name a system:
#
#   dgs-bpo-item-check   says "Grainger part number" six times and tells you
#                        "Do not search the web, do not check Grainger.com".
#   rfq-item-extract     parses "Grainger cart" PDFs with no connector at all.
#   le-lane-tuning       cites "Business Central purchase spend" as provenance
#                        for a list it reads out of the bbs-suppliers repo.
#
# A prefix is no better: bbs-pricelist-import contains `bc_sync_queue` and
# `bc_vendor_no`, which are SUPABASE COLUMN NAMES. A `bc_*` pattern invents a
# Business Central dependency on a skill that never touches it. So the Business
# Central signal is the ten real tool names, written out.
#
# A brand name is admissible only where the brand has no other sense in this
# domain — Firecrawl, Sirv and CData Connect AI name nothing but themselves.
#
# Fields:
#   kind      what a rep has to install: mcp | connector | service | cli |
#             python-package | npm-package. Lives HERE, once, and never in a
#             skill's frontmatter — the kind of a system is a property of the
#             system, and restating it in twelve skills is invariant 2 broken
#             twelve times.
#   signals   patterns that prove use.
#   canon     the string that must appear in canonical-facts.md's "Systems of
#             record" table. That table is the authority for what BBS's systems
#             are called, so the registry is bonded to it: rename a system in
#             canon without touching this and the checker FAILs. None means the
#             system is not in canon yet, which is reported, not invented.
#   bootstrap the winget id scripts/bbs-setup.ps1 installs it under, for cli
#             entries. None means a rep who ran the bootstrap does not have it.
#             The id is BONDED to that script the way `canon` is bonded to
#             canonical-facts.md: check_bootstrap_ids() FAILs if an id named
#             here is not in bbs-setup.ps1. Before that bond existed the PR
#             describing it could claim it while `OpenJS.NodeJS.LTS` could be
#             deleted from the bootstrap with the checker staying clean —
#             invariant 3, in the table reviewers were asked to check hardest.
#   caveat    optional. The bootstrap id installs, but what it installs is not
#             the thing the skills actually invoke. Reported once, not per
#             skill, because it is a fact about the system and not about any
#             one skill that uses it.
EXTERNAL_SYSTEMS = {
    # --- systems of record and connectors ---------------------------------
    "business-central": {
        "kind": "mcp", "canon": "Business Central",
        "signals": [r"\bbc_(?:customer_snapshot|describe_entity|find_customer|find_item|"
                    r"get_company_info|get_sales_document|list_entity_sets|"
                    r"list_open_sales_orders|list_unpaid_invoices|query_entity)\b"],
    },
    # A second, separate path to the same company data: a proxy exposing BC's
    # OData pages as ListXxx_PAGnnnnn. so-search and bbs-po-status use it and
    # the bc_* MCP not at all. Flattening the two into "Business Central" would
    # tell a rep to install the wrong one, which reads as authoritative and is
    # worse than saying nothing. Anchored on the PAG suffix so it cannot match
    # the repo NAME bbs-bc-mcp-proxy, which the forge quotes as an example.
    "bc-mcp-proxy": {
        "kind": "mcp", "canon": None,
        "signals": [r"\b\w*_PAG\d{5}\b", r"\bbc-mcp-proxy:"],
    },
    # And a third: CData Connect AI over catalog Dynamics365BusinessCentral1.
    "cdata-connect": {
        "kind": "connector", "canon": None,
        "signals": [r"\bCData Connect AI\b", r"\bDynamics365BusinessCentral1\b"],
    },
    "grainger": {
        "kind": "mcp", "canon": "Grainger MCP",
        # Tool names only. "Grainger MCP" reads as a dependency in
        # rfq-item-extract, which names it solely to say that `grainger-pricing`
        # is the skill that prices the list it just extracted.
        "signals": [r"\bgrainger_(?:accounts|availability|price|resolve_part|search|xref)\b"],
    },
    "supabase": {
        "kind": "mcp", "canon": "Supabase",
        # Tool names and credential names only. "Supabase Postgres" and
        # "Supabase project" are prose: site-wiring-map uses both while
        # invoking nothing, and supply-lane-tuning names the DB it is
        # describing, not one it opens.
        "signals": [r"\b(?:execute_sql|apply_migration|list_migrations|"
                    r"generate_typescript_types|deploy_edge_function)\b",
                    r"\bSUPABASE_(?:URL|SERVICE_KEY|DB_PASSWORD|ANON_KEY)\b"],
    },
    "shopify": {
        "kind": "mcp", "canon": "Shopify",
        # The four theme tools are how a session edits, checks, saves and publishes a
        # theme since Parker's "connectors in every case we can" (2026-12-03), in place
        # of `shopify theme push`. Tool names, written out, as for Business Central:
        # each is one exact name the connector lists, and nothing else in the tree
        # spells them.
        "signals": [r"\bShopify MCP\b",
                    r"\bSHOPIFY_(?:ADMIN_API_TOKEN|STORE_DOMAIN)\b",
                    r"\bgraphql_(?:query|mutation|schema)\b",
                    r"\btheme_(?:bash|commit|publish|screenshot)\b"],
    },
    "microsoft-365": {
        "kind": "connector", "canon": "SharePoint",
        # Lowercase tool names, so the word "Outlook" in vendor-quote-email's
        # "Copy for Outlook" clipboard button is not read as a mailbox call.
        "signals": [r"\b(?:outlook|sharepoint|teams)_[a-z_]+\b",
                    r"\bchat_message_search\b", r"\bM365 tools\b"],
    },
    # The BBS Sales CRM MCP connector — Dataverse `bbs_rfqs`, the pipeline of record
    # (REGISTRY.md, ruled 2026-09-13). The five tool names, written out, exactly as the
    # Business Central entry does: a `crm_*` prefix would do, today, but an enumerated
    # list is the doctrine and it cannot be tripped by a column or file named crm_x.
    # Not the words "Sales CRM" or "Dataverse": skills name both as the place a number
    # comes from far more often than they open it. canon is None because canon's
    # Systems-of-record row says "Dynamics 365 Sales", and whether that row names this
    # connector is Parker's call, not a checker's — system_not_in_canon says so.
    "sales-crm": {
        "kind": "connector", "canon": None,
        "signals": [r"\bcrm_(?:get_record|list_attributes|list_records|update_record|"
                    r"whoami)\b"],
    },
    "ca-procurement-intel": {
        "kind": "mcp", "canon": "ca-procurement-intel",
        "signals": [r"\b(?:explore_sql|market_spend_summary|market_purchase_lines|"
                    r"market_last_sales|market_product_search)\b",
                    r"\bplay_[a-z_]+\b"],
    },
    "firecrawl": {
        "kind": "mcp", "canon": None,
        # Not the bare word: site-wiring-map's map of the three repos says
        # "Firecrawl enrichment" as a description of what bbs-database contains.
        "signals": [r"\bfirecrawl_[a-z_]+\b", r"\bFIRECRAWL_KEY\b", r"\bFirecrawl MCP\b"],
    },
    "sirv": {
        "kind": "service", "canon": None,
        # Likewise: "the Sirv image CDN" in a repo map is a description.
        #
        # These two patterns match NOTHING in the repo today, so this entry can
        # never fire, and that is the doctrine working rather than a gap to
        # close. Every Sirv string in the tree is the bare brand in prose, and
        # `image-pipeline` (which really does upload to Sirv) and
        # `site-wiring-map` (which only describes what `bbs-shopify` contains)
        # use the identical wording — a signal that caught the first would
        # invent a dependency on the second. image-pipeline's declaration is
        # therefore carried by `dependencies_uncorroborated`, which says out
        # loud that a human read it out of prose. The patterns stay because
        # they are what corroboration would look like if the skill ever grows
        # a real credential or URL.
        "signals": [r"\bSIRV_[A-Z_]+\b", r"\bsirv\.com\b"],
    },
    # SAM.gov's public Get Opportunities API, read by sam-gov-opportunities through a
    # bundled stdlib script; no MCP server (README connector table). "service" because
    # what a rep has to install is a key, not a server. Signals are the credential name
    # and the API host only: the bare words "SAM.gov" name the registration that carries
    # BBS's UEI (CLAIMS.md, canon's certification table) far more often than they name
    # this API, and a skill quoting the UEI opens nothing. canon is None: SAM.gov is a
    # public data source, not a BBS system of record, and adding a row is Parker's call.
    "sam-gov": {
        "kind": "service", "canon": None,
        "signals": [r"\bSAM_GOV_API_KEY\b", r"\bapi\.sam\.gov\b"],
    },
    # USAspending's public award API, read by usaspending-awards through a bundled stdlib
    # script. No key and no server, so the host is the only proof of use. Not the word
    # "USAspending": the forge's worked example cites it as where a Bechtel subaward
    # number was found, which opens nothing. Not `usaspending_*` either: those are the
    # tool names of the separate Cursor MCP (README connector table), a different system.
    "usaspending": {
        "kind": "service", "canon": None,
        "signals": [r"\bapi\.usaspending\.gov\b"],
    },

    # --- command-line tools ------------------------------------------------
    "python3": {
        # Was 'astral-sh.uv', which put `uv` on PATH and no interpreter at all. The
        # python.org build installs `python` and the `py` launcher, never `python3.exe`
        # (on Windows that name is the Microsoft Store stub), so the caveat narrows to
        # the spelling rather than going away.
        "kind": "cli", "canon": None, "bootstrap": "Python.Python.3.12",
        "caveat": "winget-installing 'Python.Python.3.12' puts `python` and `py` on PATH, "
                  "not `python3` \u2014 on Windows `python3` is the Microsoft Store stub. "
                  "A skill that tells a rep to run `python3 x.py` fails on a bootstrapped "
                  "Windows machine; rep-facing invocations should say `python`",
        # The trailing class carries `-` so the heredoc form matches. Without it
        # `python3 - <<'EOF'` — a whole runnable script, imports and all — read
        # as no dependency at all, and bbs-order-reconciliation's cross-project
        # item walk declared neither python3 nor openpyxl while shipping both.
        # Widening it by that one character produced exactly one new FAIL
        # repo-wide, which was this one.
        "signals": [r"\bpython3? [\"'$-]", r"\bpython3?\s+\S*\.py\b"],
    },
    "node": {
        "kind": "cli", "canon": None, "bootstrap": "OpenJS.NodeJS.LTS",
        "signals": [r"\bnode\s+\S*\.(?:js|mjs)\b", r"\bnpm (?:install|run|ci)\b"],
    },
    # bbs-quote-builder converts its docx to the PDF it promises to deliver with
    # `soffice --headless`. bbs-setup.ps1 has installed it since #27; the registry
    # said None until it was told, so cli_not_bootstrapped warned on a solved problem.
    "libreoffice": {
        "kind": "cli", "canon": None, "bootstrap": "TheDocumentFoundation.LibreOffice",
        "signals": [r"\bsoffice\b", r"\blibreoffice\b"],
    },
    "shopify-cli": {
        "kind": "cli", "canon": None, "bootstrap": None,
        "signals": [r"\bshopify (?:theme|app) [a-z]+"],
    },
    "vercel-cli": {
        "kind": "cli", "canon": None, "bootstrap": None,
        "signals": [r"\bvercel (?:deploy|link|env|--prod)\b"],
    },
    # Poppler's `pdftotext` is how three skills turn a bid packet into text
    # before anything reads it, and unlike the three above it IS bootstrapped —
    # which is the point of naming it. A dependency that the bootstrap already
    # covers still has to be declarable, or `--requirements` quietly understates
    # what the job touches.
    "poppler": {
        "kind": "cli", "canon": None, "bootstrap": "oschwartz10612.Poppler",
        "signals": [r"\bpdftotext\b", r"\bpdfinfo\b"],
    },

    # --- language packages --------------------------------------------------
    # Named because their absence is the actual failure a rep hits: python3 is
    # present and the script still dies on import. The same sentence is true of
    # a missing npm package word for word, so `npm-package` exists for the one
    # case in the tree rather than leaving `docx` undeclarable.
    "pypdf": {"kind": "python-package", "canon": None,
              "signals": [r"^\s*(?:import|from) pypdf\b"]},
    "pymupdf": {"kind": "python-package", "canon": None,
                "signals": [r"^\s*(?:import|from) fitz\b", r"\bPyMuPDF\b"]},
    "anthropic": {"kind": "python-package", "canon": None,
                  "signals": [r"^\s*(?:import|from) anthropic\b"]},
    "openpyxl": {"kind": "python-package", "canon": None,
                 "signals": [r"^\s*(?:import|from) openpyxl\b"]},
    # Microsoft's auth library: bc-item-entry signs the rep in with a device code
    # (delegated), so writes carry the rep's own BC user. The import sits inside
    # a function in the script, hence the leading-whitespace tolerance.
    "msal": {"kind": "python-package", "canon": None,
             "signals": [r"^\s*(?:import|from) msal\b", r"\bpip install (?:--user )?msal\b"]},
    # Its companion: encrypts the cached token (Keychain on a Mac, DPAPI on Windows).
    # Without it the skill still runs on a 0600 file, so a skill may list it under
    # degrades-without; bc-item-entry requires it because a plain-text refresh token
    # is what the bare `Read` allow can open.
    "msal-extensions": {"kind": "python-package", "canon": None,
                        "signals": [r"^\s*(?:import|from) msal_extensions\b", r"\bmsal-extensions\b"]},
    # Not an import line: price-list-cleaner tells Claude to write the script
    # rather than shipping one, so the dependency is stated as prose and the
    # brand has no other sense in this domain.
    "pandas": {"kind": "python-package", "canon": None,
               "signals": [r"^\s*(?:import|from) pandas\b", r"\bpandas\b"]},
    # npm `docx`, not python-docx: bbs-quote-builder builds the quote in Node.
    "docx-npm": {"kind": "npm-package", "canon": None,
                 "signals": [r"\bnpm install docx\b", r"require\(['\"]docx['\"]\)"]},
}

DEP_KEYS = ("requires", "degrades-without")

# canonical-facts.md is where this registry's `canon` anchors are checked, so
# scanning it for undeclared dependencies is circular: it names `execute_sql`
# and `shopify theme list` as company canon, not as instructions to
# bbs-claude-md-forge, which merely hosts the file.
DEP_SCAN_EXEMPT = ("references/canonical-facts.md",)


def load_models(findings):
    try:
        with open(MODELS_JSON, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        findings.append({"level": "WARN", "code": "no_models_json",
                         "where": rel(MODELS_JSON),
                         "msg": f"cannot read model list ({exc}); model-ID check skipped"})
        return set(), set()
    current = set(data.get("current", {}).values())
    sup = data.get("superseded", {})
    superseded = set(sup.keys()) if isinstance(sup, dict) else set(sup)
    return current, superseded


def check_form_ids(findings, skills):
    """Form IDs named by the form skill are checked against the shared rules.

    A near-miss of a documented ID is a FAIL — that is the failure that reaches a
    binding bid (GSPD-05-106 for GSPD-05-105, STD 1000 for OBS 1000). An ID that
    is in no documented family is ALSO a FAIL, with a different message: it is
    either wrong or undocumented, and on a binding document which of the two it
    is has to be settled by a person before the packet ships. There is no
    `form_id_undocumented` WARN any more; both branches FAIL, and whether the
    second should be softened to a WARN is on the escalate list for Parker.
    """
    if not os.path.isfile(FORM_RULES):
        return
    with open(FORM_RULES, encoding="utf-8") as fh:
        rules = fh.read()
    form_re = re.compile(r"\b(?:GSPD-05-\d{3}|STD \d{3,4}|OBS \d{4})\b")
    known = set(re.findall(r"\b(?:GSPD-05-\d{3}|STD \d{3,4}|OBS \d{4}|DGS PD \d+|"
                           r"CalRecycle \d+|CV[- ]?012)\b", rules))
    # Scan every plugin markdown file, not just ca-form-filler's. The form IDs are
    # a shared fact and they are quoted wherever BBS describes a bid packet — the two
    # `STD 1000` survivors of the OBS 1000 fix were in plugins/bbs-website/agents/,
    # which this check could not see. A checker whose scope is narrower than the fact
    # it guards is invariant 3 broken from the other end.
    seen_paths = set()
    for path in sorted(walk(PLUGINS, (".md",))):
        if is_archive(path) or is_narrative(path):
            continue
        real = os.path.realpath(path)
        if real in seen_paths:
            continue
        seen_paths.add(real)
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        for m in form_re.finditer(text):
            form = m.group(0)
            if form in known or is_counter_example(text, m.start()):
                continue
            line = text[:m.start()].count("\n") + 1
            family = form.rsplit("-", 1)[0] if form.startswith("GSPD") else form.split()[0]
            near = sorted(k for k in known if k.startswith(family))
            # Both branches FAIL. The earlier code had the second as a WARN,
            # which was unreachable: `near` is empty only for a family with no
            # documented member, and all three families form_re can match
            # (GSPD-05, STD, OBS) already have one. Making it reachable means
            # loosening the near-miss test, and that test is what caught the two
            # `STD 1000` survivors of the OBS 1000 fix — loosening a control on a
            # binding document is Parker's call, not a checker's. What is fixed
            # here is the message: an undocumented form was being told it was "a
            # near-miss of STD 204, STD 205" when it is not one, and a checker
            # that says something untrue about a bid gets ignored.
            typo = sorted(k for k in near if _one_edit_apart(form, k))
            if typo:
                findings.append({"level": "FAIL", "code": "unknown_form_id",
                                 "where": f"{rel(path)}:{line}",
                                 "msg": f"names {form!r}, which is not in ca-form-rules.md "
                                        f"and is one character from {', '.join(typo)}. "
                                        f"A wrong form ID goes onto a binding bid"})
            else:
                # Order matters on a control over binding documents. Written the
                # other way round this offered "document it in ca-form-rules.md"
                # as a co-equal remedy to "it is wrong" — and documenting a form
                # that does not exist writes the defect into the file that is
                # supposed to catch it. Verifying the ID is the action; adding a
                # row is what happens only after that comes back real.
                findings.append({"level": "FAIL", "code": "unknown_form_id",
                                 "where": f"{rel(path)}:{line}",
                                 "msg": f"names {form!r}, which is not in ca-form-rules.md. "
                                        f"A wrong form ID goes onto a binding bid, so verify it "
                                        f"against the solicitation first: documented {family} "
                                        f"forms are {', '.join(near)}. Only once it is confirmed "
                                        f"to be a real form does it belong in ca-form-rules.md, "
                                        f"so the signing and leave-blank rules live in one place"
                                        if near else
                                        f"names {form!r}, which is not in ca-form-rules.md and "
                                        f"is in no documented form family. A wrong form ID goes "
                                        f"onto a binding bid — verify it against the "
                                        f"solicitation before the packet ships"})


def _one_edit_apart(a, b):
    """True if a and b differ by a single substitution, insertion or deletion.

    Distinguishes a slip of the finger (GSPD-05-106 for GSPD-05-105) from a form
    that is simply not documented yet, so the finding can say which it is.
    """
    if a == b:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if abs(len(a) - len(b)) != 1:
        return False
    lo, hi = (a, b) if len(a) < len(b) else (b, a)
    i = 0
    while i < len(lo) and lo[i] == hi[i]:
        i += 1
    return lo[i:] == hi[i + 1:]


def check_vendor_profile_keys(findings, skills):
    """Dotted vendor-profile keys quoted in a skill must exist in the profile.

    ca-form-filler's field maps referenced dvbe_details.*, rep.full_name,
    cuf_statement, broker_or_agent and uses_genai — none of which exist, so
    those fields silently filled with nothing.
    """
    try:
        with open(VENDOR_PROFILE, encoding="utf-8") as fh:
            vp = json.load(fh)
    except (OSError, ValueError):
        return

    def keys(d, pre=""):
        out = set()
        for k, v in d.items():
            p = f"{pre}{k}"
            out.add(p)
            if isinstance(v, dict):
                out |= keys(v, p + ".")
            if isinstance(v, list) and v and isinstance(v[0], dict):
                out |= {f"{p}.{ik}" for ik in v[0]}
        return out

    have = keys(vp)
    top = {k.split(".")[0] for k in have}
    pat = re.compile(r"`(" + "|".join(sorted(map(re.escape, top))) + r")((?:\.[a-z_]+)+)`")
    for name, s in skills.items():
        files = [s["path"]] + list(walk(s["dir"], (".md",)))
        for path in files:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            for m in pat.finditer(text):
                key = m.group(1) + m.group(2)
                probe = key.replace("[]", "")
                if probe in have:
                    continue
                # allow one level of list-element addressing
                if any(h.startswith(probe.rsplit(".", 1)[0]) for h in have) and probe in have:
                    continue
                if probe not in have:
                    line = text[:m.start()].count("\n") + 1
                    findings.append({"level": "FAIL", "code": "vendor_profile_key_missing",
                                     "where": f"{rel(path)}:{line}",
                                     "msg": f"`{key}` is not in vendor_profile.json; "
                                            f"the field will fill with nothing"})


def _dep_files(skill):
    """Every file a skill carries, because the dependency is not always in SKILL.md.

    bbs-order-reconciliation's real bc_* calls live in references/tool-recipes.md
    and grainger-promo-page's in scripts/units_from_bc.py. A scan narrower than
    the skill would pass both while the rep's job fails.

    The suffix list is the coverage boundary and is worth stating rather than
    leaving to be inferred: a dependency invoked only from a file type absent
    here is invisible, exactly as `undeclared_dependency` being a floor implies.
    `.html`, `.sh`, `.ts`, `.sql` and `.yml`/`.yaml` were added because nothing
    but habit had excluded them. Data assets are still out — scanning
    `dgs-bpo-item-check`'s bundled `bpo_part_numbers.txt` would be reading a
    part list for tool names.
    """
    out, seen = [], set()
    for path in sorted(walk(skill["dir"], (".md", ".py", ".js", ".mjs", ".json", ".ps1",
                                           ".html", ".sh", ".ts", ".sql", ".yml", ".yaml"))):
        r = rel(path)
        if any(r.endswith(x) for x in DEP_SCAN_EXEMPT):
            continue
        real = os.path.realpath(path)
        if real in seen:
            continue
        seen.add(real)
        out.append(path)
    return out


def _declared(meta, key):
    """(values, error) for one dependency key. Absent is not the same as empty."""
    if key not in meta:
        return None, None
    v = meta[key]
    if v is None:
        return [], None
    # Name the offending element, not just the container's type. `[grainger, 3]`
    # reporting "got list" describes the thing that is correct and says nothing
    # about the thing that is wrong, which is a whole second read of the file
    # for whoever has to fix it.
    if not isinstance(v, list):
        return None, (f"{key}: must be a list of system ids, got {type(v).__name__} "
                      f"({v!r})")
    bad = [(i, x) for i, x in enumerate(v) if not isinstance(x, str)]
    if bad:
        return None, (f"{key}: every entry must be a system id string; "
                      + ", ".join(f"item {i} is {type(x).__name__} ({x!r})"
                                  for i, x in bad))
    return [x.strip() for x in v], None


def check_dependencies(findings, skills):
    """Every skill declares the external systems it needs, and use implies a declaration.

    Two directions, and they do different jobs:

    * `requires:` is MANDATORY. The completeness this check delivers comes from
      the key being required, not from the scanner being clever — a skill that
      says "look it up in Business Central" in prose and never names a tool is
      invisible to any scanner, so the four skills that need nothing write
      `requires: []` as a reviewed assertion rather than leaving a hole that
      reads the same as an oversight.
    * `undeclared_dependency` is a FLOOR, not a ceiling. It proves only what an
      enumerated identifier can prove, and it is the half a reviewer can trust
      without re-reading 27 skills.

    Over-declaration is a WARN: a rep installing one connector too many is the
    safe direction, and the unsafe one is the bid that stops halfway.
    """
    compiled = {sid: [re.compile(p, re.M) for p in spec["signals"]]
                for sid, spec in EXTERNAL_SYSTEMS.items()}
    # Declarations that no enumerated identifier can corroborate. Saying so is the
    # honest half of this check — but as one WARN each they were sixteen lines of
    # identical prose that buried the four findings a reader has to act on, which is
    # how a checker gets ignored. Collected and reported once.
    uncorroborated = []
    # Which registry ids any skill actually declares. system_not_in_canon says
    # "skills depend on X"; until this existed it said that of every registry
    # entry whether or not one did, which is a claim about the tree made without
    # reading the tree — and it is a claim that asks Parker to amend company
    # canon. All four instances happened to be true, so nothing was wrong on
    # disk; the check was simply not the check it said it was.
    in_use = set()

    for name, s in sorted(skills.items()):
        meta, where = s["meta"], rel(s["path"])
        if "__yaml_error__" in meta or "__not_mapping__" in meta:
            continue          # already reported; frontmatter never parsed

        declared, bad = {}, False
        for key in DEP_KEYS:
            vals, err = _declared(meta, key)
            if err:
                findings.append({"level": "FAIL", "code": "requires_malformed",
                                 "where": where, "msg": err})
                bad = True
            elif vals is None and key == "requires":
                findings.append({"level": "FAIL", "code": "missing_requires",
                                 "where": where,
                                 "msg": "no requires: key. Every skill declares the external "
                                        "systems it needs so a rep can tell before installing "
                                        "whether the job will run. A skill that needs nothing "
                                        "writes `requires: []` — an omitted key and a declared "
                                        "empty one read the same to a rep and must not"})
                bad = True
            else:
                declared[key] = vals or []
        if bad:
            continue

        all_declared = set(declared["requires"]) | set(declared.get("degrades-without") or [])
        in_use |= all_declared
        for sid in sorted(all_declared):
            if sid not in EXTERNAL_SYSTEMS:
                near = sorted(k for k in EXTERNAL_SYSTEMS if k.split("-")[0] == sid.split("-")[0])
                findings.append({"level": "FAIL", "code": "unknown_dependency_id",
                                 "where": where,
                                 "msg": f"declares {sid!r}, which is not a known system. "
                                        f"A typo declares nothing and reads as a declaration"
                                        + (f". Did you mean {', '.join(near)}?" if near else "")})

        # --- use implies declaration -------------------------------------
        found = {}
        for path in _dep_files(s):
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            for sid, pats in compiled.items():
                for pat in pats:
                    for m in pat.finditer(text):
                        # Prose naming a system in order to warn about it is
                        # correct content, not a dependency. bbs-quote-builder's
                        # "Do NOT use this skill to pull existing quote records
                        # out of Business Central" must not read as a Business
                        # Central dependency.
                        if is_counter_example(text, m.start()):
                            continue
                        found.setdefault(sid, (rel(path), text[:m.start()].count("\n") + 1,
                                               m.group(0)))
                        break
                    if sid in found:
                        break

        for sid, (fpath, line, tok) in sorted(found.items()):
            if sid in all_declared:
                continue
            kind = EXTERNAL_SYSTEMS[sid]["kind"]
            findings.append({"level": "FAIL", "code": "undeclared_dependency",
                             "where": f"{fpath}:{line}",
                             "msg": f"uses {tok!r}, so this skill needs the {sid!r} {kind}, "
                                    f"but {name!r} does not declare it. Add {sid!r} to "
                                    f"requires: (or to degrades-without: if the skill still "
                                    f"completes without it). Undeclared, a rep finds out when "
                                    f"the job stops"})

        # A declared python package implies the interpreter: price-list-cleaner
        # tells Claude to extract with `fitz` and never shells out to `python x.py`,
        # so python3 is corroborated by pymupdf rather than needing its own proof.
        if any(EXTERNAL_SYSTEMS.get(x, {}).get("kind") == "python-package" and x in found
               for x in all_declared):
            found.setdefault("python3", ("(implied by a declared python package)", 0, ""))

        for sid in sorted(all_declared):
            if sid in EXTERNAL_SYSTEMS and sid not in found:
                uncorroborated.append(f"{name}:{sid}")

        # "cannot finish this job" is only true of a REQUIRED tool. Run over
        # `all_declared` it said exactly that about grainger-promo-page's
        # `vercel-cli`, which the same skill declares under `degrades-without:`
        # — the declaration says the job completes and the WARN said it cannot,
        # from one loop, and the PR body then repeated the stronger half to
        # Parker as fact. An optional tool still costs the rep the path that
        # needs it, so it is still worth a WARN; what it is not worth is that
        # sentence.
        for sid in sorted(declared["requires"]):
            spec = EXTERNAL_SYSTEMS.get(sid)
            if spec and spec["kind"] == "cli" and spec.get("bootstrap") is None:
                findings.append({"level": "WARN", "code": "cli_not_bootstrapped",
                                 "where": where,
                                 "msg": f"requires the {sid!r} command line tool, which "
                                        f"scripts/bbs-setup.ps1 does not install. A rep who ran "
                                        f"the bootstrap and nothing else cannot finish this job"})
        for sid in sorted(set(declared.get("degrades-without") or [])
                          - set(declared["requires"])):
            spec = EXTERNAL_SYSTEMS.get(sid)
            if spec and spec["kind"] == "cli" and spec.get("bootstrap") is None:
                findings.append({"level": "WARN", "code": "cli_not_bootstrapped",
                                 "where": where,
                                 "msg": f"names the {sid!r} command line tool under "
                                        f"degrades-without:, and scripts/bbs-setup.ps1 does not "
                                        f"install it. By its own declaration the job still "
                                        f"completes, so this is not a blocker — but the path "
                                        f"that uses {sid!r} will not run for a rep who ran only "
                                        f"the bootstrap"})

    if uncorroborated:
        hit = sorted({u.split(":")[0] for u in uncorroborated})
        findings.append({"level": "WARN", "code": "dependencies_uncorroborated",
                         "where": "plugins/",
                         "msg": f"{len(uncorroborated)} declaration(s) across {len(hit)} skill(s) "
                                f"are not corroborated by any identifier in the skill. They are "
                                f"read from prose by a human, not machine-checked, and a reviewer "
                                f"should treat them as assertions: "
                                f"{', '.join(uncorroborated)}. Over-declaring is the safe "
                                f"direction, so this never FAILs"})

    check_dependency_registry(findings, in_use)
    check_bootstrap_ids(findings)


def _systems_of_record_table(canon):
    """Just the rows of canonical-facts.md's "Systems of record" table.

    The anchor test used to run against the whole file, and the whole file says
    each of these names more than once for reasons that are not the table.
    `Grainger MCP` is in the Systems-of-record row AND in the punchout
    terminology row that explains the retired b2b path — so deleting the row the
    registry actually anchors on left the bond silently holding, which is the
    precise failure `dependency_registry_drift` exists to catch.
    """
    out, inside = [], False
    for line in canon.splitlines():
        if line.startswith("## "):
            inside = line.strip().lower() == "## systems of record"
            continue
        if inside and line.lstrip().startswith("|"):
            out.append(line)
    return "\n".join(out)


def check_dependency_registry(findings, in_use):
    """The registry is bonded to canon, so it cannot quietly become a third source of truth.

    canonical-facts.md's "Systems of record" table is the authority for what BBS's
    systems are called. Every registry entry claiming an anchor there must still
    find it (invariant 3, from the checker's side). An entry with no anchor is
    reported rather than invented — adding a row to company canon is Parker's,
    not a checker's.

    `in_use` is the set of ids some skill actually declares, so the "skills
    depend on this" half of system_not_in_canon is a statement the checker has
    grounds for rather than one it assumes from the registry's own contents.
    """
    canon_path = os.path.join(PLUGINS, "bbs-foundations", "skills", "bbs-claude-md-forge",
                              "references", "canonical-facts.md")
    try:
        with open(canon_path, encoding="utf-8") as fh:
            canon = fh.read()
    except OSError:
        return
    table = _systems_of_record_table(canon)
    if not table:
        findings.append({"level": "FAIL", "code": "dependency_registry_drift",
                         "where": rel(canon_path),
                         "msg": "no 'Systems of record' table found, so every registry anchor "
                                "is unverifiable. A fact with a checker is inseparable from its "
                                "checker — change both or neither"})
        return
    for sid, spec in sorted(EXTERNAL_SYSTEMS.items()):
        anchor = spec.get("canon")
        if anchor is None:
            if spec["kind"] in ("mcp", "connector", "service") and sid in in_use:
                findings.append({"level": "WARN", "code": "system_not_in_canon",
                                 "where": rel(canon_path),
                                 "msg": f"skills depend on the {sid!r} {spec['kind']}, but it is "
                                        f"not in the Systems of record table. Canon is the "
                                        f"authority for what BBS's systems are called; adding a "
                                        f"row to it is Parker's call, not a checker's"})
            continue
        if anchor not in table:
            findings.append({"level": "FAIL", "code": "dependency_registry_drift",
                             "where": rel(canon_path),
                             "msg": f"the dependency registry anchors {sid!r} on {anchor!r}, "
                                    f"which no longer appears in the Systems of record table. "
                                    f"A fact with a checker is inseparable from its checker — "
                                    f"change both or neither"})


def check_bootstrap_ids(findings):
    """Every `bootstrap` winget id must still be in scripts/bbs-setup.ps1.

    The other half of invariant 3. `cli_not_bootstrapped` decides whether to warn
    a rep purely from whether this registry wrote `None` — a hand-copied winget
    id with nothing checking it. Delete `OpenJS.NodeJS.LTS` from the bootstrap
    and, before this function, the checker stayed clean while the registry went
    on asserting `node` was installed for you.

    `caveat` is the other direction: the id IS in the script, and what it
    installs still is not what the skills invoke. Reported once per system,
    because it is a fact about the system.
    """
    setup = os.path.join(ROOT, "scripts", "bbs-setup.ps1")
    try:
        with open(setup, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        findings.append({"level": "WARN", "code": "bootstrap_unreadable",
                         "where": "scripts/bbs-setup.ps1",
                         "msg": "cannot be read, so no registry bootstrap id is verifiable "
                                "and cli_not_bootstrapped is reporting from an unchecked list"})
        return
    for sid, spec in sorted(EXTERNAL_SYSTEMS.items()):
        boot = spec.get("bootstrap")
        if boot and not re.search(r"Id\s*=\s*'%s'" % re.escape(boot), text):
            findings.append({"level": "FAIL", "code": "bootstrap_registry_drift",
                             "where": "scripts/bbs-setup.ps1",
                             "msg": f"the dependency registry says {sid!r} is installed by "
                                    f"winget id {boot!r}, which this script no longer installs. "
                                    f"cli_not_bootstrapped stays silent for {sid!r} on the "
                                    f"strength of that id, so the two must change together"})
        if boot and spec.get("caveat"):
            findings.append({"level": "WARN", "code": "bootstrap_caveat",
                             "where": "scripts/bbs-setup.ps1",
                             "msg": f"{sid!r} is treated as bootstrapped via {boot!r}, with a "
                                    f"caveat: {spec['caveat']}"})


def requirements_table(skills):
    """The 'can I run this?' view, derived at read time and never stored twice.

    For `requires:`, absent, malformed and empty are three different answers and
    this table used to print all three as "—", which is the exact conflation
    `missing_requires` exists to prevent, committed by the output the reader is
    most likely to see. It matters beyond tidiness: the CI job publishes this
    table in a `continue-on-error` step, so on a PR that FAILs `missing_requires`
    the summary would still tell the reader that skill needs nothing installed.

    `degrades-without:` is different and is rendered differently. It is an
    optional key with no completeness check behind it, so an absent one really
    does mean "nothing optional here" and claiming it is an unanswered question
    would be its own false distinction.
    """
    rows = []
    for name, s in sorted(skills.items()):
        meta = s["meta"]

        def fmt(key, required):
            vals, err = _declared(meta, key)
            if err:
                return "MALFORMED — see the FAIL above; this skill's needs are unknown"
            if vals is None:
                return (f"NOT DECLARED — no {key}: key, so this is an unanswered "
                        f"question and not an empty list") if required else "nothing"
            return ", ".join(f"{i} ({EXTERNAL_SYSTEMS[i]['kind']})"
                             if i in EXTERNAL_SYSTEMS else f"{i} (UNKNOWN)"
                             for i in vals) or "nothing"
        rows.append((s["plugin"], name,
                     fmt("requires", True), fmt("degrades-without", False)))
    return sorted(rows)


# The name of the retired third-party injection plugin, assembled so this file is not
# itself a hit for the scan below. Parker ruled it out 2026-09-28: it kept a
# per-machine copy of the doctrine tables and needed a manual onboarding step, so the
# truth lived in three places. The doctrine now rides the plugins' own hooks.
RETIRED_PLUGIN = "skill-" + "bus"

# Where a doctrine hook keeps its subscriptions, relative to the plugin root. The
# hook script reads this same file; the checker never carries a copy of the table.
DOCTRINE_TABLE = os.path.join("hooks", "doctrine", "subscriptions.json")
# The same logic twice, for a machine with PowerShell and one with only python3. Each
# ships in every plugin that carries a table, and every copy must be byte-identical.
DOCTRINE_SCRIPTS = (os.path.join("hooks", "doctrine.ps1"), os.path.join("hooks", "doctrine.py"))


def _hook_command_paths(data):
    """Every ${CLAUDE_PLUGIN_ROOT}/... path a hooks.json names, in command or args."""
    out = []
    pat = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\s\"']+)")
    for event, groups in (data.get("hooks") or {}).items():
        for group in groups or []:
            for hook in (group.get("hooks") or []):
                strings = [hook.get("command") or ""] + list(hook.get("args") or [])
                for s in strings:
                    out += pat.findall(s)
    return out


def check_doctrine_hooks(findings, skills):
    """Doctrine rides native plugin hooks; prove every piece of that wiring exists.

    A subscription naming a skill that does not exist, an insert whose file is not
    on disk, a hooks.json that does not parse, or a script path that resolves only
    on the author's machine all fail the same way: the doctrine silently never
    fires, and the skill runs without its guardrail text. This is the replacement
    for the old subscription check, plus the file-level facts the old plugin used
    to own. Counter-example awareness is not needed here: these are structured
    files, not prose.
    """
    def F(code, where, msg):
        findings.append({"level": "FAIL", "code": code, "where": where, "msg": msg})

    local_plugins = {d for d in os.listdir(PLUGINS)
                     if os.path.isdir(os.path.join(PLUGINS, d))}

    # Every hooks.json parses and its script paths exist under the plugin.
    for plugin in sorted(local_plugins):
        hooks = os.path.join(PLUGINS, plugin, "hooks", "hooks.json")
        if not os.path.isfile(hooks):
            continue
        try:
            with open(hooks, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as exc:
            F("hook_unparseable", rel(hooks), f"{exc}; no hook in this plugin fires")
            continue
        for p in _hook_command_paths(data):
            if not os.path.isfile(os.path.join(PLUGINS, plugin, p)):
                F("hook_script_missing", rel(hooks),
                  f"names ${{CLAUDE_PLUGIN_ROOT}}/{p}, which does not exist in "
                  f"plugins/{plugin}; the hook errors on every call")

    # Every doctrine table resolves.
    scripts = {}
    for plugin in sorted(local_plugins):
        table = os.path.join(PLUGINS, plugin, DOCTRINE_TABLE)
        if not os.path.isfile(table):
            continue
        where = rel(table)
        for script_rel in DOCTRINE_SCRIPTS:
            script = os.path.join(PLUGINS, plugin, script_rel)
            if os.path.isfile(script):
                with open(script, "rb") as fh:
                    scripts.setdefault(script_rel, {})[plugin] = fh.read()
            else:
                F("doctrine_script_missing", where,
                  f"plugins/{plugin}/{script_rel} is missing; the table is never read "
                  f"on a machine whose only interpreter is that one")
        hooks = os.path.join(PLUGINS, plugin, "hooks", "hooks.json")
        if not os.path.isfile(hooks):
            F("doctrine_hook_unwired", where,
              f"plugins/{plugin}/hooks/hooks.json is missing; nothing runs the script")
        try:
            with open(table, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as exc:
            F("doctrine_table_unparseable", where, str(exc))
            continue
        inserts = data.get("inserts") or {}
        if not isinstance(inserts, dict) or not inserts:
            F("doctrine_table_empty", where, "no inserts defined")
            continue
        for name, spec in inserts.items():
            fn = (spec or {}).get("file") if isinstance(spec, dict) else None
            if not fn:
                F("doctrine_file_unnamed", where, f"insert {name!r} names no file")
                continue
            path = os.path.join(os.path.dirname(table), fn)
            if not os.path.isfile(path):
                F("doctrine_file_missing", where,
                  f"insert {name!r} points at {fn!r}, which does not exist beside the table")
            elif os.path.getsize(path) == 0:
                F("doctrine_file_empty", where, f"insert {name!r}'s file {fn!r} is empty")
        used = set()
        for sub in (data.get("subscriptions") or []):
            insert, target = sub.get("insert"), sub.get("on", "")
            if insert not in inserts:
                F("doctrine_sub_unknown_insert", where,
                  f"subscription on {target!r} names insert {insert!r}, which the table "
                  f"does not define")
            used.add(insert)
            if not target:
                F("doctrine_sub_no_target", where, f"subscription for {insert!r} has no on:")
                continue
            if ":" not in target or "*" in target:
                continue          # bare or wildcard pattern; nothing to resolve
            tplugin, _, skill = target.partition(":")
            if tplugin not in local_plugins:
                continue          # pinned external plugin; not ours to resolve
            s = skills.get(skill)
            if s is None:
                cmd = os.path.join(PLUGINS, tplugin, "commands", f"{skill}.md")
                if os.path.isfile(cmd):
                    continue
                F("doctrine_sub_dangling", where,
                  f"subscribes to {target!r}, but {tplugin!r} has no skill or command "
                  f"named {skill!r}; doctrine silently never fires")
            elif s["plugin"] != tplugin:
                F("doctrine_sub_wrong_plugin", where,
                  f"subscribes to {target!r}, but {skill!r} lives in {s['plugin']!r}; "
                  f"the match is on plugin:skill")
        for name in sorted(set(inserts) - used):
            findings.append({"level": "WARN", "code": "doctrine_insert_unused",
                             "where": where,
                             "msg": f"insert {name!r} has no subscription; it never fires"})

    # The script is the same code in every plugin that carries it. Two copies of a
    # matcher is a drift risk; a checker that fails on the drift makes it a fact.
    for script_rel, copies in scripts.items():
        if len(copies) < 2:
            continue
        first = sorted(copies)[0]
        for plugin in sorted(copies)[1:]:
            if copies[plugin] != copies[first]:
                F("doctrine_hook_drift", rel(os.path.join(PLUGINS, plugin, script_rel)),
                  f"differs from plugins/{first}/{script_rel}; the copies must be "
                  f"byte-identical, fix one and copy it")


def check_retired_plugin_refs(findings):
    """The retired injection plugin must not creep back into anything live.

    Scanned repo-wide with the usual exemptions: the archive dirs and the session
    records are history and may name it; this file assembles the name from parts.
    Prose naming it in order to say it is gone — the runbook telling Parker to
    uninstall it, the steward log recording the ruling — is correct content. The
    exemption here is the same-sentence form, not the proximity form: an
    instruction to run it two sentences after an unrelated "never" is still an
    instruction to run it.
    """
    pat = re.compile(re.escape(RETIRED_PLUGIN), re.I)
    for path in walk(ROOT, (".md", ".json", ".py", ".ps1", ".mdc", ".yml", ".yaml",
                            ".txt", ".js", ".mjs")):
        r = rel(path)
        if is_archive(path) or is_narrative(path) or r == "scripts/check_marketplace.py":
            continue
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        for m in pat.finditer(text):
            if is_counter_example_in_sentence(text, m.start()):
                continue
            line = text[:m.start()].count("\n") + 1
            findings.append({"level": "FAIL", "code": "retired_plugin_ref",
                             "where": f"{r}:{line}",
                             "msg": f"names {m.group(0)!r}, which is retired (Parker, "
                                    f"2026-09-28); doctrine rides the plugins' own "
                                    f"hooks/hooks.json now"})
    # .gitignore is not in the suffix list above and is the one place it hid.
    gi = os.path.join(ROOT, ".gitignore")
    if os.path.isfile(gi):
        with open(gi, encoding="utf-8", errors="replace") as fh:
            for n, line in enumerate(fh, 1):
                if pat.search(line):
                    findings.append({"level": "FAIL", "code": "retired_plugin_ref",
                                     "where": f".gitignore:{n}",
                                     "msg": f"ignores a {RETIRED_PLUGIN} artifact; the "
                                            f"plugin is retired and writes nothing"})


# What Claude loads while a skill or command runs on a rep's machine. A plugin's
# README.md and docs/ ship too, but nothing reads them mid-run unless a runtime
# file sends Claude there with ${CLAUDE_PLUGIN_ROOT}/..., and those targets are
# added to the scan (the coach skill reads its docs/TOOLKIT.md that way).
RUNTIME_DIRS = ("skills", "commands", "agents", "hooks", "references")

# Files at the repo root that do not ship. Written as a code span they are a
# pointer to this repo's file. Bare, "an AGENTS.md" is a kind of file the forge
# writes and audits, so only the code-span form counts.
REPO_ROOT_FILES = ("AGENTS.md", "HANDOFF.md", "REGISTRY.md")
REPO_ONLY_TOKEN = re.compile(
    r"(?<![\w/.$}-])(docs/[\w./-]+?\.md)(?!\w)|`(%s)`" % "|".join(re.escape(f) for f in REPO_ROOT_FILES))

# A sentence that says the file is not on this machine is correct content.
REPO_ONLY_MARK = re.compile(
    r"marketplace repo|not on (?:your|this|a rep'?s?) machine|"
    r"maintainers?(?: only|'? record)|(?:does not|doesn't|do not|don't) ship|"
    r"not in (?:this|the) plugin", re.I)

# Runtime files written to run inside a clone of this repo, where docs/ and the
# root files are present. Each entry says why.
RUNS_IN_REPO = {
    "plugins/bbs-foundations/commands/bbs-commons-add.md":
        "pins an external plugin into this repo and opens a PR; it says to run in the "
        "bbs-claude-marketplace repo",
}

# ${CLAUDE_PLUGIN_ROOT} is the plugin's own folder in the plugin cache. The cache
# holds plugin folders only, so a path that climbs out of it finds nothing.
ESCAPES_PLUGIN_ROOT = re.compile(r"\$\{?CLAUDE_PLUGIN_ROOT\}?[\\/]\.\.")


def _runtime_files():
    """Yield (path, plugin_root) for every file Claude reads during a run."""
    seen = set()
    for plugin in sorted(os.listdir(PLUGINS)):
        proot = os.path.join(PLUGINS, plugin)
        if not os.path.isdir(proot):
            continue
        for sub in RUNTIME_DIRS:
            for path in walk(os.path.join(proot, sub), (".md", ".mdc")):
                seen.add(path)
                yield path, proot
    # A plugin doc becomes runtime content when a runtime file points Claude at it.
    for path, proot in [(p, os.path.join(PLUGINS, rel(p).split("/")[1])) for p in list(seen)]:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for m in re.finditer(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+\.mdc?)", fh.read()):
                target = os.path.normpath(os.path.join(proot, m.group(1)))
                if (target.startswith(proot + os.sep) and os.path.isfile(target)
                        and target not in seen):
                    seen.add(target)
                    yield target, proot


def check_repo_only_pointers(findings):
    """Nothing a rep's Claude reads mid-run may send it to a file that does not ship.

    The plugins reach a rep's machine; this repo's docs/ and its root files do not.
    Aanya's run reported "STEWARD.md was not available on this machine": canon,
    which /ca-rfq reads on every run, and the DSH packet stub both named
    docs/STEWARD.md as where the answer was. The quote builder did the same with
    AGENTS.md on every quote. A pointer is flagged only when its path exists at
    this repo's root and not inside the plugin making it, so a plugin's own
    docs/TOOLKIT.md passes and another repo's docs/ is not this check's business.
    Exempt only when the sentence naming the file says it does not ship. The general
    counter-example words are not enough here (see the comment at the exemption).
    """
    for path, proot in _runtime_files():
        r = rel(path)
        if r in RUNS_IN_REPO:
            continue
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        for m in REPO_ONLY_TOKEN.finditer(text):
            target = m.group(1) or m.group(2)
            if os.path.exists(os.path.join(proot, target)):
                continue
            if not os.path.exists(os.path.join(ROOT, target)):
                continue
            # Only an explicit "not on this machine" sentence exempts. The general
            # counter-example words do not: "Do not guess the signer; the answer is in
            # docs/STEWARD.md" is a pointer, and "never" let TOOLKIT.md:15 through.
            if _sentence_matches(text, m.start(), REPO_ONLY_MARK):
                continue
            line = text[:m.start()].count("\n") + 1
            findings.append({"level": "FAIL", "code": "repo_only_pointer",
                             "where": f"{r}:{line}",
                             "msg": f"sends Claude to {target}, which is in this repo and "
                                    f"not in the plugin, so on a rep's machine it does not "
                                    f"exist and the run reports a missing file. Put the "
                                    f"fact in a file that ships and point there, or say in "
                                    f"the same sentence that it is in the marketplace repo"})
        for m in ESCAPES_PLUGIN_ROOT.finditer(text):
            line = text[:m.start()].count("\n") + 1
            findings.append({"level": "FAIL", "code": "path_escapes_plugin_root",
                             "where": f"{r}:{line}",
                             "msg": "climbs out of ${CLAUDE_PLUGIN_ROOT}. An installed "
                                    "plugin lives alone in the plugin cache, so nothing "
                                    "beside or above it is this repo; the path never "
                                    "resolves on a rep's machine"})


BC_CONNECTION = os.path.join(PLUGINS, "bbs-sales", "skills", "bc-item-entry", "references",
                             "bc-connection.json")
BC_CONNECTION_KEYS = ("tenantId", "clientId", "environment", "companyId")
GUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
# An Entra client secret value: three chars, a digit, "Q~", then 31-34 more. Not the
# string CLIENT_SECRET=, which prose uses in order to say "never commit one"; the
# value's own shape, which prose has no reason to contain.
ENTRA_SECRET_SHAPE = re.compile(r"[A-Za-z0-9_~.]{3}\dQ~[A-Za-z0-9_~.-]{31,34}")
SECRET_SCAN_SKIP_EXT = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".woff", ".woff2", ".ttf", ".ico",
                        ".zip", ".pyc"}


def check_bc_connection(findings):
    """The connection file bc-item-entry ships: exactly four keys, every GUID well formed.

    The script stops on a fifth key at run time; this stops the commit that adds one, so a
    client secret pasted "for now" never reaches a rep's plugin cache. A missing file is
    not a FAIL here (the skill's own tests cover that) but a present one must be clean.
    """
    if not os.path.isfile(BC_CONNECTION):
        return
    where = rel(BC_CONNECTION)
    try:
        with open(BC_CONNECTION, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        findings.append({"level": "FAIL", "code": "bc_connection_unparseable", "where": where, "msg": str(exc)})
        return
    if not isinstance(data, dict):
        findings.append({"level": "FAIL", "code": "bc_connection_shape", "where": where,
                         "msg": "must be a JSON object"})
        return
    extra = sorted(set(data) - set(BC_CONNECTION_KEYS))
    missing = [k for k in BC_CONNECTION_KEYS if not str(data.get(k) or "").strip()]
    if extra:
        findings.append({"level": "FAIL", "code": "bc_connection_extra_key", "where": where,
                         "msg": f"carries {extra}; only {list(BC_CONNECTION_KEYS)} are allowed. This file "
                                f"holds connection values and never a secret or a company name"})
    if missing:
        findings.append({"level": "FAIL", "code": "bc_connection_missing_key", "where": where,
                         "msg": f"missing {missing}"})
    for k in ("tenantId", "clientId", "companyId"):
        v = str(data.get(k) or "")
        if v and not GUID.match(v):
            findings.append({"level": "FAIL", "code": "bc_connection_bad_guid", "where": where,
                             "msg": f"{k} is not a well-formed GUID"})
    if "environment" in data and not isinstance(data["environment"], str):
        findings.append({"level": "FAIL", "code": "bc_connection_shape", "where": where,
                         "msg": "environment must be a string"})


def check_entra_secret_shapes(findings):
    """No value shaped like an Entra client secret anywhere under plugins/.

    Searching for the string CLIENT_SECRET= finds prose that says never to commit one and
    misses a value pasted under another name. The shape of the value itself has no reason
    to appear in a skill, so a match is a FAIL with no counter-example exemption.
    """
    for dirpath, dirnames, filenames in os.walk(PLUGINS):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "__pycache__")]
        for fn in filenames:
            if os.path.splitext(fn)[1].lower() in SECRET_SCAN_SKIP_EXT:
                continue
            path = os.path.join(dirpath, fn)
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            for m in ENTRA_SECRET_SHAPE.finditer(text):
                line = text[:m.start()].count("\n") + 1
                findings.append({"level": "FAIL", "code": "entra_secret_shape",
                                 "where": f"{rel(path)}:{line}",
                                 "msg": "a value shaped like an Entra client secret. Secrets never ship in "
                                        "a plugin; rotate it, then remove it"})
                break


def check_counts(findings, skills):
    """A skill count written into a README badge is a fact, and facts drift.

    Every one of these was wrong at some point: the sales badge said 14 after the
    consolidation left 10, and the foundations badge said 1 when it had 2.
    """
    actual = {}
    for plugin in sorted(os.listdir(PLUGINS)):
        sdir = os.path.join(PLUGINS, plugin, "skills")
        if os.path.isdir(sdir):
            actual[plugin] = len([d for d in os.listdir(sdir)
                                  if os.path.isfile(os.path.join(sdir, d, "SKILL.md"))])
    badge = re.compile(r"badge/skills-(\d+)-")
    for plugin, n in actual.items():
        readme = os.path.join(PLUGINS, plugin, "README.md")
        if not os.path.isfile(readme):
            continue
        with open(readme, encoding="utf-8") as fh:
            text = fh.read()
        for m in badge.finditer(text):
            claimed = int(m.group(1))
            if claimed != n:
                line = text[:m.start()].count("\n") + 1
                findings.append({"level": "FAIL", "code": "skill_count_wrong",
                                 "where": f"{rel(readme)}:{line}",
                                 "msg": f"badge claims {claimed} skills; {plugin} has {n}"})


def check_marketplace_manifest(findings):
    manifest = os.path.join(ROOT, ".claude-plugin", "marketplace.json")
    try:
        with open(manifest, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        findings.append({"level": "FAIL", "code": "manifest_unparseable",
                         "where": rel(manifest), "msg": str(exc)})
        return
    listed = set()
    for p in data.get("plugins", []):
        src = p.get("source") or ""
        if isinstance(src, str) and src.startswith("./plugins/"):
            listed.add(src.rsplit("/", 1)[-1])
        elif p.get("name"):
            listed.add(p["name"])
    on_disk = {d for d in os.listdir(PLUGINS)
               if os.path.isdir(os.path.join(PLUGINS, d))}
    for missing in sorted(on_disk - listed):
        findings.append({"level": "WARN", "code": "plugin_not_listed",
                         "where": rel(manifest),
                         "msg": f"plugins/{missing} exists but is not in marketplace.json"})


def main():
    ap = argparse.ArgumentParser(description="BBS marketplace structural checks")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--requirements", action="store_true",
                    help="print what each skill needs installed, and exit")
    args = ap.parse_args()

    if args.requirements:
        skills, _ = load_skills()
        rows = requirements_table(skills)
        w = max(len(r[1]) for r in rows) if rows else 10
        plugin = None
        for pl, name, req, opt in rows:
            if pl != plugin:
                plugin, _ = pl, print(f"\n{pl}")
            print(f"  {name:<{w}}  requires: {req}")
            if opt != "nothing":
                print(f"  {'':<{w}}  degrades without: {opt}")
        # This footer once said python-package was installed by bbs-setup.ps1 when
        # the script installed no pip package at all, and later that macOS got none
        # after bbs-setup.sh had started installing them. It names the packages
        # rather than claiming the kind. Change it with either script.
        bootstrapped = sorted(k for k, v in EXTERNAL_SYSTEMS.items()
                              if v["kind"] == "cli" and v.get("bootstrap"))
        byhand = sorted(k for k, v in EXTERNAL_SYSTEMS.items()
                        if v["kind"] == "cli" and not v.get("bootstrap"))
        pad = "\n" + " " * 8
        print(f"\n{len(rows)} skill(s). How each kind gets onto a rep's machine:\n")
        print("  mcp, connector, service")
        print("        Installed per account, not per machine. Nothing in this repo"
              + pad + "installs them.")
        print("  cli")
        print(f"        scripts/bbs-setup.ps1 (winget, Windows) covers: "
              f"{', '.join(bootstrapped)}." + pad
              + "scripts/bbs-setup.sh (Homebrew, Mac) installs the same; its python3 is"
              + pad + "the Xcode command-line tools', which it asks for when missing." + pad
              + f"On the rep to install by hand: {', '.join(byhand)}.")
        print("  python-package, npm-package")
        print("        Both bootstraps install pypdf, pymupdf, openpyxl, msal, msal-extensions"
              + pad + "(pip) and docx and pptxgenjs (npm, with NODE_PATH set: the Windows user environment, or"
              + pad + "~/.zprofile on a Mac) \u2014 on Windows often only after the rerun it asks"
              + pad + "for. Anything else is on the rep; what saves them is that every import"
              + pad + "in the tree is guarded and fails with the install command to run"
              + pad + "rather than a traceback.")
        for sid, spec in sorted(EXTERNAL_SYSTEMS.items()):
            if spec.get("caveat"):
                print(f"\n  caveat \u00b7 {sid}: {spec['caveat']}.")
        sys.exit(0)

    findings = []
    skills = check(findings)
    fails = [f for f in findings if f["level"] == "FAIL"]
    warns = [f for f in findings if f["level"] == "WARN"]

    if args.json:
        print(json.dumps({"skills": len(skills), "findings": findings,
                          "fails": len(fails), "warns": len(warns)}, indent=2))
    else:
        for f in findings:
            print(f"{f['level']:4} {f['code']:<28} {f['where']}\n       {f['msg']}")
        print(f"\n{len(skills)} skill(s) · {len(fails)} FAIL · {len(warns)} WARN")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
