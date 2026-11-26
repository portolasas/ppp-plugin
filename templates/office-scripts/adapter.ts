// {{title}} – Office Script, import adapter (ppp osts new --pattern adapter; skill ppp-office-scripts)
// The flow passes a file as base64 ("Get file content", then $content) and writes the rows it returns.
// Before the parser: inspect real files of the source and write down here what they showed (format, version, encoding,
// structure). Support exactly that; refuse anything else with status "error" and the reason, never read half a file.

interface Row {
  key: string;
  text: string;
}

interface Result {
  status: "ok" | "error";
  message: string;
  file: string;
  sizeBytes: number;
  rows: Row[];
}

/**
 * {{title}}
 * @param contentBase64 file content as base64
 * @param fileName name of the file, for the log of the flow
 */
function main(workbook: ExcelScript.Workbook, contentBase64: string, fileName: string): Result {
  const result: Result = { status: "error", message: "", file: fileName || "", sizeBytes: 0, rows: [] };
  try {
    const bytes = decodeBase64(contentBase64 || "");
    result.sizeBytes = bytes.length;
    const problem = refusal(bytes);
    if (problem) {
      result.message = problem;
      return result;
    }
    result.rows = readRows(bytes);
    result.status = "ok";
  } catch (e) {
    result.status = "error";
    result.message = e instanceof Error ? e.message : String(e);
  }
  return result;
}

/** Why the file is not one of the observed format, or "" when it is. */
function refusal(bytes: string): string {
  if (bytes.length === 0) {
    return "empty file";
  }
  // <what the real files showed, e.g. the first bytes, a producer, a version; anything else is refused>
  return "";
}

/** The rows of the file; one function per rule of the reference, in the same order. */
function readRows(bytes: string): Row[] {
  const rows: Row[] = [];
  const lines = bytes.split(/\r?\n/);
  lines.forEach((line, index) => {
    if (line.trim()) {
      rows.push({ key: String(index + 1), text: line.trim() });
    }
  });
  return rows;
}

/** base64 to a binary string with one character per byte (0–255); Office Scripts have no atob. */
function decodeBase64(b64: string): string {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  const values: number[] = [];
  for (let i = 0; i < 256; i++) {
    values.push(-1);
  }
  for (let i = 0; i < alphabet.length; i++) {
    values[alphabet.charCodeAt(i)] = i;
  }
  values["-".charCodeAt(0)] = 62;
  values["_".charCodeAt(0)] = 63;
  const parts: string[] = [];
  let buffer: number[] = [];
  let bits = 0;
  let count = 0;
  for (let i = 0; i < b64.length; i++) {
    const c = b64.charCodeAt(i);
    if (c === 61) {
      break; // "=" ends the data
    }
    const v = c < 256 ? values[c] : -1;
    if (v < 0) {
      if (c === 32 || c === 10 || c === 13 || c === 9) {
        continue;
      }
      throw new Error("the file is not base64 (character " + c + " at " + i + ")");
    }
    bits = (bits << 6) | v;
    count += 6;
    if (count >= 8) {
      count -= 8;
      buffer.push((bits >> count) & 0xff);
      if (buffer.length >= 8192) {
        parts.push(String.fromCharCode(...buffer));
        buffer = [];
      }
    }
  }
  if (buffer.length > 0) {
    parts.push(String.fromCharCode(...buffer));
  }
  return parts.join("");
}
