// {{title}} – Office Script, read a table as JSON (ppp osts new --pattern table-read; skill ppp-office-scripts)
// Instead of "List rows present in a table" (256 rows per page, few filters): one call returns every row, filtered
// and shaped here. Values come from getValues() in one read: numbers stay numbers, dates are serial numbers.

interface Row {
  key: string;
  amount: number;
}

interface Result {
  status: "ok" | "error";
  message: string;
  rows: Row[];
}

/**
 * {{title}}
 * @param tableName name of the table in the workbook
 */
function main(workbook: ExcelScript.Workbook, tableName: string): Result {
  const table = workbook.getTable(tableName);
  if (!table) {
    return { status: "error", message: `no table ${tableName}`, rows: [] };
  }
  const values = table.getRangeBetweenHeaderAndTotal().getValues();
  const header = table.getHeaderRowRange().getValues()[0].map((h) => String(h));
  const key = header.indexOf("Key");
  const amount = header.indexOf("Amount");
  if (key < 0 || amount < 0) {
    return { status: "error", message: `table ${tableName} lacks the columns Key and Amount`, rows: [] };
  }
  const rows: Row[] = [];
  values.forEach((v) => {
    if (String(v[key]) !== "") {
      rows.push({ key: String(v[key]), amount: Number(v[amount]) });
    }
  });
  return { status: "ok", message: "", rows };
}
