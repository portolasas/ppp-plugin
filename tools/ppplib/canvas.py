"""Check screen YAML for "paste code" and convert App.Formulas from en-US to de-DE (successor of PPP-CANVAS).

Lessons: PAPPS-20260930-MAC-01…06, PAPPS-20261006-MAC-01, PAPPS-20261007-MAC-01/02, PAPPS-20261024-WIN-01. Matching is case-insensitive
where PPP-CANVAS used PowerShell's -match, -like and -eq.
"""
from __future__ import annotations

import re
from pathlib import Path

from .report import Report

OPEN, CLOSE = "([{", ")]}"


def brackets(f: str) -> str | None:
    """Brackets, strings and 'identifiers' balanced; // comments skipped."""
    stack, i, n = [], 0, len(f)
    while i < n:
        c = f[i]
        if c == '"':
            j = i + 1
            while j < n:
                if f[j] == '"':
                    if j + 1 < n and f[j + 1] == '"':
                        j += 2
                        continue
                    break
                j += 1
            if j >= n:
                return "string not closed"
            i = j + 1
            continue
        if c == "'":
            j = f.find("'", i + 1)
            if j < 0:
                return "identifier not closed"
            i = j + 1
            continue
        if c == "/" and i + 1 < n and f[i + 1] == "/":
            j = f.find("\n", i)
            i = n if j < 0 else j
            continue
        if c in OPEN:
            stack.append(c)
        elif c in CLOSE:
            if not stack or stack.pop() != OPEN[CLOSE.index(c)]:
                return f"bracket {c} at position {i} does not match"
        i += 1
    return "open brackets: " + "".join(reversed(stack)) if stack else None


def to_de(src: str) -> str:
    """en-US to de-DE outside strings, 'identifiers' and // comments (same rule as blocks/pfx.py)."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c == '"':
            j = i + 1
            while j < n:
                if src[j] == '"':
                    if j + 1 < n and src[j + 1] == '"':
                        j += 2
                        continue
                    break
                j += 1
            e = min(j, n - 1)
            out.append(src[i:e + 1])
            i = e + 1
        elif c == "'":
            j = src.find("'", i + 1)
            j = n - 1 if j < 0 else j
            out.append(src[i:j + 1])
            i = j + 1
        elif c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(src[i:j])
            i = j
        elif c == ";":
            out.append(";;")
            i += 1
        elif c == ",":
            out.append(";")
            i += 1
        elif c == "." and 0 < i < n - 1 and src[i - 1].isdigit() and src[i + 1].isdigit():
            out.append(",")
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _call(s: str, opening: int) -> str:
    """Text of a call from its opening bracket (strings already blanked)."""
    depth = 0
    for q in range(opening, len(s)):
        ch = s[q]
        if ch in OPEN:
            depth += 1
        elif ch in CLOSE:
            depth -= 1
            if depth == 0:
                return s[opening + 1:q]
    return s[opening + 1:]


def _args(inner: str) -> list[str]:
    parts, depth, start = [], 0, 0
    for q, ch in enumerate(inner):
        if ch in OPEN:
            depth += 1
        elif ch in CLOSE:
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(inner[start:q])
            start = q + 1
    parts.append(inner[start:])
    return parts


def sources_regex(sources: str) -> re.Pattern | None:
    names = [s for s in re.split(r"[,;\s]+", sources or "") if s]
    if not names:
        return None
    alt = "|".join(re.escape(s).replace(r"\*", "[A-Za-z0-9_]*") for s in names)
    return re.compile(r"^\s*'?(" + alt + r")'?\s*$", re.I)


# functions whose first argument is a data source (or a collection), and those that name a collection there
READERS = ("Filter", "LookUp", "Search", "Patch", "Remove", "RemoveIf", "UpdateIf", "SortByColumns", "AddColumns")
COLLECTORS = ("Collect", "ClearCollect")
NAME = re.compile(r"\s*('[^']+'|[^\W\d]\w*)\s*")


def screen_sources(files: list[Path]) -> list[str]:
    """The data sources the screens read: the plain first arguments of Filter(, LookUp(, Patch( and the like that no
    Collect( or ClearCollect( fills, in the order found. Mode quick takes them instead of <prefix>_* (SCHNELLMODUS SM-4)."""
    read, collections = [], set()
    for path in files:
        for _, _, value in parse_yaml(path.read_bytes().decode("utf-8-sig").splitlines())[1]:
            plain = re.sub(r'"([^"]|"")*"', '""', value)
            for names, target in ((COLLECTORS, None), (READERS, read)):
                for m in re.finditer(r"\b(" + "|".join(names) + r")\(", plain):
                    first = _args(_call(plain, m.end() - 1))[0]
                    hit = NAME.fullmatch(first)
                    if not hit:
                        continue
                    name = hit.group(1).strip("'")
                    if target is None:
                        collections.add(name.casefold())
                    elif name not in target:
                        target.append(name)
    return [n for n in read if n.casefold() not in collections and n not in ("Self", "Parent", "ThisItem")]


def names_regex(names: list[str]) -> re.Pattern | None:
    """Like sources_regex for exact names, which may hold blanks ('My list')."""
    if not names:
        return None
    return re.compile(r"^\s*'?(" + "|".join(re.escape(n) for n in names) + r")'?\s*$", re.I)


def allowed_versions(text: str) -> set[str]:
    return {m.group(1).lower() for m in re.finditer(r"([A-Za-z][A-Za-z/]*@\d+(\.\d+)*)", text)}


def parse_yaml(lines: list[str]):
    """Controls (name, indent, type, properties) and properties (control, key, value) of a screen file."""
    controls, props = [], []
    current, prop_indent, i = None, -1, 0
    while i < len(lines):
        z = lines[i]
        indent = len(z) - len(z.lstrip(" "))
        t = z.strip()
        m = re.match(r"^- ([A-Za-z0-9_]+):$", t, re.I)
        if m:
            current = {"name": m.group(1), "indent": indent, "type": "", "props": {}}
            controls.append(current)
            prop_indent, i = -1, i + 1
            continue
        m = re.match(r"^([A-Za-z0-9_]+):$", t, re.I)
        if m and indent <= 2:
            current = {"name": m.group(1), "indent": indent, "type": "Screen", "props": {}}
            controls.append(current)
            prop_indent, i = -1, i + 1
            continue
        m = re.match(r"^Control:\s*(\S+)$", t, re.I)
        if m and current:
            current["type"] = m.group(1)
            i += 1
            continue
        if t.lower() == "properties:":
            prop_indent, i = indent + 2, i + 1
            continue
        if t.lower() == "children:":
            prop_indent, i = -1, i + 1
            continue
        m = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", t)
        if prop_indent >= 0 and indent == prop_indent and m:
            key, value = m.group(1), m.group(2)
            if value.startswith("|"):
                buf, i = [], i + 1
                while i < len(lines):
                    w = lines[i]
                    if w.strip() and len(w) - len(w.lstrip(" ")) <= prop_indent:
                        break
                    buf.append(w.strip())
                    i += 1
                value = "\n".join(buf).strip()
            else:
                i += 1
            if current:
                current["props"][key] = value
            props.append((current["name"] if current else "?", key, value))
            continue
        i += 1
    return controls, props


def plain_scalars(lines: list[str]) -> list[tuple[int, str, str]]:
    """(line, key, reason) for one-line values that YAML reads otherwise: `: ` ends the value with a mapping error, ` #`
    starts a comment and cuts the formula (references/yaml.md: then a block scalar `|-`)."""
    out = []
    for n, z in enumerate(lines, 1):
        m = re.match(r"^\s*([A-Za-z0-9_]+):\s+(=.*)$", z)
        if not m:
            continue
        value = m.group(2)
        if ": " in value or value.endswith(":"):
            out.append((n, m.group(1), "': '"))
        elif " #" in value or "\t#" in value:
            out.append((n, m.group(1), "' #'"))
    return out


# SharePoint columns a list brings without being made: Studio put ComplianceAssetId into DisplayFields and SearchFields
# when a combo box was pasted (a pilot project, 14.12.); the rows then show blank
SYSTEM_COLUMNS = re.compile(r"^(ComplianceAssetId|_Compliance\w*|_IsRecord|_UIVersionString|_ModerationStatus|"
                            r"OData__\w+|ItemChildCount|FolderChildCount|AppAuthor|AppEditor|LinkTitle\w*|DocIcon|"
                            r"FileLeafRef|FileRef|FSObjType|SortBehavior)$", re.I)


def _combo_box(short: str, x: dict, props: dict, sources: re.Pattern | None, rep: Report) -> None:
    """Blank rows in a combo box (PAPPS-20261207-WIN-01): a system column as the shown or searched field, or a classic
    combo box bound to the list itself. Solved on 7.12. with a projection to the shown column; lost again on 14.12.,
    when the screen was pasted anew without it."""
    where = f"{short} :: {x['name']}"
    for key, label in (("displayfields", "DisplayFields"), ("searchfields", "SearchFields")):
        named = re.findall(r'"([^"]+)"', props.get(key, ""))
        system = [name for name in named if SYSTEM_COLUMNS.match(name)]
        if system:
            rep.error(f"{where} :: {label} names the SharePoint system column "
                      f"{system[0]}: the rows show blank; write [\"Title\"] or the column meant (PAPPS-20261207-WIN-01)")
    if not x["type"].lower().startswith("classic/combobox@") or not sources:
        return
    items = re.sub(r'"([^"]|"")*"', '""', props.get("items", ""))
    if not items or re.search(r"\bForAll\(", items, re.I):
        return
    source = next((name for name in re.findall(r"'[^']+'|\b[A-Za-z_][A-Za-z0-9_]*\b", items) if sources.match(name)), None)
    if source:
        rep.warn(f"{where} :: Items reads {source} itself: a classic combo box bound to a SharePoint list showed blank, "
                 f"unselectable rows (twice, 7.12. and 14.12.). Project the column: Items =ForAll(SortByColumns({source}, "
                 f"\"Title\") As entry, {{Title: entry.Title}}), DisplayFields =[\"Title\"], DefaultSelectedItems "
                 f"=Filter(ForAll(SortByColumns({source}, \"Title\") As entry, {{Title: entry.Title}}), Title = "
                 "<record>.<field>) (PAPPS-20261207-WIN-01)")


# Properties Studio does not know on a control type: "paste code" then fails as a whole with PA2108 "Unknown property".
# (type pattern, property, reason with the lesson); add a row only with the paste message as evidence, never guess.
UNKNOWN_PROPERTIES = [
    (re.compile(r"combobox@", re.I), "SearchItems",
     "SearchItems is not part of the Source Code schema; the paste fails with PA2108 (PAPPS-20261024-WIN-01)"),
    (re.compile(r"^classic/button@", re.I), "AccessibleLabel",
     "AccessibleLabel is unknown on {type}; Studio rejects the whole paste with PA2108 (15.12.). Remove the line, a "
     "classic button is announced by its Text (PAPPS-20261215-WIN-01)"),
]

# Classic selection controls whose Items Studio does not resolve when read (12/2026): "'Items' is not recognized",
# for a combo box and a classic dropdown alike (PAPPS-20261207-WIN-01)
ITEMS_UNREADABLE = re.compile(r"^classic/(combobox|dropdown)@", re.I)
ITEMS_READ = re.compile(r"(?<![\w.'])('[^']+'|[A-Za-z_][A-Za-z0-9_]*)\.Items\b")


def _items_read(where: str, key: str, plain: str, own_type: str, types: dict[str, str], rep: Report) -> None:
    """Self.Items or <control>.Items: Studio does not resolve them; Filter(Self.Items, …) in DefaultSelectedItems gave
    "Error, Text" and lost the default selection (15.12.). An error in DefaultSelectedItems and wherever the Items of a
    classic combo box or dropdown are read."""
    for m in ITEMS_READ.finditer(plain):
        name = m.group(1).strip("'")
        if name.lower() == "self":
            read_type = own_type
        elif name.lower() in types:
            read_type = types[name.lower()]
        else:
            continue   # a record field or a control outside the checked files
        if key.lower() != "defaultselecteditems" and not ITEMS_UNREADABLE.match(read_type):
            continue
        rep.error(f"{where} :: {m.group(0)} is not readable in Studio (\"'Items' is not recognized\"); Filter("
                  f"{m.group(0)}, …) gave \"Error, Text\" and lost the default selection. Filter the projection itself: "
                  "=Filter(ForAll(SortByColumns(<list>, \"Title\") As entry, {Title: entry.Title}), Title = "
                  "<record>.<field>) (PAPPS-20261207-WIN-01)")
        return


def check(files: list[Path], versions: set[str] | None, sources: re.Pattern | None, rep: Report) -> tuple[int, int]:
    """Findings into the report; returns (controls, formulas)."""
    n_ctl = n_fx = 0
    filters = matched = 0
    parsed = []
    for path in files:
        lines = path.read_bytes().decode("utf-8-sig").splitlines()
        parsed.append((path, lines, *parse_yaml(lines)))
    types = {x["name"].lower(): x["type"] for _, _, controls, _ in parsed for x in controls}
    for path, lines, controls, props in parsed:
        short = path.name
        for n, key, reason in plain_scalars(lines):
            rep.error(f"{short} :: line {n} {key} :: {reason} in a one-line value; YAML rejects or cuts it, the paste "
                      "fails: write the value as a block scalar `|-` (references/yaml.md)")
        for ctl, key, value in props:
            n_fx += 1
            where = f"{short} :: {ctl}.{key}"
            if not value.startswith("="):
                rep.error(f"{where} :: value does not start with '='")
                continue
            f = value[1:]
            problem = brackets(f)
            if problem:
                rep.error(f"{where} :: {problem}")
            plain = re.sub(r'"([^"]|"")*"', '""', f)
            _items_read(where, key, plain, types.get(ctl.lower(), ""), types, rep)
            if ";;" in plain:
                rep.error(f"{where} :: ';;' in YAML; YAML is always en-US (comma format)")
            if key.lower() == "layoutmode":
                rep.error(f"{where} :: LayoutMode in YAML (auto layout only through Variant)")
            if re.search(r'Coalesce\([^()"]*,\s*""\)\s*=\s*""', f, re.I):
                rep.error(f'{where} :: Coalesce(x, "") = "": check with IsBlank(x) (PAPPS-20260930-MAC-02)')
            for m in re.finditer(r"\bIfError\(", plain):
                args = _args(_call(plain, m.end() - 1))
                if len(args) >= 2 and re.search(r"\.Run\(", args[0], re.I) and args[-1].strip().lower() == "blank()":
                    rep.warn(f"{where} :: IfError(<… .Run( …>, Blank()) swallows the cause; show FirstError.Message")
                    break
            for m in re.finditer(r"\b(Sum|Average)\(", plain):
                end = m.end() + len(_call(plain, m.end() - 1)) + 1
                joined = re.match(r"\s*&", plain[end:]) or re.search(r"&\s*$", plain[:m.start()])
                if joined and not re.search(r"Coalesce\(\s*$", plain[:m.start()], re.I):
                    rep.warn(f"{where} :: {m.group(1)}( joined with & shows no number for an empty table; "
                             f"write Coalesce({m.group(1)}(…), 0) (PAPPS-20261105-MAC-01)")
                    break
            if sources:
                for m in re.finditer(r"\bFilter\(", plain):
                    inner = _call(plain, m.end() - 1)
                    args = _args(inner)
                    filters += 1
                    if not sources.search(args[0]):
                        continue
                    matched += 1
                    if re.search(r"IsBlank\([^()]*\)\s*\|\|", inner, re.I):
                        rep.warn(f"{where} :: Filter({args[0].strip()}, … IsBlank(x) || …) breaks delegation (PAPPS-20261006-MAC-01)")
                        break
                    if re.search(r"\.Value\s*<>", inner, re.I):
                        rep.warn(f"{where} :: Filter({args[0].strip()}, … .Value <> …) breaks delegation on a choice column; "
                                 "join = with || over the allowed values (PAPPS-20261024-WIN-01)")
                        break
                    if re.search(r"\s(exact)?in\s", inner, re.I):
                        rep.warn(f"{where} :: Filter({args[0].strip()}, … in …) is not delegable to SharePoint; the search "
                                 "sees only the first 500 to 2,000 items: StartsWith on a simple column "
                                 "(references/performance.md)")
                        break
                for m in re.finditer(r"\bSearch\(", plain):
                    args = _args(_call(plain, m.end() - 1))
                    if args and sources.search(args[0]):
                        rep.warn(f"{where} :: Search({args[0].strip()}, …) is not delegable to SharePoint; StartsWith in "
                                 "Filter( (references/performance.md)")
                        break
                run = plain.find(".Run(")
                if run >= 0 and not re.search(r"Refresh\(", plain, re.I):
                    for m in re.finditer(r"\bClearCollect\(", plain):
                        if m.start() < run:
                            continue
                        args = _args(_call(plain, m.end() - 1))
                        if len(args) >= 2 and sources.search(args[1]):
                            rep.warn(f"{where} :: ClearCollect(…, {args[1].strip()}) after .Run( without Refresh( (PAPPS-20260930-MAC-03)")
                            break
        for c, x in enumerate(controls):
            if x["type"] in ("Screen", ""):
                continue
            n_ctl += 1
            if versions is not None and x["type"].lower() not in versions:
                rep.error(f"{short} :: {x['name']} :: {x['type']} not in the version table (probe)")
            props_lower = {k.lower(): v for k, v in x["props"].items()}
            if x["type"].lower().startswith("groupcontainer@"):
                if "radiustopleft" not in props_lower or "borderthickness" not in props_lower:
                    rep.warn(f"{short} :: {x['name']} :: container without Radius/BorderThickness; Studio sets rounding "
                             "and border (PAPPS-20260930-MAC-04)")
                if "true" in props_lower.get("layoutwrap", "").lower():
                    child_indent = -1
                    for k in range(c + 1, len(controls)):
                        if controls[k]["indent"] <= x["indent"]:
                            break
                        if child_indent < 0:
                            child_indent = controls[k]["indent"]
                        child_props = {kk.lower(): v for kk, v in controls[k]["props"].items()}
                        if (controls[k]["indent"] == child_indent and controls[k]["type"].lower().startswith("groupcontainer@")
                                and "vertical" in child_props.get("layoutdirection", "").lower()):
                            rep.warn(f"{short} :: {x['name']} :: LayoutWrap with vertical child containers; the bar was "
                                     "invisible after pasting (PAPPS-20261007-MAC-01)")
                            break
            for pattern, prop, reason in UNKNOWN_PROPERTIES:
                if pattern.search(x["type"]) and prop.lower() in props_lower:
                    rep.error(f"{short} :: {x['name']} :: {reason.format(type=x['type'])}")
            if "combobox@" in x["type"].lower():
                _combo_box(short, x, props_lower, sources, rep)
                toggle = ("after every paste toggle IsSearchable in the Studio formula bar: false, Enter, true; without "
                          "it the box showed 15 blank rows, typing Items again did not heal it (PAPPS-20261024-WIN-01); "
                          if x["type"].lower().startswith("classic/combobox@") else "")
                rep.info(f"{short} :: {x['name']} :: combo box: {toggle}check DisplayFields after every paste; with a "
                         "collection as Items prefer a checkbox list (PAPPS-20260930-MAC-01)")
    if sources and filters and not matched:
        rep.warn("delegation not checked: no Filter( reads a data source that matches the sources; name the lists with --sources")
    return n_ctl, n_fx
