# Buyer folder markdown

Two files per buyer folder. They are the first thing read on the next quote, so they
earn their length by being short and specific — what the documents can't tell you.

## CLAUDE.md

```markdown
# <Buyer Name> — <Institution>, <Agency>

**Role:** <title>
**Reach:** <email> · <phone>
**Grainger account:** <number>   **BC customer:** <id>
**Ship to:** <address as they last confirmed it>

## How they buy

- <vehicle they use, and whether they name it>
- <format they send: worksheet, bare email list, portal>
- <turnaround they expect, and whether the deadline is real>
- <who else signs off on their side>

## What we've learned

- <accepted an equivalent on X / insists on exact part numbers>
- <recycled-content answers they've accepted>
- <forms they always require, including any beyond the standard packet>
- <anything that cost us time once and shouldn't twice>

## Open items

- <unconfirmed ship-to, missing account number, unanswered question>
```

Write the "learned" lines only when something actually surprised you. A file of
generic statements is worse than a short one, because it costs a read and returns
nothing.

## LEARNED.md

Not created at intake. It appears the first time a rep tells Claude to remember something
about this buyer (`desk-remember` writes it, one dated line per statement), and its lines are
shown at the start of every session in this folder. `CLAUDE.md` above stays the short,
settled picture of the buyer; `LEARNED.md` is where new things land first.

## quote-log.md

Generated, never typed. `scripts/quote_log.py build <buyer folder> --write` rebuilds it from
the `RFQ.md` in each deal folder (STEWARD, 2026-11-30, ruling 3). It looks like this:

```markdown
# Quote log — <Buyer Name>

<!-- quote-log: rebuilt from each deal's RFQ.md by quote_log.py; change the RFQ.md, not this table -->
<!-- quote-log table check: <12 hex characters> -->

| Date | Item | Quote # | Vehicle | Value | Outcome | Deal |
|---|---|---|---|---|---|---|
| 11.30.26 | safety cans | SQ-###### | NASPO | $2,630.40 | sent | 11.30.26 - safety cans - 6000100000 |

Deal folders with no RFQ.md, so not in the table: <folder>; <folder>.

## History

Typed by hand before the log was rebuilt from RFQ.md; kept as written.
```

One row per deal folder, newest first. Outcome is the `RFQ.md` outcome row's evidence
(`won - SO <number> per BC <date>`), `sent`, or `open - <stage>`, followed by the deal's
`- outcome: [FLAG: why]` entry under `## Flags` (written with `rfq_record.py add-flag`) when an
outcome cannot be sourced yet. To
change a row, change that deal's `RFQ.md` through `rfq_record.py` (`set-stage`, `set-header`)
and rebuild. The table check line fingerprints everything between the title and History, so
a hand edit there makes the next rebuild refuse and list the lines instead of dropping them. Value is Sell × Qty from the record's Pricing when every
line being quoted has both; the Business Central sales quote total is the record of money.
Rows under History are the old hand-typed ones, and anything under History is never touched
by a rebuild. A History row older than 30 days that still says `sent` is listed for close-out,
unless its Quote # is also in the rebuilt table (then the deal's `RFQ.md` carries the outcome),
and its Outcome cell is the one place still set by hand.
A deal folder with no `RFQ.md` is named under the table until one is written for it.
