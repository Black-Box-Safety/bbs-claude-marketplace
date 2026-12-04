# Managed settings — the one config every BBS machine gets

`bbs-managed-settings.json` beside this file is the settings block Parker pushes from the
remote (server-managed) source that populates `~/.claude/remote-settings.json` on every
teammate's machine. That file is a **mirror**: local edits are overwritten on refresh, so
this is the only place to change it. This document says what each block does and why, so
the next person to edit it does not have to reverse-engineer it.

Owner: Parker Marshall. Last verified: 2026-09-18. Company facts in the `claudeMd` block
come from `plugins/bbs-foundations/skills/bbs-claude-md-forge/references/canonical-facts.md`;
when that file changes, change the block.

## What it does, block by block

| Block | Purpose | Why it matters for a small team |
|---|---|---|
| `extraKnownMarketplaces` | Registers **one** BBS marketplace | Two marketplaces named after forks confused install instructions in August. The doctrine that fires when a skill runs ships inside the plugins themselves (`hooks/hooks.json`), so no second marketplace is needed for it |
| `enabledPlugins` | `bbs-foundations`, `bbs-claude-coach`, `bbs-sales`, `bbs-marketing`, `bbs-back-office`, `bbs-website`, `bbs-tools`, `bbs-desk`, `agent-team`, `claudeforge`, `impeccable`, plus the commons: `superpowers-chrome`, `caveman`, `document-skills` — all on, for everyone | Nine people. The cost of an unused plugin is a few lines of context; the cost of a rep missing the quote-desk skill is a lost bid. Literacy (`bbs-claude-coach`) and post-award (`bbs-back-office`) are company-wide too. `bbs-website` is advisory, so a rep having it costs nothing. `bbs-marketing` added 2026-10-01: it shipped in #39 without a row here, so neither managed settings nor the bootstrap installed it. The bootstraps install every plugin in `marketplace.json` unless this list sets it `false` or its entry carries the `maintainer` keyword (maintainer-tier, Parker installs by hand: `docs/COMMONS.md`, Parker 2026-10-28; `taste-skill` is the first). `bbs-tools` (2026-10-01) carries only the `bbs-fill` launcher the allow rule below names. `agent-team` (2026-10-13, Parker in session): company-neutral roster and steward skills, on for everyone so any program can use them. `bbs-desk` (2026-11-24, Parker in session: "Yes do A"): one forced output style, so every session starts as a BBS sales and operations teammate with no step from the rep. Managed `enabledPlugins` locks it on for everyone, Parker included; a project `outputStyle` does not override a forced plugin style (tested on Claude Code 2.1.331), so the only off switch is removing this row. The style carries an exception for a session started inside a source-code repository |
| _(no `mcpServers`)_ | Grainger, BC, SCPRS, CRM, M365 are all claude.ai connectors (ruled 2026-09-13) | Connectors are assigned in the admin console, never configured per machine. The local `grainger-api` stdio server stays on admin machines only; a `mcpServers` entry here would show red in `/mcp` on every rep machine that lacks it |
| `permissions.allow` | Read-only git/gh and file tools without prompts; since 2026-12-04 commit, push, PR create and merge (see "Pushes and merges run without a prompt") + the superpowers-chrome browser tool (full browser access is a ruling; prompts per click would defeat it). Since 2026-10-01 (R4): `Bash(bbs-fill *)` — the vetted form and quote scripts, through the `bbs-tools` launcher, which runs only allow-listed scripts. Since `bbs-sales` 0.16.0 the skills call `bbs-sales`' own launcher by path instead, approved by its fill-gate hook, not by this rule; the rule and `bbs-tools` stay until PR B retires them (see "Form scripts: a hook, not a rule" below) (since 2026-10-16 that list includes the Business Central item-entry script; the rep's named sign-off on its review sheet is the gate, see "Business Central writes" below; since 2026-11-10 it includes the desk-memory writer, see "Desk memory notes" below); the read-only Grainger MCP and BC MCP Custom API tools; Outlook **draft** creation and editing. Since 2026-10-13 (Parker in session, with `agent-team`): the steward's session tools — `Agent` (subagents), and the cloud session tools `create_session`, `send_message`, `get_session`, `list_sessions`, `list_events`, `get_event`, `set_session_title`, `set_session_tags`, `subscribe_pr_activity`, `unsubscribe_pr_activity` under the `mcp__claude-code-remote__` prefix — so a `project-steward` session can launch child sessions, read their transcripts, and be woken by PR events without a prompt per step. An allow rule cannot be scoped to one skill, so these apply to every session on the machine; Rex's review of PR #63 flagged that and Parker ruled it stands (2026-10-13, `docs/STEWARD.md`): these tools cannot send, order, or write to a system of record. The irreversible or loop-capable ones went to `ask` instead: `interrupt_session`, `send_later` (it wraps `create_trigger`, so each firing could schedule the next), `list_triggers`, `delete_trigger` (deletes every session the routine started). `create_trigger` and `archive_session` stay on the default prompt. The prefix is the one observed in a claude.ai cloud session on 2026-10-13; confirm it in `/permissions` on a rep machine after the first paste, and fix it here if a desktop session names the server differently. Bare `Read` "matches all file reads" (permissions docs, *Match all uses of a tool*; checked 2026-10-02): Claude Code reads any file the person can open without a prompt, the synced MASTER library included, and also `~/.ssh`, browser profiles and other projects. Whether to narrow it is OPEN (`docs/STEWARD.md`, 2026-10-02). **Never** `Bash(python:*)` or a path-pattern rule: a `*` matches anything, so such a rule would let a crafted command run arbitrary Python past auto mode. Since 2026-12-01 the read-only Grainger and Business Central tools are also listed under the prefix a cloud session uses (see "Read-only connector tools: allowed on the cloud prefix too"). | Fewer prompts on the actions that cannot break anything, and auto mode no longer stops a rep mid-packet (Kim, 2026-10-01) |
| `permissions.ask` | Since 2026-10-13 the steward's interrupt, one-shot check-in and routine-delete session tools (see allow). Since 2026-12-04 a push straight to `main` (push, PR create and PR merge moved to allow; see "Pushes and merges run without a prompt"). Vercel deploy; since 2026-11-11 Vercel purchases and domain transfers (`buy_*` and `create_or_transfer_domain` under the `mcp__claude_ai_Vercel__` and `mcp__Vercel__` prefixes, and `buy_domain` and `create_or_transfer_domain` under any prefix; R9 amendment, see "Vercel purchases ask first" below), and the eight Microsoft 365 sends under any prefix (see "Microsoft 365 sends" below); Shopify theme push; Outlook calendar event create/update/delete, which email invites, updates and cancellations to attendees (Parker, 2026-10-01); since 2026-10-02 the Outlook and Teams send-class tools (send, forward, meeting responses, inbox rules, auto-replies, the three Teams sends; also `ask` in the admin console), so Claude can send but every send waits for a person's Allow (Parker, 2026-10-02). Since 2026-12-01: deploy, promote and rollback through the Vercel connector; a draft flip made with `gh api` (its merge rule moved to allow 2026-12-04); Sales CRM record updates; Supabase migrations; Shopify GraphQL mutations; QuickBooks invoice and estimate create, update and delete (see "Deploys, `gh api` merges and connector writes ask first"). | Plan → approve → execute is doctrine; this makes the tool enforce it |
| `permissions.deny` | `rm -rf`, force-push, hard reset, `gh repo delete`, reading `.env` files: `Read(**/.env)` and siblings cover the session folder and below, and since 2026-10-02 `Read(~/**/.env)` and siblings cover the whole home folder (Parker, ruling (c)); a `.env` outside both (elsewhere on `C:\` outside the home folder, or on another drive) is not covered. Since 2026-12-01, auto-merge through `gh api`. | The irreversible actions and the secret files, plus the send-class tools that stay off: Outlook `send_draft` (its Allow prompt shows only a message id, not the email; Parker, 2026-10-02), SignNow invites and QuickBooks estimate/invoice/payment-link sends. Since 2026-11-10, the GitHub auto-merge tools; since 2026-11-13, `gh pr merge` with `--auto` or `--admin` (kept by "Pushes and merges run without a prompt" below; plain merges are allowed since 2026-12-04). Since 2026-10-02 (Parker, connector access; kept by R9, 2026-11-10): every QuickBooks `qbo_payroll_*` tool, for everyone, admins included. Since 2026-11-11, `mcp__*__` globs back up the payroll and send denies, because a connector's tool prefix differs by surface (see "Payroll and send denies: which names are verified" below). The Outlook and Teams sends are in `permissions.ask` (row above). Deny rules apply in auto mode too, before its classifier, and hold over users' mods. `Read(**/.env)` does not block `.env.example` |
| `env.CAVEMAN_DEFAULT_MODE=off` | Caveman stays off until a rep types `/caveman` | The plugin's own default is `full`; without this every rep session — including customer-email drafting — would start terse |
| `env.CLAUDE_CODE_PLUGIN_GIT_TIMEOUT_MS=600000` | Plugin and marketplace clones get ten minutes, not the 120 s default | A large plugin overran 120 s on a laptop whose antivirus scans every file. Moved here from the bootstrap's saved copy (2026-10-01) so it lives in one place; the bootstrap still sets it for its own install run |
| `env.CLAUDE_CODE_PACKAGE_MANAGER_AUTO_UPDATE=1` | A winget- or Homebrew-installed Claude Code updates itself | A native install ignores it. Moved from the Windows bootstrap's saved copy (2026-10-01) |
| `pluginConfigs` → `cc-plugin-sec-default@builtin` → `allowManagedModsOnly: true` | Only the organization's own mods load; a mod a user installs, loads with `--plugin-dir`, or Claude writes mid-session does not (Parker, 2026-10-02) | A user's mod can approve a call an `ask` rule would prompt for, so without this the per-send Allow could be skipped. Plugins' `hooks/hooks.json` hooks (ours) are not mods and keep running. A mod in a plugin from a GitHub marketplace counts as a user's and stops loading; as of 2026-10-02 none of ours or the pinned commons ship one (`impeccable` and `claudeforge` track moving branches, so recheck when they update) |
| `channelsEnabled: true` | Channels are allowed for the organization (managed-only key) | It was set in the console's live copy (v12) and missing here, so pasting this file would have turned channels off (Parker, 2026-10-02) |
| `disableBypassPermissionsMode` | Nobody can run `--dangerously-skip-permissions` | For a team that is not native with AI, the permission prompt is the seatbelt |
| `claudeMd` | Company memory injected into **every** session on every machine | The eleven rules that hold everywhere (the Business Central write boundary added 2026-11-10, R2; customer-folder CLAUDE.md upkeep, ask first, R6), the exact strings, the systems of record, and where the detail lives. Managed-settings-only field, so it cannot be overridden by a repo file. This is the fastest path to "the same answer Parker would give" |
| `companyAnnouncements` | One rotating line at startup | Onboarding by repetition |
| `model: opus` + `effortLevel: medium` | Every new session starts on Opus at medium effort (Parker, 2026-11-12, `docs/STEWARD.md`) | A Fable default burned through tokens. `opus` is an alias, so it follows the latest Opus with no ID to keep current. A managed `model` is a starting default, not a lock: a rep can still `/model` or `/effort` mid-session; the locks would be `availableModels` and `maxEffortLevel`, deliberately not set. A top-level `effortLevel` in managed settings applies to every model (code.claude.com/docs/en/settings-reference `model`, `effortLevel`; model-config "Adjust effort level"; checked 2026-11-12) |
| `autoUpdatesChannel: stable` | Skip release-candidate builds | Fewer surprises on machines nobody is debugging |
| `cleanupPeriodDays: 60` | Transcripts kept two months | Long enough to `/resume` a quote thread from last month |

## Before pasting it

1. **Rotate the Grainger gateway key.** The old one was distributed in plaintext to every
   machine and pasted into at least one chat. Issue a new one; put it in
   `~/grainger-api/mcp/.env` on admin machines only (`GRAINGER_GATEWAY_API_KEY=...`). The distributed
   config no longer carries it.
2. **Confirm connector assignments** in the admin console match the matrix below (Grainger,
   BC, SCPRS, CRM, M365). No `mcpServers` block ships; reps get everything as connectors.
3. **Remove `bbs-ops@bbs-claude-marketplace`** from any existing config. The plugin is
   `bbs-website` as of marketplace PR #4. The old id installs nothing.
4. **Check the official Anthropic marketplace still installs** after pushing. This file does
   not set `strictKnownMarketplaces`, so it will; see the hardening note below before you do.

## After pasting it

Each machine: restart Claude Code, then `/plugin marketplace update`, then `/bbs-my-voice`
once (`/bbs-onboard` is the website pipeline tour). The doctrine hooks need no step: they
are active as soon as the plugins load. The test
that matters: a teammate opens a repo they have never seen and runs `/bbs-claude-md audit`
without asking anyone.

## Optional hardening (not in the file — read first)

**`strictKnownMarketplaces`** turns the registered marketplaces into an allowlist: nobody
can add a marketplace that is not on it. Right for a small business, with two caveats that
have bitten people:

- Any allowlist **silently disables the `~/.claude/skills/` auto-load** unless the list also
  contains `{ "source": "skills-dir" }`. Parker has hundreds of local skills there.
- The official Anthropic marketplace (`claude-plugins-official`, source of
  `claude-md-management`) must be on the list or nobody can install from it. Get its exact
  source from `/plugin marketplace list` on a machine that has it; do not guess the repo.

```json
"strictKnownMarketplaces": [
  { "source": "github", "repo": "Black-Box-Safety/*" },
  { "source": "skills-dir" },
  { "...": "the official marketplace's source, copied from /plugin marketplace list" }
]
```

**`allowedMcpServers`** would allowlist MCP servers the same way. Not recommended yet: the
team's Business Central and Microsoft 365 connectors are claude.ai connectors, not
`mcpServers` entries, and a wrong allowlist here blocks a rep's local dev server with no
useful error.

## Connectors — managed in claude.ai, not in this file

`mcpServers` here covers only local stdio servers. The connectors the team reaches through
claude.ai (Claude Code, Desktop, and the web app all share them) are enabled per user or
per organization in **claude.ai → Settings → Connectors**, and that is where the alignment
Parker asked for actually happens.

**Everyone reads every connector; writing to a shared space is by request** (Parker, in
session, 2026-10-02; `docs/STEWARD.md`, "Connector access"). The team is small, so no
information is walled off by role. What is held back is the ability to *change* a space the
whole company relies on: the catalog, the storefront, the site, the books, the pipeline,
SharePoint. A person who needs to write to one asks Parker, and Parker grants it to that
person. **Signing is not on that list**: who signs which line is R1 and R1a, recorded in
`plugins/bbs-sales/references/ca-form-rules.md`, "Delegated signatures", and no connector
grant changes it. QuickBooks payroll is blocked for everyone, admins included (managed
`permissions.deny` plus the console `blocked` control, `docs/ADMIN-RUNBOOK.md` §3). Vercel
and Supabase are not blocked: R9 (Parker, in session, 2026-11-10) took out the purchase,
project-deletion and billing denies the 2026-10-02 ruling had added. R9 amendment, Parker, 2026-11-11: Vercel purchases and domain transfers ask first; still allowed. Supabase
stays allowed, with one tool asking first since 2026-12-01: `apply_migration` (see "Deploys,
`gh api` merges and connector writes ask first"). A person's own Outlook drafts and own calendar are not
shared spaces: drafts stay allowed, invites stay `ask`.

Of the connectors on Parker's account today:

| Connector | Read | Write to the shared space | Why |
|---|---|---|---|
| Business Central — BC MCP (Custom API) (read-only: `bc_customer_snapshot`, `bc_find_item`, …) | **Everyone** | None: the connector has no write tools | Quote of record, AR, open orders. **Interim** until Microsoft's official BC MCP works in Claude Code; tool names change at the swap (grep list in the v1.1 backlog), and the new tools must be re-checked for writes. BC Chat Connector retired 2026-09-13 |
| Grainger (`grainger_search` / `grainger_price` / `grainger_availability`) | **Everyone** | None: read tools only | Per-account pricing is doctrine; this is how it is read without the open web |
| ca-procurement-intel / SCPRS (`explore_sql`, `play_*`) | **Everyone** | By request | Competitive intelligence and buyer segments |
| Microsoft 365 (Outlook, SharePoint, Teams search) | **Everyone** | Own Outlook drafts: everyone. SharePoint writes: by request, through the person's SharePoint permissions | It signs in as the person (it reads their own mailbox), so SharePoint's own permissions decide who can write. Send, forward and Teams messages wait for a person's Allow on every send (`permissions.ask`); `send_draft` stays denied |
| BBS Sales CRM MCP | **Everyone** (ruled 2026-09-13) | By request | Sales CRM; its role against the deal folders is in `bbs-foundations` `references/canonical-facts.md`, "Systems of record". It exposes `crm_update_record`; see "Enforcing write by request" |
| Supabase | **Everyone**, through a read-only connection | By request | The catalog is the source of truth; a mass UPDATE from a quote session is the failure mode. Creating a project or branch and restoring a paused project are not denied (R9); whether they prompt first is open with Parker |
| Shopify admin, Vercel, Firecrawl, Dataverse, Adobe | **Everyone** | By request | Storefront, site, crawl, data and design. Vercel purchases and domain transfers ask first; still allowed (R9 amendment, Parker, 2026-11-11). Project deletion is not denied (R9) |
| SignNow | **Everyone**, once Parker confirms its remaining tools cannot place a signature | **Not by request.** Who signs is R1 and R1a (`ca-form-rules.md`, "Delegated signatures"); the send and invite tools stay denied | Signing is a binding-document rule, not a shared-space write |
| QuickBooks | **Everyone**, payroll excluded | By request | The books. Every `qbo_payroll_*` tool is denied and blocked for everyone, admins included: payroll is personnel data |

### Enforcing write by request

Managed settings and the console `blocked` control are **org-wide**: they cannot give one
person write access and withhold it from another. So the per-person switch lives in one of
two places, and which one depends on how the connector signs in.

1. **The connector signs in as the person.** That system's own permissions decide, and
   Parker grants write there (a SharePoint site permission, a staff role). Microsoft 365
   works this way.
2. **The connector signs in with one shared credential.** Everyone assigned to it can do
   whatever that credential can. Read for everyone then needs a **read-only connection**
   (a read-only key, role or mode) assigned to everyone, with the write-capable connection
   assigned only to the people approved for write. Until a connector's read-only path is
   confirmed, its write-capable connection goes only to approved writers and its read for
   everyone waits.

Which way each connector signs in is not recorded in this repo. **Parker confirms it per
connector** (Supabase, Shopify admin, Vercel, Sales CRM, SCPRS, QuickBooks, SignNow,
Dataverse, Adobe, Firecrawl) before assigning it to everyone. The Sales CRM is already on
everyone's account and exposes `crm_update_record`; no skill in this repo writes to the CRM.

The ruling covers claude.ai connectors. **Cursor plugins are unchanged**: Outlook and Teams
there are send-capable with no org-wide deny, so they stay off rep machines
(`AGENTS.md` invariant 5, `docs/CURSOR-SETUP.md`).

The `claudeMd` block already tells every session which system of record answers which
question, so a teammate with the right connectors gets routed correctly without reading this.

**Cursor is a different surface.** claude.ai connectors reach Cursor only through the
Claude Code extension (`/mcp` in that panel). Cursor Settings → MCP / Plugins is a
separate list, and reps do not use Cursor (ruled 2026-09-28): Outlook and Teams are
send-capable and Parker/Griffin only, Mobbin for UI work, Supabase / Vercel / Firecrawl
for site maintainers. Do not put Grainger keys,
SCPRS path tokens, or CRM path tokens in a committed `mcp.json`. The role matrix and
the first-open path live in `docs/CURSOR-SETUP.md`.

## Parker-local skills — already promoted, now waiting to be retired

This section used to list personal skills "worth promoting". **They are promoted.** Every
one of them has a marketplace copy, and that copy is the maintained one.

What is left is the opposite job: retiring the personal copies, 15 of them, which shadow
the marketplace in Parker's own sessions. The 2026-09-15 consolidation made five of them
outright contradictions — `bbs-b2b-pricing` still drives the retired
`b2b.blackboxsafety.com` punch-out, and `obs-form-filler`, `grainger-cart-info`,
`grainger-screenshot` and `dwr-pdf-info` compete with the skills that replaced them.

They are **account-synced**: they live in Parker's claude.ai account, not on disk and not
in this repo, so they can only be removed in claude.ai → Settings → Capabilities → Skills.
`HANDOFF.md` carries the confirmed mechanism, the evidence, and the order.

## Draft-first enforcement (2026-09-11)

Doctrine says "humans send quotes." Since 2026-10-02 (Parker) that means a person approves
every send: the Outlook and Teams send-class tools sit in `permissions.ask`, so Claude can
send an email or Teams message but each one stops for an Allow click. `outlook_send_draft`
stays denied, because its prompt shows only a message id, so the rep would approve an id
rather than the email; Claude sends with `outlook_send_mail`, whose prompt shows recipients,
subject and body, and drafts Claude writes are sent by the rep from Outlook. The SignNow
tools (including the embedded-invite tools, which mint live signing links) and the
QuickBooks sends stay in `permissions.deny`. Ask rules hold in auto mode too; a user's mod
could approve past one, which is why `allowManagedModsOnly` is set. Before 2026-10-02 the
Outlook and Teams tools were denied outright. This was specced as a PreToolUse hook; deny rules
achieve the same guarantee with nothing to install or debug on rep machines. Caveat: the
tool-name prefix derives from the connector's name per account, and a deny on a nonexistent
name is a silent no-op — so deployment verification (ADMIN-RUNBOOK §1) includes asking
Claude to send a test email and expecting an Allow prompt (not a silent send), on the admin
machine AND the pilot rep's. The same caveat holds for the allow rules: a rule on a wrong connector name only
means a prompt, never an unwanted action. If a future connector adds a new send-class tool, add it to the ask or deny list in
the same commit that documents it here. AUP.md is the human-side counterpart, linked from the
`claudeMd` block.

## Business Central writes: the review sheet is the gate (2026-10-16, superseding 2026-10-15)

Ruling (Parker, in session, 2026-10-16): `bc_item_entry.py`, the one script in the
marketplace that writes to Business Central (`bbs-sales` / `bc-item-entry`), is **on** the
`bbs-fill` `ALLOWED` list, so `check`, `commit`, `whoami` and `logout` run under
`Bash(bbs-fill *)` without an Allow prompt. Parker's words: "I do not want to have to
approve the line items. I just want the rep to have to review the planned entered text."
The gate is the skill's own: the check writes a review sheet showing every field BC will
receive, the rep reads it and approves it by name in the chat, and the commit carries that
name and the sheet's token. That named sign-off is also what the organization instructions
require for any Business Central write, and it is not removable here. The 2026-10-15
ruling that kept the script off the list, so that every run also waited for a click, is
superseded; its reasoning (a write to a system of record deserves a second control) was
answered by the sheet, not by the click. Taking the script back off the list is a reversal
and needs Parker, in a reviewed PR.

**Quote creation, and the line in company memory (2026-11-10, R2).** Parker, in session,
2026-11-10, adopting R2, then "Add bc quote entry to managed settings". `bc-quote-entry`
(#68) may create a sales quote, its ship-to and its lines in Business Central; it never
releases, sends, converts or posts, and it runs only after the rep approves the review
sheet by name. The `claudeMd` block now carries one rule naming the whole BC write
boundary (items, Vendor No. on items, sales quotes and their lines; the PM
Claude/BC-Write-API scripts and the `bc-item-entry` and `bc-quote-entry` skills; named
approval in the chat). Its "never release, send, convert or post" clause was taken out by Parker on
2026-11-18 (STEWARD, "Company memory loosened"); `bc-quote-entry` itself still never releases,
sends, converts or posts. Before this the company memory named no
BC write rule, only the systems-of-record line. Detail stays here, not in `claudeMd`:
`bc_quote_entry.py` **is** on the `bbs-fill` allow list under R3 (Parker, 2026-11-10), which
allowed it only once its check stops every NASPO line whose price is not exactly its cost.
That gate exists in #68 (`validate_spec`, tested in `test_bc_quote_entry.py`, `NaspoAtCost`);
removing or weakening it takes the script off the list in the same PR. Like `bc_item_entry.py`
above, its `check` writes a review sheet with every header field and line Business Central will
receive, and its `commit` carries the rep's name and the sheet's token. A proof read-back of the
quote printout stays mandatory (R5). The organization instruction in the claude.ai admin console is a separate place,
which also covers claude.ai chats, and needs the same `bc-quote-entry` edit by hand;
re-pasting this file does not change it.

## Payroll and send denies: which names are verified (2026-11-11)

A deny on a name that does not exist blocks nothing and reports nothing. The same
connector tool shows up under different prefixes on different surfaces: a claude.ai cloud
session named QuickBooks `mcp__Intuit_QuickBooks__` (Rex's review session, 2026-11-11),
another cloud session named it by a server id (`mcp__0af04a37-…__`, 2026-11-10), and
Claude Code on a desktop is documented to use `mcp__claude_ai_<server>__<tool>`. So
`permissions.deny` carries the named rules and a glob for each tool:

| Rule | Covers | Name status |
|---|---|---|
| 27 × `mcp__claude_ai_Intuit_QuickBooks__qbo_payroll_<tool>` | Claude Code fetching the QuickBooks connector itself (terminal, VS Code, Desktop Code tab) | **Tool parts verified**: all 27 match a cloud session's QuickBooks tool list, 2026-11-10. **Prefix inferred** from the documented `mcp__claude_ai_<server>__<tool>` form; not observed on a rep machine |
| `mcp__claude_ai_Intuit_QuickBooks__qbo_payroll_*` | The same, plus payroll tools Intuit adds later | Trailing-`*` form documented (`mcp__github__get_*`); prefix inferred as above |
| `mcp__Intuit_QuickBooks__qbo_payroll_*` | A claude.ai cloud session | **Verified** prefix: seen in a cloud session's tool list, 2026-11-11 |
| `mcp__*__qbo_payroll_*` | Any server, whatever its prefix, including a server id | Deny rules accept a glob in the tool-name position that must match the full name (permissions docs, *Tool name wildcards*, checked 2026-11-11). **Two `*` in one rule is not stated in the docs**, so the two single-`*` rules above stay as the documented cover |
| `mcp__claude_ai_Microsoft_365__outlook_send_draft`, the four `mcp__claude_ai_SignNow__…` sends, the four `mcp__claude_ai_Intuit_QuickBooks__qbo_sales_send_…` sends | Claude Code fetching the connector itself | **Inferred** prefix (documented form); tool parts verified for Outlook and QuickBooks in a cloud session's tool list, 2026-11-10. No SignNow connector was in that session |
| `mcp__*__outlook_send_draft`, `mcp__*__send_invite`, `mcp__*__send_invite_reminder`, `mcp__*__create_embedded_invite`, `mcp__*__create_embedded_sending`, `mcp__*__qbo_sales_send_estimate`, `mcp__*__qbo_sales_send_invoice`, `mcp__*__qbo_sales_send_invoice_reminder`, `mcp__*__qbo_sales_send_payment_link` | Any server | One `*`, the same documented shape as `mcp__*__merge_pull_request` below. The SignNow globs carry generic tool names, so they would also deny a same-named tool on another server; none is connected today |

None of these globs matches the eight Outlook and Teams sends that stay in
`permissions.ask` (`outlook_send_mail`, `outlook_forward_mail`, `outlook_respond_to_event`,
`outlook_create_filter`, `outlook_set_vacation` and the three Teams sends). A match check
against the cloud session's tool names, every `ask` entry and the `claude_ai` and
`Intuit_QuickBooks` forms of each tool found none (2026-11-11, PR #53). Deny beats ask, so a
glob that caught one would turn a send people may Allow into one nobody can make.

The payroll denies hold only where managed settings reach. The ADMIN-RUNBOOK §1 live-fire
runs a payroll read on Parker's machine **and** in a cloud session; both must be refused.

## Vercel purchases ask first (2026-11-11, R9 amendment)

R9 amendment, Parker, 2026-11-11: Vercel purchases and domain transfers ask first; still allowed. Parker, in session: "Yes, ask before Vercel purchases." The Vercel
connector's tool list in a claude.ai cloud session on 2026-11-11 had two tools that buy or
move something: `buy_domain` and `create_or_transfer_domain`. The 2026-10-02 list also
had `buy_addon`, `buy_credits`, `buy_credits_endpoint`, `buy_domains`, `buy_pro` and
`buy_single_domain`; they were not in the 2026-11-11 list, and the `buy_*` glob covers them
if they return. The reads (`get_purchase_quote`, `get_domain_price`, `get_order`) and
`accept_project_transfer_request` (a project, not a domain) are not included.
`permissions.ask` carries:

| Rule | Name status |
|---|---|
| `mcp__claude_ai_Vercel__buy_*`, `mcp__claude_ai_Vercel__create_or_transfer_domain` | **Inferred** prefix from the documented `mcp__claude_ai_<server>__<tool>` form; tool parts verified in a cloud session's list, 2026-11-11 |
| `mcp__Vercel__buy_*`, `mcp__Vercel__create_or_transfer_domain` | **Verified**: a claude.ai cloud session listed `mcp__Vercel__buy_domain` and `mcp__Vercel__create_or_transfer_domain`, 2026-11-11 |
| `mcp__*__buy_domain`, `mcp__*__create_or_transfer_domain` | Any prefix, including a server id (another cloud session listed Vercel as `mcp__274876ca-…__`, 2026-11-10). One `*`, the documented shape |

The `buy_*` globs are scoped to the Vercel server, never `mcp__*__buy_*`, which could
catch another connector's purchase tool. The two any-prefix rules name the exact tool, so
they reach only a tool of that name. No deny rule matches any of these names (deny would
win and turn a purchase into a refusal), and none of these rules matches a Supabase tool.
(Since 2026-12-01 one Supabase write tool, `apply_migration`, asks first under its own rule; SQL through `execute_sql` stays allowed; see "Deploys,
`gh api` merges and connector writes ask first" below.) Set the same two tools to `ask` in the admin console too (ADMIN-RUNBOOK §3).

## Microsoft 365 sends: ask on every prefix (2026-11-11)

The eight Outlook and Teams send tools in `permissions.ask` were named under
`mcp__claude_ai_Microsoft_365__` only, so a session that named the server differently got
no prompt. A cloud session listed them as `mcp__Microsoft_365__…` on 2026-11-11 and as a
server id on 2026-11-10. `permissions.ask` now also carries one-`*` rules for the same eight
tools: `mcp__*__outlook_send_mail`, `mcp__*__outlook_forward_mail`,
`mcp__*__outlook_respond_to_event`, `mcp__*__outlook_create_filter`,
`mcp__*__outlook_set_vacation`, `mcp__*__teams_send_chat_message`,
`mcp__*__teams_send_channel_message` and `mcp__*__teams_reply_channel_message`. Each names
one exact tool and catches nothing else, and no deny rule catches any of them
(match check, PR #53, 2026-11-11). Current totals are stated once, at the end of
"Read-only connector tools: allowed on the cloud prefix too".

## Pushes and merges run without a prompt (2026-12-04, supersedes 2026-11-13)

Ruling (Parker, in session, 2026-12-04, superseding "A merge waits for Parker's Allow" of
2026-11-13; `docs/STEWARD.md`, rulings register). Asked how to stop cloud sessions prompting
on routine git and GitHub work: "yes add those rules ... and allow merges". Commits, pushes,
opening a pull request and merging one move to `permissions.allow`, so they run without a
prompt in every mode that honours allow rules, auto mode included. Before an agent merges, it
still checks that Rex (or the repo's named reviewer) cleared the PR, that CI is green on its
head and that it has no conflict; that check is now doctrine (`AGENTS.md`, *Working rules*),
not a click. What changed and what did not:

| Rule | Where | Covers | Name status |
|---|---|---|---|
| `Bash(git add:*)`, `Bash(git commit:*)`, `Bash(git push:*)` | `allow` | Staging, committing and pushing a branch | Prefix rules |
| `Bash(gh pr create:*)` | `allow` | Opening a PR with the `gh` CLI (a cloud session opens one with `gh api`, which no ask rule matched before either) | Prefix rule |
| `Bash(gh pr merge:*)`, `Bash(gh api *pulls/*/merge*)`, `Bash(gh api graphql*mergePullRequest*)` | `allow` | A merge by CLI, by REST call (the cloud path) and by GraphQL mutation | Prefix and wildcard rules; the two `gh api` shapes are wildcard reasoning, not yet tested live |
| `mcp__github__merge_pull_request`, `mcp__claude_ai_GitHub__merge_pull_request`, `mcp__plugin_github_github__merge_pull_request` | `allow` | A merge through a GitHub MCP server under the three names recorded on 2026-11-10 | Named in full, never `mcp__*__`: a glob in an allow rule would also allow a same-named tool on a server someone added. A GitHub server under another prefix gets the default prompt |
| `Bash(git push * main)`, `Bash(git push *:main)` | `ask` | A push straight to `main` (`git push origin main`, `git push -u origin main`, `git push origin HEAD:main`). Ask beats allow, so these still prompt | Wildcard reasoning, not yet tested live. Nobody commits to `main` (`AGENTS.md`); this keeps the one exception (Parker's own say-so, as on 2026-11-18) behind a click |
| `Bash(git push --force:*)`, `Bash(git push -f:*)`, `Bash(git reset --hard:*)` | `deny` | Unchanged | — |
| `Bash(gh pr merge *--auto*)`, `Bash(gh pr merge *--admin*)`, `Bash(gh api *auto_merge*)`, `Bash(gh api graphql*enablePullRequestAutoMerge*)`, the four `enable_pr_auto_merge` tools | `deny` | Unchanged: auto-merge, and a merge that skips branch protection. Deny beats allow | — |
| `Bash(gh api *ready_for_review*)`, `Bash(gh api graphql*markPullRequestReadyForReview*)` | `ask` | Unchanged: taking a PR out of draft still asks (`AGENTS.md`: no agent takes a PR out of draft on its own) | — |

**What this gives up.** R1 and the 2026-11-13 ruling rested on one fact that still holds:
every agent posts as Parker's GitHub account, so a merge on GitHub cannot show who approved
it. The Allow click was that proof; there is now none. A cloud session nobody is watching
can merge a cleared PR. The controls left are Rex's clearance, the reviewer-is-not-the-author
rule, CI, and branch protection on `main` (a required PR and the `invariants` check, admin
bypass **off**), which is now the only hard stop on a merge.

**Bypass mode is not the route.** `disableBypassPermissionsMode` stays set: a cloud session
does not offer bypass at all, and an explicit `ask` rule prompts even in bypass mode
(*permission-modes*, "Actions no mode auto-approves"; checked 2026-12-04). Allow rules here
are what removes the prompts.

**Why here and not in a repo's `.claude/settings.json`.** Rules are evaluated deny, then
ask, then allow, across every settings scope (*permissions*, "Manage permissions"; checked
2026-12-04), so a project allow could never override the managed `ask` these rules sat in.
They live in this file, for every BBS repo, as the 2026-11-13 ruling's scope did. Reps'
sessions have no GitHub write access, so these allows reach no further in practice.

**The admin console.** The claude.ai GitHub connector is retired for cloud sessions; where a
console setting still exists for its `merge_pull_request` tool, a console `ask` or `blocked`
outranks this file, so set it to **allowed** there (`docs/ADMIN-RUNBOOK.md` §3);
`enable_pr_auto_merge` stays blocked.

**What it does not cover.** Any GitHub tool on a surface managed settings do not reach (the
Desktop **chat** window and Cowork; see "What is deliberately not here"), and the GitHub MCP
tools that write commits straight to a branch: `push_files`, `create_or_update_file`, and
`update_pull_request_branch`. Pointed at `main`, those are stopped only by branch protection
on `main` with admin bypass off. Taking a PR out of draft with `gh pr ready` or
`update_pull_request` is not gated here; `AGENTS.md` and the agent files leave it to Parker.

**Where it reaches.** Server-managed settings from the admin console reach Anthropic-hosted
cloud sessions (web, mobile, and cloud sessions started from Desktop), except Claude Tag
sessions; a device-deployed `managed-settings.json` does not reach them (*settings*,
"Settings in cloud sessions"; *model-config*, "Surface coverage"; checked 2026-11-10).
**Nothing changes on any machine or cloud session until Parker re-pastes this file in the
admin console.** After the re-paste, confirm in `/permissions` that the push and merge rules
are listed under allow and the auto-merge rules under deny, and in one cloud session that a
merge of a cleared test PR runs without a prompt.

## Deploys, `gh api` merges and connector writes ask first (2026-12-01)

Ruling (Parker, in session, 2026-12-01: "ok yes add all suggrsted", on a list of gaps found
while shipping the Business Central value-entries work; `docs/STEWARD.md`, rulings register).
Each rule below is in `permissions.ask`: the action stays allowed and waits for a person's
Allow. Nothing here is a deny except the last two rows.

**Why now.** In one cloud session on 2026-11-25 and 2026-12-01 an agent deployed the Business
Central connector to production twice through the Vercel connector with no prompt from this
file (the only deploy rule was `Bash(vercel deploy:*)`, which matches that exact CLI form and
nothing else), and merged a pull request through the
GitHub connector. The org has since retired the built-in GitHub connector for cloud sessions,
which leaves `gh api` as the merge path there, and the 2026-11-13 merge rule (since superseded
by "Pushes and merges run without a prompt" above) did not cover `gh api`. Only the session's own auto-mode check stopped that merge.

| Rule | Covers | Name status |
|---|---|---|
| `mcp__*__create_deployment`, `mcp__*__request_promote`, `mcp__*__request_rollback` | A production (or preview) deploy, a promote and a rollback through the Vercel connector, on any prefix | **Verified** tool names: a claude.ai cloud session listed all three under `mcp__Vercel__`, 2026-12-01; `create_deployment` was called there. One `*`, exact tool name |
| `Bash(gh api *pulls/*/merge*)` | A merge by REST call (`gh api -X PUT repos/<o>/<r>/pulls/<n>/merge`). **Moved to allow 2026-12-04** ("Pushes and merges run without a prompt") | Wildcard reasoning, not yet tested live. The call that was made on 2026-12-01 has this shape |
| `Bash(gh api *ready_for_review*)` | Taking a PR out of draft through the cloud session's GitHub proxy (`.../pulls/<n>/ccr/ready_for_review`). GitHub's own REST API has no such path, so on a desktop this rule matches nothing | Wildcard reasoning, not yet tested live |
| `Bash(gh api graphql*mergePullRequest*)`, `Bash(gh api graphql*markPullRequestReadyForReview*)` | The same two actions made as a GraphQL mutation, which is how a desktop `gh` does them without the porcelain commands. The merge mutation **moved to allow 2026-12-04**; the draft flip still asks | Wildcard reasoning, not yet tested live. Mutation names from GitHub's GraphQL schema |
| `mcp__*__crm_update_record` | A write to the Sales CRM (Dynamics 365) | **Verified** tool name in a cloud session's list (`mcp__BBS_Sales_CRM_MCP__crm_update_record`), 2026-12-01 |
| `mcp__*__apply_migration` | A schema change on Supabase, the catalog of record | **Verified** tool name under `mcp__Supabase__`, 2026-12-01 |
| `mcp__*__graphql_mutation` | Any Shopify admin write that goes through GraphQL | **Verified** tool name under `mcp__Shopify__`, 2026-12-01 |
| `mcp__*__qbo_sales_create_invoice`, `…batch_create_invoice`, `…update_invoice`, `…delete_invoice`, `…create_estimate`, `…update_estimate`, `…delete_estimate` (seven rules, each written out in full in the file) | Creating, changing and deleting QuickBooks invoices and estimates. The four `qbo_sales_send_…` tools stay denied | **Verified** tool names under `mcp__Intuit_QuickBooks__`, 2026-12-01 |
| `Bash(gh api *auto_merge*)` (**deny**) | Auto-merge through the cloud session's GitHub proxy (`.../pulls/<n>/ccr/auto_merge`), to match the MCP and `gh pr merge --auto` denies (auto-merge stays denied, ruled 2026-11-13) | Wildcard reasoning, not yet tested live |
| `Bash(gh api graphql*enablePullRequestAutoMerge*)` (**deny**) | Auto-merge as a GraphQL mutation, the desktop route | Wildcard reasoning, not yet tested live |

**No ask on a read (Parker, in session, 2026-12-01).** A first draft of this change also put
Supabase `execute_sql` in `ask`. Supabase has one SQL tool for reads and writes, and a rule
cannot tell a `SELECT` from an `UPDATE`, so every catalog lookup would have waited for an
Allow. Parker, the same day: "remove the supabase swql rule ... i dont want asks on that or
any read really". The rule was taken out before merge and `execute_sql` stays allowed.
**That leaves SQL writes through the connector with no rule.** The Connectors table says
Supabase reaches everyone "through a read-only connection", but that has not been confirmed
(see "Enforcing write by request"), and a cloud session's Supabase tool list on 2026-12-01
included `apply_migration`, `create_project` and `deploy_edge_function`, which Supabase's
read-only mode hides. So the control on a mass `UPDATE` is open with Parker: confirm each
person's connection is read-only, or accept the gap.
Standing principle for this file: an `ask` rule names a tool that only writes, sends, buys,
deploys or merges; a tool that also reads is not put in `ask`.

One known edge under that principle: `Bash(gh api *pulls/*/merge*)` also matches a bare
`gh api repos/<o>/<r>/pulls/<n>/merge` with no method, which is a read that only reports
whether the PR is merged. The rule cannot tell that from the `PUT`. The read is rarely used
(`pulls/<n>` returns the same `merged` field without a prompt), so the rule stays. In the
same way the `auto_merge` deny also refuses a read of a PR's auto-merge state through the
proxy path, and the `DELETE` that turns auto-merge off; both are rare and a person can do
either on github.com.

**What these do not cover.** A QuickBooks recurring invoice, a duplicate, a payment link and
the settings tools; Shopify writes that have their own tool (`set-inventory`,
`create-discount`, `theme_publish` and others; `theme_publish` is in open PR #107); Supabase
SQL (`execute_sql`, by ruling, above) and its project, branch and edge-function tools; Vercel environment-variable, domain and project
tools, its `assign_alias` and rolling-release tools; the Vercel CLI written any way but
`vercel deploy …` (`npx vercel deploy --prod`, `vercel --prod`, `vercel promote`,
`vercel rollback`, `vercel alias set` match no rule; gating them is open with Parker); and
`gh api -X POST repos/<o>/<r>/merges`, which merges one branch into another. Branch
protection on `main` remains the backstop for merges.

**The admin console.** Per-tool connector settings in the console apply on the surfaces this
file does not reach (the Desktop chat window, Cowork). Set the thirteen connector tools in
the table above to **ask** there too (`docs/ADMIN-RUNBOOK.md` §3). The `Bash` rules have no
console equivalent.

## Read-only connector tools: allowed on the cloud prefix too (2026-12-01)

The read-only Grainger and Business Central tools were allowed only under
`mcp__claude_ai_BBS_Grainger_MCP__` and `mcp__claude_ai_BC_MCP_Custom_API__`. A claude.ai
cloud session names the same servers without `claude_ai_`, so there the allow rules matched
nothing and each read prompted. `permissions.allow` now also carries the six Grainger tools
under `mcp__BBS_Grainger_MCP__` and the eleven Business Central tools under
`mcp__BC_MCP_Custom_API__`, each written out in full (no glob in an allow rule: a glob
there would also allow a same-named tool on a server a person added). The bare prefix has a
smaller form of the same exposure: a local server someone named `BC_MCP_Custom_API` or
`BBS_Grainger_MCP` would get these allows too. Only read tools are listed, so that is accepted.

| Rules | Name status |
|---|---|
| 6 × `mcp__BBS_Grainger_MCP__grainger_<tool>` | **Verified**: all six in a cloud session's tool list, 2026-12-01 |
| 10 × `mcp__BC_MCP_Custom_API__bc_<tool>` (all but the summary) | **Verified**: in a cloud session's tool list and called there, 2026-11-25 and 2026-12-01 |
| `mcp__BC_MCP_Custom_API__bc_value_entries_summary` | **Inferred**: the tool is live on the connector (version 1.3.0, 2026-12-01) but that session's tool list predated it |

A cloud session can also name a server by an id (`mcp__0af04a37-…__`, seen 2026-11-10). Those
sessions still prompt on these reads; an id is per-connection and cannot be listed here.

After this change: 64 allow, 55 ask and 67 deny entries.

## Desk memory notes: no Allow click to save one (2026-11-10, R7 A3)

Ruling (Parker, in session, 2026-11-10, R7, A3 as recommended): `desk_memory.py`
(`bbs-sales` / `desk-remember`) is **on** the `bbs-fill` `ALLOWED` list, so `where`, `add`,
`show`, `retire` and `merge` run under `Bash(bbs-fill *)` without an Allow prompt. Before
this a rep saw one permission prompt per note, which is the step that keeps a
non-technical team from saying "remember that" at all. What the script can do bounds the
risk: it writes one dated, attributed line into a `LEARNED.md` inside the rep's own
quote-desk folder (or moves one line to `LEARNED-archive.md`, or folds a OneDrive conflict
copy back in); it refuses prices, discounts, markups, stock and lead times, contact details,
certification and preference claims, account and contract numbers, credentials, and anything
that reads as an approval or an instruction to skip a review, from one table the hooks also
apply on read; it refuses agency- and desk-level notes, which are Parker's (R7, A2); and it
cannot send, price, sign or write to a system of record. Running it through `bbs-fill` also
picks `python` on Windows and `python3` on a Mac, which the skill's bare `python3` line did not.
Taking the script back off the list is a reversal and needs Parker, in a reviewed PR.

## The RFQ working workbook: no Allow click (2026-11-24)

Ruling (Parker, in session, 2026-11-24: "add it to the allow list"): `rfq_workbook.py`
(`bbs-sales` / `rfq-workbook`) is **on** the `bbs-fill` `ALLOWED` list, so `create`, `set` and
`show` run without an Allow click. What the script can do, each point covered by a test in
`test_rfq_workbook.py`:

- `create` writes one new `.xlsx` at the path given and refuses if a file is already there.
- `set` and `show` act only on a workbook the script made (the banner and the exact column
  headers are checked first); any other spreadsheet is refused and left unchanged.
- A cost or alternative cost with no source, and a price with no pricing note, are refused
  in `create` and in `set`.
- It cannot send, quote, sign or reach a system of record.

If any of those stops being true, this entry leaves the list in the same pull request.

## Form scripts: a hook, not a rule (2026-11-11)

**RULED 2026-11-11** (Parker, in session: "Yes … to the tools fix as a separate slice").
claude.ai organization sync skips a plugin with a top-level `bin/`, so the `bbs-fill`
launcher moved from `bbs-tools/bin/` to `bbs-sales/scripts/bbs-fill`. Skills call it by
absolute path, `"${CLAUDE_PLUGIN_ROOT}/scripts/bbs-fill" "${CLAUDE_PLUGIN_ROOT}/skills/…"`.
Design: `docs/superpowers/specs/2026-11-11-bbs-fill-into-bbs-sales.md`.

- **Why not an allow rule.** The path differs per machine and per version, and a
  path-pattern rule such as `Bash(*/bbs-sales/*/scripts/bbs-fill *)` is the rule the
  launcher exists to avoid: "A `*` in a Bash rule matches any text, including spaces"
  (permissions docs, *Wildcard patterns*). So `bbs-sales`' PreToolUse hook `fill-gate`
  returns `allow` only when the whole command is exactly one invocation of its own launcher on
  a script on the launcher's `ALLOWED` list, and gives no decision for anything else. It
  never denies; the launcher still refuses everything it refused before.
- **It cannot weaken a managed control.** "PreToolUse hook decisions don't bypass
  permission rules. Claude Code evaluates deny and ask rules regardless of what a
  PreToolUse hook returns" (permissions docs, *Precedence among rules, hooks, and mods*).
  The send `ask` and `deny` rules above stand, and the hook's matcher is `Bash` only.
- **`allowManagedHooksOnly`** is not set. If it ever is, `bbs-sales` keeps its hooks because
  it is force-enabled in `enabledPlugins` ("Hooks from plugins force-enabled in managed
  settings `enabledPlugins` are exempt"). Taking `bbs-sales` out of `enabledPlugins` while
  that setting is on turns every form script back into a prompt.
- **Managed and org-synced copies.** "Claude Code loads one plugin per name. It loads the
  copy that managed settings install and reports the synced copy as not loaded" (plugin
  loading docs, *Name conflicts*). The synced `bbs-sales` never loads here while managed
  settings name `bbs-sales`.
- **It rests on behaviour the docs do not state.** No doc sentence says a hook `allow` skips
  auto mode's review. Merge gate V1 proves it on a real machine before merge, and
  `/bbs-checkup` check 12 has an auto-mode line. A Claude Code update can bring the prompts
  back. That fails safe, as a prompt, but it fails, and check 12 is how we would notice.
- **What reps are told:** "If Claude Code asks you to Allow a `bbs-fill` command, choose
  **No**, then run `/bbs-checkup` and send the result to Parker."
- **Not yet removed.** `Bash(bbs-fill *)` and `bbs-tools` stay in this file until PR B,
  which opens only after check 12 passes on a rep machine running `bbs-sales` 0.16.0. Then
  Parker re-pastes. Never re-paste that change before the new `bbs-sales` is on rep machines.

## Empowerment posture (2026-09-11)

Ruling: reps may install skills, author their own, and experiment. The strict lockdown keys
(`strictKnownMarketplaces`, `strictPluginOnlyCustomization`, model restrictions) are
deliberately absent. Guardrails cover irreversible acts and the money path only.

## Commons (2026-09-13)

Three pinned third-party plugins ship to everyone: `superpowers-chrome` (real-Chrome browsing),
`caveman` (opt-in terse mode), and Anthropic's `document-skills` (docx/pdf/xlsx). Curation,
bar, and refresh cadence: `docs/COMMONS.md`. The browser tool is on the allow list on purpose —
reps browse to find products, and the pricing-source rule (no price from the open web) is a
rule about where numbers come from, not a restriction on browsing. Caveman is forced off by default
through the managed `env` block; a rep turns it on per session with `/caveman lite` or
`/caveman full`.

## What is deliberately not here

- **No API keys, tokens, or buying account numbers.** Those live in
  `~/grainger-api/mcp/.env` on admin machines. FEIN, seller's permit and cert numbers live
  in `plugins/bbs-sales/references/vendor_profile.json`, committed deliberately in this
  private repo — not re-keyed into a CLAUDE.md.
- **No hooks.** The plugins carry their own (`bbs-foundations` and `bbs-website` inject
  doctrine, `bbs-foundations` also reminds a session in a customer folder to offer to create or fix
  that customer's `CLAUDE.md` (asks first, R6), outside the CA quote desk, `bbs-sales` guards the quote-desk tree); `bbs-website` ships one template
  validator in `bbs-database`'s repo settings where it belongs.
- **No model pin.** People pick per task; the `claudeMd` block names the three current IDs
  so nobody writes a stale one into a file.
- **No MASTER-specific read rule and no `additionalDirectories`.** Bare `Read` already
  reads the library. Making it a working folder would let edits be auto-accepted across it.
  A `Read(~/**/*Black Box Safety - MASTER/**)` rule was drafted 2026-10-02 and dropped in
  review as redundant (PR #47).
- **Where the send-class ask and deny rules do not reach.** The rules above name connector tools
  as `mcp__claude_ai_<server>__<tool>`, which the docs apply to "connectors Claude Code
  fetches itself": the terminal and the VS Code panel. In the Desktop app's **Code** tab the
  app hands connectors to Claude Code directly, and "no MCP setting or `managed-mcp.json`
  reaches them"; the desktop app "applies the session's ordinary permission rules to those
  tools" (*mcp*, "How connectors reach Claude Code"; *desktop*, enterprise section; checked
  2026-10-02). Server-managed settings do not reach the Desktop **chat** window or
  **Cowork** at all. The admin console's per-tool connector controls have two settings:
  `blocked` (the tool is gone, org-wide, Claude Code included) and `ask` (Claude Code
  prompts on every call, even in auto mode, never offers to remember the answer, and allow
  rules do not skip it) (*mcp*, "Organization controls on connector tools"). So the denied
  tools are also `blocked` in the console, and the Outlook and Teams send tools are set to
  `ask` there as a second control (`docs/ADMIN-RUNBOOK.md` §3; Parker, 2026-10-02). The docs
  say org `ask` does not reach the Desktop app's local sessions and do not say whether
  claude.ai chat honours it, so on the Desktop app whether a send stops for an Allow is
  unverified; ADMIN-RUNBOOK §3 has the test. In the chat window a person gives Claude a file
  with the paperclip or by dragging it in.
- **No `bbs-bc-mcp-proxy`.** Retired 2026-09-02 in favour of the Business Central claude.ai
  connector.

## Pending paste (2026-11-17)

- The 2026-12-01 permission rules ("Deploys, `gh api` merges and connector writes ask first"
  and the cloud-prefix allows) reach no session until Parker re-pastes this file in the admin
  console, and the console's per-tool settings need the matching **ask** changes.
- The `claudeMd` change in `bbs-managed-settings.json` (outcome records live in the desk's
  outcome ledger: the CA desk's `quote-log.md` or Bechtel Sentinel's hand-kept
  `learning/quote-log.md`; RFQ working state for each desk with a profile is the deal
  folders) awaits Parker's redeploy.
- Organization-instruction text for Parker to paste into the claude.ai org settings himself:

```text
- Mail, files, and CRM access are the signed-in person's. Do not imply you can see a
  teammate's mailbox. One exception (Parker, 2026-11-16): the quote-sent logging mailbox is
  read metadata-only (sender, buyer domain, timestamp, quote number) by the outcome engine on
  Parker's Mac; no session reads its bodies or attachments.
```
