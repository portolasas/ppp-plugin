# Office Scripts

Scripts that flows run with "Excel Online (Business) – Run script from SharePoint library". They are files in a SharePoint library and reach the tenant by a card (or as `.osts` from `ppp osts pack`), not by the solution import. `ppp osts check` checks them, `ppp osts run` runs them locally; `ppp osts new` adds a script and its row. Library, script and host workbook are environment variables of the solution.

## Scripts
| Script | File in the library | Parameters | Returns | Since |
|---|---|---|---|---|

## Library and host workbook
<Site, library and folder of the scripts; the host workbook the flows pass (an empty workbook for scripts that do not touch Excel); the environment variables that hold them.>

## Per script
<What the script reads, which formats it supports (observed in real files) and which it refuses with which reason; its reference (a Python reference, expected values) and its test.>
