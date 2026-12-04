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
two routes give the same answer. If a script prints that the bbs-sales plugin is not
installed, stop and say so: do not file through the connector without the checks.

Connector rules that matter:

- **Walk by listing; search only to find the buyer elsewhere.** Below the root, reach each
  level by `read_resource` on a folder id (or one read of the expected
  `file:///{driveId}/{path}` to confirm the levels that already exist). A listing comes 200
  entries per page: read every page (until there is no closing `Note:` line) before you use
  it. The one search is the cross-tree buyer search in step 1.
- **Never overwrite or rename on create.** `sharepoint_create_folder` and
  `sharepoint_upload_file` keep `conflictBehavior` at its default, `fail`; never `rename` or
  `replace`. A `fail` means someone just made that folder or file: list the parent again and
  reuse what is there. It is the only thing that stops two reps filing the same request twice.
- **Read before you replace.** `sharepoint_update_file` overwrites with no check, and a folder
  listing carries no modified time. Keep the text exactly as you first read it. Just before
  the replace, read the file again and compare it with that first text. If it differs,
  someone else wrote it: stop, start from the new text and redo the change. SharePoint keeps
  version history if two writes still cross.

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
  no named buyer goes to the agency's (or institution's) `_Unassigned Buyer` folder, never a
  deal folder at agency or institution level. `_Unassigned Buyer` may be created on the rep's
  go-ahead; it needs no approval by name.
- **Buyer** — first look for the buyer anywhere in the tree: one `sharepoint_folder_search`
  on the buyer's last name, keeping only hits whose web address runs through
  `State of CA Agencies/All RFQ's by Agency`. A hit under another agency or institution is
  shown to the rep before anything is created (buyers move, and some are filed under the
  wrong agency). If the buyer is new to us, create their folder and a `CLAUDE.md` from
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
each new folder, pass the parent's whole listing (every page) to the same near-duplicate test
the guard hook uses:

```
python3 "$SKILL_DIR/scripts/desk_paths.py" check-new --name "<new folder>" --siblings <listing.json> [--level deal] [--all-pages]
```

`<listing.json>` is the parent's children as a JSON list of names (or of `{name, type}`
objects as the connector lists them). It prints `exists` (reuse it), `near-duplicate` (exit
3: stop, show the rep both names, and file into the existing one unless they say otherwise)
or `new`. An `exists` that also names a twin is a known pair: take the live one from
`references/agency-tree.md`. For the deal folder pass `--level deal`: a buyer's reorders
differ only by date, so a deal folder is checked for an exact match, not a near one. A
listing of exactly 200 (or 400 …) entries is refused until you have read every page and
pass `--all-pages`.

**One message, one reply.** Put the route, the filing plan and any approval in a single
message: the full path, which levels exist and which are new, the deal folder name, and the
files that will be saved or left for the rep. Then:

- a new **deal folder** under a buyer who already has a folder is created on the rep's go
  ahead ("file it");
- a new **buyer, institution or agency** folder is created only when the rep approves it by
  name in that same reply, because that is the expensive mistake.

Creating a second folder for a buyer who already has one is the most common intake
error and the most expensive, because the next quote's precedent search misses it.

## 2. Save everything as received

Every attachment, unrenamed: the RFQ or worksheet, blank certs, spec sheets, the
buyer's email itself as text or PDF. Completeness matters more than tidiness — a spec
sheet you skipped is the substitution argument you can't make later.

On the connector route, expect to upload only text: the buyer's email as
`request-email.txt` and the `RFQ.md` you write. The connector takes files up to 1 MB and
cannot carry an email attachment's bytes, so every attachment (name and size) goes on a
list for the rep to drag into the deal folder, and the same list goes in `RFQ.md` as one
`[FLAG: attachments to save — <names>]` line. The rep confirms they are in before pricing.

If the buyer sent only an email body with an item list, save it as
`request-email.txt` in the deal folder. The words they used are evidence about what
they'll accept.

## 3. Open the run record

Create `RFQ.md` in the deal folder from `references/rfq-record-template.md`. Fill what
the documents actually say and flag what they don't — an empty required field is
information, a guessed one is a liability.

On the connector route the record hook cannot see the file, so check it yourself before it
goes up. Write it into an empty scratch folder of its own, then:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/rfq_record.py" validate "<scratch>/RFQ.md"
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/rfq_record.py" compile "<scratch>/RFQ.md"
python3 "$SKILL_DIR/scripts/desk_paths.py" set-deal-path "<scratch>/rfq-state.json" --rel "<Agency>/[<Institution>/]<Buyer>/<deal folder>"
```

The last line records the deal's path from `All RFQ's by Agency` down, so every session
writes the same path whoever's computer ran it. Upload `RFQ.md` and `rfq-state.json` only
when `validate` passes. Every later change to the record (a stage, the BC quote number) goes
the same way: download both into a scratch folder, change `RFQ.md` through `rfq_record.py`,
compile and set the path, re-read the deal folder's `RFQ.md` and compare it with the text
first read, then replace both.

The fields that decide everything downstream:

| Field | Where it comes from | Why it matters |
|---|---|---|
| Due date + time + timezone | the RFQ, or the email | The only thing that can't be recovered later |
| Solicitation number | the Line-Item Cost Worksheet header, usually | Goes on every cert; missing means reference the BBS quote number |
| Vehicle | the classifier in §4, on the agency's own words | Decides the forms, the DVBE incentive and the route; each line's price method is set per line |
| Grainger account | the agency folder name or the buyer note | Wrong account, wrong price |
| Forms required | the attachment list and any "must return" language | Missing one form can make the bid non-responsive |
| Ship-to | buyer note or the RFQ | Freight, and the tax jurisdiction if tax ever applies |

Read the buyer's `CLAUDE.md` (a folder up) while you fill this in. It carries what we
learned last time: format quirks, whether they accept equivalents, how they've handled
recycled-content answers. Lines shown under DESK MEMORY at session start are what reps asked
to be remembered for this buyer and the folders above it; read those too.

## 4. Classify the request

Two questions, both answerable from the documents:

**Vehicle.** Run the classifier on the agency's own words: its request message (not BBS's
replies, which carry the LPA number in every signature) and the text of the RFQ, worksheet
or packet it sent.

```bash
python "${CLAUDE_PLUGIN_ROOT}/skills/ca-rfq-intake/scripts/classify_vehicle.py" request-email.txt rfq-text.txt
```

It answers `naspo`, `bpo`, `competitive` or `unknown`, with the words it matched. **Its answer
is a proposal, never the vehicle.** Write it as a flag the rep clears at /ca-rfq Gate 1, with
the quote, for example `[FLAG: proposed NASPO MRO LPA 7-25-51-02.03 from the RFQ: "NASPO
Contract #7-25-51-02.03" — rep to confirm]`. A flagged Vehicle line reads as unknown to every
later step, so nothing is priced or routed on it until the rep says yes; the rep's yes rewrites
it to `NASPO MRO LPA 7-25-51-02.03 (named in the RFQ: "NASPO Contract #7-25-51-02.03"; per
<rep>)`. No word list knows every way a buyer says "not this one", so the rep holds the zero.
Keep doubt words out of the confirmed line, quote included ("if", "pending", "?", "confirmed
by"): any of them makes the line read unknown again and Gate 1 asks the rep a second time.

The vehicle is the request's: it decides the forms, whether the DVBE incentive applies, and
that a DGS BPO goes to Brenda. **It does not set one pricing method for every line.** Each
line is priced by its own method at /ca-rfq Gate 4: a competitive request can still carry
Grainger lines priced from Grainger, beside lines that are a bid (Parker, 2026-11-30).

`unknown` is written `[FLAG: vehicle not named — <its reason>]` and asked of the rep at
/ca-rfq Gate 1. Do not fill it from the buyer's history or from an all-Grainger list: tested
on 26 past deals against the Business Central CONTRACT code (2026-12-03), the classifier
proposed a vehicle in 5 requests, misread none of those 26, and answered unknown on the
other 21. That was a one-time check on the live desk folders; the deals are not packaged here,
and the cases it turned up are in the script's own `--self-test`. History is worth showing the rep with
the question; it is not the answer. When the rep quotes under a different vehicle from the one
the request names (a competitive request quoted on the NASPO LPA), the line records both and
who decided: `quoted as NASPO MRO LPA 7-25-51-02.03 per <rep>; RFQ itself is competitive (…)`.

**Sourceable or not.** Line items that map to Grainger item numbers price live.
Anything else needs the supplier bench, which is a different clock — flag it in the
run record on day one, not the day before the deadline.

## 5. Register it and hand off

Add a row to `../quote-log.md` in the buyer folder (create from
`references/buyer-context-template.md` if absent) so the buyer's history stays in one
readable place. **On the connector route, skip the row and say so in the hand-off:** the
quote-log is one shared file per buyer, the likeliest place for two reps' edits to cross,
and it is to be rebuilt from the `RFQ.md` files (STEWARD, 2026-11-30, ruling 3). Until that
rebuild exists, `RFQ.md` alone is the record on that route. `RFQ.md` holds the deal's deadline, stage, sent date and outcome, and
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
  on a folder listing (`check-new`), and the desk-relative path in `rfq-state.json`
  (`set-deal-path`), for the connector route where no guard hook runs.
