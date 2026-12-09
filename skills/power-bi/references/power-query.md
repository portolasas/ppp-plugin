# Power Query: sources and shapes

## SharePoint
- `SharePoint.Tables(<site>, [Implementation = "2.0", ViewMode = "All"])` is faster and returns fewer columns [D]. Filter early (status, valid pointer joins), remove unused columns, expand JSON columns with `Json.Document`.
- SharePoint Online needs no gateway; the sign-in is the dataset owner's OAuth. Plan the switch to a technical account together with the flows. [D]
- A date-only column holds midnight of the site's time zone in UTC: convert to Europe/Berlin before taking the day ([time.md](time.md); skill sharepoint, lists).

## Excel and CSV files
- Select a worksheet by name and kind: `Source{[Item = "<Sheet>", Kind = "Sheet"]}[Data]`; Desktop rejected another selector [B] (PBI-20261201-WIN-02).
- An export that reports a wrong used range (the dimension `A1` over many rows): `Excel.Workbook(<binary>, [DelayTypes = true, InferSheetDimensions = true])` [B] (PBI-20261201-WIN-03).
- Name the columns a query keeps: `Table.SelectColumns` after promoting the headers, `Csv.Document(<binary>, [Columns = <n>])` for CSV, and a type step that names its columns. The type step Desktop adds by itself lists the columns the file had that day, so a new or missing column in the next export breaks the refresh at a step nobody chose. [D]
- Repeated or translated headers: map them through verified aliases and check the expected position of each against evidence (its neighbour, a known value), never by order alone; on a mismatch stop with `error "<what was expected where>"` [B] (PBI-20261201-WIN-03, PBI-20261201-WIN-10). An export depends on the language of the exporting user: other column names, other date formats.
- Identify the metric before pairing rows: resolve the columns, select the metric, then join or compare, and count duplicate and unmatched keys on both sides; a shared row label made one kind of record look like a duplicate of another [B] (PBI-20261201-WIN-10).
- CSV from a German Windows export: `Csv.Document(<binary>, [Encoding = 1252])` and types with the culture `"de-DE"` (`Table.TransformColumnTypes(<table>, <types>, "de-DE")`) [B].
- A file on a local path, a network share or a synced folder needs a gateway for a scheduled refresh in the Service; a file in SharePoint or OneDrive for work read through its URL does not [D].

## Queries that are not tables
- A query with **Enable load** off is an expression in `expressions.tmdl`, not a table, and is not imported. A table hidden in the report is still imported and refreshed [B] (PBI-20261201-WIN-04).
- `Table.Buffer` once where several paths of one evaluation read the same small rows (a reader that scans a sheet for its header positions and then imports it) cut a refresh from about two minutes to under one with the same values [B, once, timed by the user] (PBI-20261201-WIN-09). Not for large or foldable sources: a buffer costs memory, stops folding and is not shared between queries [D]. Time the refresh before and after and compare the values.
