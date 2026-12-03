---
name: brand-page-builder
description: 'Create an enriched manufacturer brand page in the BBS "Field Manual" Shopify theme, matching the existing 24 brand pages. Use whenever a new manufacturer/vendor is added to the catalog and needs a brand collection page — i.e. a vendor smart-collection + brand.* metafields + a CDN hero image + a true-color logo + a per-brand accent color + Brands-nav wiring, in the established navy style. Triggers: "add a brand page", "create a brand page for <X>", "new manufacturer page", "brand page like the others", "onboard <manufacturer> brand page".'
requires: [supabase, shopify]
degrades-without: [firecrawl]
---
> **BBS Website pipeline — stage: Storefront.** See `site-wiring-map` for how this fits the whole flow.

# Brand Page Builder

Produces one enriched manufacturer **brand collection page** identical in style to the existing 24
(Team Wendy, Avon, Streamlight, …). The foundational system already exists — this skill ADDS a
brand to it; it does not bootstrap it.

## How each system is reached — connectors only, no keys
Every step runs through a connector, so the skill works the same in a cloud session and on a
desktop:
- **Shopify connector** — `graphql_query` and `graphql_mutation` for vendors, the collection,
  files, metafields and the `manufacturer` metaobject; `theme_bash`, `theme_screenshot`,
  `theme_commit` and `theme_publish` for theme files. Before the first call, read the connector's
  own guides with `use_skill`: `admin-graphql` (and its `references/collections.md` and
  `references/files.md`), and `editing-themes` before the first `theme_bash`.
- **Supabase connector** — `execute_sql` on project `oaqkueputgaweojcpaim`.
- **Firecrawl connector** — `firecrawl_scrape`, and `firecrawl_search` to find an about page. If
  it is not connected, read the pages with the session's own web tools and say so.

In a cloud session, never read, look for, ask for or paste a Supabase service key, a Shopify token
or a Firecrawl key: the connectors carry the access. The Shopify CLI is not part of this skill. If a step seems
to need a key or the CLI, stop and say which step; do not improvise a workaround.

## Assumes already in place
- Store `bbs-supabase-test.myshopify.com`.
- **The live theme is read, never remembered.** Before any theme work, run `graphql_query`
  `{ themes(first: 50) { nodes { id name role } } }` and work on the theme whose role is `MAIN`;
  name it to the user. The live theme has changed before, so a theme id or name written in any
  document, this one included, is never the one to edit; a change to an unpublished theme reaches
  no buyer.
- Built 2026-06-07 and still in the live theme on 2026-12-03: `snippets/brand-hero.liquid` (the
  navy hero; reads `collection.metafields.brand.*`, accent colour with a contrast guard, logo on a
  white chip), the `main-collection.liquid` guard (renders brand-hero when `brand.overview` is
  set), `sections/brand-index.liquid` (+ `/pages/brands`), and the **20 `brand.*` collection
  metafield definitions** (namespace `brand`).
- `snippets/vendor-logo.liquid` reads the **`manufacturer` metaobject**
  (`shop.metaobjects.manufacturer[<vendor | handleize>]`, field `logo_asset` = a file name in the
  theme's `assets/`). Product cards, PDPs and the brand index take their logo from it.
- Supabase table `manufacturers` with the profile columns
  (migration `20260606_manufacturer_profile_fields.sql`).
- Reference: `docs/runbooks/2026-06-06-brand-pages.md`, `docs/brand/brand-pages-status-2026-06-07.md`
  in the bbs-shopify repo (locate it via `site-wiring-map`).

> Data-layer note: manufacturer *enrichment data* ideally originates in the `bbs-database` repo
> (`etl/enrich_manufacturer_descriptions.py`, which runs only on a machine with that clone). If the
> `manufacturers` row is already enriched, reuse it; only scrape here if it's missing. The page
> artifact (collection/metafields/logo/theme) is owned by this skill.

## Inputs
`name` (exact Shopify product **vendor** string), `slug`, `website`. Precondition: products with
that vendor already exist in the store (otherwise the smart collection is empty — confirm first via
`productVendors` or a product search).

## Procedure
1. **Confirm the vendor + counts.** `graphql_query` `productVendors` for the EXACT vendor string
   (e.g. "S&S Precision", not "ss-precision"). The smart-collection rule must match it verbatim.
2. **Enrich the profile (sourced, no fabrication).** Reuse the `manufacturers` row
   (`execute_sql`) if populated; else `firecrawl_scrape` the brand's own site (homepage +
   about/history/contact) for: overview (2–3 sentences), history, founded_year, headquarters,
   specialties[4–6], product_lines (verify against our actual SKUs), certifications, socials.
   Record `profile_source_urls`; set `profile_status='enriched'` (or `needs_review` if
   founded/HQ/overview can't be verified — never invent). Marketing voice = authoritative,
   mission-focused, gov/LE/military buyer.
3. **Hero image.** Pick a wide (≥1600px) in-use/flagship image from the brand's site and pass its
   URL as the collection `image` in step 6 (Shopify fetches it and serves it from its CDN). If the
   host refuses Shopify's fetch (HTTP 403), save the image, give it to the user, and add it with the
   connector's `upload_file` (they pick it on their device); use the Shopify URL that returns.
4. **Accent color.** Choose a brand-true hex. The hero applies a contrast guard
   (`color_contrast` vs navy `#051c2c`, threshold **2.2** → else falls back to gold) — pick a color
   that reads on navy (bright/warm); reds ~2.4 pass, near-black fails (fine, it falls back).
5. **Logo (true colour, reads on white).** The live theme puts every logo on a white chip, with no
   per-brand treatment; the old `color` / `screen` / `whiten` lists are gone. Get the official
   full-colour logo and optimise it (trim, ≤1000px; keep SVG as SVG). It goes in two places:
   - **Hero lockup:** the `brand.logo` collection metafield (`file_reference`). Create the Shopify
     file with `fileCreate` (`originalSource` = the logo's public URL) through `graphql_mutation`,
     or with `upload_file` if the host refuses the fetch. It is set in step 7.
   - **Cards, PDPs, brand index:** a theme asset `assets/mfr-<handle>.<ext>` plus the
     `manufacturer` metaobject entry that names it. Write the asset with `theme_bash`: an SVG as a
     quoted heredoc; a PNG or WebP as base64 piped through `base64 -d`. A `theme_bash` script is
     capped at 65,536 characters, so a raster logo must stay under about 45 KB; otherwise use the
     SVG or shrink it. The metaobject entry is written in step 10, after the asset is live.
     Binary assets through `theme_bash` were not yet run end to end on 2026-12-03: after the commit,
     confirm the file is in the `saved` list and renders in `theme_screenshot`.
6. **Create the smart collection** with `graphql_mutation` `collectionCreate`: title=`name`,
   `ruleSet {appliedDisjunctively:false, rules:[{column:VENDOR, relation:EQUALS, condition:name}]}`,
   `sortOrder:BEST_SELLING`, `descriptionHtml`, `image`=hero. Capture the collection GID + handle.
   Check it is published to the Online Store (`resourcePublications`); if not, publish it there
   with `publishablePublish`, reading the publication id, never reusing a remembered one.
   Smart-collection product counts populate **asynchronously** — re-poll after ~60s, don't trust 0.
7. **Set `brand.*` metafields** (`metafieldsSet`, owner=collection GID). Keys + types:
   overview/history `multi_line_text_field`; tagline/headquarters/country/lead_time
   `single_line_text_field`; founded_year `number_integer`; brand_color `color`; authorized
   `boolean`; website/hero_image_url/social_linkedin/social_youtube `url`;
   specialties/certifications/product_lines/contract_vehicles/quote_methods
   `list.single_line_text_field`; hero_image/logo `file_reference`. (Omit contract_vehicles/
   quote_methods/lead_time to use the theme defaults: GSA·NASPO·DGS LPA·Sourcewell / 5–10 BD /
   Agency PO·P-card·GovCard.)
8. **Mirror to Supabase** `manufacturers` with `execute_sql`: set the enriched fields +
   `shopify_collection_id`, `shopify_synced_at`, `brand_color`, `hero_image_url`, `profile_*`.
   Show the `UPDATE` and wait for a yes; it writes the catalog of record.
9. **Wire the nav.** The Brands roster lives in theme **settings**, not in Liquid. Two lists hold
   the full roster: `brand_handles` in `sections/header-group.json` and in
   `templates/page.brands.json`. Add `<handle>` to both with `theme_bash` and `jq` (strip a leading
   `/* … */` comment first), keeping each list's existing order. First run
   `grep -rn brand_handles sections templates config`; if a third file holds a value, stop and ask
   rather than guess which list it is. The `default:` strings in `sections/header.liquid` and
   `sections/brand-index.liquid` are fallbacks, and editing them changes nothing. Leave the two
   curated lists alone unless Parker asks: `featured_brand_handles` (the header's featured brands)
   and the "Top Brands" list in `sections/footer.liquid`.
10. **Check, save, publish, then point the metaobject at the logo.** Steps 5 and 9 are pending
    edits on the `MAIN` theme; nothing is on the storefront yet.
    - `theme_screenshot` `/collections/<handle>` (desktop and mobile) and `/pages/brands`, and look
      at the pixels before saving.
    - **Ask about git before saving.** Parker has not yet ruled whether the live theme is
      connected to the bbs-shopify GitHub repo. Ask the user. If it is connected, say that the
      commit may also write to the connected branch, and open no second PR for the same change.
      If it is not, the change also goes into bbs-shopify on a branch + PR after the commit (read
      the changed files back with `theme_bash` and diff them against the branch). If nobody in the
      conversation knows, say so and commit only on the user's yes.
    - `theme_commit` with a one-line description. Read the `saved` and `not saved` lines.
    - Name the theme and ask the user whether to publish. Call `theme_publish` only after a yes
      in this conversation; a commit on the live theme stays off the storefront until then.
    - Only once the asset is live: create or update the `manufacturer` metaobject entry (handle =
      the vendor handleized, `logo_asset` = `mfr-<handle>.<ext>`) with `graphql_mutation`
      (`metaobjectUpsert`; look it up with `graphql_schema` first). Set only `logo_asset` unless
      the user supplies the entry's other fields, such as lead time or quote-only; never invent
      them. Written earlier, it would point every card at a missing file.
11. **VERIFY VISUALLY (definition of done).** `theme_screenshot` the live page again and actually
    look at it: logo in true colour on its white chip, hero image, stats, card logos in the
    product grid, no broken image. The tool renders the theme directly, with no storefront
    password step (checked 2026-12-03 on `/collections/streamlight`). Lesson learned: a parent CSS
    `filter` once silently whitened every hero logo and a green "deployed" hid it — never call done
    without seeing pixels.

## Guardrails
- No invented facts — source profile copy; flag unverifiable as `needs_review`.
- Plan → approve → execute for every write: the collection, metafields, files and metaobject
  (`graphql_mutation`), the catalog row (`execute_sql`), and the theme (`theme_commit`, then
  `theme_publish` only on a yes). Show what will change first.
- `theme_bash` and `theme_screenshot` are rate-limited (about one call a minute when busy, seen
  2026-12-03): put every read and edit for a brand in one script.
- Logo/hero imagery is manufacturer-sourced: co-marketing OK for the internal demo; confirm reuse
  rights before any public launch.

## Scale (batch onboarding)
For several brands at once, fan out subagent-driven (one agent per brand for enrich + logo sourcing),
then batch the Shopify writes, exactly as the original 24 were built — see
`docs/brand/brand-pages-status-2026-06-07.md`. Batch the theme work too: one `theme_bash` script
writes every logo asset and roster entry, one `theme_commit` saves them.
