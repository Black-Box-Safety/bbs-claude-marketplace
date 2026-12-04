# Steward — how a work session runs

The operating manual for `.claude/agents/steward.md`. Read `AGENTS.md` first.

---

## The loop

```
scope → brief → dispatch worker → worker opens PR
      → steward reviews with a fresh reviewer
      → findings back to the SAME worker → worker tends
      → Rex clears → steward brings cleared PRs to Parker → merged on Parker's Allow
```

Four properties make it worth running:

- **A session ends at a PR, not a merge.** The agent that wrote the change never approves
  it.
- **The reviewer did not write the code, and Parker approves every merge.** An agent may
  merge a PR that Rex cleared, with CI green and no conflict, and the merge waits for
  Parker's own Allow click; auto-merge stays denied (ruled 2026-11-13, "A merge waits for
  Parker's Allow", superseding R1).
- **Findings return to the original worker**, which still holds the context. A fresh
  session re-deriving the change is slower and gets it less right.
- **The steward is woken by the PR**, not by polling. Subscribe to PR activity when the
  worker opens it.

### Commands

```bash
python3 scripts/check_marketplace.py            # every PR, must exit 0
/code-review <PR> high                          # the independent review
cd docs/evals && python3 discriminate.py \      # only if descriptions changed
  --skills skills.json --queries queries-routing.json \
  --runs 5 --workers 4 --anonymize --out /tmp/r.json
```

`--workers 4`, never 10 — the harness throttles and returns spurious `__none__`. A cluster
of `__none__` across unrelated queries is throttling; a real routing defect names the
wrong skill and reproduces in isolation.

---

## Tonight's slices

In dependency order. Each is one session.

### 0 — Land PR #12 *(blocks everything; do this first)*

It carries the consolidation, the model-ID propagation fix, the invariant checker and the
signature-doctrine change. Everything else branches off an unmerged base until it lands.

Those five findings are cleared, and so are the six the independent review then raised in
the consolidation itself — the inverted DWR de-duplication rule, the demoted
"stop parsing before Recently Viewed" instruction, the CUF statement described as a vendor
constant, the dropped Grainger substitution and pack-size rules, the signature reversal
that never reached `ca-form-filler`'s Path B, and two `STD 1000` survivors. The routing
eval was re-run on the fixed harness: 24/24, artifact committed.

Two of the review's findings were **open for Parker** and deliberately not changed — the
SB checkbox on CDCR Packet B, and whether Grainger at-cost is a reversal of the old margin
practice. Both are certification or pricing rulings on binding documents.

- **SB checkbox on CDCR Packet B — RULED 2026-09-22.** Parker ruled in session that OSDS
  2009473 carries DVBE only and BBS is not a California small business, having exceeded the
  state SB revenue threshold. The box is **`/Off`**, which is what `fill_obs_packet.py:138`
  already writes and what `docs/archive/superpowers/specs/2026-09-16-ca-form-filler-packet-profiles-design.md:111`
  specifies. Closed — `/ca-rfq` Gate 1 no longer stops on it. Fact and reasoning:
  `plugins/bbs-foundations/skills/bbs-claude-md-forge/references/canonical-facts.md`,
  "Small-business status is channel-dependent".
- **Grainger at-cost vs the old margin practice — RULED 2026-09-18 and confirmed
  2026-09-28 for California state agencies; primes RULED 2026-09-28; other channels
  OPEN.** Parker, in session, 2026-09-28: "confirmed" (to the at-cost rule; recorded only for
  California state agencies — CA state schedules and the NASPO ValuePoint CA MRO LPA —
  until the open question below is answered), and on primes: "For primes,
  grainger products can be increased. reps should ask for a discount from our grainger
  account manager first." So on a prime (e.g. Bechtel) Grainger lines may be marked up:
  the rep asks BBS's Grainger account manager for a discount first, prices from the
  discounted cost, and applies whatever markup the rep chooses — no figure is set, and
  none is invented. **Still open for Parker:** national and local cooperative contracts,
  direct federal and private. **Ask:** are national cooperative contracts (Sourcewell,
  NPPGov, UC/OMNIA) at cost? A draft of this PR had put "cooperative contracts" in the
  at-cost row, which Parker did not rule; review caught it and it was narrowed.
  The single home is `canonical-facts.md`, "Grainger sell rule, by channel" (the Systems
  of record Grainger row points there); `grainger-pricing` §2 points at it, reminds the rep
  on a prime to request the discount first and offers to write the request (never sends,
  never invents a discount). The quote builder's per-quote `pricing.graingerAtCost` (PR
  #34) follows it: `true` on a California state-schedule / NASPO LPA quote, `false` on a
  prime. PR #34 restates the rule (`spec-schema.md:30`, `:126`, `SKILL.md:142`, "not ruled
  for primes"); it merges after this PR and is to repoint at canon.
  An earlier version of this entry said every live file "agrees" with an unconditional
  at-cost rule; since the prime ruling that is no longer the test. Scoped to California
  state / NASPO and therefore still correct: `naspo-quote`, `ca-rfq-intake`, the
  `bbs-sales` README, `supply-lane-tuning`, `quote-bot`, `bbs-order-reconciliation`
  ("on these accounts"). Stated unconditionally and corrected in PR #36:
  `grainger-pricing` §2 and `bbs-doctrine.md` rule 19 (now a pointer). **Still unconditional, not edited
  here:** the managed `claudeMd` in `bbs-foundations/docs/bbs-managed-settings.json` ("BBS
  sells Grainger at cost") — a managed artifact, so it needs its own PR with a second
  reviewer and then Parker's re-paste. `bbs-quote-builder`'s 20% gross-margin house
  default (`SKILL.md:69-71`) is being changed by a separate worker (PR #34).

**Done:** findings cleared, `check_marketplace.py` exits 0, fresh review is clean, PR
merged, the six verified-dead branches deleted (`v1.1` held back — it reads as a version
marker; ask Parker).

### 1 — FY26/27 BPO list *(operationally urgent)*

`dgs-bpo-item-check` bundles `Final_BPO_Item_List_25-26B.xlsx` and says it covers
"calendar years 2025 and 2026 only." California FY26/27 began 1 July 2026. **A rep
checking today is checking last year's list**, and Aanya's version adds alternates on a
miss plus restricted-item alerts that production does not have.

Needs the FY26/27 list from Aanya's bundle. **Escalate if it is not available** — do not
synthesize a list.

**Decision 2026-09-28 (still BLOCKED on Aanya).** Parker, in session: "Aanya will
provide." Until she does, `dgs-bpo-item-check` keeps the FY25–26 list, and every answer
opens with the list it checked against plus a `⚠ STALE LIST` line once that fiscal year has
ended (`check_items.py`, `BPO_LIST_*`). The constants are now checked against the bundle:
the script exits 1 unless the named source file is in `assets/`, its name carries the FY
token, the years are consecutive, the dates are that fiscal year, and both asset files
match fingerprints stored beside the constants (`test_check_items.py`). No list is synthesized.

**Done:** current list bundled, alternates-on-miss and restricted-item alerting present,
coverage note accurate.

### 2 — One trigger, end to end *(built; PR #14 in review)*

The now-retired `/ca-rfq-log` and `/ca-rfq-quote` each **paraphrased** their skill's body —
they did not restate it verbatim, as an earlier draft of this slice said. The difference
made the case stronger: a verbatim copy is merely redundant and drift is visible in a diff,
whereas a paraphrase can silently disagree with the skill it paraphrases, and those two
already did. Parker wanted one trigger that completes documents and signs.

`/ca-rfq` is that trigger, built as an orchestration contract — **order and gates only, no
restated steps** — running intake → recognize customer/packet → extract → price → quote →
fill and sign → verify → deliver. Both commands are gone and every live pointer is
repointed, including the `claudeMd` block in `bbs-managed-settings.json`.

**Done:** one command, no duplicated skill bodies, the routing eval still green — not
re-run, because no skill `description:` changed and commands never enter
`docs/evals/skills.json`. `check_marketplace.py` now FAILs on a surviving pointer to a
retired *command*, not only to a retired skill.

**Not done here:** review and merge of PR #14. It edits a managed artifact, so it needs the
second reviewer that rule already requires. The command's behaviour on a live RFQ is
unverified — no session has run it against a real buyer folder.

### 3 — Packet profiles in `ca-form-filler`

Generalize Path A from one hard-coded packet to a profile set keyed on **customer
recognition**: `references/packets/{obs-4007b,dsh-general,dsh-atascadero}.md`. Recognition
matches text in the PDF — deterministic, unlike sibling skills competing on descriptions.
This is where Aanya's DSH iterations land: as profiles, not as skills.

**Done:** profile contract documented, OBS migrated to it, a second profile added, adding
a third needs no change to `SKILL.md`.

### 4 — Aanya's bundle

12 skills; 7 she asks to keep callable. Her genuinely personal parts stay personal — her
Excel format, her SQ+10-digit convention. The shared substance folds into the meta skills.
`daily-forms` has a **scheduled task** running off it; moving it breaks a live automation.
`grainger-sourcing-quote-builder` depends on "Kim's skill", so a third person's work is in
scope.

Enrich the Grainger sourcing/LPA-request skill from real examples in Parker's sent mail to
`customersupport@grainger.com` and to Grainger reps (Monica Flores, Phillip Barrile) — he
authorized that search.

**Done:** each of the 12 is folded, kept personal, or explicitly deferred with a reason.

### 5 — Dependency completeness

Every skill declares the connectors, MCPs and CLI tools it needs, machine-checked, so a
rep can tell before installing whether a job will run on their machine.

**Done:** `check_marketplace.py` fails on an undeclared dependency.

---

## Adding a skill from outside

`awesome-claude-skills` (ComposioHQ) and similar lists are candidate sources, not an
install path.

**Their install guidance is a user-level copy into `~/.config/claude-code/skills/`. Do not
follow it.** That is precisely the pattern that produced this company's 15 shadowed
personal skills, where the maintained marketplace copy loses to a stale local one. Route
every candidate through `docs/COMMONS.md` instead: propose, review, **pin** the upstream,
never vendor it, then `claude plugin validate . --strict`.

Candidates from that list worth a look, none yet reviewed: `brainstorming` (fits the
spec-then-plan discipline), `mercury-mcp` (multi-agent coordination), `postgres`
(read-only SQL for the supplier/catalog work), `kaizen`, `csv-data-summarizer`. Skip
`google-workspace-skills` — BBS is Microsoft 365.

---

## Build discipline

For anything that is a build rather than an edit, write the spec to
`docs/superpowers/specs/` and the plan to `docs/superpowers/plans/` before implementing,
and reference both from the PR. The repo already works this way.

When the work a spec and plan describe is finished (its last PR merged, or the work
dropped), move both to `docs/archive/superpowers/` in the next docs PR and repoint every
live link to them in the same PR. A spec whose work is still open stays in
`docs/superpowers/`. RULED 2026-11-12, Parker, in session: "Yes do both", answering whether
to add this rule; the archive layout is the one #91 chose.

Full `superpowers` is ruled **Parker-only** (`docs/COMMONS.md`) because its session hook
injects a large mandatory block. Steward sessions may use it; never push it to rep
installs.

---

## Escalate, do not decide

Write it up with evidence and move to the next slice. Do not idle.

- Anything changing a binding document: a signer, a form ID, a certification claim, a
  price rule.
- Anything outside this repo: the account-synced personal skills, managed-settings
  deployment, connector assignment. **No repo change fixes these.**
- A business ruling — which workflow owns a step, whether a vehicle applies.
- Removing a control. Say it is wrong; do not delete it.

### Already open for Parker

- **Company memory loosened — RULED 2026-11-18.** Parker edited the managed `claudeMd` in the
  admin console and, asked whether to restore two rules it dropped, said: "I want them out, i
  want their to be more flexibility and i odnt care about the claim that mcuh. Reps know it and
  this is slowing us down." Then: "we dont need a PR just change any record in the git". What
  changed in company memory: (1) the sentence that BBS is not a California small business and
  never claims the 5% SB preference (SCM 1204) is gone; the intro and the certification line
  still say California is DVBE only, and canon is unchanged; (2) "Never release, send, or
  convert a quote, and never post a document" is gone from the Business Central line; the org
  instructions and `bc-quote-entry` still carry it; (3) Grainger at cost is scoped to California
  state government customers and adds "no freight" (canon's Grainger sell rule updated to match);
  "All-Grainger requests are NASPO -> Provision Connect" is gone; (4) the stale model-ID line is
  gone; (5) the AUP line adds inside sales from the Sentinel and State of CA Agencies folders and
  SCPRS and market data for deal-level pricing strategy (canon adds: market data shapes
  strategy, never a quoted number, which Parker chose). Committed straight to `main` at his
  instruction. **Open action for Parker:** re-paste `claudeMd` from `bbs-managed-settings.json`,
  because #102 widened its systems-of-record and customer-folder lines to the Sentinel desk after
  the 2026-11-18 paste.

- **A merge waits for Parker's Allow — RULED 2026-11-13, superseding R1 (2026-11-10).**
  Parker, in the session that built the sync slices: "you are permitted to do the merges and
  deletes of branches", then "I want to change the settings for myself across the entire
  ecosystem"; asked what a merge should require, he chose "Ask each time", and for scope
  "Every BBS repo". What changes: managed settings move the GitHub `merge_pull_request` tools
  and `gh pr merge` from `deny` to `ask`, and keep auto-merge (`enable_pr_auto_merge`,
  `gh pr merge --auto`) and `gh pr merge --admin` denied. Before asking, the agent confirms
  Rex (or the repo's named reviewer) cleared the PR, CI is green on its head and it has no
  conflict. An agent may delete a branch whose PR merged. Detail and rule names:
  `plugins/bbs-foundations/docs/MANAGED-SETTINGS.md`, "A merge waits for Parker's Allow".
  Other repos: bbs-shopify's own rule (its `docs/runbooks/git-and-release-hygiene.md` §2.2,
  Parker 2026-11-13) and bbs-bd-program's merge delegation to its steward already allow agent
  merges on Parker's word; both were blocked only by the org-wide deny, and the Allow click
  now sits on top of their own conditions. **Open actions for Parker:** (1) re-paste the
  managed settings from `bbs-managed-settings.json` in the admin console; (2) in the console,
  move the GitHub connector's `merge_pull_request` from blocked to ask (keep
  `enable_pr_auto_merge` blocked; `docs/ADMIN-RUNBOOK.md`). Until both are done, merge tools
  stay refused everywhere.

- **Folders replace the CRM as the pipeline record; dashboard and folder sync (PR #90) — RULED
  2026-11-12.** Parker, in session, 2026-11-12: "The dashboard and quote log should be connected.
  I want to move from the CRM being the statement of record to our folders." On PR #90's
  decisions (`docs/superpowers/specs/2026-11-12-dashboard-folder-sync-design.md` section 12),
  Parker, in the steward session, 2026-11-12: "i take your recommendations for all 0-10"; and in
  the PR #90 session the same day: "I confirm your recommendations." Ruled as recommended:
  0. **Scope of the ruling:** the deal folder (`RFQ.md` through `rfq_record.py`, plus the buyer's
     `quote-log.md`) owns working state including sent and outcome; Business Central owns money;
     the CRM is a cross-check until Quote Velocity switches (item 6), then history. Settles
     folder-first spec 9.1. Slice 1 does not change canon before this entry exists.
  1. **Fold:** person-run `/ca-rfq-fold` in the rep's own session, approval by name per batch. A
     routine at most proposes the batch and stays staged off.
  2. **Approval:** neither a dashboard click nor a Sent-mail match counts as the approval; the
     click is the rep's statement and the fold phrase is the approval. Revisit after 30 folds
     with no error.
  3. **Decision storage:** per rep (`data/users/<self>/decisions`), reps stay Viewer or
     Contributor, after a spike on a throwaway Dashboard artifact proves the page can write. If
     the spike fails, the clipboard command and no database.
  4. **Deal key on the page:** an opaque 8-hex key resolved locally through `deal_paths.json`,
     never the folder path (folder-first 13.6 over 5.4).
  5. **No answer:** proposed on the close-out list 30 days after sent (45 for competitive bids),
     folded only with the batch approval; never automatic.
  6. **Quote Velocity switch:** after 2 consecutive weeks where folder sent and CRM submitted
     agree within 1 per rep per week and at least 90% of in-scope deals since the back-fill carry
     a recorded sent date. Reps stop clicking CRM Submitted the next day.
  7. **quote-log.md columns:** the new columns apply going forward only; older rows untouched.
  8. **Cancelled solicitations:** add `cancelled` to the outcome enum in one place
     (`rfq_record.OUTCOMES`) with a checker fixture; until built, the fold holds a cancellation
     with a flag.
  9. **Refresh routine:** turned on once slice 7 passes.
  10. **Doctrine outside the repo:** Parker updates the organization instructions and managed
      memory line "Dynamics 365 Sales for pipeline" to "deal folders for working state; Dynamics
      365 for history" when slice 1 merges.

  **Spike for item 3, 2026-11-12 — passed.** Run on a throwaway Dashboard artifact at Parker's go,
  in the PR #90 session. Dashboard page code reached the database and the viewer's identity, and a
  click wrote a decision to the clicker's own area and read it back. At Contributor level a write to
  the own area is allowed and a write to a shared collection is refused. At Viewer level nothing can
  be written (owner-run; tested at those levels, not from a rep's browser; slice 7's first rep click confirms), so item 3's "Viewer or Contributor" holds only for **Contributor**: reps who click
  must be Contributors. This is a recorded fact, not a new ruling. Storage shape: collection
  `data/users/<self>`, record `decision-<deal8>-<field>`. Test records deleted.

  **Amendments, 2026-11-12.**
  - *Items 0 and 10, scope and wording — RULED.* Parker, in the steward session: "yes to both",
    to (a) deal folders replace Dynamics for California state RFQ working state only, for now;
    outreach, federal and local pipeline stay in Dynamics 365 Sales; and (b) the managed
    `claudeMd` line points to canon and does not restate the rule, reading exactly: "deal folders
    (RFQ.md, quote-log.md) for California state RFQ working state, sent and outcome included;
    what Dynamics 365 is still used for: bbs-foundations canonical-facts.md, Systems of record."
    On switch day, only canon changes. **Item 10's wording above is superseded by (b).**
  - *Item 8, cancelled without a sent date — RULED.* Parker, in the steward session: "YES".
    `cancelled` may be recorded without a dated `sent` row, the same as `no bid`
    (`rfq_record.OUTCOMES_WITHOUT_SENT`, #96; spec section 6.1).
  - *Where the ruling came from.* First said in the session that built the sales handbook
    (PR #88), it decides item 9.1 of the folder-first RFQ pipeline spec (cited from #77; original
    on SharePoint under State of CA Agencies `docs/superpowers/specs/`, scrubbed repo copy
    `docs/superpowers/specs/2026-10-30-rfq-pipeline-folder-first-design.md`, section 9 item 1).

  **Status of the doctrine update (slice 1, #94).** Every repo file that named Dynamics or the CRM
  as the pipeline record is updated in #94 except `scripts/check_marketplace.py:598`, a comment on
  the review side. The grep used on 2026-11-12:
  `git grep -n -i "statement of record\|pipeline of record\|system of record for pipeline\|Dynamics 365 for pipeline"`
  found `REGISTRY.md:28`, `docs/CURSOR-SETUP.md:92`, `plugins/bbs-foundations/docs/MANAGED-SETTINGS.md:110`,
  `plugins/bbs-foundations/docs/bbs-managed-settings.json:196` and `scripts/check_marketplace.py:598`.
  `ca-state-sales-grounding` is account-synced through Parker's claude.ai and not in git, so a grep
  cannot see it. The grep finds nothing in `workspace/DESK-CLAUDE-template.md`; check its CRM
  wording by hand at the restamp.

  **Open actions for Parker:**
  - Admin console: re-paste the `claudeMd` from `bbs-managed-settings.json` once #94 merges, and
    replace "Dynamics 365 Sales for pipeline." in the organization instructions with the (b)
    sentence above.
  - claude.ai: update the account-synced `ca-state-sales-grounding`.
  - SharePoint: restamp the desk-root `CLAUDE.md`.
  - Delete the throwaway artifact "SPIKE Decisions DB Test" when convenient.
- **`bbs-fill` into `bbs-sales`, gated by a hook; `bbs-tools` retired — RULED 2026-11-11.**
  Parker, in session: "Yes … to the tools fix as a separate slice". It approves moving the
  launcher out of `bbs-tools`' top-level `bin/` (claude.ai org sync rejects one) into
  `bbs-sales/scripts/`, replacing the PATH-name allow rule with a vetted-command PreToolUse
  hook (`fill-gate`), and retiring `bbs-tools`. Shipped as two PRs, which is sequencing inside
  this ruling (Rex, review of #85 at 8eff944): PR A (launcher, hook, skills) and PR B
  (retirement and re-paste, after `/bbs-checkup` check 12 passes on a rep machine). Design:
  `docs/superpowers/specs/2026-11-11-bbs-fill-into-bbs-sales.md`.
- **`bbs-quote-builder` retired; items then quotes in BC — RULED 2026-11-11.** Parker, in
  session, 2026-11-11: "I want to get rid of bbs quote builder and give reps the ability to
  make items then quotes in BC. That has been working." Relayed by the steward and confirmed
  by Parker in #68's worker session the same day. #68 replaces the old quote path: the skill
  is deleted, and the rep workflow is `bc-item-entry` for any missing item, `bc-quote-entry`
  for the sales quote and its lines, then BC's own print as the customer document, proofed
  per R5 and sent by the rep. Every live pointer is repointed. **Open action for Parker:**
  delete the account-synced `anthropic-skills:bbs-quote-builder` in claude.ai → Settings →
  Capabilities → Skills (`HANDOFF.md`); until then it keeps the retired path alive in Parker's
  sessions.
- **Quote creation moves into Business Central — RULED 2026-10-16; the skill is #68.** Parker,
  in session, while running the CAL FIRE Atwater helmet-cover RFQ: the customer quote is
  created as a BC sales quote, not rendered as a PDF in Claude, and an item already in BC is
  never re-created. What binds the skill is R2–R5 of 2026-11-10, below; not restated here.
  The skill is `plugins/bbs-sales/skills/bc-quote-entry/` (`SKILL.md`, `quote-rules.md`,
  `spec-schema.md`, `bc_quote_entry.py` and its tests), which replaces the per-deal scripts in
  `PM Claude/BC-Write-API`. Pointers, current to #68's head: the NASPO gate is per R3 (no
  `zeroMarginOk` on NASPO); Kim's 18 are read from
  `canonical-facts.md` by the test, not copied; the printout proof (R5) is in `SKILL.md` §7 and
  the commit output; the routing evals are `docs/evals/results-2026-11-11-*-anonymized.json`
  (a full run on the final description is still owed). **Open for Parker:** (a)
  SharePoint `BC-WRITE-SOP-RULES.md` §4.6–§4.7 still call the skill a follow-up. (b) No
  delegated sales-quote write has been proven under a rep-class permission set
  (`rep-setup.md` 5b covers the item write only).
  - **R5 covers CSU and UC — RULED 2026-11-12.** Parker, in session: "yes CSU and UC".
- **Maintainer-tier commons entries (`taste-skill`, PR #71) — RULED 2026-10-28.** Parker, in
  session, option (a): both bootstraps skip any `marketplace.json` entry keyworded
  `maintainer`, and Parker installs it on his own machine by hand. Managed settings are not
  touched (a `false` there would also block it for Parker). Record: `docs/COMMONS.md`,
  "Maintainer-tier entries"; `plugins/bbs-foundations/docs/MANAGED-SETTINGS.md`,
  `enabledPlugins` row.

- **Email signatures — RULED 2026-10-30.** Parker, in session, with his own Outlook
  signature export in hand. A rep's signature is their real Outlook rendering with the
  stacked logo from the marketing folder (`MARKETING/BBS Logo/.../Logos Color/Stacked/Logo
  Color Stacked 2.png`), read out of their sent mail and kept in their personal
  `<first>-voice` skill under `assets/`; never a company-wide block typed into a shared
  skill, which is how `SB/DVBE` outlived the 2026-09-22 ruling. The Microsoft 365
  connector's draft tools reject images and inline styles, so a connector-created draft
  carries the attribute-free form and the reply says so; it never drops the block. Recipe:
  `bbs-voice-template` step 3b and `references/signature-template.html`; `bbs-sourcing`
  Step 8 now points at the rep's assets instead of a block that was never written.

- **Desk memory (`desk-remember`, `desk-memory` hook, `LEARNED.md`) — seven items RULED
  2026-11-10** (R7, below: A1–A7 accepted as recommended; was "OPEN, seven items ASSUMED").
  Built at Parker's request of 2026-11-10. The spec's "Open for Parker"
  list (`docs/superpowers/specs/2026-11-10-desk-memory-design.md`) is the single home: who may
  write a note without review, who approves agency-wide and desk-wide notes, whether saving a
  note runs without an Allow click (`bbs-fill` allow list; a control change), restamping the
  desk-root `CLAUDE.md`, stale thresholds, the file name, contact changes. Nothing in it
  changes a signer, a form ID, a certification claim or a price rule; notes are refused when
  they carry one.

- **`bc-item-entry`: rep-facing item creation in Business Central (PR #64) — RULED
  2026-10-14.** Parker, in session. What was ruled, and where each part lives
  (`plugins/bbs-sales/skills/bc-item-entry/`: `SKILL.md`, `scripts/bc_item_entry.py`,
  `references/item-rules.md`):
  - *Vendor.* Every item names a vendor that already exists in BC and is not blocked. The
    skill never creates a vendor; the rep does, in the BC UI, and the check runs again.
  - *Cost.* Every item carries a cost greater than zero with a document source (quote number
    and date, or the Grainger account and date the price was read). A price, when given, is
    never below cost; a price equal to cost needs an explicit `zeroMarginOk` on the row that
    the rep has seen on the sheet.
  - *Named review.* The rep reads the review sheet the check writes; commit needs the current
    token (a hash of the spec) and the preparer's name, and refuses any other name.
  - *Sign-in.* Rep-facing writes run under the rep's own delegated sign-in, so BC records the
    rep as creator (system fields and the skill's log; not a visible field on the Item Card
    page). App-only (the service principal) is a flagged fallback that runs only with
    `BBS_BC_AUTH=app-only`. Vendor No. is set through the `Item_Card_Excel` web service, since
    the v2.0 items entity hides it. Connection values ship in `references/bc-connection.json`
    (2026-10-15 amendment: the existing app's client id, no separate rep app, no secret).
  - *Scope note.* This narrows the 2026-10-13 `agent-team` ruling below, which accepted the
    session-tool allow-list on the basis that writes to a system of record "stay gated
    separately": for item creation the gate is this skill's three gates, not a separate
    control. (2026-10-15 had also kept `bc_item_entry.py` off the `bbs-fill` allow list so
    every run waited for an Allow click; **RULED 2026-10-16, Parker in session, superseding
    that:** the script is on the list and runs without a prompt. "I do not want to have to
    approve the line items. I just want the rep to have to review the planned entered text."
    The named sign-off on the review sheet is the gate, and it stays: the organization
    instructions require it for any BC write. Record:
    `plugins/bbs-foundations/docs/MANAGED-SETTINGS.md`, "Business Central writes".)
  - *Partly resolves* "Bechtel's home in this repo, and the BC write-API scripts" below.
  - *Open edges from the 2026-10-16 BC review of PR #64, for Parker:* (a) SOP
    `BC-WRITE-SOP-RULES.md` §4.5 still says Vendor No. stays blank on BBS items; §4.6 and
    this ruling make it mandatory for this skill, so §4.5 needs amending, and
    `bc_create_items_rfp817007.py` (2026-10-15, written to bypass the vendor gate for a vendor
    with no card) is either the sanctioned app-only exception or a one-off. (b) The
    `includedWith` accessory row carries cost 0 by design; confirm the "cost > 0" ruling
    covers that carve-out. (c) Manufacturer-first descriptions: the 12,000-odd existing
    Grainger items carry Grainger catalog descriptions, so the house-style gate forces a
    rewrite on every Grainger SKU; keep as a stop, or make it a warning for Grainger SKUs.
    (d) Something other than this skill created zero-cost Grainger items on 2026-10-16 (SOP
    §4.5's open Shopify-sync question); not this PR's to fix, but it is live. (e) Nothing
    has yet proven a delegated item write under a rep-class permission set; rep-setup 5b
    records the first one.

- **`agent-team` plugin (PR #63), 2026-10-13.** Four rulings in session, all closed.
  - *Enable for everyone* — **RULED 2026-10-13:** on in `enabledPlugins`. Routine.
  - *Company memory line* — **RULED 2026-10-13, narrowed after Rex's review:** the
    `claudeMd` entry is a pointer only; the steward's rules (gates, merge delegation) live in
    the skill and the adopter's profile, not restated in memory.
  - *Session-tool allow-list* — **RULED 2026-10-13, Parker in session, after Rex's
    scope finding:** the launch-and-monitor set (`Agent`, `create_session`, `send_message`,
    the session reads, the PR subscriptions) stays allowed for **every** session on a rep
    machine, a quote-desk session reading an agency PDF included. Parker accepted the risk
    on the stated basis that these tools cannot send mail, place an order, or write to a
    system of record, all of which stay gated separately (narrowed 2026-10-14: item creation
    in BC is gated by `bc-item-entry`'s own gates, see the entry above). `interrupt_session`, `send_later`,
    `list_triggers` and `delete_trigger` are `ask` (irreversible, or able to rebuild an
    unattended loop). Revisit if a rep machine ever shows an unexpected spawned session.
  - *Provenance* — **RULED 2026-10-13, Parker in session:** the plugin content is BBS's own
    work; the placeholder author in the patch was a stand-in. Author stays
    Black Box Safety, Inc.

- **Re-paste managed settings** — the model-ID and Grainger changes reach no machine from
  the repo alone, and neither does the slice-2 command line. The repo copy's `claudeMd`
  block is corrected to `/ca-rfq` (it named the two retired commands), but the correction
  reaches a rep only when Parker re-pastes; until then every session still loads the dead
  names into memory.
- **Edit the saved preference** that still says "Never pre-fill signature lines on any
  compliance form." It re-injects the removed rule into every new session.
- **The personal-copy cutover** is account-side, in claude.ai → Settings → Capabilities →
  Skills. Five orphans now contradict what replaced them; `bbs-b2b-pricing` still drives
  the retired punch-out.
- **The routing ruling — RULED 2026-09-24: file first.** A fresh "agency emailed asking us
  to quote" runs `ca-rfq-intake` before anything is priced. `/ca-rfq` Gate 0 (c) no longer
  asks. `docs/evals/queries-ambiguous.json` `naspo-1` is still `__unscored__`; re-score it
  against `ca-rfq-intake` on the next eval run that has Claude auth.
- **Both injected doctrine sets carried pre-2026-09-22 certification wording —
  RESOLVED 2026-09-22 in PR #30.** Neither was changed by the SB correction (PR #29),
  which was scoped out of them; this was a documented deferral, now closed. (At the time
  the text lived in each plugin's `hooks/skill-bus.json`, a file retired 2026-09-28; since
  then the same text, byte for byte, is in `hooks/doctrine/*.md` — see the next entry. The old file names
  below are kept as the historical record.)
  - `plugins/bbs-foundations/hooks/skill-bus.json` (retired path; now `hooks/doctrine/bbs-claude-md-doctrine.md`)
    — **RESOLVED 2026-09-22, PR #30.** It injected the *affirmative false claim* that the
    5% SB preference (SCM §1204) applies on California competitive solicitations, into
    **every CLAUDE.md-writing skill run**. Now carries the channel split: California DVBE
    only, §1204 never, §1202 still claimed; federal SDVOSB and small business.
  - `plugins/bbs-website/hooks/skill-bus.json` (retired path; now `hooks/doctrine/bbs-storefront-doctrine.md`)
    — **RESOLVED 2026-09-22, PR #30.** Its channel-neutral "BBS is NOT SB-certified" is
    replaced by the reword recorded in canonical facts, which names California. The
    matching `bbs-shopify` canonical-facts line lives in another repo and is still open
    there.

  A PR touching either gets a second reviewer: they reach every skill run without anyone
  installing anything.
- **The third-party injection plugin (`joeymnguyen/skill-bus`) — RULED 2026-09-28: retired.**
  Parker, in session: it "causes issues and has permeated throughout the entire set up."
  It is removed from managed settings, from the checker and from every live doc; the
  doctrine text it injected is **kept**, moved byte for byte into
  `plugins/{bbs-foundations,bbs-website}/hooks/doctrine/*.md`, and re-homed on each
  plugin's own `hooks/hooks.json`: `PreToolUse` on the Skill tool for a tool call and
  `UserPromptExpansion` for a typed slash command (the path `monitorSlashCommands` covered);
  PowerShell, or python3 where there is none; fails open. Same subscriptions, plus
  `bbs-claude-coach:*` on the grounding doctrine (owed from the PR #25 review).
  `check_marketplace.py` FAILs if the name creeps back into a live file. The rest of its
  settings block (telemetry, `maxMatchesPerSkill`, `observeUnmatched`, `showConditionSkips`)
  has no native equivalent and is dropped. Spec and plan for the retired plugin's removal:
  `docs/superpowers/{specs,plans}/2026-09-28-remove-skill-bus.md`.
- **Parker: after the skill-bus removal merges, re-paste managed settings and, on each
  existing machine, `/plugin uninstall skill-bus@skill-bus-marketplace` and remove the
  `skill-bus-marketplace` entry** (`/plugin marketplace remove skill-bus-marketplace`) —
  a repo change cannot do that. Until both are done a machine still runs the retired
  plugin alongside the native hooks and injects the doctrine twice. Steps:
  `docs/ADMIN-RUNBOOK.md` §1a. The Windows PowerShell 5.1 path of the new hook was not
  executable in the build environment (pwsh 7 and python3 were, and agree byte for byte);
  the first Windows rep run of any `bbs-sales:*` skill should be watched for the doctrine
  appearing once.
- **`bbs-deck-voice` claims "Largest small business seller to the State of California"** —
  **RESOLVED 2026-09-23, PR #31.** Parker ruled BBS was a California small business when
  it earned that ranking: keep the claim, make it historical. The four present-tense lines
  are now past tense ("Became the largest…"), following `:28`; nothing else in the claim
  changed and no `description:` was touched. Original entry, kept for history: it said so in
  the present tense — `SKILL.md:25`, `SKILL.md:57`, `references/federal-positioning.md:34`,
  `:57` (`:28` is past tense and reads fine). Since 2026-09-22 BBS is **not** a California
  small business, so this is the same channel-crossing sentence class PR #29 removed,
  pointing the other way. Deliberately **not** changed: it may be a ranking BBS legitimately
  earned while certified, it is deck marketing rather than a sworn certification, and
  rewriting it from this ruling alone would be the "infer a certification from a
  neighbouring file" error the cautionary tale warns against. Parker's call — keep as is,
  qualify with a date, or drop.
- **Past California bids in the filed-form corpus that carried an SB claim — RESOLVED
  2026-09-23, PR #31.** Raised in review of PR #30 and not previously recorded here.
  Parker ruled they were filed while BBS was a California small business and were correct
  when filed: no compliance problem, and the record of what was filed stays as filed. The
  fix is downstream — nothing that learns from the corpus may carry an SB claim into a bid
  made today. `naspo-quote/scripts/mine_precedents.py` now routes values carrying an SB,
  MB or small-business token to `historical_only` instead of the `filled_values`
  precedent table; a generically named checkbox still needs a human check (test:
  `test_mine_precedents.py`); `filled-form-precedents.md`, `naspo-quote` SKILL.md and the
  `bbs-sales` README say certification values come from `vendor_profile.json`, never from
  a past packet. Canon records the pre-threshold validity.
- **`ca-form-rules.md` / `vendor_profile.json` read as excluding informal solicitations
  from the DVBE incentive — RESOLVED 2026-09-23, PR #31.** Raised by both reviewers of
  PR #30 (which fixed the same wording in the foundations hook only). Parker approved
  aligning them with canon: §1204 is never claimed on any California solicitation; §1202 is
  claimed on every California competitive solicitation, informal ones included.
- **Outlook and Teams Cursor plugins for reps — RULED 2026-09-28: reps do not use Cursor.**
  Parker, in session: "Reps do not need to use Cursor; that is a guide down the line."
  Raised in the PR #27 review: `docs/CURSOR-SETUP.md` told every quoting rep to add the
  Outlook and Teams Cursor plugins, both send-capable, while Cursor does not inherit the
  managed deny list. Applied in PR #27: `docs/CURSOR-SETUP.md` is now a maintainer / future
  guide for Parker, not rep onboarding; reps set up with `docs/REP-SETUP.md` (VS Code /
  Claude Code), and every rep-facing Cursor path the PR added is gone. The Outlook and Teams
  Cursor plugins are marked send-capable, Parker/Griffin only — not for rep machines.
  No exception is granted: `.cursor/rules/bbs-invariants.mdc` keeps "Do not add
  send-capable MCP servers" and AGENTS.md is unchanged.
- **Body armor and CSU/UC out of the Kim/Aanya CA state book — RULED 2026-09-28: canon.**
  Parker, in session: "Body armor (BA-CA, BODYARMOR, BA-SRCWL) and CSU/UC are out of the
  Kim/Aanya CA state book." Raised in the PR #27 review, where the line lived only in the
  Cursor rule. Its single home is now "CA state book scope" in
  `plugins/bbs-foundations/skills/bbs-claude-md-forge/references/canonical-facts.md`;
  `.cursor/rules/bbs-invariants.mdc` points at it instead of restating it.
- **Who signs the rep-signed lines (CalRecycle 74, OBS 4007(B) Bidder Signature, Darfur
  OBS 1500) — RULED 2026-09-18: the rep who quoted the job; superseded, RULED 2026-09-28:
  any BBS employee, named by the rep.** Parker, in session, 2026-09-28: "anyone is
  permitted to sign", and, asked whether the rep names the signer: "yes, or whomever the
  rep says, they can sign it with anyone." The rule lives once, in `ca-form-rules.md`,
  "Rep-signed lines": the rep names the signer on every run (no template default; none
  given → `[MISSING — NEEDS INPUT]`); the signer must be a BBS employee (one `@`, BBS's
  domain, checked before the name; otherwise REFUSED, nothing written); a delegate in
  `vendor_profile.json` (Parker, Jackson — counsel, 2026-09-16; matched on the recorded
  email or alias) gets the delegated signature, including on a bid someone else prepared;
  any other signer gets name and title, signature and date blank, `⚑ SIGNATURE REQUIRED`.
  The signature can never differ from the signer (no free-text signature input). The DV-owner
  declarations (DGS PD 843, CV 012, STD 204) stay Jackson's. Path A: `fill_obs_packet.py`
  (`resolve_signer`, a confirmation block every run) and `test_fill_obs_packet.py`. Path B:
  `naspo-quote/scripts/fill_ca_forms.py` refuses a spec with no signer, a non-BBS signer,
  or a delegate's image for a signer whose email/alias is not that delegate's; the image
  is always the delegate's own `signature_image` from the profile (never a spec path);
  every form declares its `form` kind, and only PD843/CV012/STD204/STD205 take the
  dvbe_owner's `dv_owner` stamp (`test_fill_ca_forms.py`). OBS 1000's signer is not
  ruled (`field-maps.md`): no skill stamps it, and the draft line in this PR assigning it
  to Parker was removed — **open for Parker** (superseded 2026-10-01: OBS 1000 is
  rep-signed, and the delegates are the six of R1a — see the 2026-10-01 rulings below).
  Signer data (after PR #37): Parker has his own
  `authorized_representatives` entry, role `sales_manager`, with his alias and the
  `signature_image` moved off `default_rep`; `signature_delegation.delegates` is
  `["sales_manager", "dvbe_owner"]`, resolved to those entries by both loaders. Canon,
  `naspo-quote` §5, `field-maps.md` and the `bbs-sales` README point at the rule.
- **Company name on CalRecycle 74, OBS 1000 and Darfur OBS 1500 — RULED 2026-09-28: legal
  name.** Parker, in session: "Yes, they can match legal name". They take
  `vendor_profile.json` `business_identity.legal_name`, as DGS PD 843 already did; rule in
  `ca-form-rules.md`, "Company name"; `fill_obs_packet.py` writes it and
  `test_fill_obs_packet.py` asserts it. **Open for Parker:** the OBS Line-Item Cost
  Worksheet "BUSINESS NAME:" header was not covered and still takes the short name.
- **DGS PD 843 "Name of DVBE" — RULED 2026-09-18; confirmed RULED 2026-09-28.** Parker,
  in session: "do legal name". The field takes `vendor_profile.json`
  `business_identity.legal_name`, never `short_name`. `fill_obs_packet.py` already wrote
  `legal_name`; `ca-form-rules.md` records the confirmation, and `test_fill_obs_packet.py`
  now asserts the field equals the profile's legal name and follows the profile rather
  than a literal.
- **Quote numbers — RULED 2026-09-28: BC SQ number.** Parker, in session: "use BC SQ
  number". BBS customer quotes carry the Business Central SQ number; the local `900001`
  series is retired. Recorded in canon (Systems of record). `bbs-quote-builder`, which
  still describes the 900001 series, is being changed by a separate worker and is not
  edited by the PR that records this entry.
- **Sequencing the territory work — RULED 2026-09-28 (Parker, in session): land the
  sales-territory work before the weekly rep review build.** Landed by the PR that records
  this entry (`claude/sales-territory-land`), which brings the genuinely new work from
  Parker's branch `sales-territory-0.3.0` onto main — `ca-territory-handoff`,
  `ca-budget-timing`, `ca-agency-primer`, `ca-site-visit-brief`,
  `ca-visit-readiness-review`, `bbs-weekly-sales-report`, `/ca-territory-handoff`, and the
  `sal` and `brenda` agents — and leaves that branch untouched. The weekly rep review is
  built after it, on top of it.
- **What the weekly rep review may read — RULED 2026-09-28 (Parker, in session).** It may
  read a rep's own Sent Items **only when the rep runs it on themselves**. Business facts
  only: counterparty, agency domain, date, subject, attachment names and quote
  attachments. No personal mail, no sentiment, and no timing or volume surveillance
  metrics. Parker's team view covers **his own mailbox only**, and the output says so in
  words — it never implies coverage of anyone else's mail. Applies to the review when it is
  built; `bbs-weekly-sales-report` already reads only Parker's own mailbox. (The list of
  business facts above comes from §3.2 of the weekly-review brief, which Parker approved in
  session; it is the approved brief's wording, not his verbatim words.)
- **Reactive/proactive and new/repeat tags — RULED 2026-09-28 (Parker, in session):
  workbook-only.** They live in the rep review's workbook and nowhere else; **no new Sales
  CRM fields** are created for them.
- **What `bbs_accepted` means — RULED 2026-09-28.** Parker, in session: "I believe [it] is
  in State of CA Agencies and means the quote has converted." Checked live in the
  production CRM the same day: across 2,550 `bbs_rfqs` records created since 2026-01-01,
  `bbs_accepted` is never true, `bbs_orderfinalized` is never true, and no record has
  `bbs_ponumber` set. Home: `canonical-facts.md`, "What counts as a win" — Parker's stated
  intent is "converted" ("I believe"), to be confirmed before anything relies on it; never
  set in practice, so no skill counts a win from it today, and a report says "not recorded
  in CRM", never zero. `bbs-weekly-sales-report` (column "Accepted in CRM (unconfirmed)"),
  `ca-site-visit-brief` (and its `confidence-ledger.md`) and the `ca-territory-handoff`
  scoreboard say only that it is not a win source today and point there; none restates
  its meaning (PR #36 review). Closed. Original entry,
  kept for history: The
  territory work used the Sales CRM field two ways: `ca-site-visit-brief` said it is not a
  win flag, while `bbs-weekly-sales-report` counted it as a win and `ca-territory-handoff`'s
  scoreboard derived win rate from it. Until Parker rules, every skill takes the safe
  reading: `bbs_accepted` is **not** a confirmed win; the weekly report shows it as
  "accepted in CRM (unconfirmed)" and counts a win only on a BC quote `acceptedDate`, a
  converted order, or a quote-log Outcome of *won* confirmed by the rep. **Ask:** rule what
  `bbs_accepted` means. The ruling gets one home (canon or this register), and
  `bbs-weekly-sales-report`, `ca-site-visit-brief` and the handoff scoreboard all point
  there instead of each carrying the reading.
- **Is canon's "Dynamics 365 Sales" the BBS Sales CRM connector? — OPEN (raised in the
  PR #33 review, 2026-09-28).** Canonical facts' Systems of record table names "Pipeline /
  outreach — Dynamics 365 Sales"; the territory skills declare `sales-crm` (the BBS Sales
  CRM connector, Dataverse `bbs_rfqs`), which the checker WARNs as `system_not_in_canon`.
  **Ask:** if they are the same system, say so and the `sales-crm` registry entry in
  `scripts/check_marketplace.py` gets anchored to that canon row, clearing the WARN. If
  not, the Sales CRM needs its own canon row — Parker's call either way, since canon names
  BBS's systems.
- **Where `/ca-rfq` looks for rulings — RULED 2026-09-28: canon.** Parker, in session:
  "Yes" (to repointing it at `canonical-facts.md`). `/ca-rfq` ships to reps in `bbs-sales`
  without this repo's `docs/`, and its Gate 1 "an open ruling stops the run" looked for a
  *Ruled* table in `docs/PRODUCT.md` §9 that never existed. It now reads
  `bbs-foundations` `canonical-facts.md`, "Rulings on binding documents" — a *Ruled* table
  that points at where each rule lives, and an *Open* list — at Gate 0 (c), Gate 1 and
  *What this command deliberately does not do*; the stale "does not decide the open
  routing ruling at Gate 0 (c)" (ruled 2026-09-24) is gone. This register stays the
  maintainers' full record.
- **`docs/PRODUCT.md` is empty on main, and Parker has no content for it — noted
  2026-09-28 (Parker, in session). RESOLVED 2026-09-28: `lead-reviewer` repointed; file
  deleted in PR #36.** The reviewer (`rex`, `.claude/agents/rex.md`; `lead-reviewer` until
  2026-10-01) checks rulings against this register (*Already open
  for Parker*), merge order against *Tonight's slices*, and invariants against `AGENTS.md`.
  With `/ca-rfq` repointed at canon (above) and `README.md`'s two lines repointed at this
  file, nothing referenced it, so it is deleted.
  Original entry, kept for history:
  `.claude/agents/lead-reviewer.md` still tells the reviewer to check PRs against
  `docs/PRODUCT.md` §2 (what a rep should understand), §5 (merge order) and §9 (recorded
  rulings), none of which exist. A reviewer following it either skips those checks or
  holds a PR for a ruling it cannot find. **Recommendation:** repoint lead-reviewer's §9
  and §5 checks at this register (*Already open for Parker*, and *Tonight's slices* for
  merge order) and drop §2 or give it a real home, in its own PR — agent config is outside
  the territory PR's scope, so `lead-reviewer.md` is deliberately unchanged there.

- **The reviewer's GitHub identity — RULED 2026-10-01: COMMENT-style reviews accepted.**
  Parker, in session, asked whether Rex (the reviewer, `.claude/agents/rex.md`, renamed from
  `lead-reviewer` the same day) should get its own GitHub identity: "Accept COMMENT reviews".
  The build session and Rex both post as `pjm3wv`, so GitHub records neither an approval nor
  a "changes requested", and `main`'s branch protection requires no approval (PR #41 merged
  with none). So Rex posts every review as a COMMENT; one whose first line is
  "Request changes — do not merge" holds the PR exactly as a request-changes review would,
  and one whose first line is "Cleared — ready to merge" with the cleared head SHA clears it,
  and a green CI check alone is never a merge signal (`rex.md`, *Decide*). Rejected for now:
  a GitHub App or machine account for Rex plus one required approval on `main` — the
  stronger control, revisit if a merge ever lands without Rex's clearance. If a classifier
  or other safety control blocks a step (it blocked a post-merge `git fetch` in PR #41, and
  on 2026-10-01 blocked the build session from dispatching a reviewer to merge the build
  session's own PR), stop and report it to Parker; do not retry or route around it. ~~Parker
  merges when the session that dispatches Rex is also the PR's author.~~ Superseded
  2026-10-02 (next entry). *Since 2026-11-10 the clear marker reads "Cleared — awaiting
  Parker's merge approval" ("Parker approves every merge").*

- **impeccable: install only the fork's `plugin/` folder, with its hooks off — RULED
  2026-10-01 (Parker, in session: "go with option A").** The entry was a `url` source with
  `"path": "plugin"`, but `url` sources take only `url`/`ref`/`sha`, so Claude Code ignored
  `path`, installed the whole fork and ran its Node install: 639 MB, 16,287 files, and the
  likely reason impeccable failed to install on Kim's Windows machine. It is now
  `git-subdir` (2.2 MB, 58 files). `plugin/` also ships PostToolUse (Edit|Write) and Stop
  hooks whose launcher downloads the engine binary from upstream `pbakaus/impeccable`
  releases on first run, outside the fork pin. The marketplace entry replaces both with
  no-ops, which entry `hooks` do per event; verified with `claude -p` that neither fires
  and nothing is downloaded. `IMPECCABLE_HOOK_DISABLED` was rejected: the binary reads it
  only after the launcher has downloaded it. The skill still runs that same launcher
  (byte-identical, engine 0.1.5) when a rep invokes `/impeccable`, as it did before. The
  `plugin/` build also adds four agents (`impeccable-finish-reviewer`, `-documenter`,
  `-manual-edit-applier`, `-asset-producer`).

- **Grainger on a prime when the account manager grants no discount — OPEN (raised in the
  PR #34 review, 2026-09-28).** Canon's prime row says the rep prices "from that
  discounted cost" and "never invent a discount"; it does not say what the cost is when
  none is granted. The natural reading is the Grainger MCP `unitPrice`, but that is a
  price rule, so no skill writes it until Parker confirms. **Ask:** confirm, and the
  answer goes into canon's "Grainger sell rule, by channel" prime row, not into a skill.
- **Address spelling in `vendor_profile.json` — OPEN (2026-09-28).** The profile holds
  `1950 Cordell CT Ste 103`, which every filled form prints. **Ask:** confirm the spelling
  and case as registered (e.g. with OSDS), so binding forms match the certification record.
- **Bechtel's home in this repo, and the BC write-API scripts — OPEN (2026-09-28); PARTLY
  RESOLVED 2026-10-14.** Bechtel is the only customer outside State of CA agencies with the
  same folder structure (Parker, in session); its desk `CLAUDE.md` lives on SharePoint, not
  here. The scripts half now has a declared home: rep-facing item creation lives here as
  `bc-item-entry` (PR #64, ruling above); the per-PO quote builders and
  `bc_patch_item_vendor.py` stay in `PM Claude/BC-Write-API` on SharePoint. **Still open:**
  where Bechtel's desk context is maintained. #35 depends on that answer.
- **The macOS bootstrap installs no pip or npm libraries — RESOLVED 2026-10-01, this
  session's rep-setup PR** (`bbs-setup.sh` now installs pypdf/pymupdf/openpyxl for `python3`,
  `docx`/`pptxgenjs` with NODE_PATH in `~/.zprofile`, links `soffice`, and installs the
  plugins). Original entry:
  `scripts/bbs-setup.ps1` installs `docx` (npm; `bbs-quote-builder` needs it) and the
  Python libraries the form-fill scripts import; `scripts/bbs-setup.sh` installs no npm or pip libraries; its only Python piece is `uv`.
  A Mac rep's first quote or packet run fails on a missing module. **Fix:** mirror the
  Windows npm and pip steps in `bbs-setup.sh`, in its own PR.
- **Carried from the 2026-09-16 session task list, evidence not re-verified — OPEN.**
  (a) Account-synced office skills (`docx`, `pdf`, `xlsx`, `pptx`) in Parker's claude.ai
  account may shadow the pinned `document-skills` copies. (b) Slice 3 closed with a
  second packet profile, but no real second customer packet has been run through it.
  Verify each before acting; the `skills:` filter and `caveman-init` findings are
  recorded in `docs/COMMONS.md`.
- **R1 — delegated signing scope — RULED 2026-10-01.** Parker, in session: "Our team has
  been given broad discretion by counsel to sign for each other on anything under $250,000
  and any form that is involved in that process for quoting." Supersedes the 2026-09-16
  delegation (Parker and Jackson only) for the forms the skills fill. Counsel's written
  authorization is filed physically at BBS; the repo records only its date (2026-10-01, as
  given to Parker in session) and its scope — the six people (R1a), a quote under $250,000
  including tax (R1b), forms in the quoting process — in `vendor_profile.json`
  `signature_delegation`, never as a reference to a file. Rule home: `ca-form-rules.md`,
  "Delegated signatures". Claude still drafts; a person reviews and sends (invariant 5).
- **R1a — the team: six people — RULED 2026-10-01.** Parker, in session: Griffin, Parker,
  Joey, Kim, Aanya and Jackson, and no one else; Joyce Newell, Jeff Azar and Amy Leath are
  **not** delegates. Names, titles and emails were read the same day from BBS's Microsoft
  365 directory and each person's own email signature, never inferred from a name pattern:
  Griffin Forsyth, Vice President, griffin@; Joey Magliato, Account Manager, joey@; Kim
  Quezon, Account Manager, kim@ (the directory still says "Intern"; Parker ruled "Account
  Manager"; Kim is a man — he/him); Aanya Samarasinghe, Account Manager, aanya@; Parker and
  Jackson as already recorded. Home: `vendor_profile.json` `authorized_representatives` and
  `signature_delegation`. **For Parker:** correct Kim's M365 job title.
- **R1b — the $250,000 limit is the quoted price including tax — RULED 2026-10-01.**
  Parker, in session. The measure is the quote's grand total, tax included, as on the quote
  of record (the Business Central sales quote / the SQ the rep sends). A delegated signature
  is applied only when that total is **strictly under $250,000**; at or over it, or when the
  total is missing or unreadable, no delegated signature is applied — the line is left blank
  and flagged. The total comes from the quote of record, never an estimate. Enforced in code
  by the form scripts; the figure lives once, in `vendor_profile.json`
  `signature_delegation`.
- **R2 — signature form: the PNG of record — RULED 2026-10-01.** Parker, in session: the
  **signature image**, which each person provides. Both paths stamp the PNG; the typed-name
  "signature" `fill_obs_packet.py` wrote into the signature fields (verified 2026-10-01 at
  `:207`, `:383`, `:437` — the delegate's name as text, which Kim reported) goes.
  **R2a — where the PNGs live (the session's choice, made 2026-10-01):**
  `MASTER/Signatures/<first>-<last>.png` in the synced `Black Box Safety - MASTER` library,
  e.g. `MASTER/Signatures/kim-quezon.png`, so every machine has them through OneDrive.
  Parker's image sat inside a Bechtel RFP folder and broke once when that folder was renamed
  (2026-09-28); Jackson's was at `MASTER/Jackson Dalton Signature/Copy of JACKSON_SIG.png`.
  **For Parker:** copy both into `MASTER/Signatures/` as `parker-marshall.png` and
  `jackson-dalton.png` before this PR's profile change reaches a rep. Every other
  `signature_image` is `null` until that person's PNG is in place, and the scripts refuse to
  sign as anyone whose image is missing. The PNG spec is in `docs/ADMIN-RUNBOOK.md`.
- **R3 — Jackson's owner declarations stay Jackson's — RULED 2026-10-01.** Parker, in
  session. DGS PD 843, CV 012, STD 204 and STD 205 carry Jackson's image whoever runs the
  packet. The team ruling (R1/R1a) widens who may *run* a packet, not whose declaration those
  lines are. Rule home: `ca-form-rules.md`, "Who signs what".
- **R4 — where control lives: Parker's machine, pushed out — RULED 2026-10-01.** Parker, in
  session: "I want to ensure that I have all the managed settings and things I can control
  from my machine and then be disseminated out all set up." Everything that can be set
  centrally goes in `plugins/bbs-foundations/docs/bbs-managed-settings.json`, which Parker
  pastes in the claude.ai admin console (`docs/ADMIN-RUNBOOK.md` §1). Nothing is merged into
  a rep's own `~/.claude/settings.json`. `/bbs-checkup` stays read-only: it verifies, it
  never writes.
- **R5 — "complete the packet" is the approval to sign — RULED 2026-10-01.** Parker, in
  session: "the bbs employee says 'complete the packet' and there is implicit knowledge that
  that means you can sign everywhere that the skills know to sign for the people that are
  relevant for the solicitation (rep and jackson typically)." No separate per-run
  confirmation step: the request is the authorization, within R1–R3 (the six, under the
  limit, the right signer on each line). Rule home: `ca-form-rules.md`, "Delegated
  signatures".
- **OBS 1000 (GenAI factsheet) is a rep-signed line — RULED 2026-10-01.** Parker, in
  session, asked whether R1's "any form that is involved in that process for quoting" makes
  OBS 1000 rep-signed: "Yes, rep-signed". Closes the open question recorded under *Who signs
  the rep-signed lines* (above). Canon, `bbs-grounding-doctrine.md` and `bbs-doctrine.md` were updated to match on
  2026-10-01 (Parker, in session: "you make the canon and doctrine edits"), after the
  auto-mode classifier had refused the first attempt.
- **OBS 4007(C) front page on an LPA order: DVBE box ticked, cert number given — RULED
  2026-10-01.** Parker, in session: "Tick DVBE + cert #". The box identifies BBS's
  certification (OSDS 2009473) for the agency's DVBE reporting; SB and MB stay unticked, and
  no incentive is claimed — the DVBE incentive is still never claimed on an LPA/NASPO order.
  Certification logic is otherwise unchanged.
- **CDCR Packet C arrives partly filled and must be assembled — RULED 2026-10-01.** Parker,
  in session: "You should aggregate the other forms and be able to handle inbound documents
  that have some of the forms filled out with customer information. That is how it will
  typically work in practice." The 4007(C) profile recognises each bound form by its own
  text, and the fill keeps every value the agency already entered.
- **How auto mode lets the vetted form scripts run — RULED 2026-10-01: the `bbs-tools`
  launcher.** Parker, in session, chose "New bbs-tools launcher" after the Claude Code docs
  were checked the same day: a `*` in a `Bash()` allow rule matches anything, spaces
  included, and an allow rule overrides auto mode's classifier, so a path-pattern rule such
  as `Bash(python *…/fill_obs_packet.py *)` could be satisfied by a crafted command (one
  planted in an inbound agency PDF, say) and run arbitrary Python. Instead the managed
  settings allow exactly `Bash(bbs-fill *)`; `plugins/bbs-tools/bin/bbs-fill` runs only its
  allow-listed scripts, from the same marketplace's installed `bbs-sales`, with a fixed
  interpreter and no interpreter options. Its own plugin because claude.ai and Cowork do not
  install a plugin with a `bin/` folder. Rejected: path-pattern rules (bypassable), and no
  allow rule (Kim's original stop).
- **Kim's `ca-grainger-rfq`, `recalc_excel.ps1` and `PDF_Tools` — OPEN (2026-10-01).** Kim
  named them for the allow list; none exists in this repo. Parker, in session: "Don't know —
  skip". No permission rule is written for a name nobody can verify. **Ask:** find out from
  Kim what each is (an account-synced skill, a local script, a connector) before any rule.
- **Microsoft 365 tools that send without being "send" tools — RULED 2026-10-01.** Raised in
  the PR #44 review. Parker, in session, chose "Deny rules + vacation, ask events": the
  managed settings **deny** `outlook_create_filter` (an inbox rule can auto-forward mail)
  and `outlook_set_vacation` (auto-replies go to everyone who writes), and **ask** before
  `outlook_create_event`, `outlook_update_event` and `outlook_delete_event` (each emails
  invites, updates or cancellations to attendees). Home:
  `plugins/bbs-foundations/docs/bbs-managed-settings.json`; explained in
  `MANAGED-SETTINGS.md`.
- **The team-rollout page covers Sales — RULED 2026-10-01.** Parker, in session: "I want
  sales to be included as well", then chose one shared Sales card for Kim, Aanya, Joey and
  Griffin with four rows (`/ca-rfq` to packet, Grainger and NASPO pricing, visit and account
  prep, weekly report and follow-up drafts); later added a federal deck row for Griffin
  (`bbs-deck-voice`), SAM.gov for Kim and Griffin, and "a way for an agent to internet
  search ... without a window" (shown as the existing `supplier-scout` agent). SAM.gov has
  no skill, so the page shows it as Not built yet. Page: PR #46. Building the SAM.gov skill
  and a general web-research agent is deferred to a separate session (Parker: "we will do
  that separately").
- **Team-rollout page: impeccable's product interview skipped — RULED 2026-10-01.** Parker,
  in session, chose "Build, infer from brief": product context comes from the build prompt
  and `brief.md`; no PRODUCT.md or DESIGN.md is committed.
- **Team-rollout page, signature wording — RULED 2026-10-02.** Parker, in session: "Claude
  can sign it for outside sales, that is the point. They do not need to know about counsel,
  just that claude can sign the packets for them. make it more direct and simpler." Tile 3
  is seen by every reader, so it is scoped to Sales (PR #50 review): "If you're in Sales,
  Claude signs your packets once Parker has your signature on file. It signs each line as
  the right person, and never for a customer. Anything it can't sign comes back flagged.
  Outside Sales, it doesn't sign for you." "Each line as the right person" covers Jackson's
  owner lines (R3, R5); "Outside Sales" keeps the six non-delegates out (R1a).
  The RFQ row says it signs the packet and flags what it can't sign. Page copy only: the
  signing rules themselves stay R1, R1a, R1b, R2 and R5, unchanged. All four Sales readers'
  `signature_image` is null today, so until their PNGs are filed their lines come back
  flagged, which the "once Parker has your signature on file" clause covers.
- **Team-rollout page, Joey Magliato's picker line — OPEN (2026-10-01).** Canon records only
  his title, so "Customer accounts and quotes" is the build session's wording. **Ask:**
  Parker confirms or replaces it (one string in `PEOPLE`).
- **Reading files in Claude Desktop, and where "humans send" holds — RULED 2026-10-02.**
  Parker, in session, asked for a setting "so that users can read files in claude desktop",
  chose "Both" (the Code tab and the chat window) and approved a managed allow rule
  `Read(~/**/*Black Box Safety - MASTER/**)`. Rex's review of PR #47 found the premise wrong:
  the managed settings already allow bare `Read`, which "matches all file reads", so Claude
  Code already reads MASTER, and every other file the person can open, without a prompt.
  The rule was dropped and the docs corrected (PR #47). The chat window and Cowork never
  receive server-managed settings, and in the Desktop app's Code tab the docs say connectors
  arrive directly from the app, where our `mcp__claude_ai_…` deny rules are not documented
  to match and the console's `blocked` control is what applies. Parker then ruled, in
  session: "a keep, b no, c yes, d yes":
  (a) **keep bare `Read`**; (b) **no** `Edit` ask rule on MASTER (the quote desk writes
  packets there); (c) **yes**: the `.env` denies also cover the whole home folder
  (`Read(~/**/.env)`, `.env.local`, `.env.production`, in `bbs-managed-settings.json`);
  (d) **yes**: every connector tool the managed deny list names is also set to `blocked` in
  the claude.ai admin console (`docs/ADMIN-RUNBOOK.md` §3), so "humans send" holds on the
  Desktop app (Code tab and chat); Cowork coverage is unverified. Parker's test send from a
  Desktop Code-tab session was denied the same day ("it is blocked"); what denied it is not
  shown, so (d) stands. `AGENTS.md` invariant 5 ("On Claude Code, managed settings deny the
  send-class tools") is documented only for the terminal and VS Code; it is not edited here
  (Parker's call). A rep who answers "No, and block reads … from now on" to the first-read
  prompt loses reads outside the opened folder until
  `permissions.blockReadsOutsideWorkingDirectories` is removed from their
  `~/.claude/settings.json` and a new session is started (`/add-dir` re-opens one folder at
  a time meanwhile); `/bbs-checkup` does not detect it yet.
- **`so-search` and `bbs-po-status` move onto the Business Central connector — RULED
  2026-10-02.** Parker, in session: "The business central purchase order finding should
  work", then "Yes" to doing the retarget. This overrides the README's earlier "do not
  retarget those two skills onto `bc_*`". Both now use `bc_query_entity` (read-only):
  `salesInvoices` filtered on `customerPurchaseOrderReference` returns `orderNumber`;
  `purchaseOrders` with `expand=purchaseOrderLines` returns line-level received and invoiced
  quantities. Verified live the same day. Two behaviours the skills now state: Business
  Central text search is case-sensitive and `tolower()` returns nothing silently, and
  `purchaseOrderLines` cannot be queried without its parent. `requires:` is
  `business-central` for both; the retired `bc-mcp-proxy` is required by nothing.
  `bbs-rebate-profitability` stays on CData; this ruling does not cover it.
- **Rulings of 2026-11-10 (R1–R9) — RULED 2026-11-10.** Parker's words, in the steward session, 2026-11-10, after reading R1–R9 with the steward's recommendations: "Follow recommendations except for the last one we don't need payroll. I want vercel and supabase to be allowed". R1–R8 adopt
  the steward's recommendation as written; R9 is his exception, clarified the same day.
- **R1. Agents never merge — RULED 2026-11-10. Superseded 2026-11-13** by "A merge waits for
  Parker's Allow", above: merges move to `ask`; auto-merge stays denied.
  Adopted recommendation: "Block agents from merging, using managed settings. Agents could no longer call merge or auto-merge. Rex still reviews; you click Merge in GitHub. Every agent posts as your GitHub account, so an agent can't prove you approved. This makes the rule a hard block instead of an instruction. The cost: no “merge #82” replies, like the one I just did for you." → "Yes". "You click Merge in GitHub" is the recommendation's wording. Managed settings deny the GitHub merge and
  auto-merge tools (`permissions.deny` in `bbs-managed-settings.json`; the names, which are
  verified and which inferred, were in `MANAGED-SETTINGS.md`, "Agents never merge", now "A merge waits for Parker's Allow"), and
  `gh pr merge` moves from `ask` to `deny`. Rex reviews and posts "Cleared — awaiting
  Parker's merge approval"; Parker clicks Merge in the GitHub UI. Why: every agent posts as
  Parker's GitHub account (pjm3wv), so no agent can prove Parker approved; a deny is a
  control, a sentence is a request. Supersedes the "An agent may execute the merge only
  with his approval quoted in its brief" wording that #82 put in `.claude/agents/rex.md`,
  `.claude/agents/steward.md`, this file and `AGENTS.md` (Rex's open question M1); all four
  now say agents never merge and Parker merges in the UI. **Open action for Parker:**
  re-paste managed settings in the admin console; until then the deny reaches no machine.
  *(Re-pasted 2026-11-12 (Parker: "managed settings are in").)*
  - Pointer: a bounded exception ran 2026-11-11 to the 2026-11-12 re-paste — see "Steward
    merge authority for the 2026-11-10/11 queue — RULED 2026-11-11", below.
- **R2. Quote creation in Business Central through `bc-quote-entry` (#68) is allowed —
  RULED 2026-11-10.** Adopted recommendation (with "Follow recommendations…"): "Yes. Record it on main and add `bc-quote-entry` to the organization
  instruction. It only creates the quote and its lines; it never releases, sends, converts
  or posts." It writes only the quote, its ship-to and its lines; it never
  releases, sends, converts or posts; and it runs only after the rep approves the review
  sheet by name. Parker, in session, 2026-11-10, further: "Add bc quote entry to managed
  settings". So the `claudeMd` block in `bbs-managed-settings.json` gains one rule naming
  the BC write boundary, with `bc-quote-entry` beside `bc-item-entry` (record:
  `MANAGED-SETTINGS.md`, "Business Central writes"). `bc_quote_entry.py` is not added to
  the `bbs-fill` allow list here (R3). **Open actions for Parker (both RULED):** re-paste
  managed settings after merge; and amend the organization instruction in the admin
  console, a separate place that also covers claude.ai chats, to name both the
  `bc-item-entry` and `bc-quote-entry` skills, as the adopted recommendation says. No repo
  change does the second.
- **R3. `bc_quote_entry.py` may go on the `bbs-fill` allow list — RULED 2026-11-10.**
  Adopted recommendation: "No Allow click for the quote-entry script. The rep's named review sheet stays the approval step." → "Yes, only after #68 forces NASPO lines to sell at cost. Today it lets a markup through, and I confirmed that in the code." No
  Allow click, but **only after** #68 enforces NASPO lines at cost, per the rule in
  `plugins/bbs-foundations/skills/bbs-claude-md-forge/references/canonical-facts.md`, "Grainger sell rule, by channel". The named review sheet stays the gate. Until that check
  ships in #68, the script stays off the list.
- **R4. Salesperson split on the Kim/Aanya California state book — RULED 2026-11-10.**
  Adopted recommendation: "Who is salesperson on a state quote. Kim's 18 agencies get KQUEZON, all others AANYA, and PMARSHALL never." → "Confirm the rule and the list of 18. Keep one copy of the list in the shared facts file instead of five." The CA state book scope from canon (body armor and CSU/UC outside the book) is applied here as an existing ruling, not a new one.
  Within that book, `KQUEZON` for Kim's 18 agencies, `AANYA` for all others, `PMARSHALL`
  never on a state quote. What is outside the book (body armor and CSU/UC) is canon's,
  `plugins/bbs-foundations/skills/bbs-claude-md-forge/references/canonical-facts.md`, "CA state book scope" (RULED 2026-09-28); this split does not reach it. The list of 18 has
  one home, `plugins/bbs-foundations/skills/bbs-claude-md-forge/references/canonical-facts.md`;
  everything else points at it, and the test reads it. As of this entry the list is not
  yet in canon on `main`; it lands with the work that uses it, not re-keyed anywhere else.
- **R5. Proof read-back of the BC quote printout stays mandatory — RULED 2026-11-10.**
  Adopted recommendation: "DVBE wording on the BC quote printout. #68 drops the old check that the certification line says DVBE only." → "Keep a proof read-back required until someone confirms BC's printout says DVBE only, never SB."
  Until someone verifies that BC's sales-quote report prints DVBE only, never SB, for
  California state customers.
- **R6. #72 is narrowed — RULED 2026-11-10.**
  Adopted recommendation: "Customer-folder CLAUDE.md upkeep (#72). Sessions would update a customer folder's CLAUDE.md without being asked and record quote outcomes there." → "Narrow it. Outcomes already live in quote-log.md (#75). Notes should reuse #81's format and filters, so there is one memory system, not two." Quote outcomes live only in `quote-log.md`
  (#75). Durable customer-folder notes reuse #81's desk-memory entry format and refusal
  table, so there is one memory mechanism, not two. **Amended 2026-11-16 (D10.5):** a desk
  with a profile may keep a hand-kept outcome record; Sentinel's `learning/quote-log.md` is
  that desk's (entry "BBS Sales System: one desk model for every customer", below).
  **Amended 2026-11-24:** a dated pursuit note goes in the pursuit folder's `PURSUIT.md`,
  not through `desk-remember` (entry "`/rfq` and the working workbook", below).
- **R7. Desk memory (#81) "Open for Parker" items 1–7 accepted as recommended — RULED
  2026-11-10.**
  Adopted recommendation: "Desk memory's A1–A7 (#81)." → "Yes as listed in my last message. A3 waits for the next slice, and A4 is your SharePoint step." The items, in their own wording and each now marked RULED 2026-11-10, live
  once: `docs/superpowers/specs/2026-11-10-desk-memory-design.md`, "Open for Parker". Not
  restated here. **Open actions for Parker:** item 2 (approving agency-wide and desk-wide
  notes at the monthly review) and item 4 (restamp the desk-root `CLAUDE.md` on SharePoint;
  #81 has merged, so it is due).
- **R8. Duplicate PRs: keep #71 and close #78; keep #74 and close #73 — RULED
  2026-11-10.**
  Adopted recommendation: "Duplicate PR pairs." → "Keep #71 and close #78; keep #74 and close #73. Close each only after its useful content is copied over." Each close happens only after its unique content is ported; the ports are
  dispatched separately. Parker closes; no agent closes a PR.
- **R9. Payroll stays blocked; Vercel and Supabase tools are allowed — RULED 2026-11-10.**
  Adopted recommendation: "Revive #53, the payroll, Vercel and Supabase blocks. You approved these on 2 Oct, but they never merged." → "Yes. Without it, any session with the QuickBooks connector can read payroll." Adopted with Parker's changes: "except for the last one we don't need payroll. I want vercel and supabase to be allowed", then "Yes A", where A was "Block it. Nobody needs payroll access through Claude, so keep the 27 payroll tools blocked."
  Parker's exception to the steward's last recommendation ("we don't need payroll. I want
  vercel and supabase to be allowed"), then, asked about payroll in the steward session,
  "Yes A". So: the QuickBooks payroll tools (`qbo_payroll_*`) are denied; the Vercel and
  Supabase connector tools are **not** denied, and the Vercel and Supabase denies #53
  proposed are dropped. Implementation lives in #53, revived by a separate worker; this
  entry records the ruling only. Note: as of this entry `main`'s managed settings do not
  yet deny the payroll tools (#53 adds them), so "payroll blocked" holds only once #53
  merges and Parker re-pastes managed settings. R9 allows Vercel and Supabase, so the
  Vercel and Supabase denies Parker approved for #53 on 2026-10-02 do not ship; the payroll
  denies do. No `ask` rules for the Vercel purchase or domain tools are added: Parker said
  "allowed", and whether he wants `ask` there is a separate question the steward put to him.
  - **R9 amendment — RULED 2026-11-11.** Parker, in the steward session, 2026-11-11: "Yes,
    ask before Vercel purchases." Vercel purchases and domain transfers ask first; still
    allowed. The Vercel connector's `buy_*` tools and `create_or_transfer_domain` are in
    `permissions.ask` (Vercel-scoped `buy_*` rules, plus any-prefix rules for the two exact
    tool names; never `mcp__*__buy_*`) and set to `ask` in the console; none is denied.
    Supabase stays fully allowed. Names and their status: `MANAGED-SETTINGS.md`, "Vercel
    purchases ask first" (PR #53).
- **Parker approves every merge — RULED 2026-11-10.** Parker, in session, choosing
  "Parker approves each" over "Rex merges, steward reports" and "Parker merges by hand":
  Rex reviews and posts "Cleared" or "Request changes — do not merge"; the steward brings
  cleared PRs to Parker; nothing merges into `main`, leaves draft, or closes until Parker
  approves that PR by number. ~~An agent may execute the merge only with his approval quoted
  in its brief.~~ *Superseded 2026-11-10 by "Agents never merge" (R1), above: no agent
  merges; Parker merges in the GitHub UI.* A general instruction ("merge the valuable ones", "use Rex") is not
  approval. Supersedes the 2026-10-02 entry below. Why: on 2026-11-10, between 07:13 and
  07:24 UTC, a steward session read Parker's "deal with the many branches… merge the
  valuable ones… utilize Rex" as authority, told its Rex that "draft status alone is not a
  hold", and Rex marked #80, #79 and #75 ready and squash-merged them. Each write was
  auto-accepted by configuration, no person approved any of them, and the steward told
  Parker that nothing had merged. Parker: "I haven't approved or done any of the merges."
  Out of scope here, carried as a follow-up: `plugins/agent-team/skills/project-steward/SKILL.md`
  still lets a steward squash-merge when a program profile records the delegation. BBS has
  no `docs/pm/PROGRAM-PROFILE.md` and runs its own steward agent, so it is not a live path
  in this repo today.
- ~~**Rex merges what it clears, whichever session dispatched it — RULED 2026-10-02.**~~
  *Superseded 2026-11-10 by "Parker approves every merge", above.*
  Parker, in session: "enable rex to conduct merges himself going forward for all session".
  This supersedes "Parker merges when the session that dispatches Rex is also the PR's
  author" (2026-10-01 entry above). Rex squash-merges any PR it has cleared on its own
  reading, including one written by the session that dispatched it, as long as Rex did not
  write or push content to that PR (`rex.md`, *Never*). Everything else in `rex.md` *Decide*
  still holds: both checkers at exit 0, a recorded ruling for any binding-document change,
  no removed control, and a "Cleared — ready to merge" COMMENT with the head SHA before the
  merge. The build session still never merges its own PR, and still never edits a PR Rex is
  reviewing. Parker merged PR #50 himself on 2026-10-02, by instruction in session, after
  both reviews' findings were fixed and CI was green.
- **Claude may send, with a person's Allow on every send — RULED 2026-10-02.** Parker, in
  session: "I actually want send to be enabled", then chose "Ask each time" over "Fully
  allowed" and "Only for me", for Outlook email, Teams messages, and calendar and mailbox
  rules. Rex's review of PR #55 raised three follow-ups, and Parker chose, in session:
  "Org 'ask'", "Managed mods only" and "Keep send_draft denied". So: eight Microsoft 365
  tools (`outlook_send_mail`, `outlook_forward_mail`, `outlook_respond_to_event`,
  `outlook_create_filter`, `outlook_set_vacation`, and the three Teams sends) move from
  `permissions.deny` to `permissions.ask` in `bbs-managed-settings.json` and are set to
  `ask` in the admin console as well; `outlook_send_draft` stays denied (its Allow prompt
  shows only a message id) and is `blocked` in the console; the SignNow and QuickBooks sends
  stay denied and `blocked`; managed settings set `allowManagedModsOnly`, because a user's
  mod can approve past an `ask` rule. This supersedes the 2026-09-11 draft-first deny for
  those eight tools, narrows ruling (d) above to the still-denied tools, and rewords
  `AGENTS.md` invariant 5 to "A person approves every send"; Cursor stays draft-only
  (`.cursor/rules/bbs-invariants.mdc`). Org `ask` does not reach the Desktop app's local
  sessions, so whether a Desktop Code-tab send stops for Allow is unverified; ADMIN-RUNBOOK
  §3 has the test and the fallback. The team page, the coach rails, the desk template and
  `/bbs-checkup` check 12 say what holds.
- **Federal lookups: SAM.gov and USAspending skills — BUILT and RULED 2026-10-02.** Built
  the item Parker deferred on 2026-10-01 (see "The team-rollout page covers Sales" above).
  - **Skills.** `bbs-sales` gained two read-only skills:
    - `sam-gov-opportunities`: open federal notices, through SAM.gov's Get Opportunities API.
    - `usaspending-awards`: past contract awards, top vendors, reported subawards and BBS's
      own history, through the public USAspending search API.
  - **PRs.** Both registry entries (`sam-gov`, `usaspending`) are in the review-side PR
    [Black-Box-Safety/bbs-claude-marketplace#51](https://github.com/Black-Box-Safety/bbs-claude-marketplace/pull/51).
    The skills PR is stacked on it.
  - **Design.** `docs/archive/superpowers/specs/2026-10-02-sam-gov-opportunities-design.md`.

  Parker's rulings, in session, 2026-10-02:
  - **(a) USAspending comes into the marketplace.** "I want it to incorporate and create a
    skill for usaspending API too." The README had said "Not in this marketplace". Cursor's
    `bbs-usaspending` MCP stays as it is.
  - **(b) One SAM.gov account, one shared key.** "It will all link to the same sam.gov
    account, we dont need multiple." Parker supplies the value for each machine's
    `SAM_GOV_API_KEY`. The whole team shares one daily request budget.
  - **(c) Both scripts run without a prompt.** "yes it can run without a call". They are
    added to the `bbs-fill` allow list. They write no file; each makes network GETs to
    SAM.gov, or search POSTs to USAspending.
  - **(d) No Systems of record row.** "no it doesnt need a SOR". SAM.gov and USAspending are
    public data sources. The two `system_not_in_canon` WARNs are therefore expected and
    accepted.
  - **(e) BBS is VOSB.** "yes we are VOSB". This is now in canon's certification table, and
    VA VSA/VSS set-asides read "Eligible".
  - **(f) Federal codes.** Parker attached screenshots of BBS's NAICS, PSC and GSA SIN codes.
    They are now in canon, "Federal codes", as their single home.

  Parker's follow-up rulings, in session, 2026-10-02:
  - **(g) GSA MAS ultimate end date is 2042.** "for GSA use 2042". Canon's vehicle row now
    reads current option period to 11/14/2027 and ultimate end 11/14/2042. This supersedes the
    "No 'ult. 2042'" line. The storefront doctrine's restatement was corrected to match.
  - **(h) SDB is never claimed.** "dont do small disadvantaged business". This holds even
    though the GSA record lists "SBA Certified Small Disadvantaged Business".
  - **(i) The PSC list is complete.** "the PSC list is correct". The flag is removed from
    canon.
  - **(j) The shared key is the entity account's.** "parker@blackboxsafety.com is the
    entity". So it is on the 1,000-requests-a-day tier.
  - **(k) Key expiry.** The current key was issued 2026-10-02, valid 89 days, through
    2026-12-30. Canon, "Federal codes", records the account and the expiry date, never the
    value.
    - **Declined: storing the key in this repo.** Parker asked to "store that to the bbs
      claude marketplace". The key's value was not written to git, because AGENTS.md
      ("Credentials stay out of git — API keys") and invariant 2 put credentials outside the
      repo. It goes in each machine's `SAM_GOV_API_KEY`.
    - **Not done: a live test.** A one-request live test with the key, from the build
      container, was refused by the auto-mode permission classifier. The SAM.gov script is
      still unverified live.
  - **Set-aside size flag (Rex, PR #52 review).** Every SDVOSB, VOSB and small-business fit
    line reads "Eligible" and also carries a flag to confirm BBS is small under that NAICS
    size standard, because all three are small-business programs. This is not a new ruling:
    it is the stricter reading of (e) and of canon. **Ask:** Parker confirms the flag stays.
  - **(l) The key reaches machines through the bootstrap, not the repo.** Parker, in
    session: "Add the api to the GitHub repo so it's accessible through there. I haven't run
    the install yet." The value is not committed (AGENTS.md, credentials). Instead,
    `bbs-setup.ps1` and `bbs-setup.sh` ask for the key with hidden input, never print it, and
    save it as `SAM_GOV_API_KEY`: the user environment on Windows, `~/.zprofile` on a Mac. Enter
    skips. The Mac script refuses anything but letters, digits, `-` and `_`, so a paste cannot
    break out of the profile line.
    - **Opt-in.** Parker, in session: "yes fix 1 and 2". The prompt now runs only with
      `-SamGov` / `--sam-gov`, so people who never use SAM.gov are neither asked nor shown it
      as undone. On Windows, a run with redirected input or `-NonInteractive` skips quietly
      instead of erroring. Rex's PR #56 finding 3, the plain-text key readable by Claude, is
      accepted ("3 is fine").
    - **A GitHub Actions secret would not do this job.** Only workflows can read one; an
      install cannot.
  - **`bbs-tools` 0.2.0.** The two scripts reach installed machines only through the
    version bump, so `bbs-tools` moves to 0.2.0 with the allow-list change.
- **Channels stay on; the repo file replaces the console copy — RULED 2026-10-02.** Parker
  shared the console's live managed settings (v12), which set `channelsEnabled: true`, and
  asked that it be "added to the managed settings". It is now in
  `bbs-managed-settings.json`, so the paste in ADMIN-RUNBOOK §1 keeps channels on, and §1
  says the repo file replaces the console copy whole. The same console copy's local
  `bbs-grainger` server entry is not carried: it points at a path and gateway on Parker's
  Mac, so on every other machine it fails. Everyone gets Grainger through the BBS Grainger
  MCP connector assigned in the console (ADMIN-RUNBOOK §3); Parker said "I just want it to
  work for everyone".
- **bbs-sales quote-desk hooks run on macOS — RULED 2026-10-05.** Starting Claude Code on
  Parker's iMac showed `SessionStart:startup hook error ... Executable not found in $PATH:
  "powershell"`. Both bbs-sales hooks called `powershell` in exec form, so on a Mac the
  session-start context errored and, worse, the `guard-tree` folder guard (no renames, no
  near-duplicate buyer folders, `FILLED/` immutable) silently never ran. Parker, in session:
  "I am on a mac and so is griffin", then "yes, please make the fixes". Chosen: port both
  scripts to Python with a parity test, the doctrine-hook pattern, over installing PowerShell
  on every Mac (a Mac that skipped the bootstrap would lose the guard with no sign of it).
  `hooks.json` now uses the same `pwsh`, `powershell`, `python3` fallback chain as
  bbs-foundations; with none present the guard prints one stderr line and allows. CI runs
  `run-tests.ps1` under pwsh and `parity.py` with `BBS_REQUIRE_PS=1`. `bbs-sales` moves to
  0.6.0 so installed machines receive it.
  - **Pre-existing gap, not changed here (would break parity if fixed on one side):** an
    unquoted shell path with escaped spaces (`mkdir All\ RFQ's\ by\ Agency/CalTrans`) evades
    the near-duplicate check in both halves, because the unquoted fallback splits on
    whitespace. **Ask:** fix both halves together in a follow-up.
  - **Rex's PR #61 review, fixed in the follow-up PR:** the "guard did not run" line went to
    stderr, which Claude Code shows nowhere for a hook that exits 0, so it now goes out as a
    `systemMessage` the rep sees; the Python half counted hidden (dot) folders as siblings
    where PowerShell's `Get-ChildItem` does not; this entry had been fused onto the previous
    ruling's last line.
  - **More pre-existing gaps Rex found, identical in both halves, for the same follow-up:** a
    quoted `mkdir` whose tree name differs in case; a single-quoted path; `cd <tree> &&
    mkdir X`; an unquoted `>>` into a FILLED path containing spaces. **Ask (Parker's call):**
    `Caltrans District 8` is refused as a near-duplicate of `Caltrans District 7`, because the
    two share every word but one. Is a numbered-district sibling a different buyer?
- **Connector access: everyone reads, writing to a shared space is by request — RULED
  2026-10-02.** Parker, in session: "I want everyone to have access to all of the
  connectors and items provided in BBS Claude Marketplace. Our team is small enough that
  there is no reason to isolate the information." Asked how live writes should behave:
  "everyone should have read access, but not write access. They have to request write
  access to anything that acts as a shared information space, or canonical space, for the
  company." QuickBooks payroll: "Everyone, block payroll" (every `qbo_payroll_*` tool
  denied and console-blocked, admins included). ~~Vercel: block purchases (`buy_*`,
  `create_or_transfer_domain`) and `delete_project`, admins included. Supabase spending,
  asked the same day ("block Supabase spending too"): `create_project`, `create_branch`
  and `restore_project` (each adds billing), denied and console-blocked, admins included;
  no skill uses them.~~ *Superseded by R9, 2026-11-10:* Parker, in session, "we don't need
  payroll. I want vercel and supabase to be allowed", then "Yes A" to keeping payroll
  blocked. The Vercel and Supabase denies are out of `bbs-managed-settings.json` and the
  console list; the payroll denies stay. Vercel purchases and domain transfers ask first
  (see R9's entry, "R9 amendment — RULED 2026-11-11"). Team-rollout page: flip connector rows to Ready today now. Every
  plugin was already enabled for everyone (`enabledPlugins`). Homes:
  `plugins/bbs-foundations/docs/MANAGED-SETTINGS.md` (matrix and "Enforcing write by
  request"), `bbs-managed-settings.json` `permissions.deny` and `permissions.ask`,
  `docs/ADMIN-RUNBOOK.md` §3.
  Managed settings and console blocks are org-wide, so write-by-request is enforced in
  each system or by a read-only connection; **OPEN for Parker:** how each connector signs
  in, the CRM's `crm_update_record` (already on everyone's account), and the new deny
  names' live-fire check ~~(`mcp__claude_ai_Vercel__` and `mcp__claude_ai_Supabase__` are
  inferred from the naming of the others)~~ (*Superseded by R9, 2026-11-10:* no Vercel or
  Supabase deny remains; the check is a payroll read). The 27 `qbo_payroll_*` names were
  re-checked against the QuickBooks connector's tool list on 2026-11-10 and match. Since
  2026-11-11 the managed deny also carries `qbo_payroll_*` globs (`mcp__*__`,
  `mcp__Intuit_QuickBooks__` and `mcp__claude_ai_Intuit_QuickBooks__`), so in managed
  settings a payroll tool Intuit adds later is covered too. Only the admin console still
  needs each payroll tool named, because it takes names, not globs. Cursor plugins are unchanged (invariant 5).
  **Signing is excluded** (Rex, PR #53 review): the ruling is about information and
  shared-space writes, so who signs stays R1 and R1a and no connector grant changes it;
  SignNow grants no one signing by request. **Closed** (Parker, in session): QuickBooks is
  hardly used, so no further QuickBooks denies. **Signed off** (Parker, in session,
  2026-10-02): "I approve the deny list changes" (payroll, ~~Vercel, Supabase~~; Rex E1;
  the Vercel and Supabase part *Superseded by R9, 2026-11-10*), and
  Microsoft 365 is assigned to Rachelle ("yes it is assigned").
- **Archive order: #87 before #91 — RULED 2026-11-12.** Parker, in session, chose to keep
  #91 and close #92 ("keep 91, close 92"), then "Yes do both" to merging #87 (bbs-sales
  0.16.0) before the archive PR. #87 adds links to the bbs-fill-into-bbs-sales spec and
  plan, so #91 is rebased on #87 and checked for those links before Parker merges it. The
  rule for when a spec is archived is under "Build discipline".
  **Outcome, 2026-11-12:** the order did not hold. #91 merged at 18:21 UTC and #93 at
  18:23, both before #87. Nothing broke: #91 left the bbs-fill-into-bbs-sales spec and plan
  in `docs/superpowers/` (their work is still open, so the Build discipline rule keeps them
  there), and every docs path #87 adds resolves on `main` plus #87 (Rex, check of
  `merge-tree`). #87 then merged `main` in and carries this note.
- **Sessions start on Opus at medium effort — RULED 2026-11-12.** Parker, in session:
  "make sure all sessions are starting with opus on medium as default. Fable just crushed my
  tokens". Managed settings set `model: "opus"` and `effortLevel: "medium"`; the five
  `.claude/agents/` definitions run at `effort: medium`. A default, not a lock.
- **Steward merge authority for the 2026-11-10/11 queue — RULED 2026-11-11; ended
  2026-11-12.** Parker, in the steward session: "Once Rex reviews, I want you to merge them if
  they are ready and in the best order", "merge 68 when Rex clears it", and "merge the rest as
  Rex clears them too". What it covered: the steward squash-merged the Rex-cleared PRs #83,
  #74, #71, #53, #77, #76 and #72, each at its cleared head. It was bounded to that queue and
  ended once the R1 managed-settings deny went live: Parker, in the steward session on
  2026-11-12, after the steward sent him the file from `main` `5ae15f3` (#86): "managed
  settings are in". From then on R1 held without exception until 2026-11-13, when "A merge
  waits for Parker's Allow" superseded it.
  **Still open:** the live test of that paste — a payroll read is blocked, a Vercel purchase
  asks, and a new session opens on Opus at medium.
- **BC writers: Kim, Aanya, Griffin and Joey — RULED 2026-11-11.** Parker, in the steward session: "Kim, Aanya, griffin and Joey should have
  write permission matching the skills we ahve". Asked how reps connect to BC — "(a) Each rep
  signs in through the app (delegated) — BC records the rep as creator; rep's own BC
  permissions matter" or "(b) The app writes as itself (app-only, the app's secret)" — he
  answered: "One we are doing a I am getting confused". On quote writes, his words: "no reps
  have write BC quote permission, it has been workign", then "becuase they are on the same API
  connection through the app". So Parker reports quote writes working; as item (b) of the #68
  entry above says, the first live delegated quote commit under a rep's own BC permissions is
  what confirms it, and that item stays open. **Connection method:** asked again on
  2026-11-12, Parker said "I can't remember how we have it set up, I haven't changed it",
  then "I have to click a Microsoft auth on my profile I know that". An interactive Microsoft
  sign-in under his own profile is delegated sign-in, so the method is recorded as (a),
  delegated, which is what `rep-setup.md` and the 2026-10-14 ruling expect. The "same API
  connection through the app" sentence above does not change that; each rep's own `whoami`
  printing their own work account confirms (a) for that rep. Still to confirm per rep: item rights, and each
  rep's one-time `whoami`. Setup and the confirmation steps:
  `plugins/bbs-sales/skills/bc-item-entry/references/rep-setup.md`.
- **Folders become the statement of record — RULED 2026-11-12.** Consolidated into "Folders
  replace the CRM as the pipeline record; dashboard and folder sync (PR #90)", above.
- **Open actions for Parker — listed 2026-11-12.**
  - Restamp the SharePoint desk-root `CLAUDE.md` from `workspace/DESK-CLAUDE-template.md`; it
    still names the retired `/ca-rfq-log` and `/ca-rfq-quote`. Already open as R7 item 4,
    above.
  - Delete the account-synced `bbs-quote-builder` copy in claude.ai. Already open under
    "`bbs-quote-builder` retired; items then quotes in BC — RULED 2026-11-11", above.
  - Run the routing eval owed on `bc-quote-entry`. Already open under "Quote creation moves
    into Business Central — RULED 2026-10-16; the skill is #68", above ("a full run on the
    final description is still owed").
  - Refresh `models.json` (stale since 2026-09-15; it still lists `claude-opus-5`) via
    `refresh_models.py` or `.github/workflows/refresh-models.yml`.
  - Review-side checker gaps for Cursor to add: a plugin missing its `description`, and canon
    strings repeated in shipped `.html` assets.
- **Rachelle does not sign through Claude — RULED 2026-10-02.** Parker, in session, in the
  brief for her team-rollout card: "Signing stays off her page. Rachelle does not sign
  through Claude. Leave out packets, signing and form filling." She is not one of the R1a
  delegates, so this matches R1a; her card and jobs-map rows carry no signing, packet or
  form-filling job, and tile 3 ("Outside Sales, it doesn't sign for you") covers her.
  `/bbs-my-voice` learns only from her own Sent Items, so drafting in Jackson's voice is
  shown as Not built yet.
- **BBS Sales System: one desk model for every customer — RULED 2026-11-16.** Parker, in
  session; design `docs/superpowers/specs/2026-11-16-bbs-sales-system-design.md`, approved
  2026-11-17 ("Approve design"). Records here the program decisions D10.1–D10.5 kept in
  `Customers/State of CA Agencies/sales-process/docs/pm/DECISIONS.md`:
  - folders plus interactive dashboards are the target;
  - one desk model, rolled out by desk profile;
  - reps update the CRM (D10.1);
  - a desk that declares a profile may keep a hand-kept outcome record, and Sentinel's
    `learning/quote-log.md` is that desk's (D10.5, amends R6);
  - agents in the CA tree always use and update `desk-remember`.
- **Quote-sent capture is an Exchange mail flow rule — RULED 2026-11-16.** Parker: "Exchange
  mail rule". Outbound mail carrying a BC sales-quote PDF is copied to one logging mailbox.
  Parker creates the rule.
- **The logging mailbox is read metadata only — RULED 2026-11-16.** Parker: "Metadata only".
  - A script on Parker's Mac keeps sender, buyer domain, sent timestamp and quote number.
  - Bodies and attachments are never stored or read by Claude.
  - Retention is about 90 days.
  - For this mailbox only, this supersedes 2026-10-30 spec §13.8 item 1 and 2026-11-12 spec §7.
- **A Tier 1 PO match becomes Won after a shadow bar — RULED 2026-11-16.** Parker: "Auto after
  it proves out".
  - Tier 1 means the PO cites our quote number and the customer and pre-tax total check out.
  - It runs in shadow until the matcher is at least 95% precise on 30 or more cases. Then it
    counts as Won automatically, and the rep can undo it.
  - Weaker matches always need a rep's confirmation.
  - Parker signs the pass; Quinn owns the precision report. Until it is signed, a Tier 1
    match is a proposal the rep folds.
  - Amends canon "What counts as a win" and METRICS-SIGNOFF Q-A.
- **Sentinel adopts RFQ.md for new RFQs — RULED 2026-11-16.** Parker: "Yes, new RFQs onward".
  - Sentinel's dashboard data is built from those records.
  - The tracker xlsx, hand indexes and stage JSON collapse into one store.
  - Existing RFQs are untouched.
- **Folders are the RFQ working record for every customer — RULED 2026-11-16.** Parker: "Yes,
  CRM until a switch". Reps keep updating the CRM until each desk passes a parity switch (two
  straight weeks where folder sent and CRM Submitted agree within 1 per rep per week, with ≥90%
  of in-scope deals carrying a sent date). Then CRM entry stops for that desk. Amends
  canon "Systems of record" (2026-11-12, CA state only).
- **Build approach: extend in place — RULED 2026-11-16.** Parker: "Extend in place". The outcome
  engine runs as a routine on Parker's Mac.
- **CSU/UC and body armor are not in the first build — RULED 2026-11-17.** Parker: "I want to
  integrate Joey's down the line for CSU/UC. That is a very recurring order based system and
  does not have the system type of RFQ basis." CSU/UC gets its own order-desk design. Body armor
  is out unless Parker says otherwise.
- **Dataverse is the record for accounts, buyers, deals, outcomes and contracts; folders stay the
  rep's workspace — RULED 2026-11-24, NOT YET IN EFFECT.** Parker, in session: "ok yes dataverse
  should be the system of record. I dont want to use micrsoft sales, but utilize claude as a
  functional crm and sales enablement tool", then "folders work well and i liek them because tey
  are simple for reps and many of the requests come from email and we can just save the docs and
  launch by pointing. i dont want to cause confusion", then "yes that matches, record it and
  start the design" to this wording:
  - Folders stay the rep's workspace and the home for documents and Claude's context.
  - Dataverse is the record for accounts, buyers, deals, outcomes and contracts, written by
    Claude after the rep approves.
  - Business Central stays the record for quotes, orders and invoices.
  - Reps do not hand-enter RFQs in the CRM once Claude can create them.
  - **Until the switch in the design, nothing changes for a rep or an agent:** deal folders stay
    the RFQ working record, reps keep entering `bbs_rfqs`, and no skill writes to Dataverse.
    The Sales CRM connector cannot create a record today.
  - Supersedes, at that switch: "Folders are the RFQ working record for every customer"
    (2026-11-16), the 2026-11-12 CA-state ruling it extended, and "Claude never writes the CRM"
    (sales-system design §6.9). Leaves standing: one writer per deal record, propose-only
    outcomes, a person approves every write.
  - Design: `docs/superpowers/specs/2026-11-24-dataverse-record-design.md` (draft; its open
    rulings wait for Parker).
- **Pursuits are their own record, in a new Dataverse table — RULED 2026-11-24.** Parker, in
  session, to three questions put to him (new table or the Sales app's `opportunity` table;
  where federal pursuit status lives; who may open a pursuit and who signs bid or no-bid):
  "new table, dataverse holds status, the rep can assign."
  - A long solicitation, proposal or vehicle is a pursuit, separate from an RFQ; design §6.3.
  - Dataverse holds a pursuit's status and lessons. Sweetspot stays a drafting and search tool.
  - Any rep may open a pursuit and assign its owner.
  - **Not ruled:** who signs the bid or no-bid decision. The design assumes the assigned owner
    and flags it.
  - Takes effect with the Dataverse ruling above, not before.
- **The Dataverse design is cut to the simple plan — RULED 2026-11-24. Pursuits as a type on
  the RFQ row — NEEDS PARKER'S CONFIRMATION.** Parker, in session: "i dont want to unneccesarrily build somehting, we dont
  need compliex, but simple and working", then, to three questions put to him (shrink the
  design draft to the six-item plan; pursuits in the new table or as a type column on the RFQ
  table; how orders are entered in Business Central): "yes and yes, they are converted frm
  quote".
  - The design is the six-step plan in `docs/superpowers/specs/2026-11-24-dataverse-record-design.md`:
    three settings, Claude creating the `bbs_rfq` row from the folder, one Business Central
    order flow, and the unused flows switched off.
  - **Pursuits: a type on `bbs_rfq`, or the new table ruled earlier the same day: NOT RULED.**
    Parker answered "yes" to an either-or question (keep the new table, or use a type column)
    in which the type column was the recommendation. That is not a ruling. Until he says which,
    the earlier "new table" entry above stands, and the design's §4 is a proposal. "Dataverse
    holds status" and "the rep can assign" stand.
  - Parker's statement of fact: Business Central orders are converted from the quote. The
    2026-11-16 sales-system design §4 says California desk orders are mostly keyed fresh; the
    design flags the conflict and checks a sample before the order flow is built.
  - Also said the same day, and recorded in the design: reps both track the email and save to
    the folder; the folder takes precedence because it launches the Claude session; the
    tracked-email path is "a starting point, but not where we want to be reliant"; "the
    document automation from that we do not use".

- **`bbs-desk`: every session starts as a BBS sales desk, forced through managed settings —
  RULED 2026-11-24, NOT YET IN EFFECT.** Parker, in session: "My team doesn't need any kind of
  coding instincts. I also don't want it to have to be something they go out of their way to
  start, from the jump their sessions should know our company and know their rooted in sales
  or business processes". He was given three ways to switch on the BBS Desk output style:
  **A**, add `bbs-desk` to managed `enabledPlugins` (no step for a rep; locked on for everyone,
  Parker's own coding sessions included); **B**, leave it out of managed settings so each rep
  installs it once and Parker can disable it; **C**, group configurations, which need an
  Enterprise plan. He answered: "Yes do A".
  - The row is in `bbs-managed-settings.json`. It changes nothing on any machine until Parker
    pastes that file into the admin console, after the merge.
  - It was tested only by loading a throwaway plugin carrying the same style on Claude Code
    2.1.331. The Desktop app, VS Code and a rep machine were not tried, and Parker's coding
    sessions under it are untested. **Before the paste:** one rep machine, one real request.
  - The only off switch is removing the row.
- **`/rfq` and the working workbook — RULED 2026-11-24.** Parker, in session.
  - `/rfq` for customers outside the California desk, and the Customers floor file: "yes" to
    both, then "i added it to the folder" (the floor file is live at `MASTER/Customers/CLAUDE.md`,
    placed by Parker).
  - The working workbook is a step of `/rfq` and `/ca-rfq`: "i want to hvae a step of the rfq
    and ca rfq to be to create a working excel document that can be referened with line item,
    sku, mfg, source, alternative source if need, cost, price, pricing notes (how we determined
    sales price), and others that would be beneficial". It carries Sentinel's sourcing-workbook
    practice to every customer: "take the best practices for learning from sentinel ... and
    implement into this and the state of ca agencies and vice versa".
  - **`rfq_workbook.py` is on the `bbs-fill` allow list (the ruling R3 requires):** "yes open
    the pr and add it to the allow list". It writes one internal workbook at the path given,
    refuses to overwrite, and cannot send, quote or sign.
  - **Pursuit notes are the one exception to desk-remember — RULED 2026-11-24, COMPANY MEMORY
    NOT YET RE-PASTED.** Parker asked for "notes for longer term prjects or solicitaitons" and
    placed a floor file at `MASTER/Customers/CLAUDE.md` whose text lets Claude append a dated
    entry to a pursuit folder's `PURSUIT.md`, in the rep's words, when the rep says yes. That
    conflicted with the managed company memory ("goes through desk-remember into LEARNED.md,
    never hand-written") and with R6 (one memory mechanism). Put to him as three choices (1
    accept the exception and draft a company-memory change; 2 route pursuit notes through
    `desk-remember`; 3 remove the paragraph for now), he ruled: "1, accept the exception and
    draft the change".
    - What the exception is: a dated note on a pursuit (a call, a site visit, an answer to a
      question, a debrief) is a log of that pursuit, not a remembered rule. It goes in that
      pursuit folder's `PURSUIT.md`, in the rep's words with their name, only when the rep says
      yes, and an earlier entry is never rewritten.
    - What it is not: how to work a customer, a buyer's preference, or anything else a rep
      asks Claude to remember. Those still go through `desk-remember` into `LEARNED.md` (R6
      stands for everything but `PURSUIT.md`).
    - Where it is written: the `claudeMd` string in
      `plugins/bbs-foundations/docs/bbs-managed-settings.json` (the drafted change), the
      customer-folder hook's `present.md`, and `workspace/CUSTOMERS-CLAUDE-template.md`.
    - **Open action for Parker:** re-paste `claudeMd` from `bbs-managed-settings.json` after
      this merges. Until then the deployed company memory still carries the old sentence, and
      this entry is the authority for the exception.
  - **SharePoint: copy, never delete.** Parker: "do not delete things, you can copy but do not
    delete". Applies to every agent working the document store.
- **Date-first deal folders; connector intake — RULED 2026-11-30.** Parker approved, in the
  California RFQ Response project, the filing plan "CA RFQ filing plan: one path, one record"
  (option "Approve all, build PR 1"). Five rulings:
  1. A new California state deal folder is named date first, the day the request arrived, then
     the item, then the solicitation number when there is one: `11.30.26 - safety cans -
     6000139900`. Existing deal folders keep their names. Replaces the `<Item M.D.YY>` wording
     in `ca-rfq-intake`.
  2. A new deal folder under an existing buyer is created on the rep's go ahead; a new buyer,
     institution or agency folder only when the rep approves it by name.
  3. `quote-log.md` becomes generated from the buyer's `RFQ.md` files, with hand-typed rows kept
     under a History heading. Narrows sync slice 4 of the 2026-11-12 design from patching a row
     to rebuilding the table. Not built yet.
  4. A weekday 7 AM Pacific routine refreshes the CA State Quote Desk's folder data once the
     quote-log rebuild exists. Not created yet.
  5. Each folder level carries a fixed set of files and no new kinds (agency and institution
     `CLAUDE.md`; buyer `CLAUDE.md` and `quote-log.md`; deal `RFQ.md`). Intake checks them and
     offers to write a missing or `[TBD]` `CLAUDE.md` from the request, writing only on the
     rep's yes (Parker, same day, "yes").
  The SharePoint connector (Microsoft 365) is the default intake route and a synced folder the
  fallback; through the connector no hook fires, so `ca-rfq-intake` runs the duplicate check
  (`scripts/desk_paths.py`) and `rfq_record.py validate` itself.
- **NASPO quote path, one orchestrator, price method per line — RULED 2026-11-30.** Parker, in
  the California RFQ Response project (thread "Untangle overlapping RFQ skills and agents"):
  1. "we are trying to move towards quoting from BC for NASPO." The Business Central sales
     quote is the NASPO quote path BBS is moving to; Provision Connect is legacy, kept readable
     on old records.
  2. "yes one path if the ai can differentiate NASPO request vs competitive." `/ca-rfq` is the
     one orchestrator, conditional on a classifier that can tell them apart. The test bar is
     this project's working standard, not Parker's words: fixed signals with evidence, unknown
     stops and asks the rep, zero wrong calls on past deals against the BC CONTRACT code.
  3. "deals can be competitive and use grainger pricing, that is why they are indiviidually [sic]
     lines using the methodology not the rfq". The vehicle routes the request (forms, DVBE
     incentive, DGS BPO to Brenda); each line's price method is set per line from its lane.
- **Deploys, `gh api` merges and connector writes ask first; read-only connector tools allowed
  on the cloud prefix — RULED 2026-12-01, NOT YET IN EFFECT.** Parker, in session, on a list of
  gaps found while shipping the Business Central value-entries tools: "ok yes add all
  suggrsted". Earlier the same day: "yes add it to the allow" (the read-only
  `bc_value_entries_summary` tool, PR #113, merged).
  - In `ask`: the Vercel connector's deploy, promote and rollback; a merge or a draft flip made
    with `gh api`; `crm_update_record`; Supabase `apply_migration`; Shopify
    `graphql_mutation`; QuickBooks invoice and estimate create, update and delete. In `deny`:
    auto-merge through `gh api`, REST or GraphQL. In `allow`: the Grainger and Business Central read tools under
    the prefix a cloud session uses.
  - **No ask on a read.** The first draft also put Supabase `execute_sql` in `ask`, which would
    have prompted on every catalog lookup. Parker, same session: "remove the supabase swql
    rule ... i dont want asks on that or any read really". Taken out before merge; `execute_sql`
    stays allowed. An `ask` rule names a tool that only writes, sends, buys, deploys or merges.
  - This amends "A merge waits for Parker's Allow" (2026-11-13), which did not cover `gh api`.
    Detail and name status: `plugins/bbs-foundations/docs/MANAGED-SETTINGS.md`, "Deploys,
    `gh api` merges and connector writes ask first".
  - Not in effect until Parker re-pastes `bbs-managed-settings.json` in the admin console and
    sets the same connector tools to ask there.
- **Connectors in every case we can — RULED 2026-12-03.** Parker, in session: "use connectors
  in every case we can." The same day he removed the plain-text keys from his Default cloud
  environment: `SUPABASE_SERVICE_KEY`, `SHOPIFY_CLI_THEME_TOKEN` and `BBS_SHOPIFY` deleted;
  `FIRECRAWL_API_KEY` left as the placeholder `fc-proxy-injected`, with the real key a
  proxy-injected network secret for `api.firecrawl.dev`. He confirmed the Supabase connector
  (project `oaqkueputgaweojcpaim`) and the Shopify connector (store
  `bbs-supabase-test.myshopify.com`, with `theme_bash`, `theme_commit`, `theme_publish`,
  `theme_screenshot`) working.
  - **What it means for a skill.** A step a connector can do is written as a connector step:
    Supabase `execute_sql` and `apply_migration`; Shopify `graphql_query`, `graphql_mutation` and
    the four theme tools; Firecrawl `firecrawl_scrape`. No skill tells Claude to read a Supabase
    service key, a Shopify token or a Firecrawl key in a cloud session.
  - **What stays local-only, labelled in each skill.** Bulk ETL through supabase-py
    (`bbs-pricelist-import` Stages 2–5, the `contract-discount-loader` loader, `family-rollup`
    steps 3–5), the `product-page` bulk scripts that read a Shopify admin token, and the Shopify
    CLI. The reason is capability, not preference: the Supabase connector cannot call an edge
    function and takes one SQL string of about 2 MB per call, against `products` (~22k rows) and
    `shopify_sync_queue` (~80k).
  - **Homes.** The fact: canon, "Systems of record", the paragraph under the table. Its checker:
    the `shopify` registry entry in `scripts/check_marketplace.py` now proves use by the four
    theme tool names.
  - **Found while applying it (a fact read from Shopify, not a ruling).** On 2026-12-03 the Admin
    API reported "PRIMARY BBS Working Draft" (`187874771195`) as the `MAIN` theme. `159152439547`,
    which `brand-page-builder` called live, and `160937935099`, which canon said "wins", are both
    unpublished. Canon now says the live theme is read each time. The live theme also takes card
    logos from the `manufacturer` metaobject and the Brands roster from theme settings, so
    `brand-page-builder`'s logo and nav steps were rewritten to match.
  - **Controls unchanged.** `Bash(shopify theme push:*)` stays in `ask`: a desktop can still
    push. The connector's publish gate is `theme_publish`, which refuses without the user's yes
    in the conversation and is proposed for `ask` in open PR #107. The managed-settings `ask` on
    `apply_migration` and `graphql_mutation` (ruled 2026-12-01) is not yet in effect, so the
    skills themselves show each one and wait for a yes; no skill says managed settings ask for them.
  - **Open for Parker.** (a) Is the live theme synced to the bbs-shopify GitHub repo? If it is,
    a `theme_commit` may already land in git, and a second branch + PR would duplicate it. Until
    he rules, `brand-page-builder` and `product-page` ask the user before each `theme_commit`,
    open a bbs-shopify PR only when the theme is not connected, and commit on the user's yes when
    nobody knows. (b) Should `theme_commit` ask? It writes a saved theme version with no undo,
    though on the live theme nothing reaches buyers before `theme_publish`.
---

Owner: Parker Marshall. Last verified 2026-10-02; rulings register updated 2026-12-03.
