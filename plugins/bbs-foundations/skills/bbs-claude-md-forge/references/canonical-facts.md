# Canonical facts — the exact strings, and the contradictions they settle

When a CLAUDE.md disagrees with this file, the CLAUDE.md is wrong. When this file is wrong,
fix it here once and tell Parker. Verified against the fleet sweep of 2026-09-02 and the
owner-locked canonical facts in `bbs-shopify` (2026-07-10). Public-record data only; the
FEIN and seller's permit live in `plugins/bbs-sales/references/vendor_profile.json`, committed
deliberately in this private repo (see `.claude-plugin/PLUGINS.md`). Buying account
numbers are never committed.

## Identity

| Fact | Value | Never write |
|---|---|---|
| Legal name | `Black Box Safety, Inc.` (short: Black Box Safety, BBS) | — |
| Headquarters | `1950 Cordell Ct, Suite 103, El Cajon, CA 92020` | "San Diego, CA" as HQ (the live site once said it; El Cajon is locked) |
| Founded | 2017, Jackson Dalton, medically retired Marine Corps veteran | — |
| Main phone | `(619) 499-7943` | — |
| Parker's mobile | `757.472.1616` (signature block only) | — |
| Parker's email | `parker@blackboxsafety.com` (`pmarshall@` is an alias, same mailbox) | — |

## Certifications, by jurisdiction

| Channel | Say | Number | Expires |
|---|---|---|---|
| Federal, primes (Bechtel, USACE, Centerra, UCOR), DoD | **SDVOSB** (VA CVE / SBA VetCert), **VOSB**, **and small business** under SBA size standards | UEI `FRK5MJD35GN5` | 05/16/2028 |
| California state agencies | **DVBE** — the OSDS certification carries DVBE only | `2009473` | 12/31/2027 |
| LA County only | LA County DVBE (local credit only) | `10086` | 11/17/2027 |
| City of San Diego only | SLBE (local credit only) | `17BB1659` | — |

VOSB: Parker, in session, 2026-10-02 ("yes we are VOSB"); the GSA eLibrary record for
`47QSWA23D000Y` lists "SBA Certified Veteran Owned Small Business". So VA veteran-owned
set-asides (VSA/VSS) are claimable federally. The same record also lists "SBA Certified
Small Disadvantaged Business"; Parker ruled 2026-10-02 "dont do small disadvantaged
business": BBS **never** claims SDB, whatever that record lists.

### Federal codes

From BBS's SAM.gov entity record and GSA eLibrary, screenshots Parker supplied in session
2026-10-02. The one home for these; skills read them here.

- **NAICS** (primary first): `339113` (primary), `315210`, `316210`, `332216`, `332510`,
  `332999`, `339920`, `423440`, `423610`, `423620`, `423690`, `423710`, `423840`.
- **PSC:** `4210`, `4240`, `5110`, `5120`, `5340`, `5975`, `6135`, `6230`, `6515`, `6545`,
  `7125`, `7320`, `8415`, `8430`, `8465`, `8470`. Complete (Parker, 2026-10-02).
- **SAM.gov entity and API key.** BBS's entity registration is held by the
  `parker@blackboxsafety.com` SAM.gov account, and the team's one shared public API key is
  that account's, so it is entity-associated (the 1,000-requests-a-day tier, per the
  SAM.gov System Account User Guide). The current key was issued 2026-10-02 and is valid
  89 days, **through 2026-12-30**. The key's value is a credential: it is never written in
  this repo; each machine holds it in `SAM_GOV_API_KEY`.
- **GSA MAS `47QSWA23D000Y` SINs:** `3152`, `315210`, `316210`, `332216`, `332999`,
  `332999BMS`, `339113PA`, `OLM`.

### Small-business status is channel-dependent, and the reason matters

This fact has flipped twice. It is written with its reason so it stops flipping.

- **Federally, BBS IS a small business.** SBA size standards for BBS's NAICS codes are far
  higher than California's, and BBS is under them. Federal small-business set-asides and
  SDVOSB set-asides are both live and both claimable. Federal positioning that calls BBS a
  small business is **correct** — do not strip it.
- **For the State of California, BBS is NOT a small business.** BBS **exceeded California's
  SB revenue threshold**. OSDS certification `2009473` carries **DVBE only**. This is a
  size-standard fact that changed over time, not a misreading of the certificate — which is
  why the 2026-09-02 ruling may well have been true when it was made.

So on California solicitations, competitive and informal alike:

- **No 5% Small Business preference (SCM §1204).** BBS is not SB in California and claiming
  the preference on a bid signed under penalty of perjury is a false certification.
- **The DVBE incentive (SCM §1202) still applies** — 1–5% scaled to DVBE participation, on
  every competitive solicitation, informal ones included. BBS remains DVBE-certified and
  still claims it. §1202's note
  that a non-SB DVBE incentive "cannot displace award to a #1 ranked small business" now
  describes BBS's actual position in California.

**Ruling: Parker Marshall, in session, 2026-09-22 — OSDS 2009473 is DVBE only; BBS is not
SB certified in California; BBS remains a small business federally. This supersedes the
2026-09-02 ruling recorded below, which held that the OSDS cert carried both.**

**Bids filed before the threshold were valid when filed.** Past California bids in the
filed-form corpus that claim SB (a certification line reading SB with DVBE, a checked SB
box) were filed while BBS was a California small business and were correct then (Parker,
2026-09-23). They are not errors and are not to be "corrected" in the record. They are
also not precedent: anything that learns from, cites, or defaults from the corpus treats an
SB claim as historical only and takes the current value from `vendor_profile.json`. The
same goes for the "largest small business seller to the State of California" ranking —
earned while BBS was a California small business, so it is stated in the past tense.

Everywhere else in the fleet cites this section rather than restating the reasoning.

Where the **DVBE incentive** does **not** apply either: orders placed against an LPA or
NASPO contract (no evaluation, so no incentive — the contract-lane price passes through at
cost); federal and prime bids (SDVOSB there, never DVBE); and storefront or marketing copy,
where an evaluation incentive is not a customer benefit.

The `bbs-shopify` canonical-facts line "BBS is NOT SB-certified" (2026-07-10) and the
storefront doctrine that carries it are **correct for California** and need no change on
that point. They are, however, written channel-neutrally, and read federally they are
false. **Reword** (recorded as outstanding for Parker by PR #29): name the channel —
"BBS is not a California small business; no SB or DVBE preference language in storefront
copy" — so they cannot be read as denying BBS's federal small-business status. **Applied
to the storefront doctrine 2026-09-22, PR #30** (then in the website plugin's hook file;
since 2026-09-28 the same text, byte for byte, lives in
`plugins/bbs-website/hooks/doctrine/bbs-storefront-doctrine.md`). The `bbs-shopify` line is
in another repo and still outstanding there.

**The two injected doctrine sets carried different problems. Both were RESOLVED
2026-09-22 in PR #30.** The maintainers keep the full record in the marketplace repo; it
does not ship with the plugins and nothing here depends on it. The files named below are where the text lives today; on
2026-09-22 it lived in each plugin's `hooks/` config for the since-retired injection plugin,
and the 2026-09-28 move carried it over unchanged.

| File | What it carried | Status |
|---|---|---|
| `plugins/bbs-foundations/hooks/doctrine/bbs-claude-md-doctrine.md` | The **affirmative false claim**: "OSDS SB/DVBE 2009473 for California state, where the 5% SB preference (SCM §1204) … apply on competitive solicitations incl. informal." Injected into **every CLAUDE.md-writing skill run** | **RESOLVED 2026-09-22, PR #30** — now the channel split above |
| `plugins/bbs-website/hooks/doctrine/bbs-storefront-doctrine.md` | "BBS is NOT SB-certified — never claim 'SB credit'." Correct for California, but channel-neutral | **RESOLVED 2026-09-22, PR #30** — reworded as above |

## Contract vehicles (canonical count: 8)

| Vehicle | Number | Notes |
|---|---|---|
| NASPO ValuePoint CA MRO Statewide LPA | `7-25-51-02.03` | Grainger-fulfilled. **Not** `7-25-52-02.03` (a typo that spread to `bbs-agent`), not legacy `7-18-51-02.18` |
| CA Body Armor LPA | `1-23-84-07` | Point Blank, sole-source |
| Sourcewell Body Armor | `091924-BBS` | |
| GSA MAS | `47QSWA23D000Y` | Current option period ends 11/14/2027; ultimate contract end 11/14/2042 (GSA eLibrary; Parker, in session, 2026-10-02: "for GSA use 2042", superseding the old "no ult. 2042" line) |
| NPPGov | `PS25650` | LE; BBS is the awarded vendor |
| UC / OMNIA | `2018-000207` | |
| CSU | — | |
| DOE Grainger | — | |

CMAS is **not** a BBS vehicle. A manufacturer's own GSA schedule does not authorize BBS
to fulfill unless BBS is a named reseller.

## Systems of record

| Data | System of record | Everything else is a mirror |
|---|---|---|
| Quotes, orders, invoices, AR, spend | **Business Central** (company "Black Box Safety", tenant `fea7ae2d-…`) | Never answer PO receipt from the `fullyReceived` header flag |
| Catalog: products, specs, contract prices | **Supabase** `oaqkueputgaweojcpaim` | Shopify renders it; the quote bot reads a frozen snapshot |
| Procurement intelligence (SCPRS) | Supabase `jsrcrprxoxlnphhcpnbu` via ca-procurement-intel MCP | |
| Revenue dashboard | Supabase `hkogytbgmaucjjaeqrgd` | |
| Customer documents (RFQs, POs, packets) | **SharePoint** `Black Box Safety - MASTER/Customers/…` | Repos hold pointers and lessons, not the documents |
| Grainger pricing | **Grainger MCP** — per buying account. The `b2b.blackboxsafety.com` punch-out it replaced is retired | Never the open web; never from memory. Whether a Grainger line is sold at cost depends on the channel — "Grainger sell rule, by channel" below is the one home |
| RFQ working state, sent and outcome included, for every desk with a profile: California state and Bechtel Sentinel (D10.5) today, other desks as they join bbs-sales `references/desks.json` | **Deal folders** (`RFQ.md`, the desk's `quote-log.md`); `RFQ.md` is written only through `rfq_record.py`. Sentinel RFQs from before 2026-11-16 keep their README status log, and Sentinel's `learning/quote-log.md` is hand-kept (R-S4, D10.5) | Ruled 2026-11-12 for California state; extended to every profiled desk 2026-11-16 (STEWARD: "Folders are the RFQ working record for every customer"). Where reps already keep `bbs_rfqs` (California state today) the Sales CRM stays a cross-check and the count source until that desk's switch; desks with no `bbs_rfqs` history are folder-only |
| Outreach and pre-RFQ pipeline | Dynamics 365 Sales | RFQ working state leaves Dynamics for each profiled desk at that desk's parity switch (ruled 2026-11-16) |
| Storefront | Shopify `bbs-supabase-test.myshopify.com`, "Field Manual" design | The live theme is the one Shopify reports with role `MAIN`: read it with the Shopify connector's `graphql_query` (`themes { id name role }`) before any theme work, never from a remembered id or name |
| BBS form values (FEIN, permit, certs) | `plugins/bbs-sales/references/vendor_profile.json` | Skills resolve it as `${CLAUDE_PLUGIN_ROOT}/references/vendor_profile.json` and never re-key it |

**How a session reaches the catalog, the storefront and the crawler — connectors in every case
we can** (Parker, in session, 2026-12-03; recorded in the marketplace repo's rulings register).
Supabase, Shopify
and Firecrawl are reached through their connectors: `execute_sql` and `apply_migration` for the
catalog, `graphql_query` / `graphql_mutation` and `theme_bash` / `theme_screenshot` /
`theme_commit` / `theme_publish` for the storefront, `firecrawl_scrape` for pages. In a cloud
session a skill never reads, looks for or asks for a Supabase service key, a Shopify token or a
Firecrawl key. What a connector cannot do (bulk ETL through supabase-py, the Shopify CLI, edge-function
calls from the roll drivers) runs on a machine with the `bbs-database` or `bbs-shopify` clone and
its local credentials, and each skill labels those steps local-only.

### Grainger sell rule, by channel

The single home for whether a Grainger line may carry markup. Skills point here.

| Channel | Rule | Ruling |
|---|---|---|
| California state agencies — CA state schedules, including the NASPO ValuePoint CA MRO Statewide LPA (number in *Contract vehicles*, above) | **At cost, no freight.** The Grainger MCP's `unitPrice` is BBS's cost *and* the customer price, never marked up, and no freight line is added; BBS is paid through the contract rebate | Parker, ruled 2026-09-18; "confirmed" in session 2026-09-28; "no freight" added in the managed company memory, 2026-11-18 |
| Prime contractors (e.g. Bechtel) | **Grainger lines may be marked up.** Before pricing, the rep asks BBS's Grainger account manager for a discount on the items, prices from that discounted cost, then applies whatever markup the rep chooses. No markup figure is set — never invent one — and never invent a discount | Parker, in session, 2026-09-28: "For primes, grainger products can be increased. reps should ask for a discount from our grainger account manager first." |
| National and local cooperative contracts (Sourcewell, NPPGov, UC/OMNIA, local co-ops), direct federal, private | **Open for Parker.** Do not infer a rule from the rows above; ask the rep | — |

**Market data shapes strategy, never a quoted number.** SCPRS, the web and other competitive
data inform pricing strategy and margin at the deal level (Parker, managed company memory,
2026-11-18); a price or cost on a quote still comes only from a system of record or a vendor's
own quote.

On a quote created through `bc-quote-entry` the NASPO row is enforced: a `contract: NASPO`
line whose price is not exactly its cost stops the check (R3, 2026-11-10). On an open
channel no rule is set by inference.

**Customer quote numbers are the Business Central SQ number** (Parker, in session,
2026-09-28: "use BC SQ number"). The local `900001` series is retired.

**The customer quote is created in Business Central, not rendered in Claude** (Parker, in
session, 2026-10-16). Item numbers are checked in BC before anything is written and an
existing item is never re-created; a missing item goes through `bc-item-entry`; the quote
header and lines are created through the BC write path after the rep approves the review
sheet by name in the chat; a person releases the quote in BC and the customer document is
BC's own print. No copy of a quote is rendered in Claude: the quote builder was retired
(Parker, in session, 2026-11-11: "I want to get rid of bbs quote builder and give reps the
ability to make items then quotes in BC. That has been working."). The rep prints the quote
from BC, proofs it per R5 (DVBE 2009473 only, never SB or SDVOSB, and tax) and sends it.
Order of operations: `/ca-rfq` Gate 5.

**Salesperson follows the account split, quote by quote** (Parker, in session, 2026-10-16): on a
California state quote the BC salesperson is `KQUEZON` for Kim Quezon's agencies (CDCR, CHP, CAL FIRE,
CMD, CDFW, Cal OES, DOJ, DPR, DWR, DCC, CCC, ABC, DOC, State Water Board, OIG, POST, Horse Racing Board,
Gambling Control Commission) and `AANYA` for every other state agency. `CA STATE TEAM` is not used on
new quotes, even where the customer card still defaults to it. Body armor and CSU/UC keep their own owners.

### What counts as a win

- **A win is confirmed by Business Central** — a sales quote with an `acceptedDate`, or a
  quote converted to a sales order — **or by a quote-log Outcome of *won* that the rep has
  confirmed, or by a Tier 1 PO match once the matcher has passed its shadow bar** (≥95%
  precise on ≥30 cases, signed by Parker; STEWARD: "A Tier 1 PO match becomes Won after a
  shadow bar", 2026-11-16). Until that bar is signed, a Tier 1 match is a proposal the rep
  folds. Nothing else is a win.
- **`bbs_accepted` on a Sales CRM `bbs_rfqs` record: Parker's stated intent is
  "converted" ("I believe").** Parker, in session, 2026-09-28: "I believe [it] is in State
  of CA Agencies and means the quote has converted" — his own hedge, kept. Confirm the
  meaning before relying on it.
- **In practice it has never been set.** Checked live in the production CRM on 2026-09-28:
  across 2,550 `bbs_rfqs` records created since 2026-01-01, `bbs_accepted` is never true,
  `bbs_orderfinalized` is never true, and no record has `bbs_ponumber` set.
- **So no skill counts a win from it today**, and a report that would show it says
  "not recorded in CRM" — never zero, which would read as "we won nothing". When reps start
  setting it, confirm with Parker what `true` means and re-check the field before relying
  on it, then change this section, not the skills that point here.

## People and signatures

| Person | Role | Signs |
|---|---|---|
| Jackson Dalton | President, DV owner | Ownership lines: DGS PD 843, CV 012, STD 204, STD 205 — always his, whoever runs the packet. Also a delegate for rep-signed lines |
| Griffin Forsyth | Vice President | Federal / Sourcewell contracts. Delegate for rep-signed lines. Signed most historical CalRecycle 74s — history, not the rule |
| Parker Marshall | Sales Manager, primary responder | Delegate for rep-signed lines |
| Joey Magliato | Account Manager | Delegate for rep-signed lines |
| Kim Quezon (he/him) | Account Manager | Delegate for rep-signed lines |
| Aanya Samarasinghe | Account Manager | Delegate for rep-signed lines |

The rep-signed lines are the OBS 4007(B)/(C) bidder signature, Darfur, CalRecycle 74 and
OBS 1000; the rep names who signs them. These six are the whole team counsel's
authorization covers — Joyce Newell, Jeff Azar and Amy Leath are not delegates (Parker, in
session, 2026-10-01). Emails, signature images and the counsel record live once, in
`plugins/bbs-sales/references/vendor_profile.json`; who may sign which line, and when a
skill may apply a signature, lives once in `plugins/bbs-sales/references/ca-form-rules.md`,
"Rep-signed lines and delegated signatures".

Signatures are applied by the form skills: counsel has given the team broad discretion to
sign for each other on any form in the quoting process when the quote total including tax
is under the limit in `vendor_profile.json` `signature_delegation.limit_usd` (Parker, in
session, 2026-10-01); at or over it, or with no total, the lines stay blank and flagged. A
rep asking to "complete the packet" is the approval to sign. The rule is **whose signature
goes on which line** — never a third party's, never a customer's. Signature images are
credentials: they live outside git, at each delegate's `signature_image`, and are
referenced at run time. Sending
stays human: in Claude Code each Outlook or Teams send waits for a person's Allow and the
other send-class tools are denied (`bbs-managed-settings.json`; AGENTS.md invariant 5).

Quote desk (2026-07): Aanya Samarasinghe (quotes/crossovers), Kim Quezon (door/tactical),
Joyce Newell (POs), Jeff Azar (body armor), Griffin (federal). Accounting: Amy Leath.

## Rulings on binding documents — what `/ca-rfq` checks

`/ca-rfq` (bbs-sales) stops on an open ruling. This is where it looks, because this file
ships to reps and the marketplace repo's `docs/` does not. Each row names a question and
where its answer lives; the answer itself is not restated here. This section is complete
for a run: do not look for another file. The maintainers keep the history in the
marketplace repo, which does not ship to rep machines.

**Ruled**

| Question | Ruled | The rule lives in |
|---|---|---|
| Fresh "please quote" request: file or price first | 2026-09-24 | `/ca-rfq` Gate 0 (c) |
| CDCR Packet B SB checkbox | 2026-09-22 | "Small-business status is channel-dependent", above |
| DGS PD 843 "Name of DVBE" | 2026-09-18, confirmed 2026-09-28 | `ca-form-rules.md`, DGS PD 843 row |
| Company name on CalRecycle 74, OBS 1000, Darfur OBS 1500 | 2026-09-28 | `ca-form-rules.md`, "Company name" |
| Who signs the rep-signed lines (OBS 4007(B)/(C) bidder, Darfur, CalRecycle 74, OBS 1000) | 2026-09-28, widened 2026-10-01 | `ca-form-rules.md`, "Rep-signed lines and delegated signatures" |
| Grainger sell rule — California state schedules (incl. the NASPO LPA); primes | 2026-09-18 / 2026-09-28 | "Grainger sell rule, by channel", above |
| Customer quote number | 2026-09-28 | Systems of record, above |
| Deal folders (`RFQ.md`, `quote-log.md`) for California state RFQ working state, sent and outcome included; Dynamics 365 Sales for outreach, federal and local pipeline (extended 2026-11-16, next row) | 2026-11-12 | Systems of record, above |
| Deal folders are the RFQ working record for every profiled desk; the CRM is kept per desk until its parity switch; Dynamics 365 Sales keeps outreach and pre-RFQ pipeline | 2026-11-16 | Systems of record, above; STEWARD register, "Folders are the RFQ working record for every customer" |
| Dataverse is the record for accounts, buyers, deals, outcomes and contracts, written by Claude after the rep approves; folders stay the rep's workspace and the home for documents and context; Business Central keeps quotes, orders and invoices. **Not in effect until the design's switch**; until then the two rows above hold | 2026-11-24 | STEWARD register, "Dataverse is the record for accounts, buyers, deals, outcomes and contracts"; `docs/superpowers/specs/2026-11-24-dataverse-record-design.md` in the marketplace repo |
| Customer quote is created in BC, not rendered in Claude; existing items never re-created | 2026-10-16; `bbs-quote-builder` retired 2026-11-11 | Systems of record, above; `/ca-rfq` Gate 5 |
| Quote salesperson follows the Kim/Aanya split (KQUEZON / AANYA), never CA STATE TEAM | 2026-10-16; confirmed 2026-11-10 (R4) | Systems of record, above; `/ca-rfq` Gate 5 |
| Delegated signatures: the six, the limit incl. tax, PNG of record, "complete the packet" is the approval | 2026-10-01 | `ca-form-rules.md`, "Rep-signed lines and delegated signatures" |
| Owner declarations (PD 843, CV 012, STD 204, STD 205) stay Jackson's whoever runs the packet | 2026-10-01 | `ca-form-rules.md`, "Who signs what" |
| Who signs OBS 1000 (GenAI factsheet): rep-signed | 2026-10-01 | `ca-form-rules.md`, "Who signs what" |
| OBS 4007(C) front page on an LPA order: DVBE box and cert number | 2026-10-01 | `ca-form-rules.md`, "Certification language" |
| Price method: set per line, not per request (a competitive request can carry Grainger lines) | 2026-11-30 | `/ca-rfq` Gate 4; `bbs-sourcing` Step 1 |

**Open — awaiting Parker**

- Grainger sell rule for national and local cooperative contracts (Sourcewell, NPPGov,
  UC/OMNIA, local co-ops), direct federal and private buyers — including whether national
  cooperative contracts are at cost. A run that needs it stops and tells the rep.
- The OBS Line-Item Cost Worksheet "BUSINESS NAME:" header. The 2026-09-28 legal-name
  ruling did not cover it; it keeps the short name `fill_obs_packet.py` writes today until
  Parker rules, and does not stop a run.

## CA state book scope

Body armor (contract codes `BA-CA`, `BODYARMOR`, `BA-SRCWL`) and CSU/UC are **out** of the
Kim/Aanya CA state book. Ruling: Parker, in session, 2026-09-28.

## Model IDs

`claude-opus-5` · `claude-sonnet-5` · `claude-haiku-4-5`. Anything with a dated suffix or
an older number (`claude-opus-4-8`, `claude-opus-4-5` in `bbs-agent/config.py`) is stale.

**This list is generated — do not hand-edit it here.** `references/models.json` is the
source: `check_claude_md.py` reads it, and `scripts/refresh_models.py` rewrites it from the
Anthropic Models API (weekly, via `.github/workflows/refresh-models.yml`, which opens a PR
when the list moves). When the workflow changes `models.json`, update this line to match.

That split exists because this fact went stale in two places at once: the list said
`claude-opus-4-8` and the checker enforced it, so the checker passed the superseded ID and
told authors to write it. **When a canonical fact has a checker, the checker is part of the
fact** — which is why the checker now has no copy of its own.

## Brand

Navy `#051c2c`, gold `#b19800`, AllStar red `#fa0a0a` (co-branded dashboard only). Fonts
Archivo, JetBrains Mono. Quote SLA 48 hours. CA sales tax ~7.75%, F.O.B. Destination.

## Terms that mean two things

| Term | The two senses | Which one you mean |
|---|---|---|
| **punchout / punch-out** | (1) The standard procurement pattern: an agency's eProcurement system links out to a supplier's e-commerce catalog and the cart returns to the buyer's system. (2) BBS's own retired Grainger pricing path at `b2b.blackboxsafety.com`. | Sense (1) is live and correct — `grainger-promo-page` uses it, and agencies punch out to Grainger every day. Sense (2) is **retired**: BBS gets Grainger prices from the Grainger MCP (`grainger-pricing`). Never "fix" sense (1) into the MCP wording. |

## Contradictions the sweep found, and the ruling

| Contradiction | Ruling |
|---|---|
| MRO LPA `7-25-51-02.03` (96 places) vs `-52-` (10 places) | `-51-`. Fix `bbs-agent` |
| "CA SB & DVBE … 5% SB preference" (`ca-quote-hub`, signature block) vs "NOT SB-certified" (`bbs-shopify` canonical facts, storefront doctrine) | ~~2026-09-02: SB/DVBE is correct, claim the §1204 preference; fix the `bbs-shopify` line~~ — **superseded 2026-09-22.** Parker ruled in session that OSDS 2009473 is **DVBE only** and BBS is **not** SB in California, having passed the state SB revenue threshold. So: no §1204 preference on CA bids; §1202 DVBE incentive unchanged; the `bbs-shopify` line was right about California and stays. BBS *is* small business federally — see "Small-business status is channel-dependent" above, which is the home of this fact |
| HQ "San Diego" vs "El Cajon" | El Cajon |
| Theme "BBS — Field Manual" vs "Copy of BBS — Field Manual" id `160937935099` | ~~The id wins~~ — **neither, checked 2026-12-03.** The Shopify Admin API reported both as unpublished and "PRIMARY BBS Working Draft" (`187874771195`) as `MAIN`. Resolved 2026-12-03 from the Admin API: the live theme is read each time (Storefront row above), never remembered |
| Shopify `--only`: "always" vs "never for new files" | Both true, for the Shopify CLI on a desktop: `--only` for edits, full push when adding files, always from `theme/`. A cloud session does not use the CLI; it edits through the connector's theme tools |
| Line caps "~120" vs "~200" | 150, hard |
| Same skill, two names (`bbs-price-list-cleaner` / `price-list-cleaner`; two different `ca-rfq-intake`) | One name per behaviour. Two skills with one name is worse than a missing skill: it fails silently with a plausible answer |
| Two things named `bbs-ops`: the org repo `Black-Box-Safety/bbs-ops` and the website plugin | Resolved 2026-09-02: the plugin is now `bbs-website` (install `bbs-website@bbs-claude-marketplace`); `bbs-ops` names only the repo |
| Griffin: "VP" / "Vice President" / "federal signer" / "CalRecycle 74" | Vice President; signs federal and Sourcewell. He signed most historical CalRecycle 74s — history, not the rule; who signs it now is in "People and signatures" |
