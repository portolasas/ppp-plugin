# Working locally: ppp osts

`ppp osts` runs the Node and the TypeScript that come with VS Code (`Code.exe` with `ELECTRON_RUN_AS_NODE=1`, on the Mac its Electron); nothing to install. `PPP_NODE` (node or Code.exe) and `PPP_TYPESCRIPT` (typescript.js) override them. Without VS Code (a Linux computer, a server): `node` on the PATH and a TypeScript 6 in `~/.local/lib/ppp-typescript` (`npm install --prefix ~/.local/lib/ppp-typescript typescript@6`), else the global one of npm (`npm root -g`). TypeScript 7 and later (npm `latest` since 7.0) is native, without `lib/typescript.js`: `ppp osts` names it and asks for TypeScript 6 (tested with 6.0.3). The ExcelScript API comes from Microsoft's typings in the plugin (`tools/osts/office-scripts-docs.d.ts`, THIRD_PARTY.md).

## ppp osts check [script or folder …]
Default: every `.ts` in `components/office-scripts/`. Per script the findings and, without errors, the signature `main(workbook, …): Result` as Power Automate sees it. Exit code 1 on errors.
- **ERROR** (Excel or the flow refuses it): `type` (TypeScript, strict, without null checks like the editor), `any`, `module`, `eval`, `reserved`, `callback`, `generator`, `sort`, `constructor`, `extends`, `union`, `ts40` (newer than TypeScript 4.0.3), `main`, `flow` (fetch, atob, timers, selection and active cell), `signature` (a parameter or result type Power Automate cannot describe).
- **WARN** (it runs, but): `null` (an object that may be missing), `compare` (`<` or `>` on a cell value that may be text), `es2018` (the editor may mark it), `performance` (reads, `console.log` or try/catch in loops), `flow` (`getActiveWorksheet`, refresh, `TextEncoder`, `crypto`).
- The check runs TypeScript 6 with the rules of 4.0.3; a construct it does not know can still fail in Excel. The editor of Excel stays the final check: the card step "Save script" shows its problems.

## ppp osts run <script> [parameters]
Checks first, then calls `main` as the connector does and prints the result; exit code 1 on errors, a runtime error or a result over 5 MB.
- `--param name=value` (JSON if it parses, else text), `--params '{…}'` or a JSON file, `--file name=path` (the file as base64, like `body('Get_file_content')?['$content']`), `--text name=path` (the file as text). A parameter left out arrives as `undefined`, so its default applies; unknown names and missing required ones stop the run.
- `--workbook <file.xlsx|.xlsm|.json>`: the workbook the script runs against; default an empty one (`Host.xlsx`, one sheet `Sheet1`). `--save <file.xlsx|.json>` writes it after the run; an .xlsx keeps the formatting of the input.
- `--out <file.json>` writes the body of the action `{"result", "logs"}`; the log lines carry a time stamp like the connector's.
- A runtime error names the line of the `.ts` ("Runtime error: Line 12: …").

## The local workbook
Worksheets, ranges, tables, table columns, named items and the application's calculation mode, at the level of values:
- values, `getTexts` (as text, without number formats), number formats as stored, formulas as text (written, not calculated: their value is `""`, the run counts them), used range, offsets and resizing, `addRows`/`deleteRowsAt` (cells below shift within the table's columns), `addTable` with headers, `copyFrom` of values and formulas, sheet copy and delete.
- Texts are written as Excel reads them: `"00123"` becomes the number 123, `"TRUE"` a boolean, `"2026-11-25"` a date serial, a leading `=`, `+` or `-` a formula; a cell with the number format `@` keeps the text. The run counts these conversions (typings of `setValues` [D] for `=`, `+`, `-`; numbers and dates as Excel does it [O]; texts in a local format such as `1,5` are not converted).
- Formatting calls (`getFormat()…` setters, styles, column widths, autofit, freezing panes, protecting a sheet) are counted, not applied; clearing filters is accepted, as there are none.
- Anything else (charts, pivot tables, comments, shapes, sorting, reading filters, protection or a format, `insert`, images, workbook properties) stops with "<Type>.<method> is not available in the workbook of ppp osts run": test that part in Excel.
- From an .xlsx: values (formulas with their cached values, dates as serial numbers), formulas, tables, named ranges. As .json: `{"name", "sheets": [{"name", "values": [[…]] from A1, "formulas": {"B2": "=…"}}], "tables": [{"name", "sheet", "range"}], "names": [{"name", "sheet", "range"}]}`.
- Runtime and enum values differ from Excel (enums as texts, [O]); the tenant run is the evidence for timing.

## ppp osts new, pack, unpack
- `ppp osts new <name> --pattern adapter|table-read|table-write|compute [--title …] [--since NNN]`: the script from the pattern and its row in the README; then fill in the rules and complete the row.
- `ppp osts pack <script> [--name <file in the library>]`: refuses on check errors, writes `exchange/<Name>.osts` (format 0.3.0, `parameterInfo` from the signature, the name from the README row). Uploading it is [O] (library.md).
- `ppp osts unpack <file.osts> [--out <name>.ts]`: the code of an existing script, e.g. one the user exported from OneDrive.

## Tests against a reference
A project test (`tests/<script>/test_*.py`, run with `ppp run`) imports the building block `office_scripts` (`from office_scripts import run, check`); `run(script, params, workbook)` gives the result of `main` and raises `ScriptError` on a check error or a runtime error. The test compares the result field by field with the reference:
- real files of the source, with fixed expected values beside the reference;
- the refusals (another file, a compressed copy, an empty file);
- result files from the tenant, dropped into `exchange/<script>/` by the user, compared the same way;
- once, a deliberate change of a rule, to see the test fail.
