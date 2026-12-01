# Source recipes

How to get data out of each kind of public source. Every call here is a read of a public page
or API, with no key and no sign-in. Read a dataset's column list before querying it; field
names below are examples from real portals, not constants.

## 1. Socrata open data (data.<agency>.gov, data.<county>.us)

Find the dataset: `https://<domain>/api/catalog/v1?q=checkbook` (also try `vendor payments`,
`expenditures`, `accounts payable`), or `api.us.socrata.com/api/catalog/v1?domains=<domain>&q=…`.

Read columns: `https://<domain>/api/views/<id>.json` → `columns[].fieldName`.

Query with SoQL (URL-encode it):

```
https://<domain>/resource/<id>.json?
  $select=vendor_name, account_description, sum(amount) as paid, count(*) as lines
  &$where=department='Sheriff Dept' AND fiscal_year in('2025','2026')
  &$group=vendor_name, account_description
  &$order=paid DESC
  &$limit=5000
```

Worked example (verified 12/1/2026): Riverside County Check Book, `data.countyofriverside.us`,
dataset `swwh-4ka9`, department value `Sheriff Dept`. Grouping by account first, then account
and vendor, separated the gear accounts (Firearm Equipment And Supplies, Uniforms-Replacement
Clothing, Protective Gear, Safety-Security Supplies, Institutional Clothing) from payroll-type
accounts (Uniform Allowance) and products BBS does not sell (Tasers).

Tips: department names vary ("Sheriff Dept", "SHERIFF", "Police Department"); list distinct
values first with `$select=department, count(*)&$group=department`. Exclude the current
partial fiscal year from totals or label it.

## 2. Socrata Open Expenditures / "Open Checkbook" apps (checkbook.<city>…, `ng-app="spendingApp"`)

These Angular apps sit on Socrata and expose JSON under `/api/` at the site root:

| Call | Returns |
|---|---|
| `/api/all_years.json` | the years loaded |
| `/api/totals.json?year=2025` | total paid and transaction count |
| `/api/chart_data.json?year=2025&card=1` | totals by department (card numbers vary: 1 department, 2 vendor, 3 expense category on Corona) |
| `/api/checkbook_data.json?year=2025&limit=100&page=1` | payment rows: vendor, expense category, description, date, fund, amount |

Worked example (12/1/2026): City of Corona, `checkbook.opendatacorona.com`. Totals and the
department chart worked (Police $6.48M paid in 2025, all categories). Passing a department
filter through the API did **not** work with the parameter forms tried (`department=`,
`filters[…]=`). Two ways through: open the site in a browser and drill Department → Police →
Vendor (then record what the page shows), or page through `checkbook_data.json` and filter
rows by vendor names known to sell in scope. Say which you did.

## 3. Socrata Open Finance (`<agency>-ca-of.finance.socrata.com`)

Budget and spend explorer. Its backing data domain often has **no public datasets** (City of
Orange, 12/1/2026: only logo files). Use it in a browser for department and top-vendor views
and write down what the page shows with the date; otherwise mark payment data `[MISSING]` and
put item 1 of the records request back in.

## 4. OpenGov / OpenBook / Questica / Tyler transparency portals

Usually JavaScript-only. Try `firecrawl_scrape` with a `waitFor`, then a browser. Look for an
export (CSV) button and its URL. OpenGov had an outage on 12/1/2026; retry before calling a
portal dead.

## 5. Static vendor-payment reports

Many cities post quarterly or annual "payments over $X" PDFs or spreadsheets on the finance
page (City of Riverside: quarterly payments over $100K). Record the threshold: everything
under it is invisible.

## 6. Board and council records

| Platform | How |
|---|---|
| Legistar | Public API `https://webapi.legistar.com/v1/<client>/matters?$filter=substringof('uniform',MatterTitle)` (client is the subdomain of `<client>.legistar.com`); or `firecrawl_search "site:<client>.legistar.com uniforms police"` |
| Granicus / PrimeGov / CivicClerk / BoardDocs | `firecrawl_search` with `site:` and the product words; open the staff report, not the 300-page packet |
| Clerk pages | search "staff report" + vendor names (Galls, L.N. Curtis, Lawmen, Adamson, Proforce, LC Action, Dooley, San Diego Police Equipment, Safariland, Axon, Point Blank, Uniforms by Dahl, Long Beach Uniform) |

Capture: item number, meeting date, agreement or PO number, vendor, term, not-to-exceed,
co-op vehicle cited, URL.

## 7. Cooperative contracts

Search the agency's records for the vehicle names, then confirm the contract on the
vehicle's own site when you cite it: NASPO ValuePoint, Sourcewell, NPPGov, OMNIA Partners,
HGACBuy, BuyBoard, California CMAS, and "piggyback" or "another agency's contract" language
(e.g. LA City Supply Contract 59463, cited by Sacramento PD). BBS's own vehicles are in canon
(bbs-foundations `canonical-facts.md`); a buyer already using a vehicle BBS holds is a hook.

## 8. Announcements, grants, solicitations

- Press releases and the department's news page (new equipment, academies, unit launches).
- Grants: Byrne JAG (search the agency on bja.ojp.gov award pages), state OES, homeland
  security, asset forfeiture spending reports.
- California AB 481 military-equipment annual reports (police and sheriff sites).
- Solicitations and bid tabs: PublicPurchase, PlanetBids, BidNet, OpenGov Procurement,
  the agency's bids page.

## 9. Earlier records releases

NextRequest (`<agency>.nextrequest.com/requests?search=purchase orders`), GovQA, JustFOIA.
Most archives render with JavaScript; a fetch that returns an empty shell means "open in a
browser", not "none found".

## 10. Finance system name

Search `"enterprise system catalog" <agency>` (California SB 272), the budget book, or an ERP
RFP. Seen in 2026: PeopleSoft (Fresno Co., Sonoma Co.), CGI Advantage (Ventura Co., Tulare
Co.), Oracle (Stanislaus Co., Modesto), SAP (San Bernardino Co.), Workday (Ontario, Concord),
Tyler Munis (Fremont, Fresno city), Tyler New World (Salinas), Tyler Eden (Tulare city),
Central Square (Clovis, Vallejo). Re-verify before citing.
