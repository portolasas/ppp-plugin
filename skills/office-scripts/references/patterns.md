# Jobs for Office Scripts

## When a script is the right tool
| Job | Why not the flow alone | Pattern |
|---|---|---|
| Read a file the platform cannot read (PDF, fixed-width text, CSV with quotes) | standard connectors have no parser; AI Builder and PDF connectors are premium or external | `adapter` |
| Read a whole table as JSON | "List rows present in a table" pages by 256 rows, few filters, one sort column [D] | `table-read` |
| Write many rows | "Add a row into a table" is one call per row under the connection's limits [D] | `table-write` |
| Regular expressions, sort or group objects, totals, working days | no regex in expressions, no sort of objects, loops are slow | `compute` |
| Fill a report into a copy of a template (values, formulas, formats) | no action formats or writes formulas | `table-write` as start, plus formatting |
| Image of a chart or range for a mail (`getImage()` gives base64 PNG) | no action renders a chart | Microsoft sample `email-images-chart-table` [D] |
| Combine or compare workbooks | no action reads across workbooks | two scripts: read in one, write in the other [D] |

A script is not the place for network calls (none from a flow [D]), for what a standard action does in one step, or for rules a list or app should own.

## Patterns of ppp osts new
Each starts with the interfaces of the result and returns `status` (`ok` or `error`) and `message`.
- **adapter** `main(workbook, contentBase64, fileName)`: decodes base64 by hand (no `atob`), refuses anything but the observed format in `refusal()`, reads rows in `readRows()`.
- **table-read** `main(workbook, tableName)`: one `getValues()` of the body, columns found by their header, rows as typed objects.
- **table-write** `main(workbook, tableName, rows)`: the rows as an array, written with one `addRows(-1, values)`.
- **compute** `main(workbook, items, pattern)`: no workbook access; the flow passes the empty host workbook.

## Adapters
1. **Inspect first:** real files of the source with a tool that shows their structure (for PDF: PyMuPDF on producer, version, filters, fonts, encodings, text operators). Write down the observed feature set at the top of the script.
2. **Support exactly that**, plus what is cheap and certain beside it; **refuse the rest** with status `error` and the reason (another producer, compression, encryption, unknown fonts). A changed export format is then noticed, never read half. [B, pilot 001: a PDF assumed to need Flate and CID fonts used neither]
3. **Port the reference one to one:** when a Python reference exists, mirror it function by function and keep its settings as constants at the top; a change of the rules goes into both. Watch details that differ between languages: `\b` is ASCII in JavaScript, Unicode in Python; dictionary order; `split(":", 1)`; slicing.
4. **Test against the reference** with real files, fixed expected values beside it (so both cannot drift together), the refusals (another file, a compressed copy, an empty file) and result files from the tenant (local.md).

## Dates, numbers, texts
- `getValues()` gives dates as serial numbers; to a date: `new Date(Math.round((serial - 25569) * 86400 * 1000))` [D]. In and out of the script dates are ISO texts in UTC (`yyyy-mm-dd` or with `Z`); the flow runs in UTC [D].
- `getTexts()` gives what the cell shows, in the format and language of the workbook [D]; for logic use `getValues()`.
- Empty cells are `""` [D]. Numbers travel as JSON numbers; a decimal comma in a text is parsed explicitly in the script. [O]
- Text from a file decoded by hand is one character per byte: convert from the encoding the file declares (WinAnsi, UTF-8) before comparing text.

## Performance [D] (`develop/web-client-performance`)
- Read once with `getValues()` before a loop and write once with `setValues()` or `addRows()` after it; no API call, `console.log` or try/catch inside loops. `ppp osts check` warns about each.
- Check objects with `if (table)` instead of try/catch.
- Many formulas: `workbook.getApplication().setCalculationMode(ExcelScript.CalculationMode.manual)`, write, `calculate`, restore.
- Return only what the flow needs; the answer has at most 5 MB.
