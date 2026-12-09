# Reports

## Sources and publishing
- SharePoint, Excel, CSV and local files, queries that are not tables, buffering: [power-query.md](power-query.md).
- Publishing: the user publishes from Desktop into the workspace; workspace Git integration only if the tenant confirms it [O]. A PBIP in a SharePoint library or in OneDrive is no published report and refreshes nothing by itself [D] (`ppp pbi check` P2).

## Refresh
- Start the flow action "Refresh a dataset" after a successful save without waiting for the end; if a refresh is running, skip it, the next save catches up.
- Limits: Pro or shared about 8 refreshes per day, Premium or Fabric clearly more [D]. Note the confirmed limit of the tenant in the README.

## Visuals and embedding
- Brand theme, standard visuals first, a custom visual (Deneb) only for a named requirement, the optional plugin bi-deneb: [design.md](design.md).
- Gantt and timelines: choice of the visual, segment table and Deneb facts in [visuals.md](visuals.md). Inside an app a Gantt view is better built in the app (skill power-apps, layout).
- The Power Apps "Power BI tile" shows a pinned dashboard tile, not a whole report page; open the report through a link. [D]
- Viewers need Pro or PPU unless the workspace runs on Premium P or Fabric F64 and above; smaller F SKUs still need Pro. [D]

## Tests
| Test | Expectation |
|---|---|
| Refresh | the refresh in the service succeeds; duration noted; a test edit in the source sits in a row the report's filters let through and has a predictable effect (PBI-20261201-WIN-04) |
| Row counts | table rows = source rows after the filters |
| Time | a night of the clock change (last Sunday of March or October) shows 7 h or 9 h without a 1–2 h shift, in the service |
| Values | page values = the expectation file of the reference calculation, checked with test queries ([value-tests.md](value-tests.md)); layout and figures are accepted separately, the figures against the unmodified source (PBI-20261201-WIN-14) |
| Special visual | same records as the existing visual under the same slicer; net and gross durations explained for one record over the off-time |
| Access | a viewer without edit rights sees the report; a value one reader sees differently: the same link, filter values and reader on a test copy, before permissions or sources change; `ppp pbi check` findings and runtime causes are reported apart (PBI-20261202-WIN-06) |
