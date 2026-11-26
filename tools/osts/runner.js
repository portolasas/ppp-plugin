// ppp osts: check, signature and local run of an Office Script (entwurf/OFFICE_SCRIPTS.md OS-2, OS-3, OS-6, OS-9).
// Started by ppplib/osts.py with the Node of VS Code (ELECTRON_RUN_AS_NODE=1) or node:
//   node runner.js <request.json> <response.json>
// request: {mode: "check" | "signature" | "run", typescript, typings: [d.ts], script,
//           params: {name: value}, workbook: {...} | null, timeoutMs}
// response: {findings: [{level, rule, line, col, message}], signature, run: {...}}
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const [requestPath, responsePath] = process.argv.slice(2);
const request = JSON.parse(fs.readFileSync(requestPath, "utf8"));
const ts = require(request.typescript);
const SCRIPT = path.resolve(request.script);
const TYPINGS = request.typings.map((p) => path.resolve(p));
const text = fs.readFileSync(SCRIPT, "utf8").replace(/^\uFEFF/, "");

// ------------------------------------------------------------------ type check
const files = new Map(); // source files of the typings and libraries, shared by the programs
// The errors follow the code editor of Excel (TypeScript 4.0.3): strict, but without null checks (community 2024: the
// editor has none; the typings return T | undefined where a sheet or table may be missing) and with catch (e) as any.
// A second program with null checks gives warnings, a third with the library of ES2018 too.
function makeProgram(lib, nullChecks) {
  const options = {
    strict: true, strictNullChecks: nullChecks, useUnknownInCatchVariables: false, noImplicitAny: true,
    noImplicitReturns: true, noEmit: true, types: [], target: ts.ScriptTarget.ES2020, lib: [lib]
  };
  const host = ts.createCompilerHost(options);
  const read = host.getSourceFile;
  host.getSourceFile = (name, version, onError) => {
    if (path.resolve(name) === SCRIPT) return ts.createSourceFile(name, text, version, true);
    const key = name + "|" + JSON.stringify(version);
    if (!files.has(key)) files.set(key, read(name, version, onError));
    return files.get(key);
  };
  return ts.createProgram([SCRIPT, ...TYPINGS], options, host);
}

class Recursive extends Error {} // a type that contains itself, reported once (schemaOnce)
const findings = [];
function add(level, rule, node, message, source) {
  let line = 0, col = 0;
  if (node && source) {
    const pos = source.getLineAndCharacterOfPosition(node.getStart ? node.getStart(source) : node);
    line = pos.line + 1; col = pos.character + 1;
  }
  findings.push({ level, rule, line, col, message });
}

// globals a flow does not have; TypeScript would only say "Cannot find name"
const MAY_BE_MISSING = new Set(["TextEncoder", "TextDecoder", "crypto"]);
const NOT_IN_FLOW = {
  fetch: "a flow has no fetch (\"Runtime error: fetch is not defined\"), and a script in a SharePoint library has no network calls at all: let the flow call HTTP and pass the answer as a parameter",
  XMLHttpRequest: "no network calls in Office Scripts run by a flow",
  setTimeout: "no timers in a script run by a flow", setInterval: "no timers in a script run by a flow",
  atob: "no atob in Office Scripts: decode base64 by hand (ppp osts new --pattern adapter has a decoder)",
  btoa: "no btoa in Office Scripts: encode base64 by hand",
  TextEncoder: "TextEncoder may be missing in a flow (\"TextEncoder is not defined\"): encode by hand",
  TextDecoder: "TextDecoder may be missing in a flow: decode by hand",
  crypto: "crypto may be missing in a flow (\"crypto is not defined\")",
  document: "no DOM in Office Scripts", window: "no DOM in Office Scripts", localStorage: "no storage in Office Scripts",
  sessionStorage: "no storage in Office Scripts", require: "Office Scripts have no modules or libraries",
};

const program = makeProgram("lib.es2020.d.ts", false);
const checker = program.getTypeChecker();
const source = program.getSourceFile(SCRIPT);
const seen = new Set();
for (const d of ts.getPreEmitDiagnostics(program)) {
  const message = ts.flattenDiagnosticMessageText(d.messageText, " ");
  const name = (message.match(/^Cannot find name '([^']+)'/) || [])[1];
  if (d.file && path.resolve(d.file.fileName) !== SCRIPT) {
    findings.push({ level: "ERROR", rule: "typings", line: 0, col: 0, message: `${path.basename(d.file.fileName)}: ${message}` });
    continue;
  }
  if (name && NOT_IN_FLOW[name]) {
    // documented as "may not be available" in a flow: a warning; the others are missing for sure
    add(MAY_BE_MISSING.has(name) ? "WARNING" : "ERROR", "flow", d.start, `${name}: ${NOT_IN_FLOW[name]}`, d.file);
  } else if (d.code === 2365 && /^Operator '(<|>|<=|>=)'/.test(message) && comparesCellValues(d.start)) {
    // TypeScript 5.0 made a relation on a union an error; 4.0.3 in Excel accepts it (Microsoft's samples compare
    // getValues() with a number this way)
    add("WARNING", "compare", d.start, `${message.replace(/\.$/, "")}: Excel accepts it (TypeScript 4.0.3); a cell with text compares as text, convert with Number(…)`, d.file);
  } else {
    add("ERROR", "type", d.start, `${message} (TS${d.code})`, d.file);
  }
  seen.add(`${d.start}|${d.code}`);
}
// a relation at this place whose one side is a union holding text and numbers, as getValues() gives them
function comparesCellValues(start) {
  const mixed = (type) => !!(type.flags & ts.TypeFlags.Union) && type.types.some((t) => t.flags & ts.TypeFlags.StringLike)
    && type.types.some((t) => t.flags & ts.TypeFlags.NumberLike);
  let found = false;
  const visit = (node) => {
    if (found || start < node.getStart(source) || start >= node.getEnd()) return;
    if (ts.isBinaryExpression(node) && [ts.SyntaxKind.LessThanToken, ts.SyntaxKind.GreaterThanToken,
      ts.SyntaxKind.LessThanEqualsToken, ts.SyntaxKind.GreaterThanEqualsToken].includes(node.operatorToken.kind)
      && (mixed(checker.getTypeAtLocation(node.left)) || mixed(checker.getTypeAtLocation(node.right)))) {
      found = true;
      return;
    }
    node.forEachChild(visit);
  };
  visit(source);
  return found;
}
function extra(lib, nullChecks, rule, explain) {
  const first = new Map(); // one warning per message, at its first place, with the number of the others
  for (const d of ts.getPreEmitDiagnostics(makeProgram(lib, nullChecks))) {
    if (!d.file || path.resolve(d.file.fileName) !== SCRIPT || seen.has(`${d.start}|${d.code}`)) continue;
    seen.add(`${d.start}|${d.code}`);
    const message = ts.flattenDiagnosticMessageText(d.messageText, " ").replace(/\.$/, "");
    if (first.has(message)) first.get(message).more++;
    else first.set(message, { d, more: 0 });
  }
  for (const [message, { d, more }] of first) {
    add("WARNING", rule, d.start, explain(message) + (more ? ` (${more} more places)` : ""), d.file);
  }
}
if (!findings.some((f) => f.rule === "type")) {
  extra("lib.es2020.d.ts", true, "null", (m) => `${m}: when it is missing in the workbook the script stops with an error; check it with if (…) and return a status`);
  // the editor of Excel types like ES2018 (community, 2023): methods of ES2019 and ES2020 are a warning
  extra("lib.es2018.d.ts", false, "es2018", (m) => `newer than ES2018 (${m}); the code editor of Excel may mark it, the runtime runs it`);
}

// ------------------------------------------------------------------ rules of Office Scripts
// the API: ExcelScript and OfficeScript, not console from globals.d.ts
const apiFiles = new Set(TYPINGS.filter((p) => path.basename(p) !== "globals.d.ts"));
function declaredIn(symbol, test) {
  if (symbol && symbol.flags & ts.SymbolFlags.Alias) symbol = checker.getAliasedSymbol(symbol);
  return !!(symbol && symbol.declarations && symbol.declarations.some((d) => test(path.resolve(d.getSourceFile().fileName))));
}
const isApi = (symbol) => declaredIn(symbol, (f) => apiFiles.has(f));
const isApiType = (type) => type.flags & ts.TypeFlags.Union ? type.types.some(isApiType) : isApi(type.symbol || type.aliasSymbol);
const isOwn = (symbol) => declaredIn(symbol, (f) => f === SCRIPT);
function calleeSymbol(call) {
  const e = call.expression;
  return checker.getSymbolAtLocation(ts.isPropertyAccessExpression(e) ? e.name : e);
}
const isApiCall = (node) => ts.isCallExpression(node) && isApi(calleeSymbol(node));
function methodName(call) {
  const e = call.expression;
  return ts.isPropertyAccessExpression(e) ? e.name.text : ts.isIdentifier(e) ? e.text : "";
}
const isConsoleCall = (node) => ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression)
  && ts.isIdentifier(node.expression.expression) && node.expression.expression.text === "console";
function modifiers(node) {
  return (ts.canHaveModifiers && ts.canHaveModifiers(node) ? ts.getModifiers(node) : node.modifiers) || [];
}
function isLoop(node) {
  return ts.isForStatement(node) || ts.isForOfStatement(node) || ts.isForInStatement(node) || ts.isWhileStatement(node)
    || ts.isDoStatement(node);
}
const ARRAY_METHODS = new Set(["every", "some", "forEach", "map", "filter", "reduce", "reduceRight", "find", "findIndex",
  "sort", "flatMap", "findLast", "findLastIndex"]);
function isArrayType(type) {
  const t = checker.getApparentType(type);
  const name = t.symbol && t.symbol.name;
  return name === "Array" || name === "ReadonlyArray" || (checker.isTupleType ? checker.isTupleType(t) : false);
}
const RESERVED = new Set(["Excel", "ExcelScript", "console"]);
const FAILS_IN_FLOW = new Set(["getActiveCell", "getSelectedRange", "getSelectedRanges", "getActiveChart", "getActiveSlicer"]);
const NO_EFFECT_IN_FLOW = new Set(["refreshAllDataConnections", "refreshAllPivotTables"]);
const NEWER = []; // [check, feature, version]
NEWER.push([(n) => ts.isSatisfiesExpression && ts.isSatisfiesExpression(n), "satisfies", "4.9"]);
NEWER.push([(n) => ts.isTemplateLiteralTypeNode && ts.isTemplateLiteralTypeNode(n), "template literal type", "4.1"]);
NEWER.push([(n) => ts.isMappedTypeNode(n) && !!n.nameType, "key remapping with as in a mapped type", "4.1"]);
NEWER.push([(n) => ts.isClassStaticBlockDeclaration && ts.isClassStaticBlockDeclaration(n), "static block", "4.4"]);
NEWER.push([(n) => modifiers(n).some((m) => m.kind === ts.SyntaxKind.OverrideKeyword), "override", "4.3"]);
NEWER.push([(n) => modifiers(n).some((m) => m.kind === ts.SyntaxKind.AccessorKeyword), "accessor", "4.9"]);
NEWER.push([(n) => ts.isTypeParameterDeclaration(n) && modifiers(n).some((m) => m.kind === ts.SyntaxKind.ConstKeyword), "const type parameter", "5.0"]);
NEWER.push([(n) => ts.isTypeParameterDeclaration(n) && modifiers(n).some((m) => m.kind === ts.SyntaxKind.InKeyword || m.kind === ts.SyntaxKind.OutKeyword), "variance annotation in/out", "4.7"]);
// Using is its own bit (AwaitUsing = Const | Using), so const alone never matches
NEWER.push([(n) => ts.isVariableDeclarationList(n) && !!ts.NodeFlags.Using && !!(n.flags & ts.NodeFlags.Using), "using declaration", "5.2"]);
NEWER.push([(n) => ts.isBinaryExpression(n) && n.operatorToken.kind === ts.SyntaxKind.InKeyword && ts.isPrivateIdentifier(n.left), "#field in object", "4.5"]);

const loopApi = new Map(); // loop node -> [read calls]
function rules(node, ctx) {
  for (const [check, feature, version] of NEWER) {
    if (check(node)) add("ERROR", "ts40", node, `${feature} is TypeScript ${version}; Office Scripts compile with TypeScript 4.0.3`, source);
  }
  if (node.kind === ts.SyntaxKind.AnyKeyword) add("ERROR", "any", node, "Explicit Any is not allowed: name the type (for cell values string | number | boolean)", source);
  if (ts.isVariableDeclaration(node) && !node.type && !node.initializer && !ts.isForInStatement(node.parent.parent)
      && !ts.isForOfStatement(node.parent.parent) && !ts.isCatchClause(node.parent)) {
    add("ERROR", "any", node, `${node.name.getText(source)} has neither type nor value: implicit any is not allowed (let x: string;)`, source);
  }
  if (ts.isImportDeclaration(node) || ts.isImportEqualsDeclaration(node) || ts.isExportDeclaration(node) || ts.isExportAssignment(node)
      || modifiers(node).some((m) => m.kind === ts.SyntaxKind.ExportKeyword)
      || (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword)) {
    add("ERROR", "module", node, "Office Scripts have no modules or libraries: one file, no import or export", source);
  }
  if (ts.isCallExpression(node) || ts.isNewExpression(node)) {
    const e = node.expression;
    if (ts.isIdentifier(e) && (e.text === "eval" || e.text === "Function")) {
      add("ERROR", "eval", node, `${e.text} is not supported in Office Scripts`, source);
    }
  }
  const declared = (ts.isVariableDeclaration(node) || ts.isFunctionDeclaration(node) || ts.isClassDeclaration(node)
    || ts.isInterfaceDeclaration(node) || ts.isEnumDeclaration(node) || ts.isParameter(node) || ts.isTypeAliasDeclaration(node))
    && node.name && ts.isIdentifier(node.name) ? node.name.text : null;
  if (declared && RESERVED.has(declared)) add("ERROR", "reserved", node.name, `${declared} is a reserved name in Office Scripts`, source);
  if (ts.isHeritageClause(node)) {
    for (const t of node.types) {
      if (isApi(checker.getSymbolAtLocation(t.expression))) {
        add("ERROR", "extends", t, `${t.getText(source)}: script classes and interfaces cannot extend or implement ExcelScript types`, source);
      }
    }
  }
  if (ts.isUnionTypeNode(node)) {
    const members = node.types.filter(ts.isTypeReferenceNode).map((t) => checker.getSymbolAtLocation(t.typeName));
    if (members.some(isApi) && members.some(isOwn)) {
      add("ERROR", "union", node, "a union of an ExcelScript type with a type of the script is not supported", source);
    }
  }
  if (ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression) && ARRAY_METHODS.has(methodName(node))
      && isArrayType(checker.getTypeAtLocation(node.expression.expression))) {
    for (const arg of node.arguments) {
      if (!ts.isArrowFunction(arg) && checker.getTypeAtLocation(arg).getCallSignatures().length) {
        add("ERROR", "callback", arg, `${methodName(node)}: only arrow functions may be passed to Array methods ((a, b) => …)`, source);
      }
    }
    if (methodName(node) === "sort") ctx = { ...ctx, sort: true };
  }
  if (isApiCall(node) || isConsoleCall(node)) {
    const what = isConsoleCall(node) ? "console" : `the API call ${methodName(node)}`;
    if (ctx.generator && !isConsoleCall(node)) add("ERROR", "generator", node, `${what} inside a generator function is not supported`, source);
    if (ctx.sort && !isConsoleCall(node)) add("ERROR", "sort", node, `${what} inside a sort callback is not supported`, source);
    if (ctx.ctor) add("ERROR", "constructor", node, `${what} inside a constructor is not supported ("failed to load")`, source);
  }
  if (isApiCall(node)) {
    const name = methodName(node);
    if (FAILS_IN_FLOW.has(name) || (name === "select" && ts.isPropertyAccessExpression(node.expression))
        || (name === "activate" && /Chart/.test(checker.typeToString(checker.getTypeAtLocation(node.expression.expression))))) {
      add("ERROR", "flow", node, `${name} fails when a flow runs the script (no selection, no active cell): name sheets and ranges`, source);
    } else if (name === "getActiveWorksheet") {
      add("WARNING", "flow", node, "getActiveWorksheet gives the first sheet in a flow unless activate() ran: getWorksheet(\"<name>\")", source);
    } else if (NO_EFFECT_IN_FLOW.has(name) || (name === "refresh" && /PivotTable/.test(checker.typeToString(checker.getTypeAtLocation(node.expression.expression))))) {
      add("WARNING", "flow", node, `${name} does nothing when a flow runs the script`, source);
    }
    // a read gives data, not another API object; inside a loop every read is a round trip
    const result = checker.getTypeAtLocation(node);
    if (ctx.loop && !isApiType(result) && !(result.flags & ts.TypeFlags.Void)) {
      if (!loopApi.has(ctx.loop)) loopApi.set(ctx.loop, []);
      loopApi.get(ctx.loop).push(name);
    }
  }
  if (isConsoleCall(node) && ctx.loop) add("WARNING", "performance", node, "console.log inside a loop forces a sync each time", source);
  if (ts.isTryStatement(node) && (ctx.loop || containsLoopWithApi(node.tryBlock))) {
    add("WARNING", "performance", node, "try/catch in or around a loop with API calls slows the script: check objects with if (x) instead", source);
  }
  let inner = ctx;
  if ((ts.isFunctionDeclaration(node) || ts.isFunctionExpression(node) || ts.isMethodDeclaration(node)) && node.asteriskToken) inner = { ...inner, generator: true };
  if (ts.isConstructorDeclaration(node)) inner = { ...inner, ctor: true };
  if (isLoop(node)) inner = { ...inner, loop: node };
  if (ts.isCallExpression(node) && ARRAY_METHODS.has(methodName(node)) && methodName(node) !== "sort"
      && ts.isPropertyAccessExpression(node.expression) && isArrayType(checker.getTypeAtLocation(node.expression.expression))) {
    node.expression.forEachChild((c) => rules(c, ctx));
    for (const arg of node.arguments) rules(arg, { ...inner, loop: node });
    return;
  }
  if (ctx.sort && ts.isCallExpression(node) && methodName(node) === "sort") {
    // the sort callback itself: its arguments carry the flag, the receiver does not
    node.expression.forEachChild((c) => rules(c, { ...ctx, sort: false }));
    for (const arg of node.arguments) rules(arg, inner);
    return;
  }
  node.forEachChild((c) => rules(c, inner));
}
function containsLoopWithApi(block) {
  let found = false;
  const visit = (n, inLoop) => {
    if (found) return;
    const loop = inLoop || isLoop(n);
    if (loop && isApiCall(n)) { found = true; return; }
    n.forEachChild((c) => visit(c, loop));
  };
  visit(block, false);
  return found;
}
rules(source, {});
for (const [loop, reads] of loopApi) {
  const names = [...new Set(reads)];
  add("WARNING", "performance", loop, `reads inside a loop (${names.slice(0, 4).join(", ")}): each is a round trip to Excel; read once with getValues() before the loop`, source);
}

// ------------------------------------------------------------------ main and its signature for Power Automate
const main = source.statements.find((s) => ts.isFunctionDeclaration(s) && s.name && s.name.text === "main");
let signature = null;
if (!main) {
  add("ERROR", "main", 0, "no function main(workbook: ExcelScript.Workbook, …) at the top level", source);
} else {
  const first = main.parameters[0];
  if (!first || !first.type || first.type.getText(source).replace(/\s/g, "") !== "ExcelScript.Workbook") {
    add("ERROR", "main", first || main, "the first parameter of main must be workbook: ExcelScript.Workbook", source);
  }
  signature = describeMain(main);
}

function docOf(node) {
  const symbol = node.name && checker.getSymbolAtLocation(node.name);
  return symbol ? ts.displayPartsToString(symbol.getDocumentationComment(checker)) : "";
}
function paramDoc(param) {
  const tags = ts.getJSDocParameterTags(param);
  const comment = tags.length ? tags[0].comment : "";
  return typeof comment === "string" ? comment : (comment ? comment.map((c) => c.text).join("") : "");
}
function literalValue(expr) {
  if (!expr) return undefined;
  if (ts.isStringLiteral(expr) || ts.isNoSubstitutionTemplateLiteral(expr)) return expr.text;
  if (ts.isNumericLiteral(expr)) return Number(expr.text);
  if (ts.isPrefixUnaryExpression(expr) && expr.operator === ts.SyntaxKind.MinusToken && ts.isNumericLiteral(expr.operand)) return -Number(expr.operand.text);
  if (expr.kind === ts.SyntaxKind.TrueKeyword) return true;
  if (expr.kind === ts.SyntaxKind.FalseKeyword) return false;
  return undefined;
}

// JSON schema of a type as Power Automate needs it; problems go to the findings at the given node
function schemaOf(type, node, where, depth, path) {
  const problem = (why) => { add("ERROR", "signature", node, `${where}: ${why}; Power Automate takes string, number, boolean, unknown, object, arrays of them, unions of literals of one type and interfaces of the script`, source); return {}; };
  path = path || [];
  if (path.includes(type)) { throw new Recursive(`${where}: the type ${checker.typeToString(type)} contains itself; Power Automate needs a finite schema (flatten the tree into a list with a parent key)`); }
  if (depth > 12) return problem("nested too deeply");
  path = path.concat([type]);
  const f = type.flags;
  if (f & ts.TypeFlags.Any) return problem("any");
  if (f & ts.TypeFlags.Unknown) return {};
  if (f & (ts.TypeFlags.String | ts.TypeFlags.StringLiteral)) return f & ts.TypeFlags.StringLiteral ? { type: "string", enum: [type.value] } : { type: "string" };
  if (f & (ts.TypeFlags.Number | ts.TypeFlags.NumberLiteral)) return f & ts.TypeFlags.NumberLiteral ? { type: "number", enum: [type.value] } : { type: "number" };
  if (f & (ts.TypeFlags.Boolean | ts.TypeFlags.BooleanLiteral)) return { type: "boolean" };
  if (f & ts.TypeFlags.NonPrimitive) return { type: "object" };
  if (f & ts.TypeFlags.Union) {
    const parts = type.types.filter((t) => !(t.flags & (ts.TypeFlags.Undefined | ts.TypeFlags.Null)));
    if (parts.length && parts.every((t) => t.flags & ts.TypeFlags.BooleanLiteral)) return { type: "boolean" };
    if (parts.length === 1) return schemaOf(parts[0], node, where, depth + 1, path);
    if (parts.every((t) => t.flags & ts.TypeFlags.StringLiteral)) return { type: "string", enum: parts.map((t) => t.value) };
    if (parts.every((t) => t.flags & ts.TypeFlags.NumberLiteral)) return { type: "number", enum: parts.map((t) => t.value) };
    return problem(`the union ${checker.typeToString(type)}`);
  }
  if (f & (ts.TypeFlags.Void | ts.TypeFlags.Undefined | ts.TypeFlags.Null | ts.TypeFlags.Never)) return problem(checker.typeToString(type));
  if (f & ts.TypeFlags.Object) {
    const symbol = type.symbol || type.aliasSymbol;
    if (isApi(symbol)) return problem(`the ExcelScript type ${checker.typeToString(type)}`);
    if (checker.isTupleType && checker.isTupleType(type)) return problem(`the tuple ${checker.typeToString(type)}`);
    if (isArrayType(type)) {
      const args = checker.getTypeArguments(type);
      return { type: "array", items: args.length ? schemaOf(args[0], node, where, depth + 1, path) : {} };
    }
    if (symbol && symbol.name === "Date" && !isOwn(symbol)) return problem("Date (pass an ISO text and convert in the script)");
    if (type.getCallSignatures().length) return problem("a function");
    if ((checker.getIndexInfosOfType ? checker.getIndexInfosOfType(type) : []).length) return problem(`the index signature in ${checker.typeToString(type)}`);
    if (symbol && !isOwn(symbol) && !(symbol.flags & ts.SymbolFlags.TypeLiteral) && !(symbol.flags & ts.SymbolFlags.ObjectLiteral)) {
      return problem(`the library type ${checker.typeToString(type)}`);
    }
    const properties = {};
    for (const p of checker.getPropertiesOfType(type)) {
      const decl = p.valueDeclaration || (p.declarations || [])[0];
      if (decl && (ts.isMethodSignature(decl) || ts.isMethodDeclaration(decl))) return problem(`the method ${p.name}`);
      properties[p.name] = schemaOf(checker.getTypeOfSymbolAtLocation(p, decl || node), node, `${where}.${p.name}`, depth + 1, path);
    }
    return { type: "object", properties };
  }
  return problem(checker.typeToString(type));
}

function schemaOnce(type, node, where) {
  try {
    return schemaOf(type, node, where, 0);
  } catch (ex) {
    if (!(ex instanceof Recursive)) throw ex;
    add("ERROR", "signature", node, ex.message, source);
    return {};
  }
}

function describeMain(fn) {
  const sig = checker.getSignatureFromDeclaration(fn);
  let returns = sig ? checker.getReturnTypeOfSignature(sig) : null;
  const isAsync = modifiers(fn).some((m) => m.kind === ts.SyntaxKind.AsyncKeyword);
  if (returns && isAsync) {
    const awaited = checker.getAwaitedType ? checker.getAwaitedType(returns) : null;
    returns = awaited || (checker.getTypeArguments(returns)[0]);
  }
  const params = fn.parameters.slice(1).map((p) => {
    const name = p.name.getText(source);
    const type = checker.getTypeAtLocation(p);
    const entry = {
      name, type: p.type ? p.type.getText(source) : checker.typeToString(type),
      required: !p.questionToken && !p.initializer, comment: paramDoc(p),
      schema: schemaOnce(type, p, `parameter ${name}`)
    };
    const value = literalValue(p.initializer);
    if (value !== undefined) entry.default = value;
    else if (p.initializer) add("WARNING", "signature", p, `parameter ${name}: a default that is not a literal does not reach Power Automate`, source);
    return entry;
  });
  const none = !returns || returns.flags & (ts.TypeFlags.Void | ts.TypeFlags.Undefined);
  return {
    async: isAsync, comment: docOf(fn), params,
    returnType: fn.type ? fn.type.getText(source) : (returns ? checker.typeToString(returns) : "void"),
    returns: none ? null : schemaOnce(returns, fn.type || fn.name, "the return value of main")
  };
}

// ------------------------------------------------------------------ local run
function run() {
  const errors = findings.filter((f) => f.level === "ERROR");
  if (errors.length && !request.noCheck) return { ran: false, why: "the check found errors" };
  if (!signature) return { ran: false, why: "no main" };
  const given = request.params || {};
  const unknown = Object.keys(given).filter((k) => !signature.params.some((p) => p.name === k));
  const missing = signature.params.filter((p) => p.required && !(p.name in given)).map((p) => p.name);
  if (unknown.length || missing.length) {
    return { ran: false, why: (missing.length ? `missing parameters: ${missing.join(", ")}` : "")
      + (missing.length && unknown.length ? "; " : "") + (unknown.length ? `main has no parameters ${unknown.join(", ")}` : "") };
  }
  const emitted = ts.transpileModule(text, {
    fileName: path.basename(SCRIPT), compilerOptions: { target: ts.ScriptTarget.ES2020, sourceMap: true, removeComments: false }
  });
  const lines = lineMap(JSON.parse(emitted.sourceMapText).mappings);
  const logs = [];
  const enums = excelEnums();
  const context = vm.createContext({
    __pppLog: (msg) => logs.push(`[${new Date().toISOString()}] ${msg}`),
    __pppEnums: enums, __pppData: JSON.stringify(request.workbook || {}),
    // a flow passes text to a parameter of type string, also when it looks like a number ("00123", "true")
    __pppParams: JSON.stringify({ names: signature.params.map((p) => p.name), values: Object.fromEntries(Object.entries(given).map(([k, v]) => {
      const p = signature.params.find((x) => x.name === k);
      return [k, p && p.schema.type === "string" && (typeof v === "number" || typeof v === "boolean") ? String(v) : v];
    })) })
  });
  const filename = "script.js"; // fixed: the stack names it, whatever characters the script's name holds
  vm.runInContext(fs.readFileSync(path.join(__dirname, "workbook.js"), "utf8"), context, { filename: "workbook.js" });
  vm.runInContext(`"use strict";
    var console = { log: function () { __pppLog(Array.prototype.map.call(arguments, __pppText).join(" ")); } };
    var ExcelScript = __pppEnums;
    var OfficeScript = __pppOfficeScript();
    var __pppWorkbook = __pppCreateWorkbook(JSON.parse(__pppData));
    var __pppGiven = JSON.parse(__pppParams);
    // a parameter the flow leaves empty arrives as undefined, so that its default applies
    var __pppArgs = __pppGiven.names.map(function (n) { return n in __pppGiven.values ? __pppGiven.values[n] : undefined; });`, context);
  const started = process.hrtime.bigint();
  let value, error = null;
  try {
    vm.runInContext(emitted.outputText + "\n;var __pppMain = main;", context, { filename, timeout: request.timeoutMs || 300000 });
    value = vm.runInContext("__pppMain.apply(null, [__pppWorkbook].concat(__pppArgs))", context, { timeout: request.timeoutMs || 300000 });
  } catch (ex) {
    error = ex;
  }
  return finish(value, error, started, logs, context, lines, filename);
}

async function finishAsync(promise, started, logs, context, lines, filename) {
  try {
    return finish(await promise, null, started, logs, context, lines, filename, true);
  } catch (ex) {
    return finish(undefined, ex, started, logs, context, lines, filename, true);
  }
}

function finish(value, error, started, logs, context, lines, filename, settled) {
  if (!settled && !error && value && typeof value.then === "function") return finishAsync(value, started, logs, context, lines, filename);
  const durationMs = Number(process.hrtime.bigint() - started) / 1e6;
  const out = { ran: true, durationMs: Math.round(durationMs * 10) / 10, logs };
  if (error) {
    const stack = String(error && error.stack || error);
    const at = stack.match(new RegExp(filename.replace(/\./g, "\\.") + ":(\\d+)"));
    const line = at ? lines[Number(at[1]) - 1] : undefined;
    const message = error && error.message ? error.message : String(error);
    out.error = { message, line: line === undefined ? null : line + 1, timeout: /Script execution timed out/.test(message) };
  } else {
    context.__pppValue = value;
    const json = vm.runInContext("__pppValue === undefined ? null : JSON.stringify(__pppValue)", context);
    out.result = json === null ? null : JSON.parse(json);
    out.resultBytes = json === null ? 0 : Buffer.byteLength(json, "utf8");
  }
  out.workbook = JSON.parse(vm.runInContext("JSON.stringify(__pppWorkbook.__pppState())", context));
  return out;
}

// ExcelScript enums as objects at run time, read from the typings. Most members have no value there; Office Scripts
// wrap Office.js, whose enum values are texts, so such a member gets its name with a capital ("down" -> "Down") [O].
function excelEnums() {
  const result = {};
  for (const file of TYPINGS) {
    const sf = ts.createSourceFile(file, fs.readFileSync(file, "utf8"), ts.ScriptTarget.ES2020, false);
    sf.forEachChild((ns) => {
      if (!ts.isModuleDeclaration(ns) || ns.name.text !== "ExcelScript" || !ns.body) return;
      ns.body.forEachChild((e) => {
        if (!ts.isEnumDeclaration(e)) return;
        const members = {};
        for (const m of e.members) {
          const name = m.name.getText(sf);
          members[name] = m.initializer ? literalValue(m.initializer) : name.charAt(0).toUpperCase() + name.slice(1);
        }
        result[e.name.text] = members;
      });
    });
  }
  return result;
}

// generated line (0-based) -> original line (0-based), from the "mappings" of a source map
function lineMap(mappings) {
  const out = [];
  const B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  let sourceLine = 0;
  mappings.split(";").forEach((group, generated) => {
    let first;
    for (const segment of group.split(",")) {
      if (!segment) continue;
      const values = [];
      let shift = 0, value = 0;
      for (const ch of segment) {
        const digit = B64.indexOf(ch);
        value += (digit & 31) << shift;
        if (digit & 32) { shift += 5; continue; }
        values.push(value & 1 ? -(value >> 1) : value >> 1);
        shift = 0; value = 0;
      }
      if (values.length >= 3) {
        sourceLine += values[2];
        if (first === undefined) first = sourceLine;
      }
    }
    out[generated] = first;
  });
  return out;
}

(async () => {
  const response = { findings, signature };
  if (request.mode === "run") response.run = await run();
  fs.writeFileSync(responsePath, JSON.stringify(response), "utf8");
})().catch((ex) => {
  fs.writeFileSync(responsePath, JSON.stringify({ fatal: String(ex && ex.stack || ex) }), "utf8");
  process.exitCode = 3;
});
