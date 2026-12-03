# The script library

Scripts and their host workbook live in a SharePoint library of the solution's site, one per environment, with the same names everywhere. The package delivers them by a card; the solution import does not.

## Before the first script (one card)
- **Office Scripts on?** Excel for the web shows the tab Automate (Automatisieren). Without it: the admin turns on "Let users automate their tasks in Excel" and "… run their scripts with Power Automate" (Cloud Policy, up to 48 h). [D]
- **Library and host workbook:** a document library for the scripts (e.g. `<Prefix> Scripts`) and in it an empty workbook (New › Excel workbook, e.g. `Host.xlsx`). The action needs a workbook even when the script does not touch Excel. [D]
- Record site, library and host workbook in `components/office-scripts/README.md` › "Library and host workbook" and in the environment variables (flow.md).

## Card: create a script in the library (the proven path) [D]
Per script, in the order of the package; the card names the file and the name from its README row.
1. Excel for the web: open the host workbook › Automate › New Script › Create in Code Editor.
2. Replace the whole code with the content of `components/office-scripts/<name>.ts`; name the script exactly as "File in the library" without `.osts`; Save script. It is saved in OneDrive `Documents/Office Scripts/`.
3. Put it into the library of the scripts: in the script list (Automate › All scripts) select the script's name; its card offers **Move**, then choose the site and the library (`overview/script-storage`) [D]. **Save as** there makes a copy instead. The safe second way: in the browser, move `<Name>.osts` from OneDrive `Documents/Office Scripts/` to the library. The first card records which way worked.
4. Expected: `<Name>.osts` in the library; All scripts › View more scripts shows it there. Answers "All as expected", "Deviation – I describe it", "Not possible".

## Card: replace a script
1. Open it from the library: host workbook › Automate › All scripts › View more scripts › the library › the script.
2. Replace the whole code, Save script. File, name and ID stay. [O] Moving a script or creating it anew may change its ID, and the flows that use it break [O]; so replace it in place.
3. If `main`'s parameters or result changed: in each flow that runs it, remove the action and add it again (it keeps the signature it was created with [D]), export, `ppp unpack`; `ppp verify` C15 then finds the parameters.

## Upload of an .osts (open, OS-9)
`ppp osts pack <script>` writes `exchange/<Name>.osts` (format 0.3.0, `parameterInfo` from the signature of `main`). Uploaded into the library under the same name it would save steps 1 to 3. A hand-built `.osts` uploaded through Graph ran with "Run script from SharePoint library" including its parameters, and overwriting the same path kept the item ID (community, 2026-08). Here it is [O]: offer it as the second option on the card, the paste path first, until a run in the tenant has shown that the action finds the parameters of an uploaded file; then record a lesson (area office-scripts) and the result in the package. `ppp osts unpack <file.osts>` takes the code of an existing script back into the project.

## Script ID
- The action refers to the script by an ID, not by its name: `scriptId` in the code view (Peek code), with Run script `ms-officescript%3A%2F%2Fonedrive_business_itemlink%2F<item>` [O, flow exports]. It changes when the file is moved or created anew, and it differs per environment.
- For the environment variable: let the designer pick the script once, read `scriptId` in Peek code, put it into the Text variable; read it again after moving or recreating the file and in each new environment (Microsoft Q&A, 2025-09). [O] With an HTTP-started flow the plain drive item ID worked, `ms-officescript://sharepoint_itemlink/<id>` was refused (community, 2026-08). [O]
- Which ID form the action takes from an environment variable is recorded the first time it runs in the tenant. [O]

## Per environment
Each environment's site gets the library with the same scripts and the same host workbook name; the environment variables of that environment point at them (skill package, move to test). A script change goes to every environment by the same card.
