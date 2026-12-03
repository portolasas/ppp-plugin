# Platform facts

Researched on 2026-11-25 from Microsoft Learn (`learn.microsoft.com/office/dev/scripts/…`, connector reference `…/connectors/excelonlinebusiness/`) and community sources. [D] names the page, [O] the community source with its date.

## Language
- TypeScript **4.0.3**; later features are not supported (`develop/typescript-restrictions`, 2026-02-26). [D] `ppp osts check` reports the known ones (`satisfies`, template literal types, `override`, `accessor`, `using` …).
- No `any`, explicit or implicit: `let x;` is an error too. Cell values are `string | number | boolean`. [D]
- No `eval`; `Excel`, `ExcelScript` and `console` are reserved names; callbacks of Array methods only as arrow functions. [D]
- No Office Scripts API inside generator functions, `Array.sort` callbacks or constructors (constructors: no `console` either, "failed to load"). [D]
- No union of an ExcelScript type with a type of the script; script classes and interfaces do not extend or implement ExcelScript types. [D]
- No libraries and no modules: one file, built-in JavaScript objects only (Array, Date, Math, JSON, RegExp). [D] Scripts cannot call other scripts. [D]
- The editor of Excel checks no null values: `getWorksheet`, `getTable` and the like give `undefined` when the object is missing, and the script stops at the next call. `ppp osts check` warns (rule `null`); check with `if (…)` and return a status. [O, community 2024]
- The editor types like ES2018: newer methods (`flat`, `Object.fromEntries`) are marked there but run. [O, community 2023]
- TypeScript 4.0.3 compares a union such as `string | number | boolean` with `<`, `>`, `<=`, `>=`; TypeScript 5 refuses it. `ppp osts check` warns (rule `compare`): a cell with text compares as text, so convert with `Number(…)`. [D for 4.0.3, Microsoft's samples compare cell values this way]
- The compiler of Power Automate refused "Aliasing or assignment of Office Scripts APIs" when an API object from a property of an own object was assigned or passed on; keep API objects in local variables. [O, community 2026-08]
- Enum values at run time are texts as in Office.js ("Down"); the typings give most of them no value. `ppp osts run` uses the texts. [O]

## In a flow
- No `fetch`: "Runtime error: Line X: fetch is not defined" (`testing/platform-limits`). Scripts in a SharePoint library make no network calls at all, not even in Excel (`overview/script-storage`). [D]
- `TextEncoder` and `crypto` may be undefined ("… is not defined"; `testing/power-automate-troubleshooting`). [D] No `atob`: decode base64 by hand (the pattern `adapter` has a decoder).
- Fail in a flow: `getActiveCell`, `getSelectedRange(s)`, `getActiveChart`, `getActiveSlicer`, `Range.select`, `Chart.activate`. `getActiveWorksheet` gives the first sheet unless `activate()` ran. Refresh does nothing (`refreshAllPivotTables`, `PivotTable.refresh`; `refreshAllDataConnections` only for Power BI sources). [D]
- The flow runs in UTC, Excel in the user's time zone. [D]
- The script runs in an independent Excel session through the flow's connection; the account needs write access to the workbook (read-only: 502). Strict Open XML workbooks fail (BadGateway). [D]
- `console.log` goes to the output of the editor; the action's body carries it as `logs` beside `result`. [O, community 2022]

## Parameters and result (`develop/user-input`, `develop/power-automate-parameters-returns`)
- After the workbook: `string`, `number`, `boolean`, `unknown`, `object`; arrays of them, nested too; unions of literals of one type (a dropdown in the flow); interfaces, classes and inline object types of these. Optional with `?`, defaults with `=` (they prefill the field). [D]
- Not listed, so refused by `ppp osts check`: `Date` (pass an ISO text), index signatures, unions of different types, ExcelScript types, functions, tuples. [D by omission]
- The return value appears as dynamic content `result`; the same types. JSDoc `@param` texts are shown when the script runs in Excel. [D]
- The action stores the signature when it is created; after a change of parameters or return type it must be removed and added again. Unsupported types make fields or the result disappear. [D]
- Arrays need "Switch to input entire array" in the action. [D]

## Limits (`testing/platform-limits`, connector reference)
| Limit | Value |
|---|---|
| One synchronous call | 120 s [D] |
| Run script calls | 1,600 per user and day (reset 00:00 UTC), 3 per 10 s (else 429) [D] |
| Calls per connection | 100 per 60 s [D] |
| Parameters | 30,000,000 bytes (28.6 MB) [D] |
| Excel request or response | 5 MB; a range at most 5,000,000 cells [D] |
| File | 25 MB; locked up to 6 minutes after the last use of the connector; no two writers at once [D] |
| Table rows deleted at once | more than 1,000 may time out (typings of `Table.deleteRowsAt`) [D] |

## Availability
- On for every user unless an admin turns it off: "Let users automate their tasks in Excel", "… share their scripts …", "… run their scripts with Power Automate". Since 2025-10-27 the settings are in the Microsoft 365 Cloud Policy service, no longer in the admin center; changes take up to 48 h (`microsoft-365/admin/manage/manage-office-scripts-settings`). [D]
- Visible as the tab **Automate** (German: Automatisieren) in Excel for the web, Windows and Mac: New Script › Create in Code Editor, Record Actions. [D] Whether the account has it is checked first, on a card, before a package builds on it. [O per tenant]
- Business licences including E1 and F3; not in GCC High and DoD; Run script not in sovereign clouds; scheduling of scripts is paused. [D]
- Scripts are files (`.osts`): by default in OneDrive `Documents/Office Scripts/`, for teams in a SharePoint library. Their use is in the audit log (filter `.osts`). [D]
- ALM: scripts are no solution components; Microsoft names no ALM path beyond a central library with permissions and versions (Microsoft Q&A, 2026-06-03). [O]
