---
name: ca-rfq-intake
description: Log an inbound California state quote request into the right customer folder and open its run record — the first move on any state RFQ, NASPO or competitive. Use this the moment a request arrives from a CDCR institution, CalVet home, DSH hospital, Caltrans district, CalFire unit, CMD, DWR, or any State of California agency, whether it comes as an email with attachments, a bare item list, a Line-Item Cost Worksheet, or a portal link — and use it before pricing anything, because an RFQ that never got logged is the one that misses its deadline. Also use it when asked to file, log, intake, or "start" a state quote request, or to find where a request should live.
requires: [python3]
degrades-without: [microsoft-365]
---

# CA state RFQ intake

Logging is the cheap step that makes every later step possible. An RFQ that lands in
an inbox and never lands in a folder has no deadline anyone can see, no history for the
next quote to learn from, and no place for the certs to go. This skill does that first
move and stops — pricing and paperwork come after, in `naspo-quote`.

It runs the same for a NASPO ValuePoint reorder and a competitive solicitation. The
difference shows up at pricing, not at intake.

## 0. Pick the route: the SharePoint connector first

The State of CA Agencies tree is one SharePoint library, `Black Box Safety - MASTER`. OneDrive
on a rep's computer is a synced copy of the same files, so a folder made either way shows up in
both. Kim, Aanya and Parker all file the same way:

- **Connector route (the default).** When the Microsoft 365 connector is connected, read and
  write the tree through it: `sharepoint_folder_search` once to find `All RFQ's by Agency`,
  then `read_resource` on folder ids to list each level, `sharepoint_create_folder` one level
  at a time, `sharepoint_upload_file` for new files and `sharepoint_update_file` to change
  one. This works from a shared project, a cloud session or any rep's laptop.
- **Synced-folder route (the fallback).** When the connector is not connected, or the rep
  says to work in their synced folder, write to the local path. The guard hooks fire there on
  their own.

Through the connector **no hook fires**: not the duplicate-buyer guard, not the no-rename
guard, not the RFQ.md check. This skill runs those checks itself, with the same code, so the
two routes give the same answer. Say which route you are on in one line.

Two connector habits that matter:

- **List, never search, below the root.** Folder search is fuzzy and returns unrelated files.
  Walk down by folder id from `All RFQ's by Agency`.
- **Read before you replace.** `sharepoint_update_file` overwrites with no check, and a folder
  listing carries no modified time. Just before every replace, read the file again and
  compare its text with the copy you changed. If it differs, someone else wrote it: stop,
  start from the new text and redo the change. SharePoint keeps version history if two
  writes still cross.

## 1. Find the folder before creating one

The tree is
`Customers/State of CA Agencies/All RFQ's by Agency/<Agency>/[<Institution>/]<Buyer>/<M.D.YY> - <item> [- <solicitation #>]/`.

Work down it in that order and reuse what exists:

- **Agency** — the folder usually carries the Grainger account in its name
  (`CMC - 887895111 - California Men's Colony`). Check
  `references/agency-tree.md` for the current list before inventing a folder; the
  same agency appears under several names in the wild (Caltrans/Cal Trans, CDCR
  institutions by acronym). Never file into a retired twin: use the `(ALL)` folder.
- **Institution** — only CDCR, CalVet and DSH nest by institution, then buyer.
  Departments (DWR, CMD, PDC, CDFW and the rest) nest straight to the buyer. A request with
  no named buyer goes to the agency's `_Unassigned Buyer` folder, never a deal folder at
  agency level.
- **Buyer** — if the buyer is new to us, create their folder and a `CLAUDE.md` from
  `references/buyer-context-template.md`.
- **Deal folder** — date first, the day the request arrived, then the item in lowercase, then
  the solicitation number when there is one: `11.30.26 - safety cans - 6000139900`. Build the
  name with the script, not by hand, so every rep's folders read the same and the desk tools
  see them as deals:

  ```
  python3 "$SKILL_DIR/scripts/desk_paths.py" deal-name --date 2026-11-30 --item "safety cans" --solicitation 6000139900
  ```

  Existing deal folders keep their names, whatever form they are in. Never rename one.

Ruled by Parker, 2026-11-30 (STEWARD register, "Date-first deal folders; connector intake").

**Check every folder you are about to create against its siblings.** On either route, before
each new folder, pass the parent's listing to the same near-duplicate test the guard hook uses:

```
python3 "$SKILL_DIR/scripts/desk_paths.py" check-new --name "<new folder>" --siblings <listing.json>
```

`<listing.json>` is the parent's children as a JSON list of names (or of `{name, type}`
objects as the connector lists them). It prints `exists` (reuse it), `near-duplicate` (exit
3: stop, show the rep both names, and file into the existing one unless they say otherwise)
or `new`. An `exists` that also names a twin is a known pair: take the live one from
`references/agency-tree.md`.

**Show the filing plan before anything is created.** One short block: the full path, which
levels already exist and which are new, the deal folder name, and the files that will be
saved. Then:

- a new **deal folder** under a buyer who already has a folder is created on the rep's go
  ahead ("file it");
- a new **buyer, institution or agency** folder is created only when the rep approves it by
  name, because that is the expensive mistake.

Creating a second folder for a buyer who already has one is the most common intake
error and the most expensive, because the next quote's precedent search misses it.
Search the tree by buyer name and by item before you create anything.

## 2. Save everything as received

Every attachment, unrenamed: the RFQ or worksheet, blank certs, spec sheets, the
buyer's email itself as text or PDF. Completeness matters more than tidiness — a spec
sheet you skipped is the substitution argument you can't make later. On the connector
route, upload each file into the deal folder by its folder id; a file over 1 MB, which the
connector cannot take, goes on a list for the rep to drop in, named in the hand-off.

If the buyer sent only an email body with an item list, save it as
`request-email.txt` in the deal folder. The words they used are evidence about what
they'll accept.

## 3. Open the run record

Create `RFQ.md` in the deal folder from `references/rfq-record-template.md`. Fill what
the documents actually say and flag what they don't — an empty required field is
information, a guessed one is a liability.

On the connector route the record hook cannot see the file, so check it yourself before it
goes up. Write it in a scratch folder that repeats the tree from `All RFQ's by Agency` down
(the parser recognizes the desk by that folder name), then:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/rfq_record.py" validate "<scratch>/All RFQ's by Agency/<…>/RFQ.md"
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/rfq_record.py" compile "<scratch>/All RFQ's by Agency/<…>/RFQ.md"
```

Upload `RFQ.md` and the `rfq-state.json` beside it only when `validate` passes. Every later
change to the record (a stage, the BC quote number) goes the same way: download it into the
scratch mirror, change it through `rfq_record.py`, re-read and compare, upload both files.

The fields that decide everything downstream:

| Field | Where it comes from | Why it matters |
|---|---|---|
| Due date + time + timezone | the RFQ, or the email | The only thing that can't be recovered later |
| Solicitation number | the Line-Item Cost Worksheet header, usually | Goes on every cert; missing means reference the BBS quote number |
| Vehicle | NASPO ValuePoint, DGS BPO, or competitive | Decides whether pricing is at-cost or a bid |
| Grainger account | the agency folder name or the buyer note | Wrong account, wrong price |
| Forms required | the attachment list and any "must return" language | Missing one form can make the bid non-responsive |
| Ship-to | buyer note or the RFQ | Freight, and the tax jurisdiction if tax ever applies |

Read the buyer's `CLAUDE.md` (a folder up) while you fill this in. It carries what we
learned last time: format quirks, whether they accept equivalents, how they've handled
recycled-content answers. Lines shown under DESK MEMORY at session start are what reps asked
to be remembered for this buyer and the folders above it; read those too.

## 4. Classify the request

Two questions, both answerable from the documents:

**Vehicle.** A pre-printed NASPO number on the worksheet, or an agency that buys on
one, means at-cost NASPO pricing and the standard cert packet. No vehicle named, a
"fair and reasonable" form, or language about competing quotes means competitive —
the certs are the same, the pricing is a bid, and margin is the rep's call.

**Sourceable or not.** Line items that map to Grainger item numbers price live.
Anything else needs the supplier bench, which is a different clock — flag it in the
run record on day one, not the day before the deadline.

## 5. Register it and hand off

Add a row to `../quote-log.md` in the buyer folder (create from
`references/buyer-context-template.md` if absent) so the buyer's history stays in one
readable place. `RFQ.md` holds the deal's deadline, stage, sent date and outcome, and
this log is the buyer-level summary that travels with the documents. Which system is the
record: `bbs-foundations` `references/canonical-facts.md`, "Systems of record".

**Check the standard files on the way down.** Every level of the path you just filed into
carries a fixed set, and nothing else is added:

| Level | Carries |
|---|---|
| Agency | `CLAUDE.md` (account owner, Grainger account, vehicle, standard packet, buyers); `COMMERCIAL.md` is generated, never hand-written |
| Institution (CDCR, CalVet, DSH only) | `CLAUDE.md` |
| Buyer | `CLAUDE.md`, `quote-log.md`; `LEARNED.md` only once a rep asks Claude to remember something (`desk-remember`) |
| Deal | `RFQ.md` (and its `rfq-state.json`), the request as received; `FILLED/` and `BC-import/` come later |

Intake writes the deal's files and the buyer's quote-log row. For a `CLAUDE.md` that is
missing, or a buyer `CLAUDE.md` still full of `[TBD]`, **offer** to write or fill it from what
the request itself shows (the buyer's title, email, phone, ship-to, the vehicle they named)
and write it only when the rep says yes; never fill a line the documents do not show. Build
a new one from `references/buyer-context-template.md`, or from `bbs-claude-md-forge`'s
customer-folder template at agency level. Name in the hand-off any level that is missing a
file the rep declined. Ruled by Parker, 2026-11-30.

Then say what you found and what's next — vehicle, deadline, line count, forms, and
whether anything needs sourcing. Pricing and the cert packet are the `naspo-quote`
skill's job; hand off, don't start.

## What not to do at intake

Don't price, don't fill forms, and don't email the buyer. Intake exists to make the
request findable and its clock visible. Mixing in the work that follows is how the
deadline field ends up empty.

## Reference files

- `references/agency-tree.md` — the agency and institution folders that exist, with
  Grainger accounts, so you file into the tree rather than beside it.
- `references/rfq-record-template.md` — the `RFQ.md` run record shape.
- `references/buyer-context-template.md` — `CLAUDE.md` and `quote-log.md` for a
  buyer folder, the ICM layer that later quotes read first.
- `scripts/scaffold_folder_context.py` — generate or refresh the `CLAUDE.md` files
  across the whole tree from the buyer notes already on disk.
- `scripts/desk_paths.py` — the deal folder name (`deal-name`) and the near-duplicate check
  on a folder listing (`check-new`), for the connector route where no guard hook runs.
