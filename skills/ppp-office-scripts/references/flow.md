# Office Scripts in a flow

## The action
"Excel Online (Business) – Run script from SharePoint library", operation `RunScriptProdV2` [D]. Its fields in the definition:

| Field | Meaning | Value |
|---|---|---|
| `source`, `drive`, `file` | site, library (drive ID `b!…`), workbook the script runs against | host workbook or the target workbook |
| `scriptSource`, `scriptDrive`, `scriptId` | site, library and ID of the `.osts` | environment variables |
| `ScriptParameters/<name>` | one key per parameter of `main` | expressions |

"Run script" (`RunScriptProd`) has no script location: it takes the script from the OneDrive of the connection's account, and its ID breaks in another environment or account [D, O]. `ppp verify` C15 warns.

## Environment variables
- Site, library, host workbook and script ID are **Text** environment variables of the solution, referenced as `@parameters('<display name> (<schema name>)')` (skill ppp-power-automate, triggers.md). A move to another site or a technical account then changes no flow. [D for variables; O for these fields]
- A variable of type Data source does not fit `drive` and `scriptDrive`: they need the drive ID, not the list ID (community, 2026-07). [O]
- When the site becomes dynamic the designer may clear the script and its parameters; pick the script once with fixed values, export, then switch the fields to the variables. [O, community 2026-07]
- C15 warns about fixed text in these fields.

## Building it
Connector actions come from the designer (ppp-power-automate rule 3): a tenant-step card adds the action in the scaffold, picks library and script once and switches each field to its environment variable; then export and `ppp unpack`. Each parameter then stands as `ScriptParameters/<name>`. Changing the script's parameters later needs the action removed and added again [D].

## Import adapter
```
When a file is created in a folder (SharePoint)            inbox folder of the source
Get file content                                            → body/$content (base64)
Run script from SharePoint library
  ScriptParameters/contentBase64 = @{body('Get_file_content')?['$content']}
  ScriptParameters/fileName      = @{triggerOutputs()?['body/{FilenameWithExtension}']}
Condition  @outputs('Run_script')?['body/result/status'] is equal to ok
  yes: write the rows idempotently (key from the source), log the run
  no:  log status and message, move the file to a "rejected" folder
```
The trigger allows one run at a time when the flows write the same workbook or list (concurrency 1): the file stays locked up to 6 minutes, and two writers fail [D]. Writes are idempotent so that a retry of the connector duplicates nothing.

## Parameters, result, errors
- Arrays: "Switch to input entire array" and the whole array in one expression, e.g. `@body('Select')`. [D] Built field by field, typed parameters can fall apart; then pass one object (`ScriptParameters` as JSON) [O, community]. C15 then cannot compare names.
- Numbers as numbers, texts as texts: a number in quotes arrives as text [O, community 2026-11].
- The result: `@outputs('Run_script')?['body/result']`, the log lines `…['body/logs']` [O, community 2022].
- The script answers with `status` and `message`; the flow branches on `status`. A thrown error or a timeout fails the action ("Runtime error: Line X: …"): the Try/Catch scope logs it (ppp-power-automate rule 5).

## Calls and batches
- One call per file or per array; a call per item of Apply to each spends 3 calls per 10 s and 1,600 per day and user [D]; C15 warns.
- Too much for 120 s or 5 MB: Do until with a start index and a batch size; the script writes or reads one batch and returns whether it is done. Microsoft's sample uses 10,000 rows per batch and less with many columns (`resources/samples/write-large-dataset`). [D]
- The first tenant run of each script records runtime and size in the package (`dauerMs` in the result helps).

## Simulation and checks
- `ppp verify` C15 for each Run script action of a changed flow: "Run script" (OneDrive), fixed values for site, library, workbook or script, a call inside Apply to each, and parameters that fit no script in `components/office-scripts/` (each required parameter given, no unknown name).
- `wdl_sim`: `lauf.office_skripte()` lets both actions run the script of `components/office-scripts/` whose parameters fit, locally with `ppp osts run`; `arbeitsmappe=` names an .xlsx or .json. The answer is 200 with `{"result", "logs"}`, a runtime error 400 with its message; `lauf.skriptlaeufe` lists each call.
