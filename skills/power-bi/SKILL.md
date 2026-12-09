---
name: power-bi
description: Power BI reports on SharePoint and Excel data - report as PBIP text (TMDL model, PBIR report) with ppp pbi list, show and check, Power Query, refresh from flows, time in UTC with conversion to Europe/Berlin, brand design of a report, standard visuals from templates before custom visuals (Deneb, optional plugin bi-deneb), test queries for values, licences. Use before reading, explaining, building, designing, changing or checking a report, a page, a visual, a .pbix or a time calculation, and when a visual shows empty or unexpected values.
---

# Power BI

Status per statement: **[B]** observed in the tenant, **[D]** documentation, not yet confirmed here, **[O]** open, **[V]** version-dependent.

## Always
1. **PBIP is the only working format.** The report lives in `components/power-bi/` as `<Name>.pbip`, `<Name>.SemanticModel/` (TMDL) and `<Name>.Report/` (PBIR); Power Query functions as `m/*.pq`, Deneb specifications as `deneb/*.json`. A `.pbix` is input only: a card asks the user to open it in Desktop and save it with File › Save as › Power BI project (.pbip) into that folder, on a short path. [D] In OneDrive, P2 says once that Microsoft does not support it; the project stays where it is.
2. **Round trip:** `ppp pbi list` before reading the files; edit TMDL and PBIR as text; `ppp pbi check` until it reports no error; then a card: apply the external changes in Desktop (or reopen the project), report blocking errors, check what the change shows, save, publish. The card names device and fit mode, the longest realistic labels and the rows that must be visible without scrolling: `ppp pbi check` is a preflight, not the visual sign-off (PBI-20261201-WIN-07). Rules and pitfalls of the formats: [references/pbip.md](references/pbip.md).
3. **Metadata, and totals at most.** The agent reads model, queries and report definitions, never row data; `ppp pbi show` prints rows embedded in the model as their length. A test query may return totals of real data, never rows ([references/value-tests.md](references/value-tests.md)). `.pbi/cache.abf` holds the imported data and stays out of git (`ppp check` reports a missing `.gitignore` line).
4. Times are stored in UTC and converted explicitly; local "now" functions are never used ([references/time.md](references/time.md)). `ppp pbi check` finds them. [D]
5. The README of `components/power-bi/` is the contract: tables, filters, joins, measures, pages with their requirements, custom visuals with their reason, tests.
6. **Brand design, always.** Every report carries the brand theme of the skill bi-designer (plugin bi-design); colours, fonts and layout come from it. Without bi-designer in your skill list (Claude Code names it `bi-design:bi-designer`) a card comes before any page is designed. `ppp pbi check` reports a report without a custom theme (R10). One surface per report, white or Dark Green, on every page and in every visual; colours with a meaning are brand tokens (R13 to R15). ([references/design.md](references/design.md))
7. **Standard visuals first.** A page is built from the standard visuals of Power BI, each started from a template ([references/visual-recipes.md](references/visual-recipes.md)) or a visual Desktop wrote. A custom visual (Deneb) stands only where a named requirement cannot be met by a standard visual, and the README names that requirement; it is tested at its real size with typical, narrow and empty data (PBI-20261201-WIN-13). It is then built with the optional plugin bi-deneb, **if the skill `bi-deneb` is in your skill list** (Claude Code names it `bi-deneb:bi-deneb`); if not, a card, never an assumption. ([references/design.md](references/design.md))

## Explain a model or a value
1. `ppp pbi list` for the overview, then `ppp pbi show <name>` for one table, column, measure or query: its DAX or M, what it uses and what uses it (measures, visuals by field or formatting, filters, bookmarks).
2. Explain in the order Power BI computes: in import mode Power Query, then calculated columns and tables, all at refresh; measures at query time in the filter context of each visual (slicers, filters, the visual's own rows); DirectQuery reads the source on each query. [D]
3. An empty visual or an unexpected value: reproduce it at the visual's grain with a test query before suspecting the import, access rights or the deployment ([references/value-tests.md](references/value-tests.md); PBI-20261202-WIN-01, PBI-20261202-WIN-06).

## References
| Topic | File |
|---|---|
| PBIP: folders, TMDL and PBIR rules, external editing, pitfalls | [references/pbip.md](references/pbip.md) |
| M and DAX: errors only Desktop reports (variable names, commas, helper types, row errors after a refresh), BLANK and ratios | [references/m-and-dax.md](references/m-and-dax.md) |
| Power Query: SharePoint, Excel and CSV, column lists, headers, gateway, buffering | [references/power-query.md](references/power-query.md) |
| Values: a test query in the DAX query view, invented data, totals of real data | [references/value-tests.md](references/value-tests.md) |
| Standard visuals: templates per visual type, roles, pitfalls, slicers and bookmarks | [references/visual-recipes.md](references/visual-recipes.md) |
| Publishing, refresh, embedding, licences, tests | [references/reports.md](references/reports.md) |
| Design: brand theme, choice between standard and custom visual, the optional plugin bi-deneb | [references/design.md](references/design.md) |
| Time: UTC, conversion Europe/Berlin, shifts, data state | [references/time.md](references/time.md) |
| Gantt and timelines: choice of visual, segment table, Deneb facts, a specification by hand | [references/visuals.md](references/visuals.md) |
