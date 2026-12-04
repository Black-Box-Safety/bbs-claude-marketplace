---
name: product-page
description: Use when changing BBS storefront product cards, PDPs, collection grids, pricing display, brand logos, lead times, compliance chips, contract vehicles, quote/RFQ flow, or product metafields — or when a card/PDP renders wrong (missing logo, wrong price mode, absent contract block).
requires: [shopify]
degrades-without: [shopify-cli, node]
---
> **BBS Website pipeline — stage: Storefront.** See `site-wiring-map` for how this fits the whole flow.

# BBS Product Card + PDP System

Shipped 2026-07-22 (Phase 1). Spec: `docs/superpowers/specs/2026-07-22-product-card-pdp-redesign-design.md`. Post-ship state + fast-follow list: `docs/HANDOFF-2026-07-22-card-pdp-redesign.md`.

## Where behavior lives

| Want to change | Touch |
|---|---|
| Brand logo / vendor quote-only / vendor lead time | `manufacturer` metaobject entry (Admin → Custom data), NOT Liquid. Snippets read `shop.metaobjects.manufacturer[vendor \| handleize]` |
| Per-product quote-only, lead time, mfr part #, UOM, bullets, specs, fits, docs, restriction | `bbs.*` product metafields (12 typed definitions exist) |
| Card anatomy | `theme/snippets/product-card.liquid` + base.css "Product Cards (paper)" |
| PDP skeleton | `theme/sections/main-product.liquid` (idbar → buy col → Overview/Specs/Contracts/Docs) |
| Price/quote decision | `theme/snippets/product-pricing-mode.liquid` ONLY — shared by card, PDP, JSON-LD, COPY LINE. Never fork the logic |
| RFQ payload format | `rfq_line_items` capture in `theme/sections/main-cart.liquid` (pipe format + line-item properties) |

## Hard rules

- **Precedence** (pricing + lead time): product metafield > manufacturer metaobject > `price_min == 0`. Product-level values silently override vendor-wide — check before debugging.
- **Contract numbers NEVER hardcoded** — only from `contract_vehicle` metaobject (`name`/`number` fields). PDP falls back to name-only chips from legacy string/tags.
- **Cert language verbatim**: "Federal Service-Disabled Veteran-Owned Small Business (SDVOSB) · California-certified DVBE, OSDS #2009473." Never unqualified "certified small business". See memory `reference_cert_jurisdiction_doctrine`.
- Reference-list metafields: use the `| size` FILTER (`.count`/`.size` properties are shape-fragile).
- Lead times render only from vetted data — never invent defaults.
- CHP carrier bundles (`product.chp-carrier.json` → `main-product-chp-carrier.liquid`, 6 products via templateSuffix) are a separate protected system — generic PDP changes must not touch them.
- Card is one big `<a>` — no nested interactive elements.

## Data tools

- **Any session, cloud included — the Shopify connector.** A metafield, metaobject entry or
  definition change goes through `graphql_query` and `graphql_mutation`; show each mutation and wait for a yes before running it.
  Read the connector's `admin-graphql` guide with `use_skill` before the first call.
- **Local-only — the bulk scripts** (idempotent, dry-run default, `--apply` writes). They read
  `SHOPIFY_STORE_DOMAIN` + `SHOPIFY_ADMIN_API_TOKEN` from the environment of the machine that runs
  them, so they run only where a person has set that token locally, never in a cloud session.
  Claude never reads, looks for or asks for a Shopify token in a cloud session.
  - `scripts/setup-manufacturer-metaobjects.mjs` — definition + 46-brand seed; re-run to add brands in bulk
  - `scripts/setup-metafield-definitions.mjs` — the 12 `bbs.*` definitions
  - `scripts/seed-golden-skus.mjs` — 5 test products exercising every render path (pry bar=thin/fallback-brand, First Tactical, Streamlight=key_specs, Paraclete=quote-only+vehicles, ASP=restricted LE)

## Theme changes: edit, verify, save (the Shopify connector)

- **Read the live theme every time:** `graphql_query` `{ themes(first: 50) { nodes { id name role } } }`
  and work on the role `MAIN` theme, never a remembered id or name. It has swapped before.
- Edit with `theme_bash` on that theme, after reading the connector's `editing-themes` guide with
  `use_skill`. It is rate-limited, so put related reads and edits in one script.
- Verify with `theme_screenshot` before saving: it shows the pending edits and renders past the
  storefront password. Test all card surfaces: /collections/all, home (featured/preferred strips),
  /search, and a PDP for each golden SKU — one snippet renders everywhere. Desktop and mobile.
- Before saving, ask whether the live theme is connected to the bbs-shopify GitHub repo; Parker has
  not yet ruled on it. Connected: say the commit may also write to that branch, and open no second
  PR. Not connected: after the commit, put the same change on a branch + PR in bbs-shopify (read
  the changed files back with `theme_bash` and diff them against the branch). Unknown: say so, and
  commit only on the user's yes.
- Save with `theme_commit`; it stays off the storefront until `theme_publish`, which runs only after
  a yes in this conversation.

## Local CLI path (a desktop that still pushes by hand; never in a cloud session)

- `--only` push **silently no-ops for NEW files when run from repo root** — `cd theme/` first, always verify via pull-and-diff after. Managed settings ask before every `shopify theme push`.
- Dev themes 404 on `?preview_theme_id=` — use `shopify theme dev` proxy.
- Storefront check without the connector: curl clean-cookie flow (POST `form_type=storefront_password&password=pm-sample` to /password w/ cookie jar) — the shared Playwright browser profile gets cookie-poisoned by concurrent sessions.
