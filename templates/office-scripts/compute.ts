// {{title}} – Office Script, a calculation the flow cannot do well (ppp osts new --pattern compute;
// skill ppp-office-scripts): regular expressions, sorting and grouping objects, working days. It does not touch the
// workbook; the flow passes a fixed, empty host workbook. Dates in and out as ISO texts (yyyy-mm-dd), in UTC.

interface Item {
  group: string;
  amount: number;
}

interface Total {
  group: string;
  amount: number;
  count: number;
}

interface Result {
  status: "ok" | "error";
  message: string;
  totals: Total[];
}

/**
 * {{title}}
 * @param items the items to group
 * @param pattern regular expression a group must match, e.g. ^[A-Z]{2}-
 */
function main(workbook: ExcelScript.Workbook, items: Item[], pattern: string = ".*"): Result {
  let match: RegExp;
  try {
    match = new RegExp(pattern);
  } catch (e) {
    return { status: "error", message: `invalid pattern ${pattern}`, totals: [] };
  }
  const totals: Total[] = [];
  items.filter((i) => match.test(i.group)).forEach((i) => {
    const found = totals.find((t) => t.group === i.group);
    if (found) {
      found.amount += i.amount;
      found.count += 1;
    } else {
      totals.push({ group: i.group, amount: i.amount, count: 1 });
    }
  });
  totals.sort((a, b) => a.group < b.group ? -1 : a.group > b.group ? 1 : 0);
  return { status: "ok", message: "", totals };
}
