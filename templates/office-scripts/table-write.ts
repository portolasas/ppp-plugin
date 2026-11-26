// {{title}} – Office Script, write rows into a table in one call (ppp osts new --pattern table-write;
// skill ppp-office-scripts). Instead of "Add a row into a table" per item: the flow passes the whole array
// ("Switch to input entire array") and the script writes it with addRows. More than about 10,000 cells per call:
// split the array in the flow (Do until with a start index), each call stays under 120 s and 5 MB.

interface Row {
  key: string;
  amount: number;
}

interface Result {
  status: "ok" | "error";
  message: string;
  written: number;
}

/**
 * {{title}}
 * @param tableName name of the table in the workbook
 * @param rows the rows to write
 */
function main(workbook: ExcelScript.Workbook, tableName: string, rows: Row[]): Result {
  const table = workbook.getTable(tableName);
  if (!table) {
    return { status: "error", message: `no table ${tableName}`, written: 0 };
  }
  if (table.getColumns().length !== 2) {
    return { status: "error", message: `table ${tableName} must have the two columns Key and Amount`, written: 0 };
  }
  const values: (string | number | boolean)[][] = rows.map((r) => [r.key, r.amount]);
  if (values.length > 0) {
    table.addRows(-1, values);
  }
  return { status: "ok", message: "", written: values.length };
}
