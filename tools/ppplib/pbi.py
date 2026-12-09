"""Power BI as PBIP (PLUGIN PL-22): list the semantic model (TMDL or model.bim) and the report (PBIR or PBIR-Legacy)
compactly, show one object with its text, what it uses and what uses it, and check both before the user opens them in
Power BI Desktop. Standard library only; reads no row data (rows embedded in the model show as their length).

Findings: M1 indent, M2 unquoted name, M3 relationship column, M4 time function, M5 error queries, M6 name of a DAX
variable, M7 comma before in; R1 JSON, R2 BOM, R3 $schema, R4 name, R5 pageBinding, R6 filter name, R7 field reference
(also in formatting), R8 page order, R9 legacy format, R10 no custom theme, R11 Deneb visuals, R12 group or
interaction that is not on the page, R13 pages of one report on a light and on a dark background, R14 the box of a
visual against its page, R15 text against its background, R16 visual.query against its schema; G1 data files and git;
P1 path length.

The check is static (0.34.7): names, structure and bindings. Desktop still loads the model, evaluates M and DAX and
draws the visuals; M6, M7 and R16 catch three errors that only Desktop had reported (colleague 1.12. and 8.12.).
"""
from __future__ import annotations

import difflib
import json
import os
import re
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

from . import gitutil, surface
from .project import ToolError
from .report import Report

NAME = re.compile(r"^[\w-]+$")
DENEB = "deneb"   # visualType of the AppSource visual Deneb begins with it (deneb7E15AEF80B9E4D4F8E12924291ECE89A)
# visuals the base themes of Desktop draw without a box (CY23SU11: background show false)
BOXLESS = {"group", "basicShape", "shape", "image", "actionButton", "pageNavigator", "bookmarkNavigator"}
AUTO_DATE = re.compile(r"^(LocalDateTable_|DateTableTemplate_)", re.I)
SOURCES = re.compile(r"\b(SharePoint\.\w+|Sql\.Databases?|Excel\.Workbook|Excel\.CurrentWorkbook|Csv\.Document|"
                     r"Json\.Document|Xml\.Tables|Web\.Contents|OData\.Feed|File\.Contents|Folder\.Files|Folder\.Contents|"
                     r"Odbc\.\w+|OleDb\.\w+|AnalysisServices\.\w+|PowerPlatform\.Dataflows|PowerBI\.Dataflows|"
                     r"Dataverse\.\w+|CommonDataService\.\w+|Lakehouse\.\w+|AzureStorage\.\w+|Salesforce\.\w+|"
                     r"Table\.FromRows)\b")
M_TIME = re.compile(r"\b(?:DateTime|DateTimeZone)\.(?:Fixed)?LocalNow\b|\bDateTimeZone\.ToLocal\b")
DAX_TIME = re.compile(r"(?<![\w.])(?:NOW|TODAY)\s*\(", re.I)
DECL = re.compile(r"^([A-Za-z]+)\b ?(.*)$")
DEPTH = {"table": 0, "relationship": 0, "expression": 0, "role": 0, "perspective": 0, "culture": 0, "model": 0,
         "function": 0, "column": 1, "measure": 1, "partition": 1, "hierarchy": 1, "calculationGroup": 1,
         "level": 2, "calculationItem": 2}
NAMED = {"table", "column", "measure", "partition", "hierarchy", "level", "expression", "calculationItem", "role",
         "perspective", "function"}
DATA_FILES = ("cache.abf", "localSettings.json")
# "View errors" after a refresh adds a query 'Errors in <table>' in a query group of its own, and the next save
# writes both into the model: three clicks left three copies (PBI-20261110-MAC-01). German and English Desktop.
ERROR_GROUP = re.compile(r"^queryGroup(:?)\s+'?((?:Abfragefehler|Query Errors)\b[^']*)", re.I)
TIME_HINT = "returns UTC-based values in the service; convert explicitly (skill power-bi, references/time.md)"
# M6: a DAX variable takes a-z, A-Z, 0-9 and _, no digit first, no delimiters, no table name and no reserved word
# (learn.microsoft.com/dax/var-dax). Microsoft publishes no list of the words: NAME failed in Desktop ("incorrect
# syntax for Name", colleague 8.12.), VAR and RETURN break the grammar. The others are reserved in Analysis Services
# (MDX) or keywords of DAX queries, not confirmed for variables: a warning only.
VAR_DECL = re.compile(r"\bVAR\s+([^\s=]+)\s*=", re.I)
VAR_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
VAR_ERROR = {"NAME", "VAR", "RETURN"}
VAR_WARN = {"DEFINE", "EVALUATE", "ORDER", "BY", "START", "AT", "MEASURE", "TABLE", "COLUMN", "IN", "NOT", "TRUE",
            "FALSE", "VALUE", "COUNT", "SUM", "LEVEL", "CELL", "TYPE", "INDEX"}
M_COMMA_IN = re.compile(r",\s*\bin\b")   # M is case-sensitive: the keyword is in, never DAX IN
# TMDL lines that start an expression: the object (or property) and the language of its text
DAX_OBJECTS = {"measure", "column", "calculationItem", "function", "tablePermission"}
# ppp pbi show: the objects it finds by name and the properties it prints
SHOWN = {"table", "column", "measure", "partition", "expression", "calculationItem", "function", "hierarchy"}
PROPS = ("dataType", "formatString", "displayFolder", "isHidden", "sortByColumn", "summarizeBy", "sourceColumn",
         "dataCategory", "mode")
EXPR_PROP = re.compile(r"^(source|formatStringDefinition|detailRowsDefinition)\s*=\s*(.*)$")
# R16: what visual.query holds (schema visualConfiguration 2.8.0) and where keys written into queryState belong
QUERY_KEYS = {"queryState", "sortDefinition", "options", "isDrillDisabled"}
HOME = {"visualContainerObjects": "visual", "objects": "visual", "sortDefinition": "visual.query",
        "options": "visual.query", "isDrillDisabled": "visual.query"}


@dataclass
class Obj:
    """An object of the model for ppp pbi show: its place, its DAX or M text and the properties it declares."""
    kind: str          # table, column, measure, partition, expression, calculationItem, function, hierarchy
    table: str         # owning table; '' for an object of the model
    name: str
    where: str         # file:line in TMDL, a place in model.bim or reportExtensions.json
    lang: str = ""     # "M" or "DAX" when text is set
    text: str = ""
    props: dict = field(default_factory=dict)


@dataclass
class Table:
    name: str
    where: str
    columns: dict = field(default_factory=dict)      # casefold -> name
    calculated: list = field(default_factory=list)
    measures: dict = field(default_factory=dict)
    hierarchies: dict = field(default_factory=dict)  # casefold -> (name, {casefold level})
    kind: str = ""
    sources: set = field(default_factory=set)


@dataclass
class Model:
    path: Path
    fmt: str = "TMDL"
    tables: dict = field(default_factory=dict)       # casefold -> Table
    relationships: list = field(default_factory=list)
    expressions: list = field(default_factory=list)  # (name, sources)
    texts: list = field(default_factory=list)        # (where, text) for the time rule, without auto date tables
    error_queries: list = field(default_factory=list)  # (where, query group) per query that "View errors" left
    exprs: list = field(default_factory=list)        # ("M" | "DAX", file or place, first line or None, text)
    objects: list = field(default_factory=list)      # Obj, in file order
    findings: list = field(default_factory=list)     # (level, message)


@dataclass
class Visual:
    name: str
    type: str
    title: str
    refs: list
    where: str
    fmt: list = field(default_factory=list)          # references in objects and visualContainerObjects (formatting)


@dataclass
class Page:
    name: str
    display: str
    hidden: bool
    visuals: list
    filters: list
    where: str = ""


@dataclass
class ReportDef:
    path: Path
    fmt: str = "PBIR"
    model_path: Path | None = None
    connection: str = ""
    pages: list = field(default_factory=list)
    filters: list = field(default_factory=list)
    bookmarks: list = field(default_factory=list)    # (name, refs, where)
    extension: dict = field(default_factory=dict)    # casefold entity -> {casefold measure}
    measures: list = field(default_factory=list)     # Obj of the report-level measures
    findings: list = field(default_factory=list)
    theme: str | None = None                         # name of the custom theme, '' for none; None: report.json not read
    backgrounds: list = field(default_factory=list)  # (page display name, colour the page shows)


# ------------------------------------------------------------------ helpers
def tmdl_name(rest: str) -> tuple[str, str]:
    """Name at the start of rest ('quoted' with '' for a quote, or bare) and the remainder."""
    rest = rest.lstrip()
    if rest.startswith("'"):
        out, i = [], 1
        while i < len(rest):
            if rest[i] == "'":
                if rest[i + 1:i + 2] == "'":
                    out.append("'")
                    i += 2
                    continue
                return "".join(out), rest[i + 1:].lstrip()
            out.append(rest[i])
            i += 1
        return "".join(out), ""
    m = re.match(r"[^\s=:.']+", rest)
    return (m.group(0), rest[m.end():].lstrip()) if m else ("", rest)


def qualified(value: str) -> tuple[str, str]:
    table, rest = tmdl_name(value)
    if not rest.startswith("."):
        return table, ""
    return table, tmdl_name(rest[1:])[0]


def _json(path: Path, where: str, findings: list):
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        findings.append(("ERROR", f"R2 {where}: UTF-8 with BOM; save without BOM"))
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as ex:
        findings.append(("ERROR", f"R1 {where}: not valid JSON ({ex})"))
        return None


def _entity(expr, aliases: dict) -> str | None:
    if isinstance(expr, dict) and isinstance(expr.get("SourceRef"), dict):
        ref = expr["SourceRef"]
        return ref.get("Entity") or aliases.get(ref.get("Source"))
    return None


def refs(obj, aliases: dict | None = None, out: list | None = None) -> list:
    """Field references (kind, entity, property, level) in a PBIR or legacy query, filter or bookmark."""
    out = [] if out is None else out
    aliases = aliases or {}
    if isinstance(obj, dict):
        frm = obj.get("From")
        if isinstance(frm, list):
            aliases = {**aliases, **{f.get("Name"): f.get("Entity") for f in frm if isinstance(f, dict) and f.get("Entity")}}
        for kind in ("Column", "Measure"):
            node = obj.get(kind)
            if isinstance(node, dict) and "Property" in node:
                ent = _entity(node.get("Expression"), aliases)
                if ent:
                    out.append((kind.lower(), ent, node["Property"], None))
        node = obj.get("HierarchyLevel")
        if isinstance(node, dict):
            h = (node.get("Expression") or {}).get("Hierarchy")
            if isinstance(h, dict):
                src = h.get("Expression") or {}
                variation = src.get("PropertyVariationSource") if isinstance(src, dict) else None
                if isinstance(variation, dict):  # auto date hierarchy on a date column
                    ent = _entity(variation.get("Expression"), aliases)
                    if ent and variation.get("Property"):
                        out.append(("column", ent, variation["Property"], None))
                else:
                    ent = _entity(src, aliases)
                    if ent:
                        out.append(("hierarchy", ent, h.get("Hierarchy") or "", node.get("Level") or ""))
        for v in obj.values():
            refs(v, aliases, out)
    elif isinstance(obj, list):
        for v in obj:
            refs(v, aliases, out)
    return out


def _unique(items: list) -> list:
    seen, out = set(), []
    for r in items:
        key = tuple(x.casefold() if isinstance(x, str) else x for x in r)
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def show(ref) -> str:
    kind, ent, prop, level = ref
    return f"{ent}.{prop}.{level}" if kind == "hierarchy" else f"{ent}.{prop}"


def _title(objects) -> str:
    try:
        value = objects["title"][0]["properties"]["text"]["expr"]["Literal"]["Value"]
        return value.strip("'")
    except (KeyError, IndexError, TypeError):
        return ""


def _loads(value):
    if isinstance(value, str) and value.strip()[:1] in "{[":
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return None
    return value


# ------------------------------------------------------------------ model
def read_model(path: Path) -> Model:
    model = Model(path)
    definition = path / "definition"
    if definition.is_dir():
        for f in sorted(definition.rglob("*.tmdl")):
            _tmdl(model, f, f.relative_to(path.parent).as_posix())
    elif (path / "model.bim").is_file():
        model.fmt = "TMSL"
        _bim(model, path / "model.bim", (path / "model.bim").relative_to(path.parent).as_posix())
    else:
        model.fmt = "?"
        model.findings.append(("ERROR", f"M0 {path.name}: neither definition/*.tmdl nor model.bim"))
    return model


def _tmdl(model: Model, f: Path, rel: str) -> None:
    table = obj = None  # depth-0 table, the depth-1/2 object properties belong to
    top = ""            # keyword of the current depth-0 object
    auto = fence = False
    expr = None         # the expression being read: [language, first line, depth of its line, lines]
    part = ""           # kind of the current partition: m, calculated, …
    cur, cur_depth, doc = None, 0, []  # the object properties belong to (ppp pbi show), its depth, /// lines before it
    for no, raw in enumerate(f.read_text(encoding="utf-8-sig").splitlines(), 1):
        where = f"{rel}:{no}"
        tabs = len(raw) - len(raw.lstrip("\t"))
        if expr is not None:  # a multi-line expression stands two levels below its object or property
            if fence or not raw.strip() or tabs > expr[2] + 1:
                expr[3].append(raw)
            else:
                _close(model, expr, rel)
                expr = None
        if expr is None and not fence and not auto:
            expr = _opening(raw.strip(), tabs, top, part, no)
            prop = EXPR_PROP.match(raw.strip())
            if expr is not None and prop and cur is not None:
                expr.append((cur, prop.group(1)))
        d = DECL.match(raw.strip())
        if d and d.group(1) == "partition":
            part = tmdl_name(d.group(2))[1].lstrip("=").strip().casefold()
        if fence:
            if raw.strip().endswith("```"):
                fence = False
            if not auto:
                model.texts.append((where, raw))
            if top == "table" and table is not None and obj == "partition":
                table.sources.update(SOURCES.findall(raw))
            continue
        text = raw.strip()
        if text.startswith("///"):
            doc.append(text[3:].strip())
            continue
        if not text:
            continue
        lead = raw[:len(raw) - len(raw.lstrip(" \t"))]
        depth = len(lead) - len(lead.lstrip("\t"))  # spaces after the tabs belong to M or DAX text
        if lead.startswith(" "):
            model.findings.append(("ERROR", f"M1 {where}: indented with spaces; TMDL indents with tabs"))
        if text.count("```") == 1:
            fence = True
        if not auto:
            model.texts.append((where, raw))
        m = ERROR_GROUP.match(text)
        if m and m.group(1):  # the property of the query; the declaration of the group has no colon
            model.error_queries.append((where, m.group(2).strip()))
        m = DECL.match(text)
        kw = m.group(1) if m else ""
        if m and DEPTH.get(kw) == depth and (depth == 0 or top == "table"):
            name, rest = tmdl_name(m.group(2))
            if kw in NAMED and rest and not rest.startswith("="):
                model.findings.append(("ERROR", f"M2 {where}: {kw} name with spaces or special characters needs single "
                                                f"quotes: {kw} '{name} {rest.split('=')[0].strip()}'"))
            if depth == 0:
                top, table, obj = kw, None, None
                auto = False
                if kw == "table":
                    table = model.tables.setdefault(name.casefold(), Table(name, where))
                    auto = bool(AUTO_DATE.match(name))
                    if auto:
                        model.texts.pop()
                elif kw == "relationship":
                    obj = {"id": name, "where": where}
                    model.relationships.append(obj)
                elif kw == "expression":
                    obj = (name, set())
                    model.expressions.append(obj)
                    obj[1].update(SOURCES.findall(rest))
                cur = None if auto or kw not in SHOWN else _object(model, kw, "", name, where, doc, expr, no)
                cur_depth, doc = 0, []
                continue
            if kw in SHOWN and table is not None and not auto:
                cur, cur_depth, doc = _object(model, kw, table.name, name, where, doc, expr, no), depth, []
                if kw == "partition":
                    cur.props["type"] = rest.lstrip("=").strip()
            elif kw != "level":
                cur, doc = None, []
            if kw == "column":
                table.columns[name.casefold()] = name
                if rest.startswith("="):
                    table.calculated.append(name)
            elif kw == "measure":
                table.measures[name.casefold()] = name
            elif kw == "partition":
                table.kind = rest.lstrip("=").strip() or table.kind
            elif kw == "hierarchy":
                obj = table.hierarchies.setdefault(name.casefold(), (name, set()))
                continue
            elif kw == "calculationGroup":
                table.kind = "calculationGroup"
            elif kw == "level" and isinstance(obj, tuple):
                obj[1].add(name.casefold())
                continue
            if depth == 1:
                obj = kw
            continue
        if cur is not None and depth == cur_depth + 1 and not EXPR_PROP.match(text):
            key, sep, value = text.partition(":")
            if key.strip() in PROPS:
                cur.props[key.strip()] = value.strip() if sep else "true"
        doc = []
        if top == "relationship" and isinstance(obj, dict) and depth == 1 and ":" in text:
            key, value = text.split(":", 1)
            obj[key.strip()] = value.strip()
        elif top == "expression" and isinstance(obj, tuple):
            obj[1].update(SOURCES.findall(text))
        elif top == "table" and table is not None and obj == "partition":
            table.sources.update(SOURCES.findall(text))
    if expr is not None:
        _close(model, expr, rel)


def _object(model: Model, kind: str, table: str, name: str, where: str, doc: list, expr, no: int) -> Obj:
    """A new object for ppp pbi show; the expression its declaration line opens belongs to it."""
    o = Obj(kind, table, name, where, props={"description": " ".join(doc)} if doc else {})
    model.objects.append(o)
    if expr is not None and expr[1] == no and len(expr) == 4:
        expr.append((o, None))
    return o


def _close(model: Model, expr: list, rel: str) -> None:
    """The end of a TMDL expression: for the checks, and as the text of its object or a property of it."""
    text = "\n".join(expr[3])
    model.exprs.append((expr[0], rel, expr[1], text))
    if len(expr) > 4:
        o, prop = expr[4]
        if prop in (None, "source"):
            o.lang, o.text = expr[0], text
        else:
            o.props[prop] = text


def _opening(text: str, tabs: int, top: str, part: str, no: int) -> list | None:
    """The expression a TMDL line starts, with its language: a measure, a calculated column, a calculation item, a
    function or a role filter in DAX; the source of a partition in M or, calculated, in DAX; a shared expression in M."""
    m = EXPR_PROP.match(text)
    if m:
        lang = {"m": "M", "calculated": "DAX"}.get(part) if m.group(1) == "source" else "DAX"
        return [lang, no, tabs, [m.group(2)]] if lang and top == "table" else None
    d = DECL.match(text)
    if not d:
        return None
    kw = d.group(1)
    rest = tmdl_name(d.group(2))[1]
    if not rest.startswith("="):
        return None
    if kw == "expression" and tabs == 0:
        return ["M", no, tabs, [rest[1:].strip()]]
    if kw in DAX_OBJECTS and (top == "table" or kw == "function" and tabs == 0 or kw == "tablePermission" and top == "role"):
        return ["DAX", no, tabs, [rest[1:].strip()]]
    return None


def _code(text: str, lang: str, keep: bool = False) -> str:
    """The text with comments and strings blanked, quoted names and brackets (DAX) masked with \\x01; same length and
    line breaks, so a position in it is the position in the text. keep leaves names in quotes and brackets and the
    #"…" names of M as they are (ppp pbi show reads them)."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        c, two = text[i], text[i:i + 2]
        if two == "//" or (two == "--" and lang == "DAX"):
            end = text.find("\n", i)
            end = n if end < 0 else end
            fill = " "
        elif two == "/*":
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            fill = " "
        elif c == '"' or (lang == "DAX" and c in "'["):
            close = {"[": "]"}.get(c, c)
            end = i + 1
            while end < n:
                if text[end] == close:
                    if text[end + 1:end + 2] == close:  # "" '' ]] escape the delimiter
                        end += 2
                        continue
                    break
                end += 1
            end = min(end + 1, n)
            fill = " " if c == '"' else "\x01"
            if keep and (c != '"' or lang == "M" and text[i - 1:i] == "#"):
                i = end
                continue
        else:
            i += 1
            continue
        for k in range(i, end):
            if out[k] != "\n":
                out[k] = fill
        i = end
    return "".join(out)


def _bim(model: Model, f: Path, rel: str) -> None:
    data = _json(f, rel, model.findings) or {}
    m = data.get("model") or {}

    def text(value) -> str:
        return "\n".join(value) if isinstance(value, list) else str(value or "")

    def add(kind: str, table: str, data: dict, where: str, lang: str = "") -> Obj:
        o = Obj(kind, table, data.get("name", ""), where, lang, text(data.get("expression")) if lang else "",
                {k: str(data[k]).lower() if isinstance(data[k], bool) else str(data[k]) for k in PROPS if k in data})
        if data.get("description"):
            o.props["description"] = text(data["description"])
        definition = (data.get("formatStringDefinition") or {}).get("expression")
        if definition:
            o.props["formatStringDefinition"] = text(definition)
        model.objects.append(o)
        return o

    for t in m.get("tables") or []:
        name = t.get("name", "")
        table = model.tables.setdefault(name.casefold(), Table(name, f"{rel} table {name}"))
        auto = bool(AUTO_DATE.match(name))
        if not auto:
            add("table", "", t, f"{rel} table {name}")
        for c in t.get("columns") or []:
            if c.get("type") == "rowNumber":
                continue
            table.columns[c.get("name", "").casefold()] = c.get("name", "")
            if not auto:
                add("column", name, c, f"{rel} table {name} column {c.get('name')}",
                    "DAX" if c.get("type") == "calculated" else "")
            if c.get("type") == "calculated":
                table.calculated.append(c.get("name", ""))
                if not auto:
                    model.texts.append((f"{rel} table {name} column {c.get('name')}", text(c.get("expression"))))
                    model.exprs.append(("DAX", f"{rel} table {name} column {c.get('name')}", None, text(c.get("expression"))))
        for ms in t.get("measures") or []:
            table.measures[ms.get("name", "").casefold()] = ms.get("name", "")
            add("measure", name, ms, f"{rel} table {name} measure {ms.get('name')}", "DAX")
            model.texts.append((f"{rel} table {name} measure {ms.get('name')}", text(ms.get("expression"))))
            model.exprs.append(("DAX", f"{rel} table {name} measure {ms.get('name')}", None, text(ms.get("expression"))))
        for h in t.get("hierarchies") or []:
            table.hierarchies[h.get("name", "").casefold()] = (h.get("name", ""), {lv.get("name", "").casefold()
                                                                                    for lv in h.get("levels") or []})
        for p in t.get("partitions") or []:
            src = p.get("source") or {}
            table.kind = src.get("type") or table.kind
            body = text(src.get("expression"))
            table.sources.update(SOURCES.findall(body))
            if not auto:
                model.texts.append((f"{rel} table {name} partition {p.get('name')}", body))
                lang = {"m": "M", "calculated": "DAX"}.get(str(src.get("type", "")).casefold())
                o = add("partition", name, p, f"{rel} table {name} partition {p.get('name')}", lang or "")
                o.text, o.props["type"] = body, str(src.get("type", ""))
                if lang:
                    model.exprs.append((lang, f"{rel} table {name} partition {p.get('name')}", None, body))
        if t.get("calculationGroup"):
            table.kind = "calculationGroup"
            for item in (t.get("calculationGroup") or {}).get("calculationItems") or []:
                add("calculationItem", name, item, f"{rel} table {name} calculationItem {item.get('name')}", "DAX")
                model.exprs.append(("DAX", f"{rel} table {name} calculationItem {item.get('name')}", None,
                                    text(item.get("expression"))))
    for r in m.get("relationships") or []:
        q = lambda t, c: f"'{t}'.'{c}'"
        model.relationships.append({"id": r.get("name", ""), "where": f"{rel} relationship {r.get('name', '')}",
                                    "fromColumn": q(r.get("fromTable", ""), r.get("fromColumn", "")),
                                    "toColumn": q(r.get("toTable", ""), r.get("toColumn", "")),
                                    **{k: str(r[k]).lower() if isinstance(r[k], bool) else r[k]
                                       for k in ("crossFilteringBehavior", "isActive", "fromCardinality", "toCardinality")
                                       if k in r}})
    for e in m.get("expressions") or []:
        body = text(e.get("expression"))
        model.expressions.append((e.get("name", ""), set(SOURCES.findall(body))))
        add("expression", "", e, f"{rel} expression {e.get('name')}", "M" if str(e.get("kind", "m")).casefold() == "m" else "")
        model.texts.append((f"{rel} expression {e.get('name')}", body))
        if str(e.get("kind", "m")).casefold() == "m":
            model.exprs.append(("M", f"{rel} expression {e.get('name')}", None, body))


# ------------------------------------------------------------------ report
def read_report(path: Path) -> ReportDef:
    rep = ReportDef(path)
    base = path.parent
    pbir = path / "definition.pbir"
    if pbir.is_file():
        data = _json(pbir, pbir.relative_to(base).as_posix(), rep.findings) or {}
        ref = data.get("datasetReference") or {}
        if (ref.get("byPath") or {}).get("path"):
            rep.model_path = (path / ref["byPath"]["path"]).resolve()
        elif ref.get("byConnection"):
            rep.connection = "live connection"
    definition = path / "definition"
    if definition.is_dir():
        _pbir(rep, definition, base)
    elif (path / "report.json").is_file():
        rep.fmt = "PBIR-Legacy"
        rep.findings.append(("WARN", f"R9 {path.name}: PBIR-Legacy (report.json) is not meant to be edited outside "
                                     "Desktop; open and save it in a current Desktop to convert it to PBIR first"))
        _legacy(rep, path / "report.json", base)
    else:
        rep.fmt = "?"
        rep.findings.append(("ERROR", f"R0 {path.name}: neither definition/ nor report.json"))
    for f in sorted(path.rglob("*.json")):
        rel = f.relative_to(base)
        if ".pbi" in rel.parts or (definition.is_dir() and definition in f.parents):
            continue
        _json(f, rel.as_posix(), rep.findings)
    return rep


def _filters(conf, where: str, findings: list) -> list:
    filters = (conf or {}).get("filters") or [] if isinstance(conf, dict) else []
    for i, flt in enumerate(filters):
        if isinstance(flt, dict) and not flt.get("name"):
            findings.append(("ERROR", f"R6 {where}: filter {i + 1} has no name; Desktop may refuse to open the report"))
    return _unique(refs(filters))


def _pbir(rep: ReportDef, definition: Path, base: Path) -> None:
    def load(f: Path):
        where = f.relative_to(base).as_posix()
        data = _json(f, where, rep.findings)
        if isinstance(data, dict) and "$schema" not in data:
            rep.findings.append(("WARN", f"R3 {where}: no $schema"))
        return data, where

    for f in sorted(definition.rglob("*.json")):
        if f.name in ("report.json", "pages.json", "page.json", "visual.json", "reportExtensions.json") \
                or f.name.endswith(".bookmark.json") or f.name == "bookmarks.json":
            continue
        load(f)
    data, where = load(definition / "report.json") if (definition / "report.json").is_file() else (None, "")
    if isinstance(data, dict):
        rep.filters = _filters(data.get("filterConfig"), where, rep.findings)
        theme = (data.get("themeCollection") or {}).get("customTheme")
        rep.theme = str(theme.get("name") or "unnamed") if isinstance(theme, dict) else ""
    ext = definition / "reportExtensions.json"
    if ext.is_file():
        data, ewhere = load(ext)
        for ent in (data or {}).get("entities") or []:
            rep.extension.setdefault(ent.get("name", "").casefold(), set()).update(
                m.get("name", "").casefold() for m in ent.get("measures") or [])
            for m in ent.get("measures") or []:
                rep.measures.append(Obj("measure", ent.get("name", ""), m.get("name", ""), f"{ewhere} (report measure)",
                                        "DAX", str(m.get("expression") or ""),
                                        {k: str(m[k]) for k in ("formatString", "dataType") if k in m}))
    pages_dir = definition / "pages"
    order = []
    if (pages_dir / "pages.json").is_file():
        data, where = load(pages_dir / "pages.json")
        order = (data or {}).get("pageOrder") or []
        existing = {p.name for p in pages_dir.iterdir() if p.is_dir()}
        for name in order:
            if name not in existing:
                rep.findings.append(("WARN", f"R8 {where}: pageOrder names {name}, which has no folder"))
        active = (data or {}).get("activePageName")
        if active and active not in existing:
            rep.findings.append(("WARN", f"R8 {where}: activePageName {active} has no folder"))
    folders = sorted((p for p in pages_dir.iterdir() if p.is_dir()), key=lambda p: (order.index(p.name) if p.name in order
                                                                                     else len(order), p.name)) \
        if pages_dir.is_dir() else []
    theme = surface.Theme(rep.path)
    bindings: dict = {}
    for folder in folders:
        _name_check(folder, rep)
        page_file = folder / "page.json"
        if not page_file.is_file():
            rep.findings.append(("ERROR", f"R0 {folder.relative_to(base).as_posix()}: page.json missing"))
            continue
        data, where = load(page_file)
        data = data if isinstance(data, dict) else {}
        _same_name(folder, data, where, rep)
        binding = (data.get("pageBinding") or {}).get("name")
        if binding:
            bindings.setdefault(binding, []).append(folder.name)
        page = Page(folder.name, data.get("displayName", ""), data.get("visibility") == "HiddenInViewMode", [],
                    _filters(data.get("filterConfig"), where, rep.findings), where)
        page_color = surface.page_background(data, theme)
        if str((data.get("pageBinding") or {}).get("type", "")).casefold() != "tooltip":
            rep.backgrounds.append((page.display or page.name, page_color))
        parents = []                                   # (visual, parentGroupName, where)
        for vf in sorted((folder / "visuals").iterdir()) if (folder / "visuals").is_dir() else []:
            if not vf.is_dir():
                continue
            _name_check(vf, rep)
            vfile = vf / "visual.json"
            if not vfile.is_file():
                rep.findings.append(("ERROR", f"R0 {vf.relative_to(base).as_posix()}: visual.json missing"))
                continue
            vdata, vwhere = load(vfile)
            vdata = vdata if isinstance(vdata, dict) else {}
            _same_name(vf, vdata, vwhere, rep)
            if vdata.get("parentGroupName"):
                parents.append((vf.name, vdata["parentGroupName"], vwhere))
            visual = vdata.get("visual") or {}
            _query(visual.get("query"), vwhere, rep)
            kind = visual.get("visualType") or ("group" if "visualGroup" in vdata else "?")
            found = refs(visual.get("query")) + _filters(vdata.get("filterConfig"), vwhere, rep.findings)
            # conditional formatting: a missing field breaks the visual; a selector of a data point that names a
            # removed table is a leftover Desktop ignores (seen in a project: colours per category), so only the properties
            fmt = refs([e.get("properties") for objs in (visual.get("objects"), visual.get("visualContainerObjects"))
                        if isinstance(objs, dict) for entries in objs.values() if isinstance(entries, list)
                        for e in entries if isinstance(e, dict)])
            page.visuals.append(Visual(vf.name, kind, _title(visual.get("visualContainerObjects")), _unique(found), vwhere,
                                       _unique(fmt)))
            _background(rep, vdata, kind, page_color, theme, vwhere)
        names = {v.name for v in page.visuals}
        for name, group, vwhere in parents:
            if group not in names:
                rep.findings.append(("ERROR", f"R12 {vwhere}: belongs to group {group}, which is not on the page; Desktop "
                                              "removes the visual when it saves. Remove parentGroupName or copy the group "
                                              "with it (skill power-bi, references/pbip.md)"))
        ghosts = sorted({x.get(k) for x in (data.get("visualInteractions") or []) if isinstance(x, dict)
                         for k in ("source", "target") if x.get(k) and x.get(k) not in names})
        if ghosts:
            rep.findings.append(("WARN", f"R12 {where}: visualInteractions name visuals that are not on the page "
                                         f"({', '.join(ghosts[:4])}); rename them to the visual that replaced them or "
                                         "remove the entries"))
        rep.pages.append(page)
    for binding, pages in bindings.items():
        if len(pages) > 1:
            rep.findings.append(("ERROR", f"R5 pageBinding.name {binding} on {len(pages)} pages ({', '.join(pages)}); "
                                          "give each page its own"))
    bm = definition / "bookmarks"
    for f in sorted(bm.glob("*.bookmark.json")) if bm.is_dir() else []:
        name = f.name[:-len(".bookmark.json")]
        if not NAME.match(name):
            rep.findings.append(("ERROR", f"R4 {f.relative_to(base).as_posix()}: name {name} not of [A-Za-z0-9_-]"))
        data, where = load(f)
        rep.bookmarks.append((name, _unique(refs(data)), where))
    if (bm / "bookmarks.json").is_file():
        load(bm / "bookmarks.json")


def _query(query, vwhere: str, rep: ReportDef) -> None:
    """R16: queryState holds only the roles of the visual, each with projections; visualContainerObjects written into
    it left Desktop with "Error loading report" while the check said OK (colleague 1.12.)."""
    if not isinstance(query, dict):
        return
    for key, role in (query.get("queryState") or {}).items() if isinstance(query.get("queryState"), dict) else ():
        if not isinstance(role, dict) or "projections" not in role:
            home = f"; {key} belongs to {HOME[key]}" if key in HOME else ""
            rep.findings.append(("ERROR", f"R16 {vwhere}: queryState.{key} has no projections; queryState holds only the "
                                          f"roles of the visual, each with projections{home}. Desktop reports only "
                                          "\"Error loading report\" (skill power-bi, references/pbip.md)"))
    for key in query:
        if key not in QUERY_KEYS:
            home = f"; {key} belongs to {HOME[key]}" if key in HOME and HOME[key] != "visual.query" else ""
            rep.findings.append(("WARN", f"R16 {vwhere}: visual.query.{key} is not part of visual.query (queryState, "
                                         f"sortDefinition, options, isDrillDisabled){home}"))


def _background(rep: ReportDef, vdata: dict, kind: str, page_color: str, theme, vwhere: str) -> None:
    """R14 a box of the other kind than its page (a white visual on a dark green page), R15 text that does not stand
    on its background (its own fill, else the box). Without its own background a visual shows the box of the theme;
    the base themes of Desktop draw it white and opaque except for BOXLESS (a Deneb visual on a dark page in a project,
    17.11.)."""
    if kind in ("group", "?") or vdata.get("isHidden"):
        return
    color, _ = surface.box(vdata, page_color, theme, default_shown=kind not in BOXLESS)
    runtime = surface.runtime_box(vdata, theme)  # a colour from a measure is not judged (colleague 8.12.: traffic light)
    if not runtime and surface.kind(color) != surface.kind(page_color):
        rep.findings.append(("WARN", f"R14 {vwhere}: a {surface.kind(color)} box ({color}) on a {surface.kind(page_color)} "
                                     f"page ({page_color}); give the visual the background of the page or switch its "
                                     "background off, and its text the text colour of that background (skill "
                                     "power-bi, references/design.md)"))
    low = [(where, c, own or color) for where, c, own in surface.text_colors(vdata, theme)
           if (own or not runtime) and surface.contrast(c, own or color) < 3]
    if low:
        rep.findings.append(("WARN", f"R15 {vwhere}: text does not stand on its background: "
                                     + ", ".join(f"{w} {c} on {b} ({surface.contrast(c, b):.1f}:1)" for w, c, b in low[:3])
                                     + (" …" if len(low) > 3 else "")
                                     + "; text on a light background is Dark Green #08312A, on a dark one White #FFFFFF "
                                       "(skill power-bi, references/design.md)"))


def _name_check(folder: Path, rep: ReportDef) -> None:
    if not NAME.match(folder.name):
        rep.findings.append(("ERROR", f"R4 {folder.relative_to(rep.path.parent).as_posix()}: folder name not of "
                                      "[A-Za-z0-9_-]; Desktop ignores it"))


def _same_name(folder: Path, data: dict, where: str, rep: ReportDef) -> None:
    if data.get("name") and data["name"] != folder.name:
        rep.findings.append(("WARN", f"R4 {where}: name {data['name']} differs from its folder {folder.name}"))


def _legacy(rep: ReportDef, f: Path, base: Path) -> None:
    where = f.relative_to(base).as_posix()
    data = _json(f, where, rep.findings) or {}
    config = _loads(data.get("config")) or {}
    for ext in config.get("modelExtensions") or [] if isinstance(config, dict) else []:
        for ent in ext.get("entities") or []:
            rep.extension.setdefault(ent.get("name", "").casefold(), set()).update(
                m.get("name", "").casefold() for m in ent.get("measures") or [])
    rep.filters = _unique(refs(_loads(data.get("filters"))))
    if data and isinstance(config, dict):
        theme = (config.get("themeCollection") or {}).get("customTheme")
        rep.theme = str(theme.get("name") or "unnamed") if isinstance(theme, dict) else ""
    for s in data.get("sections") or []:
        sconf = _loads(s.get("config")) or {}
        page = Page(s.get("name", ""), s.get("displayName", ""), isinstance(sconf, dict) and sconf.get("visibility") == 1,
                    [], _unique(refs(_loads(s.get("filters")))), f"{where} page {s.get('displayName') or s.get('name')}")
        for i, vc in enumerate(s.get("visualContainers") or [], 1):
            vconf = _loads(vc.get("config")) or {}
            single = vconf.get("singleVisual") or {} if isinstance(vconf, dict) else {}
            kind = single.get("visualType") or ("group" if isinstance(vconf, dict) and "singleVisualGroup" in vconf else "?")
            found = refs(vconf) + refs(_loads(vc.get("filters"))) + refs(_loads(vc.get("query")))
            page.visuals.append(Visual(vconf.get("name", str(i)) if isinstance(vconf, dict) else str(i), kind,
                                       _title(single.get("vcObjects")), _unique(found),
                                       f"{where} page {s.get('displayName') or s.get('name')} visual {i}"))
        rep.pages.append(page)


# ------------------------------------------------------------------ loading
SEARCH_DEPTH = 3   # levels below the current folder when a command gets no path outside a project
SKIP = {".git", "node_modules", "AppData", "__pycache__", ".venv", "venv", "$Recycle.Bin"}


def walk(target: Path, depth: int | None = None) -> list:
    """Every path below target; with depth only so many levels, without .git, node_modules, AppData and the inside of
    .SemanticModel and .Report folders: the current folder may be a large one (review 9.12.)."""
    if depth is None:
        return list(target.rglob("*"))
    out: list = []

    def down(folder: Path, level: int) -> None:
        try:
            entries = sorted(folder.iterdir())
        except OSError:
            return
        for e in entries:
            out.append(e)
            if level < depth and e.name not in SKIP and e.suffix not in (".SemanticModel", ".Report") and e.is_dir():
                down(e, level + 1)

    down(target, 1)
    return out


def load(target: Path, depth: int | None = None) -> tuple[dict, list]:
    """Models (path -> Model) and reports below target: a folder, a .pbip file or one item folder; depth limits the
    search in a folder (walk)."""
    target = target.resolve()
    found = walk(target, depth) if target.is_dir() and target.suffix not in (".SemanticModel", ".Report") else []
    if target.is_file() and target.suffix.lower() == ".pbip":
        pbips = [target]
        dirs = [d for d in (target.with_suffix(".SemanticModel"), target.with_suffix(".Report")) if d.is_dir()]
    elif target.is_dir() and target.suffix in (".SemanticModel", ".Report"):
        pbips, dirs = [], [target]
    elif target.is_dir():
        pbips = sorted(p for p in found if p.suffix.lower() == ".pbip" and p.is_file())
        dirs = sorted(d for d in found if d.suffix in (".SemanticModel", ".Report") and d.is_dir()
                      and ".pbi" not in d.relative_to(target).parts)
    else:
        pbips, dirs = [], []
    missing = []
    for f in pbips:  # the .pbip names its report folder; it may lie elsewhere
        try:
            artifacts = json.loads(f.read_text(encoding="utf-8-sig")).get("artifacts") or []
        except (OSError, ValueError, AttributeError):
            continue
        for a in artifacts:
            path = ((a or {}).get("report") or {}).get("path") if isinstance(a, dict) else None
            if path:
                d = (f.parent / path).resolve()
                if d.is_dir():
                    if d not in dirs:
                        dirs.append(d)
                else:
                    missing.append(f"{f.name} -> {path}")
    if not dirs:
        pbix = sorted(p for p in found if p.suffix.lower() == ".pbix") if target.is_dir() else \
            ([target] if target.suffix.lower() == ".pbix" else [])
        hint = (f" Found PBIX ({', '.join(p.name for p in pbix[:3])}); ppp reads PBIP only." if pbix else "")
        hint += (f" The .pbip names a missing folder ({'; '.join(missing[:3])}): move the .pbip with its "
                 ".Report and .SemanticModel folders together." if missing else "")
        raise ToolError(f"No PBIP at {target}.{hint} Open the file in Power BI Desktop and save it with File › Save as › "
                        "Power BI project (.pbip), on a short path (Microsoft does not support a PBIP in OneDrive: P2).")
    models = {d: read_model(d) for d in dirs if d.suffix == ".SemanticModel"}
    reports = [read_report(d) for d in dirs if d.suffix == ".Report"]
    for r in reports:
        if r.model_path and r.model_path not in models and r.model_path.is_dir():
            models[r.model_path] = read_model(r.model_path)
    return models, reports


# ------------------------------------------------------------------ list
def _rel(path: Path, base: Path) -> str:
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.as_posix()


def listing(models: dict, reports: list, base: Path) -> list[str]:
    out = []
    for path, m in models.items():
        tables = [t for t in m.tables.values() if not AUTO_DATE.match(t.name)]
        auto = len(m.tables) - len(tables)
        rels = [r for r in m.relationships if not any(AUTO_DATE.match(qualified(r.get(k, ""))[0])
                                                      for k in ("fromColumn", "toColumn"))]
        out.append(f"model {_rel(path, base)} ({m.fmt}): {len(tables)} tables, "
                   f"{sum(len(t.measures) for t in tables)} measures, {len(rels)} relationships, "
                   f"{len(m.expressions)} expressions")
        for t in sorted(tables, key=lambda t: t.name.casefold()):
            src = f" [{t.kind}{': ' + ', '.join(sorted(t.sources)) if t.sources else ''}]" if t.kind or t.sources else ""
            plain = [c for c in t.columns.values() if c not in t.calculated]
            line = f"table {t.name}{src} columns({len(plain)}): {', '.join(plain)}"
            if t.calculated:
                line += f" | calculated({len(t.calculated)}): {', '.join(t.calculated)}"
            if t.measures:
                line += f" | measures({len(t.measures)}): {', '.join(t.measures.values())}"
            if t.hierarchies:
                line += " | hierarchies: " + ", ".join(n for n, _ in t.hierarchies.values())
            out.append(line)
        if auto:
            out.append(f"auto date tables: {auto} (LocalDateTable_*, not listed; Desktop option Auto date/time)")
        for r in rels:
            (ft, fc), (tt, tc) = qualified(r.get("fromColumn", "")), qualified(r.get("toColumn", ""))
            card = f"{r.get('fromCardinality', 'many')}:{r.get('toCardinality', 'one')}"
            extra = (", both" if r.get("crossFilteringBehavior") == "bothDirections" else "") + \
                    (", inactive" if str(r.get("isActive", "true")).lower() == "false" else "")
            out.append(f"rel {ft}.{fc} -> {tt}.{tc} {card}{extra}")
        for name, sources in m.expressions:
            out.append(f"expression {name}" + (f" [{', '.join(sorted(sources))}]" if sources else ""))
    for r in reports:
        target = _rel(r.model_path, base) if r.model_path else (r.connection or "no model reference")
        out.append(f"report {_rel(r.path, base)} ({r.fmt}) -> {target}: {len(r.pages)} pages, {len(r.bookmarks)} bookmarks"
                   + (f"; filters: {', '.join(map(show, r.filters))}" if r.filters else ""))
        for p in r.pages:
            out.append(f"page {p.name} \"{p.display}\"{' hidden' if p.hidden else ''}: {len(p.visuals)} visuals"
                       + (f"; filters: {', '.join(map(show, p.filters))}" if p.filters else ""))
            for v in p.visuals:
                title = f" \"{v.title}\"" if v.title else ""
                out.append(f"  {v.type} {v.name}{title}: {', '.join(map(show, v.refs)) or '-'}")
    return out


# ------------------------------------------------------------------ show
REF = re.compile(r"(?:'((?:[^']|'')+)'|([A-Za-z_]\w*))?[ \t]*\[((?:[^\]]|\]\])+)\]")
WORD = re.compile(r"'((?:[^']|'')+)'|\b([A-Za-z_]\w*)\b")
M_WORD = re.compile(r'#"((?:[^"]|"")+)"|(?<![\w.#"])([A-Za-z_][\w.]*)')
M_STEP = re.compile(r'^\s*(?:#"((?:[^"]|"")+)"|([A-Za-z_][\w.]*))\s*=(?!=)', re.M)
QUERY = re.compile(r"^(?:'((?:[^']|'')+)'|([^\[\]']*?))\s*\[((?:[^\]]|\]\])+)\]$")
LOOKUP = ("table", "expression", "measure", "column", "hierarchy", "calculationItem", "function")


def _q(kind: str, table: str, name: str) -> str:
    t = "'" + table.replace("'", "''") + "'"
    if kind == "table":
        return "'" + name.replace("'", "''") + "'"
    if kind in ("expression", "function"):
        return name
    return f"{t}[{name.replace(']', ']]')}]" if table else f"[{name.replace(']', ']]')}]"


def _embedded(text: str) -> str:
    """Rows of data inside the model text (Enter data, DATATABLE, #table) as their length only: the agent reads no rows."""
    text = re.sub(r'(Binary\.FromText\(\s*")([^"]{60,})(")', lambda m: f"{m.group(1)}<embedded data, {len(m.group(2))} "
                  f"characters>{m.group(3)}", text)
    out, i = [], 0
    for hit in re.finditer(r"\bDATATABLE\s*\(|#table\s*\(", text, re.I):
        if hit.start() < i:
            continue
        depth, k, quote = 1, hit.end(), False
        while k < len(text) and depth:
            c = text[k]
            quote = not quote if c == '"' else quote
            if not quote:
                depth += {"(": 1, ")": -1}.get(c, 0)
            k += 1
        if k - hit.end() > 200:
            out.append(text[i:hit.end()] + f"<embedded rows, {k - hit.end() - 1} characters>)")
            i = k
    return "".join(out) + text[i:]


def _body(text: str) -> list:
    lines = [x for x in text.split("\n") if x.strip() != "```"]
    first, rest = (lines[0].strip(), lines[1:]) if lines else ("", [])
    rest = textwrap.dedent("\n".join(rest).expandtabs(4)).split("\n") if rest else []
    lines = ([first] if first else []) + rest
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def _uses(o: Obj, m: Model, measures: dict) -> set:
    """(kind, table, name) the text of an object names: measures, columns and tables in DAX, queries and tables in M.
    measures: casefold measure name -> table, for [Name] without a table."""
    out: set = set()
    texts = [(o.lang, o.text), ("DAX", o.props.get("formatStringDefinition", ""))]
    for lang, text in texts:
        if not text:
            continue
        code = _code(text, lang, keep=True)
        if lang == "DAX":
            local = {x.casefold() for x in VAR_DECL.findall(code)}
            rest = list(code)
            for hit in REF.finditer(code):
                table = (hit.group(1) or "").replace("''", "'") or hit.group(2) or ""
                name = hit.group(3).replace("]]", "]")
                if table:
                    t = m.tables.get(table.casefold())
                    if t is not None:
                        out.add(("measure" if name.casefold() in t.measures else "column", t.name, name))
                elif name.casefold() in measures:
                    out.add(("measure", measures[name.casefold()], name))
                elif o.kind != "partition" and o.table and \
                        name.casefold() in getattr(m.tables.get(o.table.casefold()), "columns", {}):
                    out.add(("column", o.table, name))
                rest[hit.start():hit.end()] = " " * (hit.end() - hit.start())
            rest = "".join(rest)
            for hit in WORD.finditer(rest):
                name = (hit.group(1) or "").replace("''", "'") or hit.group(2)
                if rest[hit.end():].lstrip()[:1] == "(" or (hit.group(2) and name.casefold() in local):
                    continue
                t = m.tables.get(name.casefold())
                if t is not None:
                    out.add(("table", "", t.name))
        else:
            steps = {(a or b).replace('""', '"') for a, b in M_STEP.findall(code)}
            queries = {n for n, _ in m.expressions}
            tables = {t.name for t in m.tables.values()}
            for hit in M_WORD.finditer(code):
                name = hit.group(1).replace('""', '"') if hit.group(1) else hit.group(2)
                if name in steps or (name == o.name and o.kind == "expression") or (name == o.table and o.kind == "partition"):
                    continue
                if name in queries:
                    out.add(("expression", "", name))
                elif name in tables:
                    out.add(("table", "", name))
    return out


def describe(models: dict, reports: list, query: str, base: Path) -> tuple[list, int]:
    """ppp pbi show: one object of the model with its text, what it uses and what uses it (lines, exit code)."""
    found = []  # (model path, model, object, reports on this model)
    for path, m in models.items():
        on = [r for r in reports if r.model_path == path]
        found += [(path, m, o, on) for o in m.objects]
    found += [(None, models.get(r.model_path), o, [r]) for r in reports for o in r.measures]
    q = query.strip()
    hit = QUERY.match(q)
    if hit:
        table = (hit.group(1) or "").replace("''", "'") or (hit.group(2) or "").strip()
        want = [("", table.casefold(), hit.group(3).replace("]]", "]").casefold())]
    else:
        plain = q[1:-1].replace("''", "'") if len(q) > 1 and q[0] == q[-1] == "'" else q
        want = [("plain", "", plain.casefold())] + [("", plain[:i].casefold(), plain[i + 1:].casefold())
                                                    for i, c in enumerate(plain) if c == "."]
    cands = []
    for mode, table, name in want:
        cands = [x for x in found if x[2].kind in LOOKUP and x[2].name.casefold() == name
                 and (mode == "plain" or x[2].table.casefold() == table or not table and x[2].table)]
        if mode == "plain" and any(x[2].kind in ("table", "expression") for x in cands):
            cands = [x for x in cands if x[2].kind in ("table", "expression")]
        if mode != "plain" and not table and any(x[2].kind == "measure" for x in cands):
            cands = [x for x in cands if x[2].kind == "measure"]
        if cands:
            break
    if not cands:
        names = {_q(x[2].kind, x[2].table, x[2].name): x for x in found if x[2].kind in LOOKUP}
        close = difflib.get_close_matches(q, names, 5, 0.6) or \
            [n for n in names if q.casefold().strip("'[]") in n.casefold()][:5]
        return ([f"Nothing named {q} in {len(models)} model(s)" + (f"; similar: {', '.join(close)}" if close else "")
                 + ". Names as in ppp pbi list: Table, 'Table'[Column], [Measure]."], 1)
    if len(cands) > 1:
        def call(path, o) -> str:
            pbip = path.with_suffix(".pbip") if path else None
            where = f' "{_rel(pbip if pbip and pbip.is_file() else path, base)}"' if len({x[0] for x in cands}) > 1 and path else ""
            return f'  ppp pbi show "{_q(o.kind, o.table, o.name)}"{where}   ({o.kind}, {o.where})'
        return [f"{len(cands)} objects named {q}; name one:"] + [call(path, o) for path, _, o, _ in cands], 1
    path, m, o, on = cands[0]
    return _describe(path, m or Model(Path(".")), o, on, base), 0


def _describe(path, m: Model, o: Obj, on: list, base: Path) -> list:
    measures = {k: t.name for t in m.tables.values() for k in t.measures}
    for r in on:
        for x in r.measures:
            measures.setdefault(x.name.casefold(), x.table)
    model = f"  (model {_rel(path, base)})" if path else "  (report measure)"
    out = [f"{o.kind} {_q(o.kind, o.table, o.name)}  {o.where}{model}"]
    props = [("hidden" if k == "isHidden" else f"{k}: {o.props[k]}") for k in PROPS if k in o.props and o.props[k] != "false"]
    if o.kind == "partition" and o.props.get("type"):
        props.insert(0, f"type: {o.props['type']}")
    if props:
        out.append("; ".join(props))
    if o.props.get("description"):
        out.append(f"description: {o.props['description']}")
    target = (o.kind, o.table.casefold(), o.name.casefold())
    if o.kind == "table":
        t = m.tables.get(o.name.casefold())
        parts = [x for x in m.objects if x.kind == "partition" and x.table == o.name]
        for p in parts:
            out.append(f"partition {p.name} [{p.props.get('type', '')}{', ' + p.props['mode'] if p.props.get('mode') else ''}]"
                       + (f" {p.lang}:" if p.text else ""))
            out += ["  " + x for x in _body(_embedded(p.text))]
        cols = [x for x in m.objects if x.kind == "column" and x.table == o.name]
        if cols:
            out.append(f"columns({len(cols)}): " + ", ".join(
                c.name + (f" ({c.props['dataType']})" if c.props.get("dataType") else "") + (" = DAX" if c.text else "")
                for c in cols))
        if t is not None and t.measures:
            out.append(f"measures({len(t.measures)}): {', '.join(t.measures.values())}")
        if t is not None and t.hierarchies:
            out.append("hierarchies: " + ", ".join(n for n, _ in t.hierarchies.values()))
        for r in m.relationships:
            ends = [qualified(r.get(k, "")) for k in ("fromColumn", "toColumn")]
            if any(e[0].casefold() == o.name.casefold() for e in ends) and not any(AUTO_DATE.match(e[0]) for e in ends):
                out.append(f"rel {ends[0][0]}.{ends[0][1]} -> {ends[1][0]}.{ends[1][1]} "
                           f"{r.get('fromCardinality', 'many')}:{r.get('toCardinality', 'one')}"
                           + (", both" if r.get("crossFilteringBehavior") == "bothDirections" else "")
                           + (", inactive" if str(r.get("isActive", "true")).lower() == "false" else ""))
    elif o.text:
        out.append(f"{o.lang}:")
        out += ["  " + x for x in _body(_embedded(o.text))]
    if o.props.get("formatStringDefinition"):
        out.append("format string (DAX):")
        out += ["  " + x for x in _body(o.props["formatStringDefinition"])]
    uses = _uses(o, m, measures)
    if o.kind == "table":
        for p in (x for x in m.objects if x.kind == "partition" and x.table == o.name):
            uses |= _uses(p, m, measures)
    if uses:
        out.append("uses: " + ", ".join(sorted(_q(*u) for u in uses)))
    users: dict = {}
    for x in m.objects + [x for r in on for x in r.measures]:
        if x is o or (o.kind == "table" and x.table == o.name):
            continue
        got = _uses(x, m, measures)
        hit = any((k, t.casefold(), n.casefold()) == target for k, t, n in got) if o.kind != "table" else \
            any(k == "table" and n.casefold() == o.name.casefold() or t.casefold() == o.name.casefold() for k, t, n in got)
        if hit:
            label = f"'{x.table}' (partition {x.name})" if x.kind == "partition" else _q(x.kind, x.table, x.name)
            users.setdefault("calculated tables and queries" if x.kind == "partition" else f"{x.kind}s", []).append(
                f"{label} ({x.where})")
    if o.kind == "column":
        for r in m.relationships:
            ends = [qualified(r.get(k, "")) for k in ("fromColumn", "toColumn")]
            if any(t.casefold() == o.table.casefold() and c.casefold() == o.name.casefold() for t, c in ends) and \
                    not any(AUTO_DATE.match(t) for t, _ in ends):
                users.setdefault("relationships", []).append(f"{r.get('fromColumn')} -> {r.get('toColumn')}")
        for x in m.objects:
            if x.kind == "column" and x.table == o.table and x.props.get("sortByColumn", "").strip("'").casefold() == o.name.casefold():
                users.setdefault("sort by", []).append(_q("column", x.table, x.name))

    def match(ref) -> bool:
        kind, ent, prop, _ = ref
        if o.kind == "table":
            return ent.casefold() == o.name.casefold()
        return ent.casefold() == o.table.casefold() and prop.casefold() == o.name.casefold() and \
            (kind == o.kind or o.kind == "column" and kind == "hierarchy")

    for r in on:
        if any(map(match, r.filters)):
            users.setdefault("report filters", []).append(r.path.name)
        for p in r.pages:
            page = p.display or p.name
            if any(map(match, p.filters)):
                users.setdefault("page filters", []).append(f'"{page}"')
            for v in p.visuals:
                how = [w for w, refs_ in (("field", v.refs), ("format", v.fmt)) if any(map(match, refs_))]
                if how:
                    title = f' "{v.title}"' if v.title else ""
                    users.setdefault("visuals", []).append(f'"{page}": {v.type} {v.name}{title} ({", ".join(how)})')
        for name, found, _ in r.bookmarks:
            if any(map(match, found)):
                users.setdefault("bookmarks", []).append(name)
    if users:
        out.append("used by:")
        for kind, items in users.items():
            out.append(f"  {kind}({len(items)}): " + "; ".join(items))
    else:
        out.append("used by: nothing in the model or its reports")
    return out


# ------------------------------------------------------------------ check
def _missing(ref, model: Model, extension: dict) -> str | None:
    kind, ent, prop, level = ref
    table = model.tables.get(ent.casefold())
    if table is None:
        return f"table {ent} is not in the model"
    p = prop.casefold()
    if kind == "column" and p not in table.columns:
        return f"{ent}.{prop} is a measure, referenced as a column" if p in table.measures else \
            f"column {ent}.{prop} is not in the model"
    if kind == "measure" and p not in table.measures and p not in extension.get(ent.casefold(), set()):
        return f"{ent}.{prop} is a column, referenced as a measure" if p in table.columns else \
            f"measure {ent}.{prop} is not in the model"
    if kind == "hierarchy":
        h = table.hierarchies.get(p)
        if h is None:
            return f"hierarchy {ent}.{prop} is not in the model"
        if level and level.casefold() not in h[1]:
            return f"level {level} is not in hierarchy {ent}.{prop}"
    return None


def check(models: dict, reports: list, rep: Report, base: Path) -> str:
    n_refs = 0
    for path, m in models.items():
        for level, msg in m.findings:
            rep.add(level, msg)
        for r in m.relationships:
            for key in ("fromColumn", "toColumn"):
                t, c = qualified(r.get(key, ""))
                table = m.tables.get(t.casefold())
                if not t or table is None or c.casefold() not in table.columns:
                    rep.error(f"M3 {r['where']}: {key} {t}.{c} is not a column of the model")
        for where, text in m.texts:
            for found in M_TIME.findall(text) + [x.strip(" (") for x in DAX_TIME.findall(text)]:
                rep.error(f"M4 {where}: {found} {TIME_HINT}")
        _expressions(m, rep)
        if m.error_queries:
            where, group = m.error_queries[0]
            count = len(m.error_queries)
            rep.warn(f"M5 {where}: {count} error quer{'y' if count == 1 else 'ies'} saved by \"View errors\" in Desktop (query group "
                     f"'{group}'); remove the expressions, their query groups and their names in PBI_QueryOrder "
                     "(skill power-bi, references/m-and-dax.md)")
    for r in reports:
        for level, msg in r.findings:
            rep.add(level, msg)
        if r.theme == "" and r.pages:
            rep.warn(f"R10 {r.path.name}: no custom theme; a report carries the brand theme (skill bi-designer of the "
                     "plugin bi-design: powerbi-theme.json; in Desktop View › Themes › Browse for themes), "
                     "skill power-bi, references/design.md")
        kinds: dict = {}
        for page, color in r.backgrounds:
            kinds.setdefault(surface.kind(color), []).append(f"{page} {color}")
        if len(kinds) > 1:
            rep.warn(f"R13 {r.path.name}: pages on a dark background ({', '.join(kinds['dark'][:4])}"
                     f"{' …' if len(kinds['dark']) > 4 else ''}) and on a light one ({', '.join(kinds['light'][:4])}"
                     f"{' …' if len(kinds['light']) > 4 else ''}); a report keeps one background on every page, white "
                     "or Dark Green, and every visual follows it (skill power-bi, references/design.md)")
        deneb = [(p.display or p.name, v.name) for p in r.pages for v in p.visuals if v.type.startswith(DENEB)]
        if deneb:
            pages = _unique([page for page, _ in deneb])
            rep.info(f"R11 {r.path.name}: {len(deneb)} Deneb visual{'s' if len(deneb) > 1 else ''} on "
                     f"{', '.join(pages[:4])}{' …' if len(pages) > 4 else ''}; a custom visual stands only where no "
                     "standard visual meets the requirement, with its reason in the README; build and check it with "
                     "the skill bi-deneb if it is in your skill list (skill power-bi, references/design.md)")
        model = models.get(r.model_path) if r.model_path else None
        if model is None:
            rep.info(f"R7 {r.path.name}: {r.connection or 'model not found'}; field references not checked")
            continue
        items = [("report filters", f"{r.path.name}/definition/report.json", r.filters)]
        items += [("page filters", p.where, p.filters) for p in r.pages]
        items += [("visuals", v.where, v.refs) for p in r.pages for v in p.visuals]
        items += [("visual formatting", v.where, v.fmt) for p in r.pages for v in p.visuals]
        items += [("bookmarks", where, found) for _, found, where in r.bookmarks]
        problems: dict = {}  # one finding per missing object: references, places by kind, first place
        for kind, where, found in items:
            for ref in found:
                n_refs += 1
                problem = _missing(ref, model, r.extension)
                if problem:
                    entry = problems.setdefault(problem, [0, {}, where])
                    entry[0] += 1
                    entry[1].setdefault(kind, set()).add(where)
        for problem, (count, places, first) in problems.items():
            spread = ", ".join(f"{len(w)} {k}" for k, w in places.items())
            rep.error(f"R7 {r.path.name}: {problem} ({count} references in {spread}; e.g. {first})")
    _paths(models, reports, rep, base)
    _onedrive(models, reports, rep)
    _git(models, reports, rep)
    seen: set = set()
    rep.lines[:] = [line for line in rep.lines if not (line in seen or seen.add(line))]
    n_vis = sum(len(p.visuals) for r in reports for p in r.pages)
    return (f"Checked: {len(models)} models ({sum(len(m.tables) for m in models.values())} tables), {len(reports)} reports "
            f"({sum(len(r.pages) for r in reports)} pages, {n_vis} visuals, {n_refs} field references)")


def _expressions(m: Model, rep: Report) -> None:
    """M6 names of DAX variables, M7 a comma after the last step of let: errors that only Desktop had reported, after
    the agent had read the lesson about them (colleague 8.12.)."""
    for lang, place, first, text in m.exprs:
        code = _code(text, lang)

        def at(pos: int) -> str:
            return f"{place}:{first + code.count(chr(10), 0, pos)}" if first else place

        if lang == "M":
            for hit in M_COMMA_IN.finditer(code):
                rep.error(f"M7 {at(hit.start())}: comma after the last step of let, before in; Desktop reports a "
                          "syntax error: remove it (skill power-bi, references/m-and-dax.md)")
            continue
        for hit in VAR_DECL.finditer(code):
            name = text[hit.start(1):hit.end(1)]
            word = name.upper()
            if "\x01" in code[hit.start(1):hit.end(1)] or name[0].isdigit() or \
                    (name.isascii() and not VAR_NAME.match(name)):
                problem = "takes letters, digits and _ only, no digit first and no quotes or brackets"
            elif word in VAR_ERROR:
                problem = ("is a reserved word; Desktop rejects it (\"incorrect syntax for Name\") and every visual that "
                           "needs the table or measure fails")
            elif name.casefold() in m.tables:  # documented as not allowed; Desktop took it in a project since 9.11.
                rep.warn(f"M6 {at(hit.start(1))}: VAR {name} has the name of a table of the model, which Microsoft does "
                         "not allow for a variable (Desktop accepted it in a calculated table); a different name avoids "
                         "the question (skill power-bi, references/m-and-dax.md)")
                continue
            elif word in VAR_WARN:
                rep.warn(f"M6 {at(hit.start(1))}: VAR {name} may be a reserved word of DAX (as Name, which Desktop "
                         "rejected); a descriptive name avoids it (skill power-bi, references/m-and-dax.md)")
                continue
            elif not name.isascii():
                rep.warn(f"M6 {at(hit.start(1))}: VAR {name} has letters outside a-z; Microsoft allows a-z, A-Z, 0-9 "
                         "and _ for a variable")
                continue
            else:
                continue
            rep.error(f"M6 {at(hit.start(1))}: VAR {name} {problem}: rename it, e.g. a descriptive name such as "
                      "MaterialName (skill power-bi, references/m-and-dax.md)")


def _paths(models: dict, reports: list, rep: Report, base: Path) -> None:
    longest = None
    for d in [*models, *(r.path for r in reports)]:
        for f in d.rglob("*"):
            if ".pbi" in f.relative_to(d).parts:
                continue
            length = len(str(f)) if os.name == "nt" else len(_rel(f, base))
            if longest is None or length > longest[0]:
                longest = (length, f)
    if not longest:
        return
    if os.name == "nt" and longest[0] > 259:
        rep.error(f"P1 path of {longest[0]} characters ({longest[1].name}); Windows allows 259: move the project to a "
                  "shorter folder")
    elif os.name != "nt" and longest[0] > 200:
        rep.warn(f"P1 {_rel(longest[1], base)} has {longest[0]} characters; under Windows the project folder may then "
                 "use only 59 characters")


def _onedrive(models: dict, reports: list, rep: Report) -> None:
    roots = [Path(os.environ[k]).resolve() for k in ("OneDrive", "OneDriveCommercial", "OneDriveConsumer")
             if os.environ.get(k)]
    for d in [*models, *(r.path for r in reports)]:
        if any(p.casefold().startswith("onedrive") for p in d.parts) or any(root in d.parents for root in roots):
            rep.warn(f"P2 {d.name} lies in a OneDrive folder; Microsoft does not support saving a PBIP to OneDrive or "
                     "SharePoint: tell the user once; the project stays where the user keeps it")
            return


def _git(models: dict, reports: list, rep: Report) -> None:
    dirs = [*models, *(r.path for r in reports)]
    try:
        top = gitutil.git(dirs[0], "rev-parse", "--show-toplevel", check=False).decode("utf-8").strip()
    except ToolError:
        top = ""
    if not top:
        rep.info("G1 not in a git repository: no commit to go back to, and .pbi/cache.abf and .pbi/localSettings.json "
                 "not checked. If the user wants git: a project (skill intake) or quick mode (ppp init --mode quick "
                 "--modules power-bi; it moves the PBIP into components/power-bi/, so close Desktop first)")
        return
    root = Path(top)
    for d in dirs:
        for name in DATA_FILES if d.suffix == ".SemanticModel" else DATA_FILES[1:]:
            rel = gitutil.rel(root, d / ".pbi") + "/" + name
            if gitutil.git(root, "ls-files", "--", rel, check=False).strip():
                rep.error(f"G1 {rel} is in git; it holds local {'data' if name == 'cache.abf' else 'settings'}: "
                          f"git rm --cached \"{rel}\"")
            elif not gitutil.git(root, "check-ignore", "--no-index", rel, check=False).strip():
                rep.error(f"G1 {rel} is not ignored; add **/.pbi/cache.abf and **/.pbi/localSettings.json to .gitignore")
