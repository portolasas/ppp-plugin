"""Office Scripts (entwurf/OFFICE_SCRIPTS.md): find the Node of VS Code and its TypeScript (OS-4), check, describe and
run a script locally with tools/osts/runner.js (OS-2, OS-3, OS-6), read and write the workbook of a run, build and read
.osts files (OS-9), create a script from a pattern (OS-8), and read the parameters of main for ppp verify C15 and
wdl_sim (OS-7)."""
from __future__ import annotations

import base64
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .project import ToolError

TOOLS = Path(__file__).resolve().parent.parent / "osts"
RUNNER = TOOLS / "runner.js"
TYPINGS = (TOOLS / "office-scripts-docs.d.ts", TOOLS / "globals.d.ts")
PATTERNS = Path(__file__).resolve().parent.parent.parent / "templates" / "office-scripts"
FOLDER = Path("components") / "office-scripts"
RESPONSE_LIMIT = 5 * 1024 * 1024      # Excel requests and responses (platform limits) [D]
PARAMETER_LIMIT = 30_000_000          # parameters of Run script [D]
FLOW_SECONDS = 120                    # synchronous call of a flow [D]
OSTS_VERSION = "0.3.0"                # as Excel writes it in 2026; uploading a built file is [O] (OS-9)
BLOCKED = ("gruppenrichtlinie", "group policy", "blocked by your system administrator", "applocker")
NO_RUNTIME = ("No Node for Office Scripts: ppp osts runs the Node and the TypeScript that come with VS Code (Code.exe). "
              "Install VS Code, or set PPP_NODE (node or Code.exe) and PPP_TYPESCRIPT (typescript.js).")
# without VS Code (Claude-VM, 14.12.2026): the folder of the user where npm puts a TypeScript of its own for ppp
OWN_TYPESCRIPT = Path.home() / ".local" / "lib" / "ppp-typescript"
TS_INSTALL = f"npm install --prefix {OWN_TYPESCRIPT} typescript@6"
TESTED_TS = "6.0.3"   # runner.js needs lib/typescript.js, the compiler API in JavaScript (TypeScript 6 and earlier)


# ------------------------------------------------------------------ runtime (OS-4)
def _vscode_roots() -> list[Path]:
    if sys.platform == "win32":
        bases = [(os.environ.get("LOCALAPPDATA"), "Programs"), (os.environ.get("ProgramFiles"), ""),
                 (os.environ.get("ProgramFiles(x86)"), "")]
        return [Path(b) / sub / "Microsoft VS Code" for b, sub in bases if b]
    if sys.platform == "darwin":
        return [Path("/Applications/Visual Studio Code.app"), Path.home() / "Applications" / "Visual Studio Code.app"]
    return [Path("/usr/share/code"), Path("/snap/code/current/usr/share/code"), Path("/opt/visual-studio-code")]


def _exe(root: Path) -> Path | None:
    names = {"win32": ["Code.exe"], "darwin": ["Contents/MacOS/Electron", "Contents/MacOS/Code"]}.get(sys.platform, ["code"])
    return next((root / n for n in names if (root / n).is_file()), None)


def _typescript(root: Path) -> Path | None:
    tail = "extensions/node_modules/typescript/lib/typescript.js"
    found = [p for pattern in (f"*/resources/app/{tail}", f"resources/app/{tail}", f"Contents/Resources/app/{tail}")
             for p in root.glob(pattern)]
    # commit folders are hashes: the newest by time, an older one may stay behind after an update
    return max(found, key=lambda p: p.stat().st_mtime) if found else None


def _found_roots() -> list[Path]:
    """The folders of VS Code where ppp setup finds its command line (code on PATH, code.cmd, Code.exe with cli.js)."""
    from . import vscode
    try:
        command = vscode.code_command()
    except OSError:
        command = None
    path = Path(command[0]).resolve() if command else None
    return [p for p in ([path.parent] + list(path.parents)[:5]) if p.is_dir()] if path else []


def _npm_root() -> Path | None:
    """The global node_modules of npm (npm root -g), or None without npm."""
    npm = shutil.which("npm")
    if not npm:
        return None
    try:
        out = subprocess.run([npm, "root", "-g"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                             timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    line = out.stdout.strip().splitlines()[-1:] if out.returncode == 0 else []
    return Path(line[0]) if line else None


def _package_version(package: Path) -> str:
    try:
        return str(json.loads((package / "package.json").read_text(encoding="utf-8")).get("version", "?"))
    except (OSError, ValueError, AttributeError):
        return "?"


def _major(version: str) -> int:
    m = re.match(r"(\d+)\.", version)
    return int(m.group(1)) if m else 0


def _fallback_packages() -> list[Path]:
    """Folders of the package typescript outside VS Code: the own one of ppp, then the global one of npm."""
    found = [OWN_TYPESCRIPT / "node_modules" / "typescript"]
    root = _npm_root()
    if root:
        found.append(root / "typescript")
    return found


def _native(package: Path) -> ToolError:
    return ToolError(f"TypeScript {_package_version(package)} in {package} is the native version (TypeScript 7 and later) "
                     f"without lib/typescript.js; ppp osts needs TypeScript 6 (tested with {TESTED_TS}): {TS_INSTALL}, "
                     "or set PPP_TYPESCRIPT to the lib/typescript.js of a TypeScript 6.")


def _usable(ts: Path) -> Path:
    """ts itself, or a ToolError when it is a TypeScript 7 and later (Claude-VM, 14.12.2026: npm latest is 7.0.2)."""
    package = ts.parent.parent
    if ts.is_file() and _major(_package_version(package)) >= 7:
        raise _native(package)
    return ts


def runtime() -> tuple[list[str], dict, Path]:
    """(command that starts Node, its environment, typescript.js): PPP_NODE and PPP_TYPESCRIPT first, then VS Code;
    without VS Code node on PATH and a TypeScript in ~/.local/lib/ppp-typescript or in the global folder of npm."""
    node = os.environ.get("PPP_NODE")
    ts = Path(os.environ["PPP_TYPESCRIPT"]) if os.environ.get("PPP_TYPESCRIPT") else None
    given = ts
    exe = Path(node) if node else None
    for root in _vscode_roots() + _found_roots():
        if exe and ts:
            break
        if root.exists():
            exe = exe or _exe(root)
            ts = ts or _typescript(root)
    if exe is None and shutil.which("node"):
        exe = Path(shutil.which("node"))
    if exe is None or not exe.is_file():
        raise ToolError(NO_RUNTIME + (f" PPP_NODE names {node}, which does not exist." if node else ""))
    if given is not None and not given.is_file():
        # a TypeScript 7 named by its folder or by the lib/typescript.js it no longer has
        for package in (given, given.parent.parent):
            if (package / "package.json").is_file() and _major(_package_version(package)) >= 7:
                raise _native(package)
        raise ToolError(NO_RUNTIME + f" PPP_TYPESCRIPT names {given}, which does not exist.")
    native = None
    if ts is None:
        for package in _fallback_packages():
            candidate = package / "lib" / "typescript.js"
            if candidate.is_file() and _major(_package_version(package)) < 7:
                ts = candidate
                break
            if native is None and (package / "package.json").is_file() and _major(_package_version(package)) >= 7:
                native = package
    if ts is None or not ts.is_file():
        if native is not None:
            raise _native(native)
        raise ToolError(NO_RUNTIME + f" No typescript.js found beside VS Code, in {OWN_TYPESCRIPT} or in the global "
                                     f"folder of npm; without VS Code: {TS_INSTALL}.")
    ts = _usable(ts)
    env = dict(os.environ)
    if exe.stem.lower() not in ("node", "nodejs"):
        env["ELECTRON_RUN_AS_NODE"] = "1"  # VS Code and its Electron act as Node
    return [str(exe)], env, ts


def typescript_version(ts: Path) -> str:
    return _package_version(ts.parent.parent)


def _call(mode: str, script: Path, **extra) -> dict:
    command, env, ts = runtime()
    if not script.is_file():
        raise ToolError(f"Script not found: {script}")
    request = {"mode": mode, "typescript": str(ts), "typings": [str(p) for p in TYPINGS], "script": str(script.resolve()),
               **extra}
    with tempfile.TemporaryDirectory(prefix="ppp-osts-") as tmp:
        req, res = Path(tmp) / "request.json", Path(tmp) / "response.json"
        req.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        limit = (extra.get("timeoutMs") or 300_000) / 1000 + 120
        try:
            proc = subprocess.run([*command, str(RUNNER), str(req), str(res)], env=env, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=limit)
        except subprocess.TimeoutExpired:
            raise ToolError(f"ppp osts {mode}: no answer from Node within {int(limit)} s") from None
        except OSError as ex:
            raise ToolError(f"ppp osts {mode}: Node did not start ({command[0]}): {ex}") from ex
        output = (proc.stderr or "") + (proc.stdout or "")
        if any(b in output.lower() for b in BLOCKED):
            raise ToolError(f"A group policy blocks {command[0]}: {output.strip()[-300:]}")
        if not res.is_file():
            raise ToolError(f"ppp osts {mode}: the runner gave no answer (exit code {proc.returncode}): {output.strip()[-600:]}")
        response = json.loads(res.read_text(encoding="utf-8"))
    if "fatal" in response:
        raise ToolError(f"ppp osts {mode}: the runner failed: {response['fatal'][:1200]}")
    response["typescript"] = typescript_version(ts)
    return response


def check(script: Path) -> dict:
    """Findings and the signature of main (OS-2)."""
    return _call("check", script)


def run(script: Path, params: dict, workbook: dict | None = None, no_check: bool = False, timeout: float = 300) -> dict:
    """Run main locally as the connector does (OS-3); response["run"] holds result, logs, duration and the workbook."""
    return _call("run", script, params=params, workbook=workbook, noCheck=no_check, timeoutMs=int(timeout * 1000))


# ------------------------------------------------------------------ parameters of main without Node (C15, wdl_sim)
def _strip_comments(text: str) -> str:
    """The text without comments; texts in quotes stay as they are ("https://…" holds no comment)."""
    out, i, quote = [], 0, None
    while i < len(text):
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < len(text):
                out.append(text[i + 1])
                i += 1
            elif ch == quote:
                quote = None
        elif ch in "\"'`":
            quote = ch
            out.append(ch)
        elif text.startswith("//", i):
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            out.append(" ")
            i = len(text) if end < 0 else end + 2
            continue
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def main_params(text: str) -> list[tuple[str, bool]] | None:
    """(name, required) of each parameter of main after the workbook, read from the text; None without main."""
    text = _strip_comments(text)
    m = re.search(r"\bfunction\s+main\s*\(", text)
    if not m:
        return None
    depth, i, start = 1, m.end(), m.end()
    quote = None
    while i < len(text) and depth:
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = None
        elif ch in "\"'`":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        i += 1
    inner = _strip_comments(text[start:i - 1])
    parts, depth, current, quote, escaped, angle = [], 0, "", None, False, 0
    for ch in inner:
        if quote:  # a default value in quotes may hold commas and brackets
            current += ch
            escaped = ch == "\\" and not escaped
            if ch == quote and not escaped:
                quote = None
            continue
        if ch in "\"'`":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "<" and re.search(r"[\w$]$", current):
            angle += 1  # Array<…>, not a comparison
        elif ch == ">" and angle and not current.endswith("="):
            angle -= 1
        if ch == "," and depth == 0 and angle == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    parts.append(current)
    out = []
    for part in [p.strip() for p in parts if p.strip()][1:]:
        name = re.match(r"(\w+)", part)
        if name:
            rest = part[name.end():].lstrip()
            bare = re.sub(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|`[^`]*`", "''", rest)  # no = inside quotes
            out.append((name.group(1), not bare.startswith("?") and "=" not in re.sub(r"=>|[<>!=]=", "", bare)))
    return out


def scripts(root: Path) -> dict[str, list[tuple[str, bool]]]:
    """The scripts of components/office-scripts/ with the parameters of their main."""
    folder = root / FOLDER
    found = {}
    for p in sorted(folder.glob("*.ts")) if folder.is_dir() else []:
        params = main_params(p.read_text(encoding="utf-8-sig"))
        if params is not None:
            found[p.name] = params
    return found


def matching(available: dict[str, list[tuple[str, bool]]], given: set[str]) -> list[str]:
    """The scripts whose parameters fit the names a Run script action passes: no unknown name, every required one."""
    return [name for name, params in available.items()
            if given <= {n for n, _ in params} and {n for n, req in params if req} <= given]


# ------------------------------------------------------------------ the workbook of a run (OS-6)
EPOCH = dt.datetime(1899, 12, 30)


def _serial(value) -> float:
    if isinstance(value, dt.datetime):
        return (value - EPOCH).total_seconds() / 86400
    if isinstance(value, dt.date):
        return float((value - EPOCH.date()).days)
    if isinstance(value, dt.time):
        return (value.hour * 3600 + value.minute * 60 + value.second) / 86400
    if isinstance(value, dt.timedelta):
        return value.total_seconds() / 86400
    return value


def load_workbook(path: Path) -> dict:
    """A workbook for ppp osts run from a JSON file of the runner's format or from an .xlsx/.xlsm (values, formulas as
    text, tables, named ranges; dates as serial numbers, as getValues() gives them)."""
    if path.suffix.lower() == ".json":
        return json.loads(path.read_text(encoding="utf-8-sig"))
    if path.suffix.lower() not in (".xlsx", ".xlsm"):
        raise ToolError(f"A workbook for ppp osts run is an .xlsx, .xlsm or .json file: {path.name}")
    try:
        import openpyxl
    except ImportError:
        raise ToolError("Reading an .xlsx needs openpyxl: install it after the user agreed with ppp setup --install.") from None
    formulas = openpyxl.load_workbook(path, data_only=False)
    values = openpyxl.load_workbook(path, data_only=True)
    data = {"name": path.name, "sheets": [], "tables": [], "names": []}
    for ws in formulas.worksheets:
        cached = values[ws.title]
        grid, found, formats = [], {}, {}
        for row in ws.iter_rows():
            for cell in row:
                if cell.number_format and cell.number_format != "General":
                    formats[cell.coordinate] = cell.number_format
                v = cell.value
                if v is None:
                    continue
                while len(grid) < cell.row:
                    grid.append([])
                line = grid[cell.row - 1]
                while len(line) < cell.column:
                    line.append("")
                if isinstance(v, str) and v.startswith("="):
                    found[cell.coordinate] = v
                    v = cached[cell.coordinate].value
                    v = "" if v is None else v
                line[cell.column - 1] = _serial(v) if not isinstance(v, (str, int, float, bool)) else v
        data["sheets"].append({"name": ws.title, "values": grid, "formulas": found, "numberFormats": formats})
        for table in ws.tables.values():  # items() gives (name, ref) as texts
            data["tables"].append({"name": table.displayName, "sheet": ws.title, "range": table.ref,
                                   "totals": bool(table.totalsRowCount)})
    for name, defined in getattr(formulas.defined_names, "items", lambda: [])():
        for sheet, ref in defined.destinations:
            data["names"].append({"name": name, "sheet": sheet, "range": ref.replace("$", "")})
    return data


def save_workbook(state: dict, target: Path, source: Path | None = None) -> None:
    """The workbook after a run: JSON, or an .xlsx (a copy of the source with its formatting, values and formulas of
    the run, tables resized or added)."""
    if target.suffix.lower() == ".json":
        target.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return
    try:
        import openpyxl
        from openpyxl.worksheet.table import Table
    except ImportError:
        raise ToolError("Writing an .xlsx needs openpyxl: install it after the user agreed with ppp setup --install.") from None
    wb = openpyxl.load_workbook(source) if source and source.suffix.lower() in (".xlsx", ".xlsm") else openpyxl.Workbook()
    keep = {s["name"] for s in state["sheets"]}
    for ws in list(wb.worksheets):
        if ws.title not in keep:
            wb.remove(ws)
    for s in state["sheets"]:
        ws = wb[s["name"]] if s["name"] in wb.sheetnames else wb.create_sheet(s["name"])
        for row in ws.iter_rows():
            for cell in row:
                if not isinstance(cell, openpyxl.cell.cell.MergedCell):
                    cell.value = None
        for r, row in enumerate(s["values"], 1):
            for c, v in enumerate(row, 1):
                if v != "":
                    ws.cell(r, c, v)
        for coordinate, formula in s.get("formulas", {}).items():
            ws[coordinate] = formula
        wanted = {t["name"]: t for t in state["tables"] if t["sheet"] == s["name"]}
        for name in list(ws.tables):
            if name in wanted:
                table = ws.tables[name]
                table.ref = wanted.pop(name)["range"]
                if table.autoFilter is not None:
                    table.autoFilter.ref = table.ref
            else:
                del ws.tables[name]
        for name, t in wanted.items():
            ws.add_table(Table(displayName=name, ref=t["range"]))
    if not wb.worksheets:
        raise ToolError("The workbook after the run has no worksheet.")
    wb.save(target)


# ------------------------------------------------------------------ .osts (OS-9)
def parameter_info(signature: dict) -> dict:
    """parameterInfo as Excel writes it (version 1): order, JSON schemas of the parameters and the result, comments."""
    params = signature.get("params") or []
    if params:
        properties = {}
        for p in params:
            schema = dict(p["schema"])
            if "default" in p:
                schema["default"] = p["default"]
            properties[p["name"]] = schema
        schema = {"type": "object", **({"required": [p["name"] for p in params if p["required"]]}
                                       if any(p["required"] for p in params) else {}), "properties": properties}
    else:
        schema = {"type": "object", "default": {}, "x-ms-visibility": "internal"}
    returns = signature.get("returns")
    return {"version": 1,
            "originalParameterOrder": [{"name": p["name"], "index": i} for i, p in enumerate(params)],
            "parameterSchema": schema,
            "returnSchema": {"type": "object", "properties": {"result": returns} if returns is not None else {}},
            "signature": {"comment": signature.get("comment", ""),
                          "parameters": [{"name": "workbook", "comment": ""}]
                          + [{"name": p["name"], "comment": p.get("comment", "")} for p in params]}}


def osts_text(body: str, signature: dict, description: str = "") -> str:
    data = {"version": OSTS_VERSION, "body": body, "description": description, "noCodeMetadata": "",
            "parameterInfo": json.dumps(parameter_info(signature), ensure_ascii=False, separators=(",", ":")),
            "apiInfo": json.dumps({"variant": "synchronous", "variantVersion": 2}, separators=(",", ":"))}
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def read_osts(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as ex:
        raise ToolError(f"{path.name} is no .osts (not JSON): {ex}") from ex
    if not isinstance(data, dict) or not isinstance(data.get("body"), str):
        raise ToolError(f"{path.name} is no .osts: it has no body with the code")
    return data


# ------------------------------------------------------------------ new script from a pattern (OS-8)
PATTERN_NAMES = ("adapter", "table-read", "table-write", "compute")
NAME = re.compile(r"[a-z][a-z0-9]*(?:[_-][a-z0-9]+)*")


def new(root: Path, name: str, pattern: str, title: str | None = None, since: str = "") -> list[str]:
    """components/office-scripts/<name>.ts from a pattern, and its row in the inventory."""
    if pattern not in PATTERN_NAMES:
        raise ToolError(f"Pattern must be one of {', '.join(PATTERN_NAMES)}")
    stem = name[:-3] if name.endswith(".ts") else name
    if not NAME.fullmatch(stem):
        raise ToolError(f"Script name {stem!r}: lower case letters and digits, parts joined by _ or -, e.g. read_orders")
    folder = root / FOLDER
    readme = folder / "README.md"
    created = []
    if not readme.is_file():
        try:
            modules = json.loads((root / "project.json").read_text(encoding="utf-8-sig")).get("modules") or []
        except (OSError, ValueError):
            modules = []
        if "office-scripts" not in modules:
            raise ToolError('The module office-scripts is not in project.json: add it to "modules" after the user agreed, '
                            "then ppp osts new creates its inventory.")
        folder.mkdir(parents=True, exist_ok=True)
        readme.write_bytes((PATTERNS.parent / "components" / "office-scripts" / "README.md").read_bytes())
        created.append(f"{FOLDER.as_posix()}/README.md")
    target = folder / f"{stem}.ts"
    if target.exists():
        raise ToolError(f"Exists already: {FOLDER.as_posix()}/{target.name}")
    title = title or stem.replace("_", " ").replace("-", " ").capitalize()
    text = (PATTERNS / f"{pattern}.ts").read_text(encoding="utf-8").replace("{{title}}", title)
    target.write_bytes(text.encode("utf-8"))
    params = ", ".join(f"`{n}`" for n, _ in main_params(text) or [])
    row = f"| [{target.name}]({target.name}) | `{title}.osts` | {params} | `Result`: status, message, … | {since or '<package>'} |"
    lines = readme.read_text(encoding="utf-8").split("\n")
    head = next((i for i, line in enumerate(lines) if line.startswith("| Script")), None)
    if head is None or head + 1 >= len(lines) or not lines[head + 1].startswith("|"):
        raise ToolError(f"{FOLDER.as_posix()}/README.md has no table '| Script | …'; add the row by hand: {row}")
    end = head + 2
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    lines.insert(end, row)
    readme.write_bytes("\n".join(lines).encode("utf-8"))
    return [f"Created {', '.join(created + [FOLDER.as_posix() + '/' + target.name])} (pattern {pattern}) and its row in README.md.",
            f"Next: fill in the rules, ppp osts check {FOLDER.as_posix()}/{target.name}, then ppp osts run with a real "
            "file or workbook; complete the row (file in the library, returns, since)."]


# ------------------------------------------------------------------ parameters given on the command line
def parse_params(pairs: list[str], files: list[str], texts: list[str], given: str | None, base: Path) -> dict:
    """--params (a JSON object or a file with one), --param name=value (JSON if it parses, else text), --file name=path
    (its content as base64, as "Get file content" gives $content) and --text name=path (its content as text)."""
    params: dict = {}
    if given:
        path = Path(given) if Path(given).is_absolute() else base / given
        source = path.read_text(encoding="utf-8-sig") if not given.lstrip().startswith("{") and path.is_file() else given
        try:
            loaded = json.loads(source)
        except ValueError as ex:
            raise ToolError(f"--params is neither a JSON object nor a file with one: {ex}") from ex
        if not isinstance(loaded, dict):
            raise ToolError("--params must be a JSON object: {\"name\": value}")
        params.update(loaded)
    for kind, items in (("param", pairs), ("file", files), ("text", texts)):
        for item in items:
            name, sep, value = item.partition("=")
            if not sep or not name:
                raise ToolError(f"--{kind} {item!r}: write name=value")
            if kind == "param":
                try:
                    params[name] = json.loads(value)
                except ValueError:
                    params[name] = value
                continue
            path = Path(value) if Path(value).is_absolute() else base / value
            if not path.is_file():
                raise ToolError(f"--{kind} {name}: file not found: {path}")
            params[name] = base64.b64encode(path.read_bytes()).decode("ascii") if kind == "file" \
                else path.read_bytes().decode("utf-8-sig")
    size = len(json.dumps(params, ensure_ascii=False).encode("utf-8"))
    if size > PARAMETER_LIMIT:
        raise ToolError(f"The parameters are {size:,} bytes; Run script takes at most {PARAMETER_LIMIT:,} (28.6 MB).")
    return params
