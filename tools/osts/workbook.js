// The workbook of `ppp osts run` (entwurf/OFFICE_SCRIPTS.md OS-6), loaded by runner.js into the context of the script.
// It holds values, formulas as text (not calculated), number formats, worksheets, tables and named items. Formatting
// calls are counted, not applied. Any other method throws with its name, so that a result never rests on a guess.
// Texts are written as Excel reads them: a number, TRUE or FALSE, an ISO date, and a leading = + or - (a formula),
// unless the cell has the number format @ (typings of setValues [D]; numbers and dates as in Excel [O]).
// Input and state: {name, sheets: [{name, values: [[…]] from A1, formulas: {"B2": "=…"}}], tables: [{name, sheet,
// range}], names: [{name, sheet, range}]}.
"use strict";

function __pppText(v) {
  if (typeof v === "string") return v;
  if (v === undefined) return "undefined";
  try { return JSON.stringify(v); } catch (e) { return String(v); }
}

function __pppOfficeScript() {
  const no = (name) => function () { throw new Error(`OfficeScript.${name} is not available in ppp osts run`); };
  return { saveCopyAs: no("saveCopyAs"), convertToPdf: no("convertToPdf"), downloadFile: no("downloadFile"),
    sendMail: no("sendMail"), Metadata: { getScriptName: () => "ppp osts run" } };
}

function __pppCreateWorkbook(data) {
  const MAX_ROWS = 1048576, MAX_COLS = 16384, MAX_CELLS = 5000000;
  const stats = { formatting: 0, formulasNotCalculated: 0, calculation: 0, textsConverted: 0 };
  const LOCAL = "is not available in the workbook of ppp osts run (values, formulas as text, sheets, tables and named " +
    "items; entwurf/OFFICE_SCRIPTS.md OS-6): test it in Excel";
  const IN_FLOW = "fails when a flow runs the script (no selection, no active cell)";
  const fail = (message) => { throw new Error(message); };
  const sheets = [];
  const tables = [];
  const names = [];
  let active = null, nextId = 1;

  // ---------------------------------------------------------------- addresses
  function colName(c) {
    let s = "";
    for (let n = c + 1; n > 0; n = Math.floor((n - 1) / 26)) s = String.fromCharCode(65 + ((n - 1) % 26)) + s;
    return s;
  }
  function colIndex(letters) {
    let n = 0;
    for (const ch of letters.toUpperCase()) n = n * 26 + ch.charCodeAt(0) - 64;
    return n - 1;
  }
  const quote = (name) => /^[A-Za-z_][A-Za-z0-9_.]*$/.test(name) ? name : `'${name.replace(/'/g, "''")}'`;
  const local = (r, c, rows, cols) => rows === 1 && cols === 1 ? colName(c) + (r + 1)
    : `${colName(c)}${r + 1}:${colName(c + cols - 1)}${r + rows}`;
  function one(part) {
    const m = /^([A-Za-z]{0,3})(\d{0,7})$/.exec(part);
    if (!m || (!m[1] && !m[2])) fail(`The address ${part} is not valid.`);
    return { c: m[1] ? colIndex(m[1]) : null, r: m[2] ? Number(m[2]) - 1 : null };
  }
  function parse(text, sheet) {
    let ref = String(text).trim();
    const bang = ref.lastIndexOf("!");
    if (bang >= 0) {
      let name = ref.slice(0, bang);
      if (name.startsWith("'")) name = name.slice(1, -1).replace(/''/g, "'");
      sheet = findSheet(name) || fail(`There is no worksheet ${name}.`);
      ref = ref.slice(bang + 1);
    }
    if (!sheet) fail(`The address ${text} names no worksheet.`);
    const parts = ref.replace(/\$/g, "").split(":");
    if (parts.length > 2) fail(`The address ${text} is not valid.`);
    const a = one(parts[0]), b = one(parts[1] || parts[0]);
    let [r0, r1, c0, c1] = [a.r, b.r, a.c, b.c];
    if (r0 === null || r1 === null) { r0 = 0; r1 = MAX_ROWS - 1; }
    if (c0 === null || c1 === null) { c0 = 0; c1 = MAX_COLS - 1; }
    return { sheet, r: Math.min(r0, r1), c: Math.min(c0, c1), rows: Math.abs(r1 - r0) + 1, cols: Math.abs(c1 - c0) + 1 };
  }
  const refOf = (address, sheet) => address && address.__pppRef ? address.__pppRef() : parse(address, sheet);

  // ---------------------------------------------------------------- cells
  function newSheet(name) {
    return { name, id: `{${String(nextId++).padStart(8, "0")}}`, values: [], formulas: [], formats: [], visibility: "Visible" };
  }
  function findSheet(name) {
    const key = String(name).toLowerCase();
    return sheets.find((s) => s.name.toLowerCase() === key);
  }
  function value(sh, r, c) {
    const row = sh.values[r];
    const v = row ? row[c] : undefined;
    return v === undefined || v === null ? "" : v;
  }
  function put(store, r, c, v) {
    if (v === undefined) { if (store[r]) store[r][c] = undefined; return; }
    (store[r] = store[r] || [])[c] = v;
  }
  const NUMBER = /^\s*[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?\s*$/;
  const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/;
  // what Excel makes of a text the script writes; parse false for a copy of cells, which keeps their types
  function parsed(sh, r, c, v) {
    if (typeof v !== "string" || ((sh.formats[r] || [])[c] === "@")) return v;
    if (NUMBER.test(v)) { stats.textsConverted++; return Number(v); }
    if (/^(true|false)$/i.test(v)) { stats.textsConverted++; return v.toLowerCase() === "true"; }
    const d = ISO_DATE.exec(v);
    const day = d ? new Date(Date.UTC(+d[1], +d[2] - 1, +d[3])) : null;
    if (day && day.getUTCMonth() === +d[2] - 1 && day.getUTCDate() === +d[3]) {
      stats.textsConverted++;
      if (!(sh.formats[r] || [])[c]) put(sh.formats, r, c, "yyyy-mm-dd");
      return day.getTime() / 86400000 + 25569;
    }
    return v;
  }
  function write(sh, r, c, v, parse = true) {
    if (v === null || v === undefined) return; // null leaves the cell as it is
    if (parse) v = parsed(sh, r, c, v);
    const formula = typeof v === "string" && v.length > 1 && (v.startsWith("=") || ((v.startsWith("+") || v.startsWith("-"))
      && parse && (sh.formats[r] || [])[c] !== "@"));
    if (formula) {
      if (!v.startsWith("=")) stats.textsConverted++; // a text with + or - in front, which Excel reads as a formula
      put(sh.formulas, r, c, v.startsWith("=") ? v : "=" + v); put(sh.values, r, c, ""); stats.formulasNotCalculated++;
    } else {
      if (!["string", "number", "boolean"].includes(typeof v)) fail(`The value ${__pppText(v)} is not a string, number or boolean.`);
      put(sh.values, r, c, v); put(sh.formulas, r, c, undefined);
    }
  }
  function extent(sh, withFormats) {
    let r0 = Infinity, c0 = Infinity, r1 = -1, c1 = -1;
    const scan = (store, used) => store.forEach((row, r) => row && row.forEach((v, c) => {
      if (used(v)) { r0 = Math.min(r0, r); c0 = Math.min(c0, c); r1 = Math.max(r1, r); c1 = Math.max(c1, c); }
    }));
    scan(sh.values, (v) => v !== undefined && v !== null && v !== "");
    scan(sh.formulas, (v) => !!v);
    if (withFormats) scan(sh.formats, (v) => !!v);
    return r1 < 0 ? null : { r: r0, c: c0, rows: r1 - r0 + 1, cols: c1 - c0 + 1 };
  }
  function grid(ref, cell) {
    if (ref.rows * ref.cols > MAX_CELLS) fail("The response payload size has exceeded the limit (more than 5,000,000 cells).");
    const out = [];
    for (let i = 0; i < ref.rows; i++) {
      const row = [];
      for (let j = 0; j < ref.cols; j++) row.push(cell(ref.r + i, ref.c + j));
      out.push(row);
    }
    return out;
  }
  function fits(ref, values) {
    if (!Array.isArray(values) || values.length !== ref.rows || values.some((row) => !Array.isArray(row) || row.length !== ref.cols)) {
      fail("The number of rows or columns in the input array doesn't match the size or dimensions of the range.");
    }
  }
  function text(v) {
    return typeof v === "boolean" ? (v ? "TRUE" : "FALSE") : String(v);
  }
  // move the cells of the columns c..c+cols-1 from row `from` on by n rows (n < 0 removes rows first)
  function shift(sh, from, c, cols, n) {
    for (const store of [sh.values, sh.formulas, sh.formats]) {
      const last = store.length - 1;
      if (n > 0) {
        for (let r = last; r >= from; r--) for (let j = c; j < c + cols; j++) { put(store, r + n, j, store[r] ? store[r][j] : undefined); put(store, r, j, undefined); }
      } else {
        for (let r = from; r <= last; r++) for (let j = c; j < c + cols; j++) put(store, r, j, store[r - n] ? store[r - n][j] : undefined);
      }
    }
    for (const t of tables) if (t.sheet === sh && t.r >= from && t.c >= c && t.c + t.cols <= c + cols) t.r += n;
  }

  // ---------------------------------------------------------------- API objects
  const objects = new WeakMap();
  function api(type, key, make, formatting) {
    if (key && objects.has(key)) return objects.get(key);
    const target = make();
    const proxy = new Proxy(target, {
      get(t, prop) {
        if (prop in t) return t[prop];
        if (typeof prop === "symbol" || prop === "then" || prop === "toJSON") return undefined;
        if (formatting && formatting.test(prop)) {
          if (/^get/.test(prop)) return function () { fail(`${type}.${String(prop)} ${LOCAL}`); };
          return function () { stats.formatting++; };
        }
        return function () { fail(`${type}.${String(prop)} ${LOCAL}`); };
      }
    });
    if (key) objects.set(key, proxy);
    return proxy;
  }
  const FORMAT_OBJECTS = new Set(["getFill", "getFont", "getBorders", "getRangeBorder", "getBorder", "getProtection", "getFormat"]);
  function recorder(type = "RangeFormat") {
    const self = new Proxy({}, {
      get(t, prop) {
        if (typeof prop === "symbol" || prop === "then" || prop === "toJSON") return undefined;
        if (FORMAT_OBJECTS.has(prop)) return function () { return recorder(prop.slice(3)); };
        if (/^get/.test(String(prop))) return function () { fail(`${type}.${String(prop)} ${LOCAL}`); };
        return function () { stats.formatting++; };
      }
    });
    return self;
  }
  // objects with a few calls that are safe locally; every other call stops
  const counted = () => { stats.formatting++; };
  const freezePanes = () => api("WorksheetFreezePanes", null, () => ({ freezeRows: counted, freezeColumns: counted, freezeAt: counted, unfreeze: counted }));
  const protection = () => api("WorksheetProtection", null, () => ({ protect: counted, unprotect: counted }));
  // the local workbook has no filters, so clearing them is right; reading their state is not
  const autoFilter = () => api("AutoFilter", null, () => ({ clearCriteria: () => {}, clearColumnCriteria: () => {}, remove: () => {}, reapply: () => {} }));
  const FORMATTING = /^(get|set)(Format|ColumnWidth|RowHeight|Style|PredefinedTableStyle|Show|Highlight|TabColor|Hyperlink|ConditionalFormat)|^(autofit|addConditionalFormat|clearAllConditionalFormats|merge|unmerge)/;

  function range(sh, r, c, rows, cols) {
    if (rows < 1 || cols < 1 || r < 0 || c < 0 || r + rows > MAX_ROWS || c + cols > MAX_COLS) fail("The range lies outside the worksheet.");
    const ref = { sheet: sh, r, c, rows, cols };
    const at = (i, j) => range(sh, r + i, c + j, 1, 1);
    const each = (fn) => { for (let i = 0; i < rows; i++) for (let j = 0; j < cols; j++) fn(r + i, c + j, i, j); };
    return api("Range", null, () => ({
      __pppRef: () => ref,
      getAddress: () => `${quote(sh.name)}!${local(r, c, rows, cols)}`,
      getAddressLocal: () => `${quote(sh.name)}!${local(r, c, rows, cols)}`,
      getWorksheet: () => worksheet(sh),
      getRowIndex: () => r, getColumnIndex: () => c, getRowCount: () => rows, getColumnCount: () => cols,
      getCellCount: () => rows * cols,
      getValues: () => grid(ref, (i, j) => value(sh, i, j)),
      getValue: () => value(sh, r, c),
      getTexts: () => grid(ref, (i, j) => text(value(sh, i, j))),
      getText: () => text(value(sh, r, c)),
      getFormulas: () => grid(ref, (i, j) => (sh.formulas[i] || [])[j] || value(sh, i, j)),
      getFormula: () => (sh.formulas[r] || [])[c] || value(sh, r, c),
      getNumberFormats: () => grid(ref, (i, j) => (sh.formats[i] || [])[j] || "General"),
      getNumberFormat: () => (sh.formats[r] || [])[c] || "General",
      setValues: (values) => { fits(ref, values); each((i, j, a, b) => write(sh, i, j, values[a][b])); },
      setValue: (v) => each((i, j) => write(sh, i, j, v)),
      setFormulas: (values) => { fits(ref, values); each((i, j, a, b) => write(sh, i, j, values[a][b])); },
      setFormula: (v) => each((i, j) => write(sh, i, j, v)),
      setFormulaLocal: (v) => each((i, j) => write(sh, i, j, v)),
      setNumberFormats: (values) => { fits(ref, values); each((i, j, a, b) => put(sh.formats, i, j, values[a][b])); },
      setNumberFormat: (f) => each((i, j) => put(sh.formats, i, j, f)),
      setNumberFormatLocal: (f) => each((i, j) => put(sh.formats, i, j, f)),
      getCell: (i, j) => at(i, j),
      getRow: (i) => range(sh, r + i, c, 1, cols),
      getColumn: (j) => range(sh, r, c + j, rows, 1),
      getRowsAbove: (n = 1) => range(sh, r - n, c, n, cols),
      getRowsBelow: (n = 1) => range(sh, r + rows, c, n, cols),
      getColumnsBefore: (n = 1) => range(sh, r, c - n, rows, n),
      getColumnsAfter: (n = 1) => range(sh, r, c + cols, rows, n),
      getOffsetRange: (dr, dc) => range(sh, r + dr, c + dc, rows, cols),
      getResizedRange: (dr, dc) => range(sh, r, c, rows + dr, cols + dc),
      getAbsoluteResizedRange: (nr, nc) => range(sh, r, c, nr, nc),
      getLastRow: () => range(sh, r + rows - 1, c, 1, cols),
      getLastColumn: () => range(sh, r, c + cols - 1, rows, 1),
      getLastCell: () => at(rows - 1, cols - 1),
      getEntireRow: () => range(sh, r, 0, rows, MAX_COLS),
      getEntireColumn: () => range(sh, 0, c, MAX_ROWS, cols),
      getUsedRange: (valuesOnly) => {
        const u = extent(sh, !valuesOnly);
        const hit = u && intersect(ref, u);
        return hit ? range(sh, hit.r, hit.c, hit.rows, hit.cols) : undefined;
      },
      getIntersection: (other) => {
        const o = refOf(other, sh);
        const hit = o.sheet === sh ? intersect(ref, o) : null;
        return hit ? range(sh, hit.r, hit.c, hit.rows, hit.cols) : undefined;
      },
      clear: (applyTo) => {
        const how = String(applyTo || "All").toLowerCase();
        if (how === "all" || how === "contents") each((i, j) => { put(sh.values, i, j, undefined); put(sh.formulas, i, j, undefined); });
        if (how === "all" || how === "formats") { each((i, j) => put(sh.formats, i, j, undefined)); stats.formatting++; }
      },
      copyFrom: (source, copyType) => {
        const how = String(copyType || "All").toLowerCase();
        if (how !== "all" && how !== "values" && how !== "formulas") fail(`Range.copyFrom with ${copyType} ${LOCAL}`);
        const s = refOf(source, sh);
        const vals = grid(s, (i, j) => (how !== "values" && (s.sheet.formulas[i] || [])[j]) || value(s.sheet, i, j));
        for (let i = 0; i < s.rows; i++) for (let j = 0; j < s.cols; j++) write(sh, r + i, c + j, vals[i][j], false);
      },
      getFormat: () => { stats.formatting++; return recorder(); },
      select: () => fail(`Range.select ${IN_FLOW}`),
    }), FORMATTING);
  }
  function intersect(a, b) {
    const r = Math.max(a.r, b.r), c = Math.max(a.c, b.c);
    const r1 = Math.min(a.r + a.rows, b.r + b.rows), c1 = Math.min(a.c + a.cols, b.c + b.cols);
    return r1 > r && c1 > c ? { r, c, rows: r1 - r, cols: c1 - c } : null;
  }

  function worksheet(sh) {
    return api("Worksheet", sh, () => ({
      getName: () => sh.name,
      setName: (name) => { const other = findSheet(name); if (other && other !== sh) fail("A worksheet with the same name already exists."); sh.name = name; },
      getId: () => sh.id,
      getPosition: () => sheets.indexOf(sh),
      setPosition: (p) => { sheets.splice(sheets.indexOf(sh), 1); sheets.splice(Math.max(0, Math.min(p, sheets.length)), 0, sh); },
      getVisibility: () => sh.visibility,
      setVisibility: (v) => { sh.visibility = v; },
      getRange: (address) => {
        if (address === undefined || address === "") return range(sh, 0, 0, MAX_ROWS, MAX_COLS);
        const ref = parse(address, sh);
        return range(ref.sheet, ref.r, ref.c, ref.rows, ref.cols);
      },
      getRangeByIndexes: (r, c, rows, cols) => range(sh, r, c, rows, cols),
      getCell: (r, c) => range(sh, r, c, 1, 1),
      getUsedRange: (valuesOnly) => {
        const u = extent(sh, !valuesOnly);
        return u ? range(sh, u.r, u.c, u.rows, u.cols) : undefined;
      },
      getTables: () => tables.filter((t) => t.sheet === sh).map(table),
      getTable: (key) => { const t = findTable(key); return t && t.sheet === sh ? table(t) : undefined; },
      addTable: (address, hasHeaders) => addTable(refOf(address, sh), hasHeaders),
      activate: () => { active = sh; },
      delete: () => {
        if (sheets.length === 1) fail("A workbook must contain at least one visible worksheet.");
        sheets.splice(sheets.indexOf(sh), 1);
        for (let i = tables.length - 1; i >= 0; i--) if (tables[i].sheet === sh) tables.splice(i, 1);
        if (active === sh) active = null;
      },
      copy: () => {
        let n = 2, name;
        do { name = `${sh.name} (${n++})`; } while (findSheet(name));
        const copy = newSheet(name);
        for (const k of ["values", "formulas", "formats"]) copy[k] = sh[k].map((row) => row ? row.slice() : row);
        sheets.splice(sheets.indexOf(sh) + 1, 0, copy);
        return worksheet(copy);
      },
      getFreezePanes: freezePanes, getProtection: protection, getAutoFilter: autoFilter,
    }), FORMATTING);
  }

  // ---------------------------------------------------------------- tables
  function findTable(key) {
    const k = String(key).toLowerCase();
    return tables.find((t) => t.name.toLowerCase() === k || String(t.id) === String(key));
  }
  const dataRows = (t) => t.rows - 1 - (t.totals ? 1 : 0);
  function addTable(ref, hasHeaders) {
    if (!hasHeaders) fail(`addTable(…, false) ${LOCAL}; give the range with its header row and hasHeaders true`);
    for (const t of tables) {
      if (t.sheet === ref.sheet && intersect(ref, t)) fail("A table can't overlap another table.");
    }
    const t = { name: "", id: nextId++, sheet: ref.sheet, r: ref.r, c: ref.c, rows: Math.max(ref.rows, 2), cols: ref.cols, totals: false };
    let n = 1;
    while (findTable(`Table${n}`)) n++;
    t.name = `Table${n}`;
    for (let j = 0; j < t.cols; j++) if (value(t.sheet, t.r, t.c + j) === "") write(t.sheet, t.r, t.c + j, `Column${j + 1}`);
    tables.push(t);
    return table(t);
  }
  function table(t) {
    const header = () => range(t.sheet, t.r, t.c, 1, t.cols);
    const body = () => range(t.sheet, t.r + 1, t.c, Math.max(dataRows(t), 1), t.cols);
    const columnNames = () => header().getValues()[0].map(String);
    const insert = (index, values) => {
      const count = dataRows(t);
      const at = index === undefined || index === null || index === -1 ? count : index;
      if (at < 0 || at > count) fail(`The row index ${index} is outside the table.`);
      fits({ rows: values.length, cols: t.cols }, values);
      // new rows take the number formats of the data row above them (the first one when inserting at the top)
      const model = t.r + 1 + (at > 0 ? at - 1 : 0);
      const formats = Array.from({ length: t.cols }, (_, j) => (t.sheet.formats[model] || [])[t.c + j]);
      shift(t.sheet, t.r + 1 + at, t.c, t.cols, values.length);
      t.rows += values.length;
      values.forEach((row, i) => formats.forEach((f, j) => { if (f) put(t.sheet.formats, t.r + 1 + at + i, t.c + j, f); }));
      values.forEach((row, i) => row.forEach((v, j) => write(t.sheet, t.r + 1 + at + i, t.c + j, v)));
    };
    return api("Table", t, () => ({
      getName: () => t.name,
      setName: (name) => { const other = findTable(name); if (other && other !== t) fail("A table with the same name already exists."); t.name = name; },
      getId: () => String(t.id),
      getWorksheet: () => worksheet(t.sheet),
      getRange: () => range(t.sheet, t.r, t.c, t.rows, t.cols),
      getHeaderRowRange: header,
      getRangeBetweenHeaderAndTotal: body,
      getTotalRowRange: () => t.totals ? range(t.sheet, t.r + t.rows - 1, t.c, 1, t.cols) : undefined,
      getShowTotals: () => t.totals,
      setShowTotals: (on) => { if (!!on !== t.totals) { t.totals = !!on; t.rows += on ? 1 : -1; } },
      getShowHeaders: () => true,
      getRowCount: () => dataRows(t),
      getColumns: () => columnNames().map((_, j) => column(t, j)),
      getColumnByName: (name) => { const j = columnNames().indexOf(String(name)); return j < 0 ? undefined : column(t, j); },
      getColumn: (key) => {
        const names = columnNames();
        const j = names.indexOf(String(key)) >= 0 ? names.indexOf(String(key)) : Number(key) - 1;
        return j >= 0 && j < t.cols ? column(t, j) : undefined;
      },
      getColumnById: (id) => Number(id) >= 1 && Number(id) <= t.cols ? column(t, Number(id) - 1) : undefined,
      addRow: (index, values) => insert(index, [values || new Array(t.cols).fill("")]),
      addRows: (index, values) => insert(index, values || [new Array(t.cols).fill("")]),
      deleteRowsAt: (index, count = 1) => {
        if (index < 0 || index + count > dataRows(t)) fail(`The rows ${index} to ${index + count - 1} are outside the table.`);
        shift(t.sheet, t.r + 1 + index, t.c, t.cols, -count);
        t.rows -= count;
        if (dataRows(t) < 1) t.rows += 1; // a table keeps one (empty) data row
      },
      delete: () => {
        each(t, (r, c) => { put(t.sheet.values, r, c, undefined); put(t.sheet.formulas, r, c, undefined); });
        tables.splice(tables.indexOf(t), 1);
      },
      convertToRange: () => { tables.splice(tables.indexOf(t), 1); return range(t.sheet, t.r, t.c, t.rows, t.cols); },
      getAutoFilter: autoFilter, clearFilters: () => {},
    }), FORMATTING);
  }
  function each(t, fn) { for (let i = 0; i < t.rows; i++) for (let j = 0; j < t.cols; j++) fn(t.r + i, t.c + j); }
  function column(t, j) {
    return api("TableColumn", null, () => ({
      getName: () => String(value(t.sheet, t.r, t.c + j)),
      setName: (name) => write(t.sheet, t.r, t.c + j, String(name)),
      getIndex: () => j, getId: () => j + 1,
      getRange: () => range(t.sheet, t.r, t.c + j, t.rows, 1),
      getHeaderRowRange: () => range(t.sheet, t.r, t.c + j, 1, 1),
      getRangeBetweenHeaderAndTotal: () => range(t.sheet, t.r + 1, t.c + j, Math.max(dataRows(t), 1), 1),
      getTotalRowRange: () => t.totals ? range(t.sheet, t.r + t.rows - 1, t.c + j, 1, 1) : undefined,
    }), FORMATTING);
  }

  // ---------------------------------------------------------------- named items and the workbook
  function named(n) {
    return api("NamedItem", n, () => ({
      getName: () => n.name, getType: () => "Range", getVisible: () => true, getComment: () => n.comment || "",
      getValue: () => `=${quote(n.ref.sheet.name)}!${local(n.ref.r, n.ref.c, n.ref.rows, n.ref.cols)}`,
      getRange: () => range(n.ref.sheet, n.ref.r, n.ref.c, n.ref.rows, n.ref.cols),
      delete: () => names.splice(names.indexOf(n), 1),
    }));
  }
  let calculation = "Automatic";
  const application = api("Application", null, () => ({
    getCalculationMode: () => calculation,
    setCalculationMode: (mode) => { calculation = mode; stats.calculation++; },
    calculate: () => { stats.calculation++; },
  }));

  for (const s of (data.sheets && data.sheets.length ? data.sheets : [{ name: "Sheet1" }])) {
    const sh = newSheet(s.name);
    (s.values || []).forEach((row, r) => (row || []).forEach((v, c) => { if (v !== "" && v !== null && v !== undefined) put(sh.values, r, c, v); }));
    for (const [cell, f] of Object.entries(s.formulas || {})) { const ref = parse(cell, sh); put(sh.formulas, ref.r, ref.c, f); }
    for (const [cell, f] of Object.entries(s.numberFormats || {})) { const ref = parse(cell, sh); put(sh.formats, ref.r, ref.c, f); }
    sheets.push(sh);
  }
  for (const t of data.tables || []) {
    const ref = parse(t.range, findSheet(t.sheet) || fail(`The table ${t.name} names the missing worksheet ${t.sheet}.`));
    tables.push({ name: t.name, id: nextId++, sheet: ref.sheet, r: ref.r, c: ref.c, rows: ref.rows, cols: ref.cols, totals: !!t.totals });
  }
  for (const n of data.names || []) names.push({ name: n.name, ref: parse(n.range, findSheet(n.sheet)), comment: n.comment || "" });

  return api("Workbook", null, () => ({
    getName: () => data.name || "Host.xlsx",
    getWorksheet: (name) => { const sh = findSheet(name); return sh ? worksheet(sh) : undefined; },
    getWorksheets: () => sheets.map(worksheet),
    getFirstWorksheet: () => worksheet(sheets[0]),
    getLastWorksheet: () => worksheet(sheets[sheets.length - 1]),
    getActiveWorksheet: () => worksheet(active || sheets[0]),
    addWorksheet: (name) => {
      if (name === undefined || name === null || name === "") { let n = sheets.length + 1; while (findSheet(`Sheet${n}`)) n++; name = `Sheet${n}`; }
      if (findSheet(name)) fail("A worksheet with the same name already exists.");
      const sh = newSheet(String(name));
      sheets.push(sh);
      return worksheet(sh);
    },
    getTable: (key) => { const t = findTable(key); return t ? table(t) : undefined; },
    getTables: () => tables.map(table),
    addTable: (address, hasHeaders) => addTable(refOf(address, null), hasHeaders),
    getNamedItem: (name) => { const n = names.find((x) => x.name.toLowerCase() === String(name).toLowerCase()); return n ? named(n) : undefined; },
    getNamedItems: () => names.map(named),
    addNamedItem: (name, reference, comment) => {
      const n = { name, ref: refOf(reference, null), comment };
      names.push(n);
      return named(n);
    },
    getApplication: () => application,
    getActiveCell: () => fail(`Workbook.getActiveCell ${IN_FLOW}`),
    getSelectedRange: () => fail(`Workbook.getSelectedRange ${IN_FLOW}`),
    getSelectedRanges: () => fail(`Workbook.getSelectedRanges ${IN_FLOW}`),
    refreshAllDataConnections: () => {}, refreshAllPivotTables: () => {},
    __pppState: () => ({
      name: data.name || "Host.xlsx",
      sheets: sheets.map((sh) => {
        const u = extent(sh, false);
        const values = u ? grid({ r: 0, c: 0, rows: u.r + u.rows, cols: u.c + u.cols }, (i, j) => value(sh, i, j)) : [];
        const formulas = {};
        sh.formulas.forEach((row, r) => row && row.forEach((f, c) => { if (f) formulas[colName(c) + (r + 1)] = f; }));
        return { name: sh.name, values, formulas };
      }),
      tables: tables.map((t) => ({ name: t.name, sheet: t.sheet.name, range: local(t.r, t.c, t.rows, t.cols), totals: t.totals })),
      names: names.map((n) => ({ name: n.name, sheet: n.ref.sheet.name, range: local(n.ref.r, n.ref.c, n.ref.rows, n.ref.cols) })),
      stats,
    }),
  }));
}
