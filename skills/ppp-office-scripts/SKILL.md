---
name: ppp-office-scripts
description: Office Scripts that flows run with Excel Online (Business) "Run script from SharePoint library" - import adapters for files the platform cannot read (PDF, text, CSV), reading or writing a whole table in one call, reports into template workbooks, calculations a flow does badly (regex, grouping, working days); ppp osts check, run, new and pack; the card for the script library; environment variables for script and host workbook. Use before writing, changing, checking, running or delivering an Office Script, or a flow step that runs one.
---

# Office Scripts

Status per statement: **[B]** observed in the tenant (or, where marked, locally on real files), **[D]** Microsoft documentation, not yet confirmed here, **[O]** open; a community report stays [O] until observed here. Facts with sources: [references/platform.md](references/platform.md).

An Office Script is one TypeScript file with `function main(workbook: ExcelScript.Workbook, …)`. A flow runs it in its own Excel session against a workbook in a SharePoint library and gets its return value as `result`. It is a standard connector: no premium licence, no PC with Python.

## Always
1. **One file per script** in `components/office-scripts/<name>.ts`, one row per script in its `README.md` (file in the library, parameters, returns, since which package). `ppp osts new <name> --pattern adapter|table-read|table-write|compute` creates both; `ppp check` reports a script without a row and a row without a file.
2. **Inspect the file first.** Before an adapter parses anything, inspect real files of the source (producer, version, compression, encoding, structure) and write down what they showed, at the top of the script and in the README section "Per script". Support exactly that; refuse anything else with status `error` and the reason, so a changed format is noticed and never read half. [B, BRRP 001 locally]
3. **The loop:** `ppp osts check` until it reports no ERROR, then `ppp osts run` on real input (`--file <param>=<path>` passes a file as base64 as "Get file content" does, `--workbook` an .xlsx), compared with the reference: a Python reference implementation or fixed expected values. Each WARN is fixed or its reason is named in the README. ([references/local.md](references/local.md))
4. **The contract with the flow** is the signature of `main`: parameters and return value of the types Power Automate can describe (string, number, boolean, unknown, object, arrays of them, unions of literals of one type, interfaces of the script) [D]. The script returns a typed result with `status` and `message` instead of throwing; the flow branches on the status. A changed signature needs the action removed and added again, because it keeps the signature it was created with [D]; tell the user on the tenant-step card. `ppp verify` C15 reports parameters that fit no script.
5. **In the flow:** "Run script from SharePoint library", never "Run script" (that one takes the script from the OneDrive of the connection's account [D]). Site, library, script and host workbook are environment variables of the solution; one call per file or per array, never one per item (3 calls per 10 s, 1,600 per day and user [D]). ([references/flow.md](references/flow.md))
6. **Delivery:** scripts are files, not solution components: they reach the tenant by the card in [references/library.md](references/library.md), a task of the package next to the import. Replace a script in place under the same name: a script moved or created anew may get another ID, and the flows that use it break [O].
7. **Limits:** 120 s per call, 5 MB per answer, 28.6 MB of parameters [D]. A local run is far faster than the tenant; plan the margin and split large work over several calls. The first tenant run of each script records its runtime in the package.

## Where a script fits
A script does what a flow does badly or not at all: parse a file, regular expressions, sort or group objects, write or read many rows in one call, format a report. It cannot reach the network from a flow [D] and is no place for logic a standard action covers in one step. The four patterns and further jobs: [references/patterns.md](references/patterns.md).

## References
| Topic | File |
|---|---|
| Language rules, types, what fails in a flow, limits, availability, sources | [references/platform.md](references/platform.md) |
| Card: create or replace a script in the library, host workbook, script ID, upload of an .osts | [references/library.md](references/library.md) |
| The flow: action, environment variables, parameters, result, errors, batches, simulation, C15 | [references/flow.md](references/flow.md) |
| Which job suits a script, the four patterns, adapters, dates and numbers, performance | [references/patterns.md](references/patterns.md) |
| `ppp osts check`, `run`, `new`, `pack`, `unpack`, the local workbook and its limits, tests against a reference | [references/local.md](references/local.md) |
