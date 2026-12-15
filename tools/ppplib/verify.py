"""Checks of a solution folder before packing (successor of PPP-CHECK C1–C11, plus C12–C16).

The base is a git commit (default: the commit that brought the current solution version, see gitutil.base_commit).
Flow checks C7–C13 and C15 (Office Scripts) run on changed flows; with check_all on every flow.
"""
from __future__ import annotations

import html
import json
import re
import xml.dom.minidom
from pathlib import Path

from . import flows, osts, parts, refpaths
from .gitutil import read_blobs, rel, tracked_files, version_of
from .report import Report

FORBIDDEN = ("createObject", "padLeft")
# Every function of the workflow definition language, by the groups of "Reference guide to functions in expressions for
# workflows in Azure Logic Apps and Power Automate" (learn.microsoft.com/azure/logic-apps/expression-functions-reference,
# ms.date 2026-07-21, retrieved 2026-11-13); a name in two groups stands in the first. The server imports a flow that
# calls any other name and switches it on; the run fails (pac test 12.11.). Names are case-insensitive.
FUNCTIONS = (
    # String
    "chunk", "concat", "endsWith", "formatNumber", "guid", "indexOf", "isFloat", "isInt", "lastIndexOf", "length",
    "nthIndexOf", "replace", "slice", "split", "startsWith", "substring", "toLower", "toUpper", "trim", "trimByteOrderMark",
    # Collection
    "contains", "empty", "first", "intersection", "item", "join", "last", "reverse", "skip", "sort", "take", "union",
    # Logical comparison
    "and", "equals", "greater", "greaterOrEquals", "if", "less", "lessOrEquals", "not", "or", "strongEquals",
    # Conversion (decodeBase64 and parse deprecated, still listed)
    "array", "base64", "base64ToBinary", "base64ToJson", "base64ToString", "binary", "bool", "createArray", "dataUri",
    "dataUriToBinary", "dataUriToString", "decimal", "decodeBase64", "decodeDataUri", "decodeUriComponent", "encodeBase64",
    "encodeUriComponent", "float", "int", "json", "parse", "string", "uriComponent", "uriComponentToBinary",
    "uriComponentToString", "xml",
    # Math
    "add", "div", "max", "min", "mod", "mul", "rand", "range", "sub", "pow",
    # Date and time
    "addDays", "addHours", "addMinutes", "addSeconds", "addToTime", "convertFromUtc", "convertTimeZone", "convertToUtc",
    "dateDifference", "dayOfMonth", "dayOfWeek", "dayOfYear", "formatDateTime", "formatTimeSpan", "getFutureTime",
    "getPastTime", "parseDateTime", "startOfDay", "startOfHour", "startOfMonth", "subtractFromTime", "ticks", "utcNow",
    # Workflow
    "action", "actions", "body", "formDataMultiValues", "formDataValue", "items", "iterationIndexes", "listCallbackUrl",
    "multipartBody", "outputs", "parameters", "result", "trigger", "triggerBody", "triggerFormDataMultiValues",
    "triggerFormDataValue", "triggerMultipartBody", "triggerOutputs", "variables", "workflow",
    # URI parsing
    "uriHost", "uriPath", "uriPathAndQuery", "uriPort", "uriQuery", "uriScheme",
    # Manipulation: JSON and XML
    "addProperty", "coalesce", "decodeXmlName", "decodeXmlValue", "encodeXmlName", "encodeXmlValue", "mergeObjects",
    "removeProperty", "setProperty", "xpath",
    # Named by earlier versions of the reference, no longer listed; kept so that an older flow is not refused
    "actionBody", "actionOutputs",
)
KNOWN = {f.lower() for f in FUNCTIONS}
MAX_DEPTH = 8  # Power Automate rejects actions nested deeper than level 8, top level = 0 (PA-20261008-MAC-01)
BOOL_RX = re.compile(r"string\(\s*(or|and|not|equals|greater|greaterOrEquals|less|lessOrEquals|empty|contains|startsWith|endsWith|bool)\(")
REF_RX = re.compile(r"\b(outputs|body|actions|result|items|variables)\(\s*'([^']+)'\s*\)")
SET_VARIABLE = ("SetVariable", "AppendToArrayVariable", "AppendToStringVariable")
CHANGE_VARIABLE = SET_VARIABLE + ("IncrementVariable", "DecrementVariable")
SOLUTION_XML = "Other/Solution.xml"
EXPRESSION_LIMIT = 8_192  # characters of one template expression, without the leading @ (PA-20261118-WIN-03)


VOLATILE = re.compile(r"CanvasApps/[^/]+\.meta\.xml")
OTHER_XML = ("Other/Customizations.xml", SOLUTION_XML)
SERVICEABILITY = re.compile(rb'(\bCRMServerServiceabilityVersion=")[^"]*(")')


def stable(name: str, data: bytes) -> bytes:
    """The content of a file that counts as a change. In CanvasApps/<app>.meta.xml the server writes three values anew
    on every export and import, while the .msapp and the flows stay byte-identical (pac test 12.11., VERBUNDEN VB-9):
    the text of AppVersion, workflowName under parameterHints and parameterHintsV2, every iconUri. They are blanked
    here; everything else counts. JSON inside an element is read; if it cannot be read, the element stays as it is
    and a difference in it counts. In Other/Customizations.xml and Other/Solution.xml the attribute
    CRMServerServiceabilityVersion changes with an update of the server, not with the solution (Erprobung 13.11.: the
    only difference there between two exports and between source and target); its value is blanked (user, 13.11.)."""
    if name in OTHER_XML:
        return SERVICEABILITY.sub(rb"\1\2", data)
    if not VOLATILE.fullmatch(name):
        return data

    def blank(node) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "iconUri":
                    node[key] = ""
                elif key in ("parameterHints", "parameterHintsV2") and isinstance(value, dict) and isinstance(value.get("workflowName"), dict):
                    value["workflowName"]["value"] = ""
                blank(node[key])
        elif isinstance(node, list):
            for value in node:
                blank(value)

    def element(m: re.Match) -> bytes:
        try:
            content = json.loads(html.unescape(m.group(3).decode("utf-8")))
        except ValueError:
            return m.group(0)
        blank(content)
        return m.group(1) + json.dumps(content, sort_keys=True, ensure_ascii=False).encode("utf-8") + m.group(4)

    data = re.sub(rb"(<AppVersion>)[^<]*(</AppVersion>)", rb"\1\2", data)
    return re.sub(rb"(<(\w+)>)\s*([\[{].*?[\]}])\s*(</\2>)", element, data, flags=re.S)


def _bom(b: bytes) -> bool:
    return b[:3] == b"\xef\xbb\xbf"


def _short(text: str, n: int = 90) -> str:
    return text if len(text) <= n else text[:n] + "…"


def files_of(folder: Path) -> list[str]:
    """Files of a solution folder; hidden files such as .DS_Store are no part of the solution."""
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*")
                  if p.is_file() and not any(part.startswith(".") for part in p.relative_to(folder).parts))


def canvas_apps(folder: Path) -> list[str]:
    return sorted(p.name[:-len(".meta.xml")] for p in (folder / "CanvasApps").glob("*.meta.xml"))


def _parse(name: str, data: bytes) -> str | None:
    try:
        if name.endswith(".json"):
            json.loads(data.decode("utf-8-sig"))
        elif name.endswith(".xml"):
            xml.dom.minidom.parseString(data)
    except Exception as ex:  # noqa: BLE001 – any parse error is a finding
        return str(ex)
    return None


def _conditions(actions: dict) -> dict[str, str]:
    """Conditions (If) with their expression string; structured ones as '<structured>'."""
    found = {}
    for name, a, *_ in flows.walk(actions):
        if a.get("type") == "If":
            found[name] = a["expression"] if isinstance(a.get("expression"), str) else "<structured>"
    return found


SCHEMA_MAPS = ("properties", "patternProperties", "definitions", "$defs", "dependencies")  # name -> schema
SCHEMA_DATA = ("enum", "const", "default", "examples")  # values, no schemas


def schema_patterns(schema, found: set | None = None) -> set:
    """The keywords pattern and patternProperties in a JSON schema; a property with such a name is none."""
    found = set() if found is None else found
    if isinstance(schema, list):
        for sub in schema:
            schema_patterns(sub, found)
    elif isinstance(schema, dict):
        for key, value in schema.items():
            if key in ("pattern", "patternProperties"):
                found.add(key)
            if key in SCHEMA_MAPS:
                for sub in (value.values() if isinstance(value, dict) else []):
                    schema_patterns(sub, found)
            elif key not in SCHEMA_DATA:
                schema_patterns(value, found)
    return found


def check_flow(rep: Report, short: str, text: str, base_text: str | None, retry_none: list[str], retry_seen: set,
               scripts: dict | None = None) -> None:
    flow = json.loads(text)
    actions = flows.definition(flow).get("actions") or {}
    every = list(flows.walk(actions))
    # a connector as trigger or action: the import then refuses some schema keywords in Parse JSON (PA-20261111-WIN-01)
    connector = any(str(a.get("type")).startswith("OpenApiConnection") for a in
                    [a for _, a, *_ in every] + list((flows.definition(flow).get("triggers") or {}).values())
                    if isinstance(a, dict))

    # C7 runAfter only on siblings, unique names
    def siblings(acts: dict, path: str):
        for name, a in acts.items():
            for dep in a.get("runAfter") or {}:
                if dep not in acts:
                    rep.error(f"C7 {short} :: {name} runAfter '{dep}' is not on the same level ({path})")
            for label, sub in flows.branches(a):
                siblings(sub, f"{path}/{name}" + (f"/{label}" if label else ""))

    siblings(actions, "")
    names = [n for n, *_ in every]
    dups = sorted({n for n in names if names.count(n) > 1})
    if dups:
        rep.error(f"C7 {short} :: duplicate action names: {', '.join(dups)}")

    variables = set()
    for _, a, *_ in every:
        if a.get("type") == "InitializeVariable":
            for v in (a.get("inputs") or {}).get("variables") or []:
                variables.add(v.get("name"))
    by_name = {n: (a, loops) for n, a, _, loops, _ in every}

    for name, a, _, loops, _ in every:
        t = a.get("type")
        inputs = a.get("inputs")
        # C10 Terminate in loops, URI and filter fields made of one expression
        if t == "Terminate" and loops:
            rep.error(f"C10 {short} :: {name} (Terminate) is inside a loop (Foreach/Until); saving fails "
                      "(InvalidWorkflowRunAction). Collect errors, terminate after the loop.")
        if isinstance(inputs, dict):
            fields = [("uri", inputs["uri"])] if "uri" in inputs else []
            fields += [(k, v) for k, v in (inputs.get("parameters") or {}).items() if re.search(r"(^|/)(uri|\$filter|\$orderby)$", k)]
            for field, value in fields:
                if isinstance(value, str) and value.startswith("@") and not value.startswith("@{"):
                    msg = (f"C10 {short} :: {name} field '{field}' consists of one expression ({value[:50]}...). "
                           "Fixed text first, dynamic parts as @{...}.")
                    rep.error(msg) if field.endswith("uri") else rep.warn(msg)
        # C7 SetVariable/Append… with value, without reading itself
        if t in SET_VARIABLE:
            inputs = inputs if isinstance(inputs, dict) else {}
            vn = inputs.get("name")
            if "value" not in inputs or inputs.get("value") == "":
                rep.error(f"C7 {short} :: {name} ({t}) has an empty or missing value. The designer requires a value; "
                          "use a sentinel literal, for example.")
            else:
                value = inputs["value"] if isinstance(inputs["value"], str) else json.dumps(inputs["value"])
                if re.search(r"variables\((\\u0027|')" + re.escape(str(vn)) + r"(\\u0027|')\)", value):
                    rep.error(f"C7 {short} :: {name} ({t}) reads its own variable '{vn}' (self reference)")
        # C7 request bodies
        body = None
        if isinstance(inputs, dict):
            if "body" in inputs:
                body = inputs["body"]
            elif "parameters/body" in (inputs.get("parameters") or {}):
                body = inputs["parameters"]["parameters/body"]
        if t == "ParseJson" and connector and isinstance(inputs, dict):
            keywords = sorted(schema_patterns(inputs.get("schema")))
            if keywords:
                rep.error(f"C7 {short} :: {name} (Parse JSON) schema uses {' and '.join(keywords)}; the import of a flow with a "
                          "connector trigger or action fails on it (ActionSchemaNotSupported). Check the form of a text "
                          "with a condition after the parsing.")
        if body is not None and t != "ParseJson":
            text_body = body if isinstance(body, str) else json.dumps(body)
            if "json(" in text_body:
                rep.warn(f"C7 {short} :: {name} body contains json(...). json() is no serializer; JSON-escape text values.")
            if BOOL_RX.search(text_body):
                rep.warn(f"C7 {short} :: {name} body serializes a Boolean with string(...). True/False is no JSON; "
                         "use if(<bool>,'true','false').")

    # C8 conditions in structured form
    current_if = _conditions(actions)
    base_if = {}
    if base_text:
        try:
            base_if = _conditions(flows.definition(json.loads(base_text)).get("actions") or {})
        except (ValueError, KeyError):
            pass
    legacy = []
    for k, v in current_if.items():
        if v == "<structured>":
            continue
        if base_if.get(k) != v:
            rep.error(f"C8 {short} :: condition {k} as an expression string (cannot be shown in the designer and is lost "
                      "on editing). Use the structured form and/or/not + equals ...")
        else:
            legacy.append(k)
    if legacy:
        rep.warn(f"C8 {short} :: {len(legacy)} existing conditions as expression strings (do not edit in the designer): "
                 + ", ".join(sorted(legacy)))

    # C9 expression syntax and function names
    n_expr, bad9, unknown = 0, 0, set()
    for where, s in flows.located_strings(flows.definition(flow)):
        found, unclosed = flows.expressions(s)
        for u in unclosed:
            bad9 += 1
            rep.error(f"C9 {short} :: interpolation @{{ … }} not closed :: {_short(u)}")
        for e in found:
            n_expr += 1
            # the import passes with a warning, the flow stays off, and only saving in the designer names the limit
            # (PA-20261118-WIN-03: 9,125 characters, counted without the leading @)
            if len(e) > EXPRESSION_LIMIT:
                bad9 += 1
                if bad9 <= 10:
                    rep.error(f"C9 {short} :: {where} holds an expression of {len(e):,} characters, more than "
                              f"{EXPRESSION_LIMIT:,}; the import passes, the flow stays off and cannot be saved. Shorten "
                              f"repeated text or build parts in a Compose before it :: {_short(e)}")
            problem = flows.syntax_problem(e)
            if problem:
                bad9 += 1
                if bad9 <= 10:
                    rep.error(f"C9 {short} :: expression: {problem} :: {_short(e)}")
            for fn in flows.function_names(e):
                # the server imports an unknown function and switches the flow on; the run fails (pac test 12.11.)
                if fn.lower() in KNOWN or fn in FORBIDDEN or (where, fn.lower()) in unknown:  # FORBIDDEN: C7
                    continue
                unknown.add((where, fn.lower()))
                bad9 += 1
                if bad9 <= 10:
                    rep.error(f"C9 {short} :: {where} calls unknown function {fn}(); the import passes, the run fails "
                              f":: {_short(e)}")
            for fn, key in flows.literal_property_names(e):
                # '.', '[' and ']' fail at run time only (PA-20261026-WIN-01)
                if any(c in key for c in "[]."):
                    bad9 += 1
                    if bad9 <= 10:
                        rep.error(f"C9 {short} :: {fn}() property name '{key}' contains . [ or ]; the run fails. "
                                  "Nest the objects instead")
    for key in flows.keys(flows.definition(flow)):
        # a key is read as an expression too: '@odata.nextLink' in a schema failed the import (PA-20261024-WIN-01)
        if key.startswith("@") and not key.startswith(("@@", "@{")):
            bad9 += 1
            if bad9 <= 10:
                rep.error(f"C9 {short} :: property name {key} is read as an expression; write @{key} for a literal @")
    if bad9 > 10:
        rep.error(f"C9 {short} :: {bad9 - 10} more faulty expressions")
    rep.info(f"C9 {short} :: {n_expr} expressions checked for syntax and function names")

    # C11 references to actions, variables and loops
    bad11 = 0
    for name, a, _, loops, _ in every:
        if a.get("type") in CHANGE_VARIABLE and (a.get("inputs") or {}).get("name") not in variables:
            bad11 += 1
            rep.error(f"C11 {short} :: {name} sets unknown variable '{(a.get('inputs') or {}).get('name')}'")
        for s in flows.strings(flows.own_part(a)):
            if "@" not in s:
                continue
            for fn, arg in REF_RX.findall(s):
                if fn == "variables":
                    if arg not in variables:
                        bad11 += 1
                        rep.error(f"C11 {short} :: {name} reads unknown variable '{arg}'")
                elif fn == "items":
                    if arg not in loops:
                        bad11 += 1
                        rep.error(f"C11 {short} :: {name} uses items('{arg}') outside that loop")
                elif arg not in by_name:
                    bad11 += 1
                    rep.error(f"C11 {short} :: {name} refers to unknown action '{arg}'")
                else:
                    foreign = [lp for lp in by_name[arg][1] if lp not in loops]
                    if foreign:
                        rep.warn(f"C11 {short} :: {name} reads '{arg}' from a foreign loop ({foreign[0]})")
    if not bad11:
        rep.ok(f"C11 {short} :: references to actions, variables and loops resolved")

    # C7 functions missing in Power Automate, retry policies
    for fn in FORBIDDEN:
        n = len(re.findall(r"\b" + re.escape(fn) + r"\s*\(", text))
        if n:
            rep.error(f"C7 {short} :: function {fn}() occurs {n} times (not available)")
    n = len(re.findall(r"\bcreateArray\(\s*\)", text))
    if n:  # imports, then fails at run time (PA-20261024-WIN-02)
        rep.error(f"C7 {short} :: createArray() without arguments occurs {n} times; it fails at run time, use json('[]')")
    for rn in retry_none:
        if rn not in by_name:
            continue
        retry_seen.add(rn)
        policy = ((by_name[rn][0].get("inputs") or {}).get("retryPolicy") or {}) if isinstance(by_name[rn][0].get("inputs"), dict) else {}
        if policy.get("type") == "none":
            rep.ok(f"C7 {short} :: {rn} retryPolicy = none")
        else:
            rep.error(f"C7 {short} :: {rn} without retryPolicy none")
    rep.info(f"C7 {short} :: {len(every)} actions checked")

    # C12 nesting depth
    too_deep = [n for n, *_, lvl in every if lvl > MAX_DEPTH]
    depth = max((lvl for *_, lvl in every), default=0)
    if too_deep:
        rep.error(f"C12 {short} :: nesting deeper than level {MAX_DEPTH} (Power Automate rejects it): "
                  + ", ".join(too_deep[:8]) + (f" and {len(too_deep) - 8} more" if len(too_deep) > 8 else ""))
    else:
        rep.ok(f"C12 {short} :: nesting depth {depth}/{MAX_DEPTH}")

    # C13 reference paths
    findings, _, root_note = refpaths.check(flow)
    for f in findings[:10]:
        rep.error(f"C13 {short} :: {f}")
    if len(findings) > 10:
        rep.error(f"C13 {short} :: {len(findings) - 10} more reference path findings")
    if not findings:
        rep.ok(f"C13 {short} :: every referenced action lies on a runAfter or scope path")
    if root_note:
        rep.warn(f"C13 {short} :: {root_note}")

    run_script(rep, short, every, by_name, scripts)


# C15 the actions of Excel Online (Business) that run an Office Script (entwurf/OFFICE_SCRIPTS.md OS-7)
RUN_SCRIPT = {"RunScriptProd": "Run script", "RunScriptProdV2": "Run script from SharePoint library"}
PLACES = {"RunScriptProd": ("source", "drive", "file", "scriptId"),
          "RunScriptProdV2": ("source", "drive", "file", "scriptSource", "scriptDrive", "scriptId")}


def run_script(rep: Report, short: str, every: list, by_name: dict, scripts: dict | None) -> None:
    """Where the action takes the script and the workbook from, whether its parameters fit a script of
    components/office-scripts/, and whether it runs once per item of a loop."""
    for name, a, _, loops, _ in every:
        inputs = a.get("inputs") if isinstance(a.get("inputs"), dict) else {}
        host = inputs.get("host") or {}
        op = host.get("operationId")
        if str(host.get("apiId", "")).split("/")[-1] != "shared_excelonlinebusiness" or op not in RUN_SCRIPT:
            continue
        p = inputs.get("parameters") or {}
        label = f"C15 {short} :: {name} ({RUN_SCRIPT[op]})"
        if op == "RunScriptProd":
            rep.warn(f"{label} takes the script from the OneDrive of the connection's account; its scriptId breaks in another "
                     "environment or account. Use Run script from SharePoint library with the script in a library whose "
                     "site, library and script ID are environment variables (skill office-scripts).")
        fixed = [k for k in PLACES[op] if isinstance(p.get(k), str) and p[k] and not p[k].lstrip().startswith("@")
                 and "@{" not in p[k]]
        if fixed:
            rep.warn(f"{label}: fixed {', '.join(fixed)}; environment variables (Text) for them keep a move of site, library "
                     "or account free of changes to the flow (skill office-scripts, references/flow.md)")
        foreach = [loop for loop in loops if (by_name.get(loop, ({},))[0] or {}).get("type") == "Foreach"]
        if foreach:
            rep.warn(f"{label} runs once per item of {foreach[-1]}: Run script allows 3 calls per 10 s and 1,600 per day "
                     "and user. Pass the whole array to one call (Switch to input entire array); split only by size.")
        # an object parameter may stand as ScriptParameters/<name>/<property>: the parameter is the first part
        given = {k.split("/")[1] for k in p if k.startswith("ScriptParameters/")}
        if "ScriptParameters" in p and not given:
            rep.info(f"{label}: the parameters go as one object (ScriptParameters); their names are not checked")
        elif scripts is None:
            rep.info(f"{label}: no components/office-scripts/ to compare its parameters with")
        else:
            fits = osts.matching(scripts, given)
            if fits:
                rep.ok(f"{label}: parameters fit {', '.join(fits)}")
            else:
                rep.error(f"{label}: the parameters {', '.join(sorted(given)) or '(none)'} fit no script in "
                          "components/office-scripts/ (" + "; ".join(f"{n}: {', '.join(x for x, _ in ps) or 'none'}"
                                                             for n, ps in list(scripts.items())[:4])
                          + "). After main's parameters changed, remove the action and add it again: it keeps the "
                          "signature it was created with.")


def verify(root: Path, folder: Path, base: str, *, allowed: list[str] | None = None, retry_none: list[str] | None = None,
           check_all: bool = False, with_apps: bool = False, version_required: bool = True) -> Report:
    """version_required: False for ppp verify during the build; there ppp pack has not raised the version yet."""
    allowed = allowed or []
    retry_none = retry_none or []
    rep = Report(f"ppp verify | {rel(root, folder)} | base {base[:10]}")
    prefix = rel(root, folder) + "/"
    base_files = tracked_files(root, base, folder)
    base_data = read_blobs(root, base, [prefix + f for f in base_files])
    base_data = {k[len(prefix):]: v for k, v in base_data.items()}
    current = files_of(folder)
    data = {f: (folder / f).read_bytes() for f in current}

    # C1 file set; what ppp add writes passes here and C16 checks it (stage 2, user 15.12.)
    missing = [f for f in base_files if f not in data]
    extra = [f for f in current if f not in base_data]
    added = parts.added_parts(extra)
    foreign = [f for f in extra if f not in added]
    if not missing and not foreign:
        rep.ok(f"C1 files: {len(current)} as in the base" + (f", {len(added)} of them new parts (ppp add)" if added else ""))
    else:
        rep.error("C1 files differ from the base. Missing: " + (", ".join(missing) or "-") + " | Added: "
                  + (", ".join(foreign) or "-") + ". New components come from ppp add (variable, reference, flow) or "
                  "from the tenant via export.")
    if added:
        rep.info("C1 new parts (ppp add): " + ", ".join(added))

    # C2/C3 parse
    bad = 0
    for f in current:
        problem = _parse(f, data[f])
        if problem:
            bad += 1
            rep.error(f"{'C2 JSON' if f.endswith('.json') else 'C3 XML'} not parsable: {f} :: {problem}")
    if not bad:
        rep.ok("C2/C3 all JSON and XML files parsable")

    # C4 changed files; the values the server rewrites in an app's metadata are no change (stable)
    changed = [f for f in current if f in base_data and stable(f, data[f]) != stable(f, base_data[f])]
    rep.info(f"C4 changed files ({len(changed)}): " + (", ".join(changed) or "-"))
    volatile = [f for f in current if f in base_data and data[f] != base_data[f] and f not in changed]
    if volatile:
        rep.info("C4 not counted, only values the server rewrites differ (AppVersion, workflowName hints, iconUri, "
                 "CRMServerServiceabilityVersion): "
                 + ", ".join(volatile))
    if allowed:
        # C4 names files relative to the solution; a bare file name released nothing (SOL-20261025-WIN-01)
        released = set()
        for a in allowed:
            hits = [f for f in changed if f == a or f.endswith("/" + a.strip("/"))]
            if len(hits) == 1:
                released.add(hits[0])
            elif hits or not any(f == a or f.endswith("/" + a.strip("/")) for f in current):
                rep.warn(f"C4 --allowed {a} matches " + (f"{len(hits)} changed files: " + ", ".join(hits) if hits else "no changed file")
                         + "; give the path as C4 names it")
        not_allowed = [f for f in changed if f != SOLUTION_XML and f not in released]
        if not_allowed:
            rep.error("C4 changes not released: " + ", ".join(not_allowed))
        else:
            rep.ok("C4 only released files changed, the rest is byte-identical")

    # C5 version
    vb, vc = version_of(base_data.get(SOLUTION_XML, b"")), version_of(data.get(SOLUTION_XML, b""))
    try:
        if tuple(map(int, vc.split("."))) > tuple(map(int, vb.split("."))):
            rep.ok(f"C5 version {vb} -> {vc}")
        elif version_required:
            rep.error(f"C5 version not increased ({vb} -> {vc})")
        else:
            rep.info(f"C5 version not increased yet ({vb} -> {vc}); ppp pack --version <next> sets it")
    except (AttributeError, ValueError):
        rep.error(f"C5 version not readable (base {vb}, current {vc})")

    # C6 BOM and line endings of changed files
    for f in changed:
        bc, br = data[f], base_data[f]
        if f.startswith("Workflows/") and f.endswith(".json") and _bom(bc):
            rep.error(f"C6 BOM in workflow JSON: {f}")
        elif _bom(bc) != _bom(br):
            rep.warn(f"C6 BOM state changed ({_bom(br)} -> {_bom(bc)}): {f}")
        crc, lfc = bc.count(b"\r\n"), len(re.findall(rb"(?<!\r)\n", bc))
        crr, lfr = br.count(b"\r\n"), len(re.findall(rb"(?<!\r)\n", br))
        if crc and lfc:
            rep.warn(f"C6 mixed line endings (CRLF {crc} / LF {lfc}): {f}")
        elif (crr and not crc and lfc) or (lfr and not crr and crc):
            rep.warn(f"C6 line ending style changed: {f}")

    # C7–C13 flows
    flow_files = [f for f in current if f.startswith("Workflows/") and f.endswith(".json")]
    targets = flow_files if check_all else [f for f in flow_files if f in changed or f in extra]
    retry_seen: set = set()
    scripts = osts.scripts(root) if (root / osts.FOLDER).is_dir() else None
    for f in targets:
        short = f.split("/")[-1]
        try:
            text = data[f].decode("utf-8-sig")
            json.loads(text)
        except ValueError:
            continue  # reported by C2
        base_text = base_data[f].decode("utf-8-sig") if f in base_data else None
        check_flow(rep, short, text, base_text, retry_none, retry_seen, scripts)
    for rn in retry_none:
        if rn not in retry_seen:
            rep.warn(f"C7 RetryNone action not found in the checked flows: {rn}")

    # C16 new parts and connector steps from a template (user 15.12.)
    parts.check(rep, root, folder, data, base_data, added, changed)

    # C14 apps stay outside the package (A-7, Ü-10)
    apps = canvas_apps(folder)
    if apps and not with_apps:
        rep.error("C14 the solution contains apps: " + ", ".join(apps) + ". A package excludes apps (A-7): remove them "
                  "from the solution in the tenant, export again, then pack. Only a move to test or production packs apps (--with-apps).")
    elif apps:
        rep.info("C14 apps packed on purpose: " + ", ".join(apps))
    else:
        rep.ok("C14 no apps in the solution")
    return rep
