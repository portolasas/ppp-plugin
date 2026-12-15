"""Command line `ppp` with subcommands. Exit codes: 0 done, 1 check found errors, 2 tool error."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from . import VERSION, canvas, flows, gitutil, importlog, pbi, project, solution, storage, structure, tenant, walk
from .project import ToolError, find_root, load_config, solution_dir
from .report import Report
from .verify import verify

EPILOG = "Exit codes: 0 done, 1 errors found, 2 tool error."


def _split(value: str) -> list[str]:
    return [s.strip() for s in value.split(",") if s.strip()]


def cmd_unpack(a) -> int:
    root = find_root(a.project)
    zip_path = Path(a.zip).resolve()
    if not zip_path.is_file():
        raise ToolError(f"ZIP not found: {zip_path}")
    code = _take_export(root, zip_path, force=a.force, no_commit=a.no_commit, message=a.message)
    if code == 0 and not a.no_commit:
        from . import connected     # a connected project where pac does not work here: the export fetched by hand counts
        info = solution.zip_manifest(zip_path)
        importlog.mark_exported(root, info["uniqueName"], info["version"], "unpack", only_version=True)
    return code


def _take_export(root: Path, zip_path: Path, *, force: bool = False, no_commit: bool = False, message: str = "") -> int:
    """Take an export ZIP into solution/<UniqueName>/, show what changed against the last commit and commit it as
    'Export <name> <version>'. The one way an export enters the project, whoever fetched the ZIP."""
    info = solution.zip_manifest(zip_path)
    target = root / "solution" / info["uniqueName"]
    repo = gitutil.is_repo(root)
    if repo and target.exists():     # never, not even with --force (LEITPLANKEN L-8): uncommitted work has no other copy
        dirty = gitutil.git(root, "status", "--porcelain", "--", gitutil.rel(root, target)).decode().strip()
        if dirty:
            raise ToolError(f"Uncommitted changes in {gitutil.rel(root, target)} would be lost. Commit them first, or, when the "
                            f"user wants them gone, discard them with git restore -- {gitutil.rel(root, target)} after a card.")
    solution.unpack(zip_path, target)
    print(f"Unpacked {zip_path.name} to {gitutil.rel(root, target)}")
    kept = solution.keep_volatile(root, target) if repo else []
    if kept:
        print("Kept as committed, only values the server rewrites on every export differ: " + ", ".join(kept))
    note = structure.register_solution(root, info["uniqueName"])
    if note:
        print(note)
    print("\n".join(solution.summary(target)))
    warning = _publisher_warning(root, info["uniqueName"], target)
    if warning:
        print(warning)
    if not repo:
        print("Not a git repository: nothing committed.")
        return 0
    status = gitutil.git(root, "status", "--porcelain", "--untracked-files=all", "--", gitutil.rel(root, target)).decode()
    changes = [line.strip() for line in status.splitlines() if line.strip()]
    if not changes:
        print("Same content as the last commit.")
        return 0
    added = [c for c in changes if c.startswith("??")]
    if len(added) == len(changes) and not gitutil.tracked_files(root, "HEAD", target, missing_ok=True):
        print(f"New solution folder with {len(added)} files.")
    else:
        print(f"Changed against the last commit ({len(changes)}): M modified, D deleted, ?? added")
        for line in changes[:40]:
            print("  " + line)
        if len(changes) > 40:
            print(f"  … {len(changes) - 40} more")
    if no_commit:
        return 0
    message = message or f"Export {info['uniqueName']} {info['version']}"
    paths = [gitutil.rel(root, target)] + (["project.json"] if note else [])
    gitutil.git(root, "add", "-A", "--", *paths)
    gitutil.git(root, "commit", "-q", "-m", message, "--", *paths)
    print(f"Committed: {gitutil.describe(root, 'HEAD')}")
    return 0


def _publisher_warning(root: Path, name: str, folder: Path) -> str | None:
    """A WARNING line when the unpacked solution has another Publisher than project.json names. Nothing is changed."""
    try:
        named = load_config(root).get("publisher")
        found = solution.read_publisher(folder)
    except (ToolError, OSError, AttributeError):
        return None
    if not (isinstance(named, str) and named and found and found["uniqueName"] != named):
        return None
    return (f"WARNING solution {name} has the Publisher {found['uniqueName']}, project.json names {named}; project.json is "
            "unchanged: check which of the two is right")


def cmd_inventory(a) -> int:
    if a.path:
        path = Path(a.path)
        files = [path] if path.is_file() else sorted((path / "Workflows" if (path / "Workflows").is_dir() else path).glob("*.json"))
    else:
        root = find_root(a.project)
        folder = solution_dir(root, a.solution)
        files = [f for f in sorted((folder / "Workflows").glob("*.json")) if a.filter.lower() in f.name.lower()]
        main = project.solution_with_role(load_config(root), "main")
        # mode large: the package solution is the transfer solution, empty at first; the flows live in the main solution
        # (Erprobung 13.11., B2)
        if not files and not a.solution and main and main != folder.name and (root / "solution" / main).is_dir():
            files = sorted((root / "solution" / main / "Workflows").glob("*.json"))
            if any(a.filter.lower() in f.name.lower() for f in files):     # said, so no one edits a flow that is not packed
                print(f"From solution/{main}/: not in the package solution {folder.name}; ppp members <flow> adds it there.")
    files = [f for f in files if a.filter.lower() in f.name.lower()]
    if not files:
        raise ToolError("No flow matches.")
    for f in files:
        print("\n".join(flows.inventory(f)))
    return 0


def _base(root: Path, folder: Path, ref: str | None) -> str:
    if ref:
        return gitutil.git(root, "rev-parse", "--verify", ref + "^{commit}").decode().strip()
    return gitutil.base_commit(root, folder)


def cmd_verify(a) -> int:
    root = find_root(a.project)
    folder = solution_dir(root, a.solution)
    base = _base(root, folder, a.base)
    rep = verify(root, folder, base, allowed=_split(a.allowed), retry_none=_split(a.retry_none),
                 check_all=a.all, with_apps=a.with_apps, version_required=False)
    print(f"Base: {gitutil.describe(root, base)}")
    print(rep.text())
    return 1 if rep.errors else 0


def cmd_pack(a) -> int:
    root = find_root(a.project)
    folder = solution_dir(root, a.solution)
    from . import connected     # after an import the tenant's state is the base of the next package (VERBUNDEN VB-8)
    importlog.need_export(root, folder.name, "ppp pack")
    base = _base(root, folder, a.base)
    solution.pac()  # before the version changes
    info = solution.manifest((folder / "Other" / "Solution.xml").read_bytes())
    stem = f"{info['uniqueName']}_{a.version.replace('.', '_')}" + (f"_{a.label}" if a.label else "")
    out = root / "exchange" / f"{stem}_IMPORTABLE.zip"
    report_path = root / "exchange" / f"{stem}_REPORT.md"
    if out.exists():  # before the version changes, so a refused pack leaves the folder as it was (Erprobung 13.11.)
        raise ToolError(f"Target exists, not overwritten: {out}. Nothing was changed; pack with another version, or with "
                        f"--label for a second package of this version.")
    old = solution.set_version(folder, a.version)
    print(f"Version {old} -> {a.version}")
    rep = verify(root, folder, base, allowed=_split(a.allowed), retry_none=_split(a.retry_none),
                 check_all=a.all, with_apps=a.with_apps)
    # ppp import refuses a package packed before the last export: it checks this commit's history (VERBUNDEN VB-8)
    head = gitutil.git(root, "rev-parse", "--verify", "HEAD").decode().strip()
    lines = [f"Base: {gitutil.describe(root, base)}", f"Packed on: {head}", rep.text()]
    if rep.errors:
        print("\n".join(lines))
        print("Not packed. The version stays set; fix the errors and run ppp pack again.")
        return 1
    solution.pack(folder, out)
    digest = solution.sha256(out)
    lines += ["", f"Package: {out.name}", f"SHA-256: {digest}"]
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    print(f"Report: {gitutil.rel(root, report_path)}")
    return 0


TOOLS = Path(__file__).resolve().parent.parent
BLOCKS = TOOLS / "blocks"
PACKAGES = {"yaml": "PyYAML", "docx": "python-docx"}  # module name -> PyPI package, where they differ
OWN_MODULES = {"playwright", "docx", "pptx", "pymupdf", "fitz", "PIL", "openpyxl"}  # installed by ppp setup --install


def _project_or_none(project: Path | None) -> Path | None:
    """The project, or None outside one. A --project that is none and the old copy ppp move left behind stay errors:
    neither falls back to the current folder (review 9.12.)."""
    try:
        return find_root(project)
    except ToolError as ex:
        if project is None and str(ex).startswith("Not a ppp project"):
            return None
        raise


def _here(what: str, command: str) -> Path:
    """The current folder for a command without a path outside a project, searched pbi.SEARCH_DEPTH levels deep. The
    home folder and a drive root are refused: the search would cover the disk ("Nothing found at None", colleague
    7.12.)."""
    cwd = Path.cwd().resolve()
    if cwd == Path.home().resolve() or cwd == Path(cwd.anchor):
        raise ToolError(f"No path given and no ppp project in {cwd}: give the folder with {what}, e.g. "
                        f"ppp {command} \"<folder>\", or run it in that folder.")
    print(f"Folder: {cwd} (no path given; searched {pbi.SEARCH_DEPTH} levels deep)")
    return cwd


def cmd_canvas(a) -> int:
    root = _project_or_none(a.project)
    if a.de is not None:
        return _formulas_de(root, a.de, a.out)
    here = not a.path and root is None
    target = Path(a.path) if a.path else (root / "components" / "power-apps" / "screens" if root else
                                          _here("the screen YAML", "canvas"))
    if not target.exists():
        raise ToolError(f"No screen YAML found at {target}. Give a folder or a .pa.yaml file.")
    if here:
        files = sorted(p for p in pbi.walk(target, pbi.SEARCH_DEPTH) if p.name.lower().endswith(".pa.yaml"))
    else:
        files = sorted(target.rglob("*.pa.yaml")) if target.is_dir() else [target]
    if a.versions == "none":
        versions_file = None
    elif a.versions:
        versions_file = Path(a.versions)
    else:
        own = root / "components" / "power-apps" / "generator" / "versionen.py" if root else None
        versions_file = own if own and own.is_file() else BLOCKS / "versionen.py"
    versions = canvas.allowed_versions(versions_file.read_text(encoding="utf-8")) if versions_file else None
    sources, rx = a.sources, None
    if sources is None and root:
        config = load_config(root)
        if config.get("mode") == "quick":   # the prefix is no list prefix there: the sources the screens read (SM-4)
            names = canvas.screen_sources(files)
            sources, rx = ", ".join(names), canvas.names_regex(names)
        else:
            sources = f"{config['prefix']}_*" if config.get("prefix") else ""
    rx = rx or canvas.sources_regex(sources or "")
    rep = Report("ppp canvas")
    n_ctl, n_fx = canvas.check(files, versions, rx, rep)
    lines = [f"[{lvl}]".ljust(8) + msg for lvl, msg in rep.lines]
    print("\n".join(lines[:a.max]))
    if len(lines) > a.max:
        print(f"... {len(lines) - a.max} more findings (--max {a.max})")
    print(f"Checked: {len(files)} files, {n_ctl} controls, {n_fx} formulas, {rep.count('INFO')} notes, "
          + (f"version table {versions_file.name} ({len(versions)} entries)" if versions_file else "without version table")
          + (f", sources {sources}" if rx else ", without sources (delegation and refresh not checked)"))
    print(rep.result())
    return 1 if rep.errors else 0


def cmd_pbi(a) -> int:
    limit = 2 if a.action == "show" else 1
    if len(a.args) > limit or (a.action == "show" and not a.args):
        raise ToolError("ppp pbi show NAME [PATH]" if a.action == "show" else f"ppp pbi {a.action} [PATH]: one path at most")
    name = a.args[0] if a.action == "show" else ""
    a.path = (a.args[1:] if a.action == "show" else a.args)[0] if len(a.args) == limit else ""
    root = _project_or_none(a.project)
    here = not a.path and root is None
    target = Path(a.path) if a.path else (root / "components" / "power-bi" if root else _here("the PBIP", f"pbi {a.action}"))
    if not target.exists():
        raise ToolError(f"Nothing found at {target}. Give a folder with a PBIP, a .pbip file or a .SemanticModel/.Report folder.")
    base = root or (target.parent if target.is_file() or target.suffix in (".SemanticModel", ".Report") else target)
    models, reports = pbi.load(target, pbi.SEARCH_DEPTH if here else None)
    if a.action == "show":
        lines, code = pbi.describe(models, reports, name, base.resolve())
        print("\n".join(lines[:a.max]))
        if len(lines) > a.max:
            print(f"... {len(lines) - a.max} more lines (--max {a.max})")
        return code
    if a.action == "list":
        lines = pbi.listing(models, reports, base.resolve())
        print("\n".join(lines[:a.max]))
        if len(lines) > a.max:
            print(f"... {len(lines) - a.max} more lines (--max {a.max})")
        return 0
    rep = Report("ppp pbi check")
    summary = pbi.check(models, reports, rep, base.resolve())
    lines = [f"[{lvl}]".ljust(8) + msg for lvl, msg in rep.lines]
    print("\n".join(lines[:a.max]))
    if len(lines) > a.max:
        print(f"... {len(lines) - a.max} more findings (--max {a.max})")
    print(summary)
    # "OK" read like an acceptance, while Desktop still failed (colleague 1.–8.12.): the line says what it covers
    print(rep.result() + ("" if rep.errors else "; static: names, structure and bindings; Desktop still loads the "
                                                 "model, evaluates M and DAX and draws the visuals"))
    return 1 if rep.errors else 0


def _osts_line(script: Path, base: Path, f: dict) -> str:
    where = f"{gitutil.rel(base, script) if base in script.parents else script.name}" + (f":{f['line']}:{f['col']}" if f.get("line") else "")
    return f"{where} [{f['rule']}] {f['message']}"


def _osts_signature(sig: dict | None) -> str:
    if not sig:
        return "no main"
    params = ", ".join(f"{p['name']}{'' if p['required'] else '?'}: {p['type']}" for p in sig["params"])
    return f"main(workbook{', ' + params if params else ''}){': ' + sig['returnType'] if sig.get('returns') is not None else ''}"


def _osts_report(rep: Report, script: Path, base: Path, response: dict) -> None:
    for f in response["findings"]:
        rep.add({"WARNING": "WARN"}.get(f["level"], f["level"]), _osts_line(script, base, f))
    errors = sum(f["level"] == "ERROR" for f in response["findings"])
    if not errors:
        rep.ok(f"{script.name}: {_osts_signature(response.get('signature'))}"
               + ("; result for Power Automate as body/result" if (response.get("signature") or {}).get("returns") is not None else ""))


def cmd_osts(a) -> int:
    """Office Scripts (entwurf/OFFICE_SCRIPTS.md OS-2, OS-3, OS-8, OS-9)."""
    from . import osts
    root = _project_or_none(a.project)
    base = root or Path.cwd()
    folder = base / osts.FOLDER

    def script_path(given: str, suffix: str = ".ts") -> Path:
        if not given:
            raise ToolError(f"ppp osts {a.action} needs the {suffix} file")
        path = Path(given)
        for candidate in (path, base / path, folder / path):
            if candidate.is_file():
                return candidate.resolve()
        raise ToolError(f"Not found: {given}")

    if len(a.target) > 1 and a.action != "check":
        raise ToolError(f"ppp osts {a.action} takes one file, not {len(a.target)}")
    target = a.target[0] if a.target else ""
    if a.action == "new":
        if not root:
            raise ToolError("ppp osts new works in a ppp project (project.json)")
        print("\n".join(osts.new(root, target, a.pattern, a.title, a.since)))
        return 0
    if a.action == "unpack":
        source = script_path(target, ".osts")
        data = osts.read_osts(source)
        out = Path(a.out) if a.out else source.with_suffix(".ts")
        if out.exists():
            raise ToolError(f"Exists already: {out}; give --out")
        out.write_bytes(data["body"].replace("\r\n", "\n").encode("utf-8"))
        print(f"Code of {source.name} (format {data.get('version', '?')}) written to {out}. Add it to the inventory and run "
              "ppp osts check.")
        return 0
    if a.action == "check":
        targets = [Path(t) for t in a.target] or [folder]
        files = []
        for t in targets:
            t = t if t.is_absolute() or t.exists() else base / t
            files += sorted(t.glob("*.ts")) if t.is_dir() else [t]
        if not files:
            raise ToolError(f"No .ts file in {', '.join(str(t) for t in targets)}")
        rep = Report("ppp osts check")
        version = ""
        for f in files:
            response = osts.check(f.resolve())
            version = response["typescript"]
            _osts_report(rep, f.resolve(), base.resolve(), response)
        lines = [f"[{lvl}]".ljust(8) + msg for lvl, msg in rep.lines]
        print("\n".join(lines[:a.max_findings]))
        if len(lines) > a.max_findings:
            print(f"... {len(lines) - a.max_findings} more findings")
        print(f"Checked {len(files)} scripts with TypeScript {version} of VS Code against the ExcelScript API "
              "(Office Scripts compile with 4.0.3).")
        print(rep.result())
        return 1 if rep.errors else 0

    script = script_path(target)
    rep = Report(f"ppp osts {a.action}")
    if a.action == "pack":
        response = osts.check(script)
        _osts_report(rep, script, base.resolve(), response)
        if rep.errors:
            print("\n".join(f"[{lvl}]".ljust(8) + msg for lvl, msg in rep.lines))
            print("Not packed: the check found errors.")
            print(rep.result())
            return 1
        name = a.name or _library_name(folder, script) or script.stem
        out = Path(a.out) if a.out else (root / "exchange" if root else script.parent) / f"{name}.osts"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(osts.osts_text(script.read_text(encoding="utf-8-sig"), response["signature"], a.description).encode("utf-8"))
        print("\n".join(f"[{lvl}]".ljust(8) + msg for lvl, msg in rep.lines))
        print(f"Packed {script.name} as {out} (format {osts.OSTS_VERSION}, parameters from main). Whether an uploaded .osts "
              "runs is open [O] until observed (skill office-scripts, references/library.md); the proven way is to paste "
              "the code in Excel.")
        return 0

    # run
    params = osts.parse_params(a.param, a.file, a.text, a.params, base)
    source = (Path(a.workbook) if Path(a.workbook).is_absolute() else base / a.workbook) if a.workbook else None
    workbook = osts.load_workbook(source) if source else None
    response = osts.run(script, params, workbook, timeout=a.timeout)
    _osts_report(rep, script, base.resolve(), response)
    ran = response.get("run") or {}
    if not ran.get("ran"):
        print("\n".join(f"[{lvl}]".ljust(8) + msg for lvl, msg in rep.lines))
        print(f"Not run: {ran.get('why', 'unknown')}.")
        print(rep.result())
        return 1
    seconds = ran["durationMs"] / 1000
    if ran.get("error"):
        err = ran["error"]
        rep.error(("Timeout: " if err.get("timeout") else "Runtime error: ") + (f"Line {err['line']}: " if err.get("line") else "")
                  + err["message"])
    else:
        size = ran.get("resultBytes", 0)
        if size > osts.RESPONSE_LIMIT:
            rep.error(f"The result is {size:,} bytes; Excel answers at most 5 MB (\"The response payload size has exceeded the "
                      "limit\"): return less or split the work over several calls")
        rep.ok(f"Ran main in {ran['durationMs']:.0f} ms locally: result {size:,} bytes, {len(ran['logs'])} log lines"
               + ("" if seconds < FLOW_SECONDS_HINT else f"; locally already {seconds:.0f} s, a flow stops after 120 s"))
        stats = (ran.get("workbook") or {}).get("stats") or {}
        if stats.get("formulasNotCalculated"):
            rep.info(f"{stats['formulasNotCalculated']} formulas written, not calculated locally (their values are \"\")")
        if stats.get("formatting"):
            rep.info(f"{stats['formatting']} formatting calls counted, not applied locally")
        if stats.get("textsConverted"):
            rep.info(f"{stats['textsConverted']} texts written as Excel reads them (a number, TRUE or FALSE, an ISO date, + or - "
                     "as a formula); to keep a text, set the number format @ first or pass the value with its type")
    print("\n".join(f"[{lvl}]".ljust(8) + msg for lvl, msg in rep.lines))
    for line in ran["logs"][:20]:
        print("  log " + line)
    if len(ran["logs"]) > 20:
        print(f"  ... {len(ran['logs']) - 20} more log lines")
    body = {"result": ran.get("result"), "logs": ran["logs"]}
    if a.out:
        Path(a.out).write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"body of the action (result, logs) written to {a.out}")
    if not ran.get("error"):
        text = json.dumps(ran.get("result"), ensure_ascii=False, indent=1)
        print("result: " + (text if len(text) <= a.max else text[:a.max] + f"\n... {len(text) - a.max:,} more characters (--out)"))
    if a.save:
        target = Path(a.save) if Path(a.save).is_absolute() else base / a.save
        osts.save_workbook(ran["workbook"] if ran.get("workbook") else {}, target, source)
        print(f"workbook after the run written to {target}")
    print(rep.result())
    return 1 if rep.errors else 0


FLOW_SECONDS_HINT = 60  # a local run this long leaves little room in the 120 s of a flow, which is slower


def _library_name(folder: Path, script: Path) -> str | None:
    """The file name in the library from the inventory row of the script, without .osts."""
    from . import structure
    readme = folder / "README.md"
    if not readme.is_file():
        return None
    for line in readme.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) > 1 and structure.SCRIPT_CELL.search(cells[0]) and structure.SCRIPT_CELL.search(cells[0]).group(1) == script.name:
            m = re.search(r"`?([^`|]+?)\.osts`?", cells[1])
            return m.group(1).strip() if m and "<" not in m.group(1) else None
    return None


def _formulas_de(root: Path | None, given: str, out_given: str) -> int:
    """ppp canvas --de (until 0.28.6 ppp formulas): App.Formulas from en-US to de-DE, brackets checked."""
    src = Path(given) if given else (root / "components" / "power-apps" / "theme" / "App.Formulas.en-US.txt" if root else None)
    if not src or not src.is_file():
        raise ToolError(f"App.Formulas in en-US not found: {src}")
    out = Path(out_given) if out_given else src.with_name(re.sub(r"\.en-US$", "", src.stem) + ".de-DE.txt")
    text = src.read_bytes().decode("utf-8-sig")
    de = canvas.to_de(text)
    out.write_bytes(de.encode("utf-8"))
    problem = canvas.brackets(text)
    print(f"[ERROR] formulas (en-US): {problem}" if problem else "[OK]    formulas (en-US): brackets and strings balanced")
    print(f"[OK]    de-DE written: {out} ({len(de)} characters)")
    return 1 if problem else 0


def cmd_run(a) -> int:
    """Run a project script with the central building blocks importable; the script's own folder comes first."""
    root = find_root(a.project)
    script = (root / a.script).resolve() if not Path(a.script).is_absolute() else Path(a.script)
    if not script.is_file():
        raise ToolError(f"Script not found: {script}")
    return _child(script, a.args, root, BLOCKS)


def _child(script: Path, args: list[str], root: Path, importable: Path) -> int:
    """Run a script in its own Python: unlike python -I it sees packages installed with --user."""
    path = os.pathsep.join(p for p in (str(importable), os.environ.get("PYTHONPATH", "")) if p)
    env = dict(os.environ, PYTHONPATH=path, PPP_PROJEKT=str(root), PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    proc = subprocess.run([sys.executable, "-B", str(script), *args], cwd=root, env=env,
                          stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    sys.stderr.write(proc.stderr)
    missing = re.search(r"ModuleNotFoundError: No module named '([A-Za-z0-9_]+)", proc.stderr)
    if proc.returncode and missing:
        name = missing.group(1)
        package = PACKAGES.get(name, name)
        if name in OWN_MODULES:  # a package of ppp itself: the setup installs it with the others it misses
            print(f"ppp: the module {name} is missing. Install it after the user agreed with ppp setup --install "
                  "(skill setup), which installs all packages ppp misses on this computer.", file=sys.stderr)
        else:
            print(f"ppp: the script needs the module {name}. If it is a package from PyPI ({package}), install it after "
                  f"the user agreed: \"{sys.executable}\" -m pip install --user {package}. "
                  "No virtual environment: group policies often block it.", file=sys.stderr)
    return proc.returncode


def _walk_path(root: Path, given: str) -> Path:
    path = Path(given) if Path(given).is_absolute() else root / given
    if not path.is_file():
        raise ToolError(f"Walk file not found: {path}")
    return path


def cmd_walk(a) -> int:
    import time
    began = time.time()  # the player counts its own start into the time it reports
    root = find_root(a.project)
    path = _walk_path(root, a.file)
    rep = walk.check_file(root, path)
    if a.check or rep.errors:
        print(rep.text())
        return 1 if rep.errors else 0
    loaded = walk.load(path)
    if walk.writes(loaded) and not a.allow_writes:
        print(rep.text())
        print("ERROR: this walk writes data. Confirm on a decision card what it creates, when, what its flows trigger "
              "and how the test data is removed, then run it with --allow-writes.", file=sys.stderr)
        return 1
    for level, message in rep.lines:
        if level == "WARN":
            print(f"[WARN]  {message}")
    from . import agent
    profile = Path(a.profile) if a.profile else walk.profile_dir(agent.PPP_HOME, loaded)
    # response bodies may hold personal data, so they stay outside git whatever the walk's "out" says
    work = root / "exchange" / "walks" / walk.name_of(path)
    diagnosis = work / "diagnosis.json" if a.diagnose else ""
    # a recording keeps apart from the pictures and their baseline
    out = work / "video" if a.video else walk.out_dir(root, path, loaded)
    work = out if a.video else work
    options = {"walk": str(path), "url": walk.resolved_url(root, str(loaded["url"])), "video": a.video, "out": str(out), "profile": str(profile), "diagnosis": str(diagnosis), "work": str(work),
               "screens": walk.screen_hashes(root, loaded),
               "channel": a.channel, "headless": a.headless, "timeout": a.timeout, "signin": a.signin,
               "first": a.first_viewport, "began": began}
    return _child(TOOLS / "child" / "walk_browser.py", [json.dumps(options)], root, TOOLS)


def _bippt(given: str) -> Path | None:
    """The generator bippt of the plugin bi-design: given, else from PPP_BIPPT, the plugins of Claude Code and VS Code, the
    plugin bi-design beside this one in the marketplace of ppp (since 0.27.0), or a clone of the repository bi-design
    beside the ppp repository (since 12.12.2026 the plugin lies in its plugin/bi-design); the newest one found."""
    if given:
        path = Path(given).expanduser()
        if not path.is_file():
            raise ToolError(f"bippt not found: {path}")
        return path
    if os.environ.get("PPP_BIPPT"):
        return _bippt(os.environ["PPP_BIPPT"])
    home = Path.home()
    roots = [home / ".claude" / "plugins", home / ".vscode", home / ".vscode-insiders",
             home / "Library" / "Application Support" / "Code", Path(os.environ.get("APPDATA", home)) / "Code"]
    found = [p for r in roots if r.is_dir() for p in r.glob("**/bi-design*/**/tools/bippt.py")]
    clone = TOOLS.parents[2] / "bi-design"  # since 12.12.2026 in plugin/bi-design; the former repository: root or plugin/
    beside = TOOLS.parent / "bi-design"     # PLUGIN PL-26: the folder lies in the released copy of ppp, enabled or not
    found += [p for p in (beside / "tools" / "bippt.py", clone / "plugin" / "bi-design" / "tools" / "bippt.py",
                          clone / "tools" / "bippt.py", clone / "plugin" / "tools" / "bippt.py") if p.is_file()]
    return max(found, key=lambda p: p.stat().st_mtime) if found else None


def cmd_guide(a) -> int:
    root = find_root(a.project)
    if a.files[0].endswith(".md"):
        if len(a.files) > 1:
            raise ToolError("A handbook in Markdown comes alone; it names its walks itself with <!-- walk: <name> -->")
        source = Path(a.files[0]) if Path(a.files[0]).is_absolute() else root / a.files[0]
        if not source.is_file():
            raise ToolError(f"Handbook not found: {source}")
        stem = source.stem + ("" if a.kind == "handbook" else f"-{a.kind}")
        if a.role:
            stem += "-" + walk.profile_dir(Path(), {"role": {"name": a.role}}).name.removeprefix("edge-profile-")
        if a.kind == "deck":
            target = Path(a.out) if a.out else Path("docs") / "training" / f"{stem}.pptx"
            options = {"root": str(root), "markdown": str(source), "out": str(root / target), "title": a.title,
                       "role": a.role, "language": structure.handbook_language(load_config(root)),
                       "bippt": "" if a.bippt == "-" else str(_bippt(a.bippt) or "")}
            return _child(TOOLS / "child" / "walk_deck.py", [json.dumps(options)], root, TOOLS)
        target = Path(a.out) if a.out else source.with_name(f"{stem}.docx")
        options = {"root": str(root), "markdown": str(source), "out": str(root / target), "title": a.title,
                   "template": _template(root, a.template), "role": a.role, "kind": a.kind,
                   "orientation": a.orientation,
                   "language": structure.handbook_language(load_config(root))}
        code = _child(TOOLS / "child" / "walk_word.py", [json.dumps(options)], root, TOOLS)
        return _word_fields(root / target, root) if code == 0 and a.word else code
    if a.kind != "handbook":
        raise ToolError("--kind needs a handbook in Markdown with chapters marked <!-- kind: quick|exercises -->; "
                        "a deck is built from the handbook in Markdown")
    paths = [_walk_path(root, name) for name in a.files]
    stem = ""
    if a.role:
        roles = {p: walk.role_name(walk.load(p)) for p in paths}
        paths = [p for p in paths if roles[p] == a.role]
        if not paths:
            raise ToolError(f"No walk for role {a.role}; roles in these walks: {', '.join(sorted(set(filter(None, roles.values())))) or 'none'}")
        stem = "-" + walk.profile_dir(Path(), {"role": {"name": a.role}}).name.removeprefix("edge-profile-")
    target = Path(a.out) if a.out else Path("docs") / "handbook" / f"{walk.name_of(paths[0])}{stem}.docx"
    options = {"root": str(root), "walks": [str(p) for p in paths], "out": str(root / target), "title": a.title,
               "template": _template(root, a.template), "orientation": a.orientation,
               "language": structure.handbook_language(load_config(root))}
    code = _child(TOOLS / "child" / "walk_word.py", [json.dumps(options)], root, TOOLS)
    return _word_fields(root / target, root) if code == 0 and a.word else code


def _word_fields(target: Path, root: Path) -> int:
    """Word updates table of contents and fields and saves; on Windows it also draws every page, and the child turns
    the pages into pictures in exchange/pages/<file>/ (user, 2026-12-01: always with --word, in the project)."""
    from . import word
    folder = root / "exchange" / "pages" / target.stem
    result = word.update(target, folder)
    if result.note:
        print(f"NOTE: {result.note}")
    if not result.drawn:
        return 0
    options = {"folder": str(folder), "pages": result.pages, "root": str(root)}
    return _child(TOOLS / "child" / "word_pages.py", [json.dumps(options)], root, TOOLS)


def _template(root: Path, given: str) -> str:
    """The template named, else the project's own docs/handbook/template.docx, else none: the neutral look. Never the
    template of bi-design by itself: its folder lies in every copy of ppp, chosen or not (PLUGIN PL-24, PL-26)."""
    if given:
        if not (root / given).is_file():
            raise ToolError(f"Template not found: {root / given}")
        return str(root / given)
    own = root / "docs" / "handbook" / "template.docx"
    return str(own) if own.is_file() else ""


def cmd_init(a) -> int:
    modules = _split(a.modules)
    connected = a.environment.strip().lower() != "offline"
    from . import agent, registry
    if a.from_quick:
        return _init_from_quick(a, modules)
    if a.mode == "quick":
        return _init_quick(a, modules, connected)
    missing = [flag for flag, value in (("--name", a.name), ("--prefix", a.prefix), ("--storage", a.storage)) if not value]
    if missing:
        raise ToolError("ppp init needs " + ", ".join(missing) + " (mode quick does without them: ppp init --mode quick).")
    root = Path(a.folder).resolve() if a.folder else Path.cwd()
    publisher, source = a.publisher.strip(), "--publisher"
    if not publisher:  # the developer's publisher from the settings of this computer, if there is one
        publisher, source = (agent.publisher_of(agent.read_settings()) or {}).get("uniqueName", ""), str(agent.SETTINGS)
    if a.role and not connected:
        raise ToolError("--role needs --environment <name>: an offline project has no environment.")
    lines = structure.init(root, a.name, a.prefix, modules, a.mode, a.language, a.solution or None, a.storage,
                           a.environment.strip() if connected else None, publisher=publisher or None, role=a.role,
                           exchange=a.exchange)
    print("\n".join(lines))
    if publisher:
        print(f"Publisher {publisher} in project.json (from {source}).")
    registry.note(root)
    rep = structure.check(root)
    print(rep.text())
    return 1 if rep.errors else 0


def _init_quick(a, modules: list[str], connected: bool) -> int:
    """ppp init --mode quick (SCHNELLMODUS SM-3, SM-4, SM-12, SM-13): in the given folder, else in the opened folder when it
    is a quick folder, else in <quickHome>/<solution>."""
    from . import agent, registry
    if a.publisher.strip():
        raise ToolError("Mode quick takes the Publisher from the solution only (SM-13): leave out --publisher.")
    if a.storage not in (None, "local") or a.exchange != "local":
        raise ToolError("A quick folder starts with storage local and exchange/ out of git; \"In GitHub ablegen\" switches later "
                        "with ppp storage github --remote <url>.")
    if a.role and not connected:
        raise ToolError("--role needs --environment <name>: an offline quick folder has no environment.")
    opened, elsewhere = Path.cwd(), None
    if a.folder:
        root = Path(a.folder).expanduser().resolve()
    else:
        elsewhere = structure.folder_problem(opened)
        if elsewhere and not (a.solution or a.name):
            raise ToolError(f"The opened folder is no quick folder: {elsewhere}. Give --solution <name>, and ppp init creates "
                            "<quickHome>/<name>.")
        root = structure.quick_folder(agent.quick_home(), a.solution or a.name) if elsewhere else opened
    lines = structure.init_quick(root, a.solution or None, a.name or None, a.prefix or None, modules,
                                 a.language, a.environment.strip() if connected else None, a.role)
    print("\n".join(lines))
    if elsewhere:
        print(f"Created outside the opened folder ({elsewhere}). Next, in this order: "
              + f"write the request into {root / 'CHANGE.md'} and commit there; then a card: open {root} and start a new chat "
              "there; after the answer the start prompt as a code block at the end of your reply. This chat goes no further.")
    registry.note(root)
    rep = structure.check(root)
    print(rep.text())
    return 1 if rep.errors else 0


def _init_from_quick(a, modules: list[str]) -> int:
    """ppp init --from-quick: take a quick folder up as a project (SM-8), with the facts of the intake card."""
    from . import registry
    missing = [flag for flag, value in (("--name", a.name), ("--prefix", a.prefix), ("--storage", a.storage)) if not value]
    if a.mode not in structure.PROJECT_MODES:
        missing.append("--mode small|medium")
    if missing:
        raise ToolError("ppp init --from-quick needs the facts of the intake card: " + ", ".join(missing) + ".")
    root = find_root(Path(a.folder) if a.folder else None)
    lines = structure.from_quick(root, a.name, a.prefix, modules, a.mode, a.language, a.storage)
    print("\n".join(lines))
    registry.note(root)
    rep = structure.check(root)
    print(rep.text())
    return 1 if rep.errors else 0


def cmd_setup(a) -> int:
    from . import agent, deps
    if a.models:
        from . import vscode
        if a.wait:  # the helper that models_step starts: waits for VS Code to close, writes, logs
            from datetime import datetime
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S} waiting for VS Code to close", flush=True)
            lines = vscode.wait_then_write()
            print("\n".join(f"{datetime.now():%Y-%m-%d %H:%M:%S} {line}" for line in lines), flush=True)
            return 0
        print("\n".join(deps.models_step()))
        return 0
    if (a.vscode or a.install) and sys.platform == "win32" and not agent.recorded_python():
        # fill the gap only: a Python recorded before stays, it may hold the packages (review 9.12.)
        python = agent.record_python()
        if python:
            agent.write_tool_call()
            print(f"Python for the VS Code hooks and the tool call: {python} (kept in {agent.PYTHON_FILE})", flush=True)
    if a.vscode:
        lines, ok = deps.setup_vscode()
        print("\n".join(lines), flush=True)
        found = deps.parts()
        print("\n".join(["", "ppp on this computer:", *deps.report(found)]))
        return 0 if ok and not any(p.required and not p.ok for p in found) else 1
    if a.install:
        lines, ok = deps.install(deps.parts())
        print("\n".join(lines), flush=True)
        found = deps.parts()
        print("\n".join(["", "ppp on this computer:", *deps.report(found)]))
        return 0 if ok and not any(p.required and not p.ok for p in found) else 1
    if not a.check:
        print("\n".join(agent.setup()))
        print()
    found = deps.parts()
    print("\n".join(["ppp on this computer:", *deps.report(found)]))
    return 1 if any(p.required and not p.ok for p in found) else 0


def cmd_settings(a) -> int:
    from . import agent
    options = {"uniqueName": a.publisher_name, "displayName": a.publisher_display, "prefix": a.publisher_prefix,
               "optionValuePrefix": a.publisher_option_prefix}
    given = {k: v for k, v in options.items() if v is not None}
    if a.publisher_from is not None and given:
        raise ToolError("--publisher-from takes all four values from the solution: not together with --publisher-name, "
                        "--publisher-display, --publisher-prefix or --publisher-option-prefix.")
    if a.publisher_from is not None:
        found = solution.read_publisher(Path(a.publisher_from).expanduser())
        if not found:
            raise ToolError(f"No <Publisher> block in {a.publisher_from}: give the folder of an unpacked solution or the path to "
                            "its Other/Solution.xml.")
        if found["optionValuePrefix"] is None:
            raise ToolError(f"The Publisher {found['uniqueName']} in {a.publisher_from} has no CustomizationOptionValuePrefix "
                            "that is a number.")
        given = {**found, "displayName": found["displayName"] or found["uniqueName"]}
    if not (a.language or a.guidance or a.sessions or a.backup or given or a.team or a.person or a.quick_home
            or a.report_to):
        current = agent.read_settings()
        print(f"{agent.SETTINGS}: {current}" if current else f"{agent.SETTINGS} is missing. "
              "Set it with --language <code> --guidance beginner|standard|experienced.")
        if current:
            found = agent.publisher_of(current)
            print(f"Publisher: {found['uniqueName']} ({found['displayName']}), prefix {found['prefix']}, option value prefix "
                  f"{found['optionValuePrefix']}" if found else "Publisher: not set. Set it with --publisher-name <UniqueName> "
                  "--publisher-prefix <prefix> --publisher-option-prefix <10000-99999> [--publisher-display <text>], or take it "
                  "from an unpacked solution with --publisher-from <folder or Other/Solution.xml>.")
        return 0
    saved = agent.write_settings(a.language, a.guidance, a.sessions, a.backup, given or None, a.team, a.person,
                                 a.quick_home, a.report_to)
    print(f"Saved {agent.SETTINGS}: {saved}")
    return 0


def cmd_check(a) -> int:
    from . import agent, connected, registry, situation, team
    root = find_root(a.project)
    try:    # first, before the fetch and the tenant: a long or cut output keeps them (KERNREGELN, review 26.11.)
        settings = agent.read_settings()
        rules = situation.text(root, load_config(root), settings)
        if rules and settings is None:     # the session start says it too; the core rules no longer (stage 2)
            rules += (f"- No settings on this computer ({agent.SETTINGS}): ask language of chat and cards and guidance "
                      "(beginner, standard, experienced) on one card, then ppp settings --language <code> --guidance <level>.\n")
        elif rules and isinstance(settings, dict):   # also without hooks, where the session start says nothing (review 27.11.)
            rules += (f"- Settings: chat and cards in {settings.get('language') or 'the user’s language'}, guidance "
                      f"{settings.get('guidance') or 'standard'}.\n")
    except (ToolError, OSError, ValueError):
        rules = ""
    if rules:
        print(rules, flush=True)
    registry.note(root)  # the register of this computer (HOME HO-3)
    update = agent.update_clone() or agent.update_copy()  # a clone pulls, a copy names its way (pilot 27.11.)
    rep = structure.check(root, update, agent.agent_note(),
                          settings_publisher=(agent.publisher_of(agent.read_settings()) or {}).get("uniqueName"))
    for level, message in connected.check_lines(root):  # a connected project: does the tenant still have what the project has?
        rep.add(level, message)
    for level, message in team.check_lines(root):  # a shared project: who else works on it, who holds it (HOME HO-13)
        rep.add(level, message)
    print(rep.text())
    return 1 if rep.errors else 0


def _project_alias(root: Path) -> str:
    """The alias of the project's environment for a message, also offline."""
    return load_config(root).get("environment") or "the project's environment"


def cmd_connect(a) -> int:
    from . import connected, move, publisher, tenant
    root = find_root(a.project)
    if a.target:    # a move target: only environments/<target>.json is written (ERWEITERUNGEN C.1)
        if a.role not in ("test", "production"):
            raise ToolError("ppp connect --target needs --role test or --role production: the role of the move target.")
        if not a.name:
            raise ToolError("ppp connect --target needs the display name of the move target: ppp connect \"<Name>\" --role "
                            "test|production --target.")
        if a.off or a.pac_direct or a.once:
            raise ToolError("ppp connect --target writes only environments/<target>.json: not together with --off, "
                            "--once or --pac-direct, which belong to project.json.")
        print("\n".join(move.connect_target(root, a.name, role=a.role, imports=a.imports)))
        return 0
    if a.pac_direct:    # project.json only, no tenant call; allow after its card
        if a.name or a.role or a.imports or a.off or a.once:
            raise ToolError("ppp connect --pac-direct stands alone: the connection is set by another ppp connect.")
        lines = connected.set_pac_direct(root, a.pac_direct, a.confirmed)
        print("\n".join(lines))
        return 1 if lines and lines[-1].startswith("CONFIRM FIRST") else 0
    if a.confirmed is not None and not a.off:
        raise ToolError("--confirmed belongs to --pac-direct or --off here.")
    if a.once and a.off:
        raise ToolError("--once connects for one task; --off ends it.")
    lines = connected.connect(root, a.name or None, a.role, off=a.off, imports=a.imports, once=a.once, confirmed=a.confirmed)
    if lines and lines[0].startswith("CONFIRM FIRST"):
        print("\n".join(lines))
        return 1
    if not a.off and load_config(root).get("mode") != "quick":  # the publisher of the settings there (ERWEITERUNGEN A.1);
        lines += publisher.connect_lines(root, tenant.environment(root))   # mode quick has the solution's only (SM-13)
    print("\n".join(lines))
    return 0


def cmd_export(a) -> int:
    from . import connected, move
    root = find_root(a.project)
    if a.environment:   # from a move target only a comparison (ERWEITERUNGEN C.1)
        if not a.compare:
            raise ToolError(f"the project's base comes from {_project_alias(root)}; ppp export --compare --environment {a.environment} "
                            "shows the difference.")
        if a.no_commit or a.force:
            raise ToolError("ppp export --compare --environment changes nothing: not together with --no-commit or --force.")
        return move.compare(root, a.environment, a.solution, a.wait)
    return connected.export(root, _take_export, a.solution, a.compare, a.no_commit, a.force, a.wait)


def cmd_import(a) -> int:
    from . import connected, move, publisher
    root = find_root(a.project)
    if a.create and load_config(root).get("mode") == "quick":
        raise ToolError("Mode quick changes an existing solution and creates none (SM-13). A new solution makes this a project: "
                        "ppp init --from-quick.")
    if a.create:        # an empty first solution with the publisher of the settings (ERWEITERUNGEN A.1)
        given = [flag for flag, on in (("a package", a.package), ("--restore", a.restore), ("--environment", a.environment),
                                       ("--accept-drift", a.accept_drift), ("--with-apps", a.with_apps),
                                       ("--raise-version", a.raise_version)) if on]
        if given:
            raise ToolError("ppp import --create builds and imports an empty solution: not together with " + ", ".join(given) + ".")
        if a.transfer and not a.solution:
            raise ToolError("--transfer needs --solution <UniqueName>: ppp import --create --solution <UniqueName> --transfer.")
        return publisher.create(root, a.solution, a.confirmed, a.wait, transfer=a.transfer)
    if a.transfer:
        raise ToolError("--transfer goes with --create --solution <UniqueName>.")
    if a.solution:
        raise ToolError("--solution goes with --create; ppp import imports the package solution of project.json.")
    if a.environment:   # the move into a target of role test or production (ERWEITERUNGEN C.1)
        if a.package:
            raise ToolError(f"a move takes the export of {_project_alias(root)}, no package.")
        if a.restore:
            raise ToolError("a restore in a move target goes on a card.")
        if a.raise_version:
            if a.accept_drift or a.with_apps:
                raise ToolError("--raise-version only raises the version: --accept-drift and --with-apps go with the move after it.")
            return move.raise_version(root, a.environment, a.confirmed)
        return move.move(root, a.environment, a.confirmed, a.accept_drift, a.with_apps, a.wait)
    if a.raise_version:
        raise ToolError("--raise-version goes with --environment <target>: ppp import --environment <target> --raise-version.")
    if a.restore:
        return connected.restore(root, a.package or None, a.confirmed, a.with_apps, a.wait)
    return connected.import_package(root, a.package or None, a.confirmed, a.accept_drift, a.with_apps, a.wait)


def cmd_tenant(a) -> int:
    from . import connected, move
    root = find_root(a.project)
    if a.connections and (a.log or a.values or a.write):
        raise ToolError("ppp tenant --connections only lists the connections: not together with --log, --values or --write.")
    if a.environment or a.connections:  # a move target, or the connections to bind (ERWEITERUNGEN C.1)
        return move.status(root, a.environment or None, a.connections, a.log, a.values, a.write)
    return connected.status(root, a.log, a.values, a.write)


def cmd_add(a) -> int:
    from . import parts
    root = find_root(a.project)
    if a.kind != "reference" and a.connector:
        raise ToolError("--connector belongs to ppp add reference.")
    if a.kind != "variable" and a.default is not None:
        raise ToolError("--default belongs to ppp add variable.")
    if a.kind == "variable":
        lines = parts.add_variable(root, a.solution, a.name, a.display, a.default)
    elif a.kind == "reference":
        if not a.connector:
            raise ToolError("ppp add reference needs --connector, e.g. shared_sharepointonline, as a flow of the project has it.")
        lines = parts.add_reference(root, a.solution, a.name, a.display, a.connector)
    else:
        lines = parts.add_flow(root, a.solution, a.name)
    print("\n".join(lines))
    return 0


def cmd_variables(a) -> int:
    from . import parts
    print("\n".join(parts.variables(find_root(a.project), a.solution, a.environment)))
    return 0


def cmd_members(a) -> int:
    from . import members
    return members.run(find_root(a.project), a.names)


def cmd_runs(a) -> int:
    from . import runs
    return runs.run(find_root(a.project), a.flows, a.hours, a.failed, a.environment)


def cmd_storage(a) -> int:
    root = find_root(a.project)
    lines = storage.switch(root, a.kind, a.remote or None) if a.kind or not a.exchange else []
    if a.exchange:
        lines += storage.set_exchange(root, a.exchange)
    print("\n".join(lines))
    return 0


def cmd_backup(a) -> int:
    from . import team
    root = find_root(a.project)
    print("\n".join(storage.listing(root) if a.list else storage.backup(root)))
    if not a.list:
        team.write_status(root, load_config(root))  # a shared project: the commit this person now has
    return 0


def cmd_projects(a) -> int:
    from . import registry, team
    if sum(map(bool, (a.team, a.scan, a.forget, a.solution, a.share))) > 1:
        raise ToolError("ppp projects takes one of --team, --scan, --forget, --solution and --share.")
    if a.share:     # until 0.28.6 ppp team share
        return team.share(find_root(a.project), a.confirmed)
    if a.confirmed is not None:
        raise ToolError("--confirmed goes with --share.")
    if a.solution:
        lines = registry.solution_lines(a.solution)
    elif a.team:
        lines = team.table()
    elif a.forget:
        lines = registry.forget(a.forget)
    else:
        lines = (registry.scan(Path(a.home).expanduser() if a.home else Path.home()) if a.scan else []) + registry.table(a.live)
    print("\n".join(lines))
    return 0


def cmd_catalog(a) -> int:
    from . import catalog
    root = _project_or_none(a.project)
    if a.add:
        if root is None:
            raise ToolError("ppp catalog --add runs in a project.")
        if not a.note:
            raise ToolError("--add needs --note \"<one sentence>\": what the building block does and why it proved itself.")
        lines = catalog.add(root, a.add, a.note)
    elif a.show:
        lines = catalog.show(root, a.show)
    else:
        lines = catalog.listing(root, a.module, a.word)
    print("\n".join(lines))
    return 0


def cmd_restore(a) -> int:
    print("\n".join(storage.restore(Path(a.source), Path(a.target))))
    return 0


def cmd_move(a) -> int:
    print("\n".join(storage.move(find_root(a.project), Path(a.target), confirmed=a.confirmed)))
    return 0


def cmd_migrate(a) -> int:
    print("\n".join(structure.migrate(find_root(a.project))))
    return 0


def cmd_new(a) -> int:
    fields = {k: getattr(a, k, None) for k in ("observation", "rule", "evidence", "validity", "tags")}
    if a.kind == "lesson" and a.project is None:
        try:
            find_root(None)
        except ToolError as ex:
            if not str(ex).startswith("Not a ppp project"):
                raise  # the old copy of a moved project stays an error
            # colleague 1.12.: outside a project the lesson had no way and went into the session folder of the host
            from . import agent
            path = structure.personal_lesson(agent.PPP_HOME / "lessons", a.title,
                                             "WIN" if sys.platform == "win32" else "MAC", fields)
            print(f"Created {path} (outside a ppp project). ppp feedback takes it to the maintainer of ppp, with chats "
                  "or alone; the learning session of ppp builds it into the plugin.")
            return 0
    elif any(fields.values()) and a.kind != "lesson":
        raise ToolError("--observation, --rule, --evidence, --validity and --tags belong to ppp new lesson.")
    root = find_root(a.project)
    if a.kind == "spec-delta":
        package, _, capability = a.title.partition(":")
        path = structure.spec_delta(root, package.strip(), capability.strip())
    else:
        path = structure.new(root, a.kind, a.title, "WIN" if sys.platform == "win32" else "MAC", fields)
    print(f"Created {gitutil.rel(root, path)}")
    if a.kind == "lesson":
        # learning session 01.12.: asked to make a wish the standard of ppp, an agent wrote the lesson and then changed
        # and pushed ppp's own repository; the user had meant the proposal alone
        print("A proposal: fill it in and commit it with the project. The learning session of ppp builds lessons into the "
              "plugin, a wish of the user about ppp itself included; ppp's own files stay as they are until then.")
    return 0


def cmd_archive(a) -> int:
    """Close a package: move it to changes/archive/, then tidy exchange/ (until 0.28.6 a second command, ppp tidy).
    An archived package again only tidies, so the command can follow a held ZIP; --leftovers instead removes empty
    leftover folders."""
    from . import exchange
    root = find_root(a.project)
    if a.leftovers:
        if a.package:
            raise ToolError("ppp archive --leftovers takes no package number.")
        print("\n".join(structure.remove_leftovers(root, a.dry_run)))
        return 0
    if not a.package:
        raise ToolError("ppp archive needs the package number, e.g. ppp archive 003 (or --leftovers).")

    def named(folder: Path) -> list[str]:
        return [p.name for p in folder.iterdir() if p.is_dir() and p.name != "archive"
                and (p.name == a.package or p.name[:3] == a.package.zfill(3))] if folder.is_dir() else []

    archived, active = named(root / "changes" / "archive"), named(root / "changes")
    others = [p.name for p in (root / "changes").iterdir() if p.is_dir() and p.name != "archive"
              and p.name not in active] if (root / "changes").is_dir() else []
    if archived and not active and others:
        # exchange/ belongs to the active package now: tidying would move its package and delete exports (review 28.11.)
        raise ToolError(f"{archived[0]} is archived already, and {', '.join(others)} is active: exchange/ belongs to it now, "
                        "nothing tidied. Close that package with its own number.")
    if a.dry_run:
        if active or not archived:      # the same checks as the real run: one active package, every task checked
            structure.archive_ready(root, a.package)
        lines = ["Dry run: nothing archived or deleted. The plan for exchange/:"]
    elif archived and not active:
        lines = [f"{archived[0]} is archived already; only exchange/ is tidied."]
    else:
        lines = structure.archive(root, a.package)
    try:
        lines += exchange.tidy(root, a.keep, a.dry_run)
    except exchange.NothingToTidy as ex:
        lines.append(f"exchange/ stays as it is: {ex}")
    except (ToolError, OSError):     # a file OneDrive holds: the lines of the archive still reach the agent
        print("\n".join(lines))
        raise
    print("\n".join(lines))
    return 0


def cmd_checkpoint(a) -> int:
    from . import chatguard, checkpoint
    code, lines = checkpoint.run(find_root(a.project), a.after, a.pause, chat=chatguard.for_checkpoint())
    print("\n".join(lines))
    return code


def cmd_keep(a) -> int:
    root = find_root(a.project)
    print("\n".join(structure.keep(root, a.paths)))
    return 0


def cmd_mail(a) -> int:
    from . import mail
    print("\n".join(mail.show(Path(a.file), Path(a.out) if a.out else None)))
    return 0


def cmd_transcript(a) -> int:
    from . import transcript
    path = Path(a.file).resolve()
    speakers = Path(a.speakers).resolve() if a.speakers else path.parent / transcript.SPEAKERS
    folder = Path(a.out).resolve() if a.out else path.parent
    try:
        root = find_root(a.project or path.parent)
    except ToolError:
        root = None
    repo = bool(root) and gitutil.is_repo(root)
    notes = []
    if repo:  # names of people: before anything is written, a project made before 0.33.0 gets the lines (TR-7)
        ignore = root / ".gitignore"
        text = ignore.read_text(encoding="utf-8") if ignore.is_file() else ""
        if "inputs/transcripts/*" not in text.splitlines():
            eol = "\r\n" if "\r\n" in text else "\n"
            ignore.write_bytes((text + (eol if text and not text.endswith("\n") else "")
                                + transcript.GITIGNORE.replace("\n", eol)).encode("utf-8"))
            notes.append("Added to .gitignore: inputs/transcripts/* except *.findings.md (commit it with the next step)")
    lines = transcript.prepare(path, speakers, a.part_size, folder)
    if repo:
        top = root.resolve()
        loose = [gitutil.rel(root, p) for p in [path, speakers, *transcript.outputs(folder, path.stem)]
                 if p.is_file() and p.resolve().is_relative_to(top)
                 and not gitutil.git(root, "check-ignore", "--no-index", gitutil.rel(root, p), check=False).strip()]
        if loose:
            notes.append(f"WARN not ignored by git, and they name people: {', '.join(loose)}. Move the transcript and "
                         "speakers.md into inputs/transcripts/ (mode quick: exchange/transcripts/), delete the prepared "
                         "parts left here, and run again there; commit nothing before")
    print("\n".join(notes + lines))
    return 0


def _schema_path(root: Path, given: str) -> Path:
    path = Path(given) if given else root / "components" / "sharepoint" / "schema.json"
    if not path.is_file():
        raise ToolError(f"schema.json not found: {path}")
    return path


def _schema_check(root: Path | None, given: str) -> int:
    """ppp setupflow --check (until 0.28.6 ppp schema): check schema.json only, also outside a project."""
    from . import schema
    path = Path(given) if given else (root / "components" / "sharepoint" / "schema.json" if root else Path("schema.json"))
    if not path.is_file():
        raise ToolError(f"schema.json not found: {path}")
    rep = Report(f"ppp setupflow --check | {path.name}")
    schema.check(schema.load(path), load_config(root).get("prefix") if root else None, rep)
    print(rep.text())
    return 1 if rep.errors else 0


def cmd_setupflow(a) -> int:
    import json

    from . import flows as fl
    from . import schema, setupflow
    from .verify import MAX_DEPTH
    if a.check:
        return _schema_check(_project_or_none(a.project), a.schema)
    root = find_root(a.project)
    prefix = load_config(root).get("prefix")
    if not prefix:
        raise ToolError("project.json has no prefix")
    path = _schema_path(root, a.schema)
    definition = schema.load(path)
    rep = Report("schema.json")
    schema.check(definition, prefix, rep)
    if rep.errors:
        print(rep.text())
        raise ToolError("schema.json has errors; the setup flow was not built")
    folder = solution_dir(root, a.solution)
    wanted = a.flow or f"{prefix}_Setup"
    candidates = [f for f in sorted((folder / "Workflows").glob("*.json"))
                  if re.sub(r"-[0-9A-Fa-f-]{36}$", "", f.stem) == wanted or (a.flow and a.flow.lower() in f.name.lower())]
    if len(candidates) != 1:
        raise ToolError(f"Expected one flow {wanted} in {gitutil.rel(root, folder)}/Workflows, found {len(candidates)}. "
                        "Create the scaffold in the designer (manual trigger with text input Phase, one Send an HTTP request "
                        "to SharePoint; the result goes into a Compose Ergebnis), export and unpack it.")
    flow_file = candidates[0]
    raw = flow_file.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ToolError(f"{flow_file.name} starts with a BOM; exported flows have none")
    text = raw.decode("utf-8")
    workflow = json.loads(text)
    try:
        http_t, response_t, phase_key, note = setupflow.templates(workflow)
    except setupflow.ScaffoldError as ex:
        raise ToolError(f"{flow_file.name}: {ex}") from ex
    actions, writing = setupflow.build(definition, prefix, http_t, response_t, phase_key)
    new_text = setupflow.replace_value(text, "actions", actions, after_marker='"definition":')
    if json.loads(new_text)["properties"]["definition"]["actions"] != actions:
        raise ToolError("internal: actions not replaced as built")
    every = list(fl.walk(actions))
    depth = max(lvl for *_, lvl in every)
    if depth > MAX_DEPTH:
        raise ToolError(f"nesting depth {depth} > {MAX_DEPTH}")
    flow_file.write_bytes(new_text.encode("utf-8"))
    print(f"Setup flow written: {gitutil.rel(root, flow_file)}")
    print(f"  {len(every)} actions, nesting depth {depth}/{MAX_DEPTH}, schema {definition.get('schemaVersion', definition.get('version'))}, "
          f"{len(definition['listen'])} lists, setup parts: {', '.join(sorted(definition.get('setup') or {})) or 'none'}")
    if note:
        print(f"  Note: {note}")
    print("  Result: " + ("the Compose Ergebnis in the run history." if response_t is None else
                          "the response output ergebnis (the scaffold has Respond to a PowerApp or flow; a long first run "
                          "failed there in a pilot, 15.12.: without a caller the Compose is the default)."))
    print(f"  Writing actions ({len(writing)}) have retryPolicy none. Check: ppp verify --retry-none {','.join(writing)}")
    return 0


def cmd_sessions(a) -> int:
    from datetime import datetime

    from . import agent, sessions
    repo = a.repo or (agent.read_settings() or {}).get("sessionsRepo")
    if not repo:
        raise ToolError("No sessions repository set. Save the folder of its clone with ppp settings --sessions <folder>.")
    since = datetime.fromisoformat(a.since).timestamp() if a.since else None
    home = Path(a.home).expanduser() if a.home else Path.home()
    print("\n".join(sessions.upload(Path(repo).expanduser(), home, since, a.dry_run)))
    return 0


def cmd_feedback(a) -> int:
    from . import agent, feedback
    address = a.to or (agent.read_settings() or {}).get("reportTo") or ""
    if address:  # without one the window asks for it (since 0.34.6: also without a chat, review 9.12.)
        address = feedback.check_address(address)
    if not agent.TOOL_CALL.is_file():  # the line that starts the window without a chat reads it (colleague 7.12.: missing)
        agent.write_tool_call()
    home = Path(a.home).expanduser() if a.home else None
    out = Path(a.out).expanduser() if a.out else None
    if not a.here:
        if os.name == "nt":  # the entry in the Start menu for a computer that ran ppp setup before 0.34.13
            menu = feedback.start_menu()
            if menu and not (menu / feedback.SHORTCUT_NAME).is_file():
                feedback.write_shortcut(menu)
        extra = [*(["--home", str(home)] if home else []), *(["--out", str(out)] if out else []),
                 *(["--no-mail"] if a.no_mail else []), *(["--outlook", a.outlook] if a.outlook else []),
                 *(["--part-mb", f"{a.part_mb:g}"] if a.part_mb != feedback.PART_MB else [])]
        print("\n".join(feedback.launch(address, extra)))
        return 0
    try:
        return feedback.dialog(address, home, out, mail=not a.no_mail, outlook=a.outlook, part_mb=a.part_mb)
    except Exception:                       # in the window: show what failed before it closes
        if not a.pause:
            raise
        import traceback
        traceback.print_exc()
        return 1
    finally:
        if a.pause:
            try:
                input("\nEnter schließt dieses Fenster. ")
            except EOFError:
                pass


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ppp", description="ppp tools for Power Platform solutions.", epilog=EPILOG)
    p.add_argument("--version", action="version", version=f"ppp {VERSION}")
    sub = p.add_subparsers(dest="command", required=True)

    def command(name: str, func, help_text: str, solution_arg: bool = True) -> argparse.ArgumentParser:
        c = sub.add_parser(name, help=help_text, description=help_text, epilog=EPILOG)
        c.add_argument("--project", type=Path, default=None, help="project folder (default: nearest with project.json)")
        if solution_arg:
            c.add_argument("--solution", default=None,
                           help="unique name of the solution (default: the transfer solution, else the main solution)")
        c.set_defaults(func=func)
        return c

    c = command("unpack", cmd_unpack, "Unpack an export ZIP with pac to solution/<UniqueName>/ and commit it as 'Export <name> <version>'.", False)
    c.add_argument("zip", help="export ZIP, usually in exchange/")
    c.add_argument("--no-commit", action="store_true", help="unpack only")
    c.add_argument("--message", default="", help="commit message instead of 'Export <name> <version>'")
    c.add_argument("--force", action="store_true", help=argparse.SUPPRESS)  # older calls; uncommitted work is never replaced

    c = command("inventory", cmd_inventory, "List flows compactly: trigger, connection references, action tree with type, line and runAfter.")
    c.add_argument("filter", nargs="?", default="", help="part of the flow file name")
    c.add_argument("--path", default="", help="a workflow JSON or a folder instead of the project solution")

    def check_args(c):
        c.add_argument("--base", default=None, help="git ref to compare with (default: commit of the current solution version)")
        c.add_argument("--allowed", default="", help="comma-separated files that may change, as C4 names them or by a file name that matches one changed file (Other/Solution.xml always)")
        c.add_argument("--retry-none", default="", help="comma-separated actions that need retryPolicy none")
        c.add_argument("--all", action="store_true", help="check every flow, not only changed ones")
        c.add_argument("--with-apps", action="store_true", help="apps stay in the package (move to test or production only)")

    c = command("verify", cmd_verify, "Check the solution folder against the base (C1-C16) without packing; "
                                      "a version not raised yet (C5) is only a hint, ppp pack raises it.")
    check_args(c)

    c = command("pack", cmd_pack, "Set the version, check (C1-C16) and pack the solution (default: the transfer solution, else "
                                  "the main solution) with pac to exchange/ with a report.")
    c.add_argument("--version", required=True, dest="version", help="new four-part version, e.g. 1.0.0.23")
    c.add_argument("--label", default="", help="short label in the file name")
    check_args(c)

    c = command("connect", cmd_connect, "Connect the project to an environment by its display name, or refresh the "
                                        "connection: find it in the tenant, write its address, role and use into "
                                        "environments/<alias>.json and the alias into project.json, and list which solutions "
                                        "of the project are online. Needs the sign-in of pac on this computer.", False)
    c.add_argument("name", nargs="?", default="", help="display name of the environment (default: the connected one, else "
                                                       "'Citizen Developments')")
    c.add_argument("--role", choices=structure.ENVIRONMENT_ROLES, default=None,
                   help="what the environment is for: development (built and imported here), test (the user test) or "
                        "production (the solution is used there); the card before an import follows --imports, not the "
                        "role. pac does not name it, so the first connect needs it; afterwards the role in "
                        "environments/<alias>.json counts")
    c.add_argument("--imports", choices=tenant.IMPORTS, default=None,
                   help="what ppp may do in this environment, the user's choice and alone what decides the card before "
                        "an import: card (a card before each import; the default for every role), auto (a card only where "
                        "the import itself asks: drift, the first import, a new solution) or never (ppp only reads); with "
                        "--target for the target")
    c.add_argument("--pac-direct", choices=tenant.PAC_DIRECT, default=None,
                   help="the user's choice, after a card, for pac calls against the tenant outside the ppp commands: deny "
                        "(the hook stops them; default) or allow; writes project.json only; allow answers CONFIRM FIRST, "
                        "then the same command with --confirmed <code>")
    c.add_argument("--confirmed", nargs="?", const="", default=None, metavar="CODE",
                   help="with --pac-direct allow or --off: the code its CONFIRM FIRST line names, after the user's card")
    c.add_argument("--off", action="store_true", help="make the project offline again after a card (CONFIRM FIRST, then "
                                                      "--confirmed <code>); without a card only after --once; the "
                                                      "environment file stays")
    c.add_argument("--once", action="store_true", help="connect an offline project for one task only, the user's answer "
                                                       "\"Only this time\" on the card to connect; ppp connect --off ends "
                                                       "it without a card. A later ppp connect without --once makes it "
                                                       "permanent: to refresh role or imports meanwhile, add --once again")
    c.add_argument("--target", action="store_true",
                   help="with a name and --role test or production: connect a move target, a second environment (the user "
                        "test, or production); writes only environments/<target>.json, project.json keeps its environment. "
                        "Then ppp import --environment <target>")

    c = command("export", cmd_export, "Connected projects: fetch the solution (default: the transfer solution, else the main "
                                      "solution) from the tenant, unpack it to solution/<UniqueName>/ and commit it as "
                                      "'Export <name> <version>'; what changed against the last commit was changed by hand "
                                      "in the tenant. Refuses when the folder holds work the tenant does not have.")
    c.add_argument("--compare", action="store_true", help="only list the files in which tenant and project differ; changes nothing")
    c.add_argument("--no-commit", action="store_true", help="unpack only")
    c.add_argument("--force", action="store_true", help="replace the folder even with work that is not imported")
    c.add_argument("--wait", type=float, default=540, help="seconds to wait for the export (default 540)")
    c.add_argument("--environment", default="", metavar="TARGET",
                   help="with --compare only: compare a move target (the alias of environments/<target>.json) with the project; "
                        "the project's base comes from its own environment")

    c = command("import", cmd_import, "Connected projects: import a package built by ppp pack. Checks first: it is the "
                                      "project's package solution, unmanaged, the file its report names, its version above the "
                                      "one online, no import running, no drift in the tenant (the export taken for this check "
                                      "stays as backup in exchange/tenant/). Reads the result from the server: version, import "
                                      "record, flow switches, bindings. Never where environments/<alias>.json says imports never.", False)
    c.add_argument("package", nargs="?", default="", help="the ZIP (default: the newest package of the package solution in exchange/)")
    c.add_argument("--confirmed", nargs="?", const="", default=None, metavar="CODE",
                   help="the user confirmed this import on a card: the code its CONFIRM FIRST line names. Without it the command "
                        "says when a card is needed and what it shows; a code that no longer fits the state shows the new card")
    c.add_argument("--accept-drift", action="store_true", help="import although the tenant differs from the state the package "
                                                               "was built on; overwrites those changes, after a card")
    c.add_argument("--with-apps", action="store_true", help="the package may contain apps (move to test only)")
    c.add_argument("--restore", action="store_true",
                   help="instead of a package bring back a backup taken before an import (default: the newest in "
                        "exchange/tenant/<Name>/, else the file named): its content returns under a version above the one "
                        "online; what an import added since stays. Always after a card")
    c.add_argument("--wait", type=float, default=100, help="seconds until the command returns with RUNNING (default 100; the "
                                                           "same command again waits further, it starts no second import)")
    c.add_argument("--create", action="store_true",
                   help="instead of a package create an empty solution with the Publisher of ~/.ppp/settings.json (the main "
                        "solution, or the one of --solution) in the project's environment; the import creates the Publisher "
                        "where it is missing, except in the default environment. Always after a card")
    c.add_argument("--solution", default=None,
                   help="with --create: unique name of a solution of role main or transfer in project.json (default: the main "
                        "solution)")
    c.add_argument("--transfer", action="store_true",
                   help="with --create --solution: the solution is the transfer solution; in mode large without one, "
                        "project.json gets it with the role transfer when the import starts (with --confirmed)")
    c.add_argument("--environment", default="", metavar="TARGET",
                   help="move instead: the fresh export of the main solution from the project's environment, same version, into "
                        "the move target of environments/<target>.json (role test or production), with its bindings and "
                        "values; no package "
                        "argument, no --restore. Always after a card")
    c.add_argument("--raise-version", action="store_true",
                   help="with --environment, mode large only: instead of the move raise the version of the main solution in "
                        "the project's environment above the one the target has or used up (pac solution online-version); then "
                        "ppp export --solution <main> and the move. Always after a card")

    c = command("tenant", cmd_tenant, "Connected projects: what the tenant holds of this project, without the account: versions "
                                      "against the project, flows that are off, connection references without a connection or "
                                      "with a broken one. Exit code 1 when something deviates.", False)
    c.add_argument("--log", action="store_true", help="also the record of the last import: results and the texts of errors and warnings")
    c.add_argument("--values", action="store_true", help="also the current values of the environment variables (on the user's request only)")
    c.add_argument("--write", action="store_true", help="write the bindings and the flow switches as read into environments/<alias>.json")
    c.add_argument("--environment", default="", metavar="TARGET",
                   help="the environment of environments/<target>.json instead, a move target (the project's alias: the same as "
                        "without)")
    c.add_argument("--connections", action="store_true",
                   help="only list the connections there per connector of the main solution, with ID and status (no account); "
                        "reads only, not with --log, --values or --write")

    c = command("add", cmd_add, "Write a new part into solution/<Name>/ without the designer: an environment variable (Text), "
                                "a connection reference of a connector a flow of the project uses, or a flow with a manual "
                                "trigger to build on. It reaches the tenant with the next package; the connection itself "
                                "stays with the user. ppp verify C16 checks it.")
    c.add_argument("kind", choices=("variable", "reference", "flow"), help="what to add")
    c.add_argument("name", help="variable or reference: the name, the publisher's prefix is put before it unless it starts "
                                "with it; flow: its name (letters, digits, _ and -)")
    c.add_argument("--display", default="", help="display name (default: the name)")
    c.add_argument("--default", default=None, help="variable: its default value (no secret)")
    c.add_argument("--connector", default="", help="reference: the connector, e.g. shared_sharepointonline")

    c = command("variables", cmd_variables, "The environment variables of the solution with their values from "
                                            "environments/<alias>.json, as text for entering them in the tenant. Reads only.")
    c.add_argument("--environment", default="", metavar="ALIAS",
                   help="environments/<alias>.json to take the values from (default: the project's environment)")

    c = command("members", cmd_members, "Connected projects in mode large: list the members of the transfer solution, or add "
                                        "flows, environment variables and connection references of the main solution to it, "
                                        "each at its ID, a flow with its references and variables. Removing goes on a card.", False)
    c.add_argument("names", nargs="*", default=[], metavar="NAME",
                   help="components of solution/<main>/ to add: a flow by its name, a variable by its schema name, a reference "
                        "by its logical name, regardless of case (default: list the members)")

    c = command("runs", cmd_runs, "Connected projects: the runs of the project's flows as the tenant recorded them: start "
                                  "(UTC), status, and code and error text of a failed run. It knows the run, not its "
                                  "actions; a run shows up 3 to 5 minutes after its start. Reads only.", False)
    c.add_argument("flows", nargs="*", default=[], metavar="FLOW",
                   help="name of a flow or a part of it, regardless of case (default: every flow in solution/)")
    c.add_argument("--hours", type=int, default=24, help="how far back (default 24, at most 672: the table keeps 28 days)")
    c.add_argument("--failed", action="store_true", help="only runs that did not succeed")
    c.add_argument("--environment", default="", metavar="TARGET",
                   help="the environment of environments/<target>.json instead, a move target")

    c = command("canvas", cmd_canvas, "Check screen YAML before pasting: formulas, en-US, control versions, containers, delegation.", False)
    c.add_argument("path", nargs="?", default="", help="folder or .pa.yaml (default: components/power-apps/screens)")
    c.add_argument("--versions", default="", help="file with Type@Version entries (default: the project's generator/versionen.py, "
                                                  "else the central one); 'none' skips the check")
    c.add_argument("--sources", default=None, help="data source patterns such as 'ABC_*' (default: <prefix>_* from project.json)")
    c.add_argument("--max", type=int, default=60, help="findings shown (default 60)")
    c.add_argument("--de", nargs="?", const="", default=None, metavar="FILE",
                   help="instead: convert App.Formulas from en-US to de-DE and check brackets (default file: "
                        "components/power-apps/theme/App.Formulas.en-US.txt)")
    c.add_argument("--out", default="", help="with --de: target file (default: same name with .de-DE.txt)")

    c = command("pbi", cmd_pbi, "Power BI as PBIP: list the model (TMDL or model.bim) and the report pages compactly, show "
                                "one object with its DAX or M, what it uses and what uses it, or check them before "
                                "opening in Desktop (field references, names, BOM, $schema, time functions, DAX variable "
                                "names, a comma before in, visual.query, .pbi data files in git). The check is static: "
                                "Desktop still loads the model, evaluates M and DAX and draws the visuals. Reads PBIP "
                                "only, no PBIX and no row data (embedded rows show as their length).", False)
    c.add_argument("action", choices=("list", "show", "check"),
                   help="list: one line per object; show NAME: one table, column, measure or query (Table, "
                        "'Table'[Column], [Measure]) with its text and its users; check: findings, exit code 1 on errors")
    c.add_argument("args", nargs="*", metavar="NAME|PATH",
                   help="show: the name, then optionally the path; list and check: the path: a folder, .pbip file or "
                        "one .SemanticModel/.Report folder (default: components/power-bi in a project, else the "
                        f"current folder, {pbi.SEARCH_DEPTH} levels deep)")
    c.add_argument("--max", type=int, default=400, help="lines shown (default 400)")

    c = command("osts", cmd_osts, "Office Scripts in components/office-scripts/ (skill office-scripts): check them "
                                  "(types against the ExcelScript API, rules of Office Scripts and of a flow, signature for "
                                  "Power Automate), run one locally as Run script does, create one from a pattern, build or "
                                  "read an .osts. Uses the Node and the TypeScript of VS Code.", False)
    c.add_argument("action", choices=("check", "run", "new", "pack", "unpack"),
                   help="check: findings, exit code 1 on errors; run: check, then main(workbook, …) locally; new: a script "
                        "from a pattern with its inventory row; pack: the .osts for the library; unpack: the code of an .osts")
    c.add_argument("target", nargs="*", default=[],
                   help="check: scripts or folders (default components/office-scripts); run, pack: the script; new: the "
                        "script name; unpack: the .osts")
    c.add_argument("--param", action="append", default=[], metavar="NAME=VALUE",
                   help="run: a parameter of main (JSON if it parses, else text); repeatable")
    c.add_argument("--params", default=None, help="run: all parameters as a JSON object, or a file with one")
    c.add_argument("--file", action="append", default=[], metavar="NAME=PATH",
                   help="run: a parameter with the content of a file as base64, as Get file content gives $content")
    c.add_argument("--text", action="append", default=[], metavar="NAME=PATH", help="run: a parameter with the text of a file")
    c.add_argument("--workbook", default=None,
                   help="run: .xlsx, .xlsm or .json to run against (default: an empty workbook Host.xlsx)")
    c.add_argument("--save", default=None, help="run: write the workbook after the run (.xlsx keeps the formatting of --workbook, or .json)")
    c.add_argument("--out", default=None, help="run: the body of the action {result, logs} as JSON; pack: the .osts (default "
                                               "exchange/<file name in the library>.osts); unpack: the .ts")
    c.add_argument("--max", type=int, default=4000, help="run: characters of the result shown (default 4000)")
    c.add_argument("--max-findings", type=int, default=200, help="check: findings shown (default 200)")
    c.add_argument("--timeout", type=float, default=300, help="run: seconds before the local run stops (default 300)")
    c.add_argument("--pattern", choices=("adapter", "table-read", "table-write", "compute"), default="adapter",
                   help="new: adapter (a file as base64 to rows), table-read, table-write or compute (no workbook)")
    c.add_argument("--title", default=None, help="new: title in the script and the inventory")
    c.add_argument("--since", default="", help="new: package that adds the script, e.g. 001")
    c.add_argument("--name", default=None, help="pack: file name in the library without .osts (default: from the inventory)")
    c.add_argument("--description", default="", help="pack: description of the script")

    c = command("mail", cmd_mail, "Show an Outlook message (.msg) without Outlook: subject, sender, recipients, date, body "
                                  "(text, else HTML as text) and attachments.", False)
    c.add_argument("file", help=".msg file, e.g. in exchange/ or inputs/")
    c.add_argument("--out", default="", help="folder for the attachments (equal names are numbered)")

    c = command("transcript", cmd_transcript, "Prepare a Teams meeting transcript (.vtt, .docx, .txt) for reading: numbered "
                                              "lines 'L<n> [h:mm:ss] Role: text', roles instead of names (speakers.md), "
                                              "parts of at most 18 KB.", False)
    c.add_argument("file", help="transcript, e.g. in inputs/transcripts/ (mode quick: exchange/transcripts/)")
    c.add_argument("--speakers", default="", help="name = role list (default: speakers.md beside the file; an unknown "
                                                  "speaker is added as Person <n>)")
    c.add_argument("--part-size", type=int, default=18_000, help="bytes per part (default 18000)")
    c.add_argument("--out", default="", help="folder for the prepared parts (default: beside the file)")

    c = command("run", cmd_run,"Run a project generator or test with the central building blocks (bausteine, pfx, versionen, wdl_sim, office_scripts).", False)
    c.add_argument("script", help="script path relative to the project")
    c.add_argument("args", nargs=argparse.REMAINDER, help="arguments for the script")

    c = sub.add_parser("init", help="Create the core of a ppp project in a folder; existing files stay untouched.",
                       description="Create the core of a ppp project (README, AGENTS, CLAUDE, STATE, ROADMAP, project.json, "
                                   "core folders, components/<module>/README.md); existing files stay untouched. --mode quick "
                                   "creates a quick folder for one change, --from-quick takes one up as a project.", epilog=EPILOG)
    c.add_argument("folder", nargs="?", default="", help="project folder (default: current folder)")
    c.add_argument("--name", default="", help="project name, e.g. 'ABC – Room Booking' (mode quick: "
                                               "default the solution)")
    c.add_argument("--prefix", default="", help="prefix before flows, lists and components, e.g. ABC (mode quick: derived, "
                                                "provisional)")
    c.add_argument("--modules", default="", help="comma-separated: " + ", ".join(structure.MODULES))
    c.add_argument("--mode", default="medium", choices=structure.MODES,
                   help="small, medium, large; quick: one change to existing material, with project.json, CHANGE.md, "
                        ".gitignore and .gitattributes only, storage local; without a folder in the opened folder when it is "
                        "empty or holds only the material, else in <quickHome>/<solution> (ppp settings --quick-home)")
    c.add_argument("--from-quick", action="store_true",
                   help="take the quick folder up as a project: with --name, --prefix, --storage, --mode small|medium and "
                        "--modules; each change of CHANGE.md becomes an archived package, manual changes and open points go "
                        "to STATE.md")
    c.add_argument("--language", default=None, help="language of the files for people, handbook and training included "
                                                     "(fileLanguage; default: the chat language of ppp settings, else de)")
    c.add_argument("--solution", default="", help="unique name of the main solution, if it exists already")
    c.add_argument("--storage", default=None, choices=storage.STORAGES,
                   help="where the project lives: github (git with a remote, pushed) or local (git without a remote, "
                        "backed up with ppp backup); bitbucket is prepared and starts as local (ABLAGE AB-6)")
    c.add_argument("--exchange", choices=storage.EXCHANGES, default="local",
                   help="git: exchange/ travels through git, for a project built on one computer and imported from "
                        "another; local (default): ZIPs stay out of git")
    c.add_argument("--environment", default="offline",
                   help="display name of the environment the work starts in, e.g. 'Citizen Developments': connects the "
                        "project to it (environment in project.json, environments/<alias>.json, with the role of --role); "
                        "offline (default): the user exports and imports by hand")
    c.add_argument("--role", choices=structure.ENVIRONMENT_ROLES, default=None,
                   help="with --environment: what the environment is for (development, test, production); pac does not "
                        "name it. Without it the file has no role yet and ppp connect --role sets it")
    c.add_argument("--publisher", default="",
                   help="unique name of the Publisher of the solutions (publisher in project.json); without it the unique "
                        "name from ~/.ppp/settings.json (ppp settings --publisher-name), if there is one")
    c.set_defaults(func=cmd_init)

    command("check", cmd_check, "Report deviations from the project structure (target: none), the storage with its "
                                "remote and, for a local project, the backup reminder, and an old agent copy that hides "
                                "the agent of the plugin; updates the ppp clone (git pull --ff-only) when it is behind "
                                "its upstream and clean; creates a missing exchange/.", False)

    c = command("storage", cmd_storage, "Show the storage of the project (github, bitbucket, local), or switch it: set or "
                                        "remove the remote origin and write project.json. Never pushes: the first "
                                        "push after a switch to github or bitbucket follows a card. With "
                                        "--exchange it takes exchange/ into git or out of it.", False)
    c.add_argument("kind", nargs="?", choices=storage.STORAGES, default=None, help="new storage (default: show it)")
    c.add_argument("--remote", default="", help="address of the empty repository on GitHub or Bitbucket")
    c.add_argument("--exchange", choices=storage.EXCHANGES, default=None,
                   help="git: exchange/ and exchange/archive/ travel through git, for a project built on one computer "
                        "and imported from another; local: ZIPs stay out of git (the default of a project). Writes "
                        "project.json and .gitignore and commits nothing")

    c = command("backup", cmd_backup, "Back up a local project, at each stopping point and on request: the whole git "
                                      "history as one checked bundle <prefix>_<time>_<commit>.bundle in "
                                      "ppp-sicherungen/<prefix>/ beside the project, created by this command (backupFolder "
                                      "of ppp settings instead, when set); only without uncommitted changes, none when "
                                      "nothing is new; the newest 10 stay. A project shared with the team (ppp projects --share) "
                                      "backs up into the team folder instead, under the person's name.", False)
    c.add_argument("--list", action="store_true", help="list the backups with time, size and commit instead")

    c = sub.add_parser("projects", help="List the ppp projects of this computer (~/.ppp/projects.json).",
                       description="List the ppp projects this computer knows: prefix, name, storage, mode, modules, folder "
                                   "and the day last seen. The register fills by itself when ppp check or ppp init runs in "
                                   "a project and never leaves the computer.", epilog=EPILOG)
    c.add_argument("--live", action="store_true", help="also read each project: active package, last commit, last backup "
                                                       "of a local project, a missing ppp migrate")
    c.add_argument("--scan", action="store_true", help="first add the projects the Copilot sessions of this computer worked in")
    c.add_argument("--forget", default="", metavar="FOLDER", help="remove one entry; the folder stays untouched")
    c.add_argument("--team", action="store_true", help="instead the shared projects of the team folder: who was last on "
                                                       "which, who holds it, how to take it over")
    c.add_argument("--home", default="", help="with --scan: home folder with .copilot (default: the user's)")
    c.add_argument("--solution", default="", help="only the projects of any mode that work on this solution (its unique name), "
                                                  "to offer before a new quick folder")
    c.add_argument("--share", action="store_true",
                   help="instead: share this project with the team folder (ppp settings --team <folder> --person <name>): "
                        "writes teamId into project.json and creates projects/<prefix>-<teamId>/ there. A local project "
                        "then backs up into the team folder with ppp backup, under the person's name; a project with a "
                        "remote notes only who works on it and what proved itself. Always after a card.")
    c.add_argument("--confirmed", nargs="?", const="", default=None, metavar="CODE",
                   help="with --share: the user confirmed the sharing on a card, the code its CONFIRM FIRST line names")
    c.add_argument("--project", type=Path, default=None, help="with --share: project folder (default: nearest with project.json)")
    c.set_defaults(func=cmd_projects)

    c = command("catalog", cmd_catalog, "List the building blocks that proved themselves in the other projects of this "
                                        "computer and of the team folder (proven in their project.json), print one, or "
                                        "mark one of this project as proven. Only the user calls something proven, on a card.", False)
    c.add_argument("word", nargs="?", default="", help="search word in path, note and project name")
    c.add_argument("--module", default="", choices=("", *structure.MODULES), help="only building blocks of this module")
    c.add_argument("--show", type=int, default=0, metavar="NUMBER", help="print the building block with this number of the "
                                                                         "unfiltered list: a file, or a folder with its README")
    c.add_argument("--add", default="", metavar="PATH", help="mark a file or folder under components/ of this project as proven")
    c.add_argument("--note", default="", help="with --add: one sentence, what it does and why it proved itself; no "
                                              "addresses, names of people or IDs")

    c = command("move", cmd_move, "Move the project with its whole history and its local files into another folder, "
                                  "e.g. back into OneDrive: only without uncommitted changes; material already in the "
                                  "target stays where it is, outside git; the old folder is renamed to "
                                  "<name>.verschoben-<date>, the register follows.", False)
    c.add_argument("target", help="the new project folder: new, empty, or holding only the user's material")
    c.add_argument("--confirmed", nargs="?", const="", default=None, metavar="CODE",
                   help="the code a CONFIRM FIRST line names (an empty folder with another name than the project), "
                        "after the user's card")

    c = sub.add_parser("restore", help="Restore a backup into a new folder; never overwrites.",
                       description="Clone a backup bundle, or the newest one in a folder, into a new folder, remove the "
                                   "remote that points to the bundle and create exchange/. Never overwrites a project; "
                                   "an older single state comes from the project's own history (git restore --source).",
                       epilog=EPILOG)
    c.add_argument("source", help="a .bundle file, or the project's folder inside the backup folder (takes the newest)")
    c.add_argument("target", help="new or empty folder for the restored project")
    c.set_defaults(func=cmd_restore)

    c = sub.add_parser("setup", help="Set up ppp on this computer and check what it needs (--check), or install the missing Python packages (--install).",
                       description="Remove the agent copy of ppp before 0.2.0 (~/.copilot/agents/ppp.agent.md), which hides "
                                   "the agent of the plugin, keep the Python and the tool call in ~/.ppp, show the "
                                   "installation entries for VS Code and Claude Code, and check what ppp needs on this "
                                   "computer: Python, git and its identity, pac, and for single commands Playwright with "
                                   "Edge and ffmpeg (ppp walk), python-docx and Word (ppp guide) and the packages of "
                                   "bi-design. Exit code 1 when Python or git is missing.", epilog=EPILOG)
    mode = c.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="only check, change nothing")
    mode.add_argument("--install", action="store_true",
                      help="install the missing Python packages with pip (with --user outside a virtual environment) and "
                           "the ffmpeg of Playwright, then check again; programs such as git, pac, Edge and Word not, nor the "
                           "Git identity")
    mode.add_argument("--vscode", action="store_true",
                      help="set up VS Code for ppp without a profile import: GPT-6.2 Sol, thinking level high, the "
                           "context of 272K and the marketplace in the settings of the Copilot runtime "
                           "(~/.copilot/settings.json), which new sessions of the Agents view take; the settings of ppp "
                           "in settings.json of the Default profile (only those not set yet); the extensions of ppp with "
                           "code --install-extension; the model list of the Agents view (--models). Backs each file up "
                           "first and keeps every other key")
    mode.add_argument("--models", action="store_true",
                      help="show only GPT-6.2 Sol, Claude Opus 5.5, Claude Sonnet 5.5 and Claude Haiku 5.5 "
                           "in the model list of VS Code and pin Sol and Opus: written into the database of VS Code "
                           "(backed up first) when VS Code is closed, else by a helper once every window is closed")
    c.add_argument("--wait", action="store_true", help=argparse.SUPPRESS)
    c.set_defaults(func=cmd_setup)
    c = sub.add_parser("settings", help="Show or save the personal settings (~/.ppp/settings.json).",
                       description="Show or save the personal settings in ~/.ppp/settings.json: language of chat and cards, "
                                   "guidance level, folder of the sessions repository, backup folder, and the Publisher of the "
                                   "developer (one for all his projects, once per computer). For trials and tests the "
                                   "environment variable PPP_HOME names another folder instead of ~/.ppp; the ordinary "
                                   "user does not set it. Without options the path of the file that applies is shown.",
                       epilog=EPILOG)
    c.add_argument("--language", default="", help="language of chat and cards, e.g. de or en")
    c.add_argument("--guidance", default="", help="beginner, standard or experienced")
    c.add_argument("--sessions", default="", help="folder of the clone of the private sessions repository (ppp sessions)")
    c.add_argument("--backup", default="", help="backup folder for local projects instead of ppp-sicherungen beside "
                                                "the projects (the default, created by ppp backup); one subfolder per "
                                                "prefix; default removes the setting")
    c.add_argument("--team", default="", help="team folder: a synced folder the team shares, e.g. a SharePoint library; an "
                                              "empty one gets the layout (projects/, knowledge/, material/). Needs --person")
    c.add_argument("--person", default="", help="your name in the team folder: it names your file and your backups there")
    c.add_argument("--quick-home", default="", help="folder for the quick folders of mode quick, OneDrive included "
                                                    "(default ~/ppp/schnell); created when missing")
    c.add_argument("--report-to", default="", help="mail address of the maintainer for ppp feedback, from the PPP Hub page")
    c.add_argument("--publisher-name", default=None, help="unique name of the Publisher: letters, digits and underscores, no digit "
                                                          "first, at most 256 characters")
    c.add_argument("--publisher-display", default=None, help="display name of the Publisher (default: the unique name)")
    c.add_argument("--publisher-prefix", default=None, help="customization prefix of the Publisher: 2 to 8 letters and digits, "
                                                            "a letter first, not mscrm...")
    c.add_argument("--publisher-option-prefix", default=None, help="option value prefix of the Publisher: a whole number from "
                                                                   "10000 to 99999")
    c.add_argument("--publisher-from", default=None, metavar="FOLDER_OR_SOLUTION_XML",
                   help="take all four values from the Publisher of an unpacked solution (its folder or Other/Solution.xml); "
                        "not together with the other --publisher-* options. Without a saved Publisher --publisher-name, "
                        "--publisher-prefix and --publisher-option-prefix come together; else single values change")
    c.set_defaults(func=cmd_settings)
    command("migrate", cmd_migrate, "Bring the project to the current structure version (2: storage in "
                                    "project.json, taken from the remote origin).", False)

    c = command("new", cmd_new, "Create a file from a template with the next free number; a package whose name a planned row of "
                                "ROADMAP.md carries takes the number of that row.", False)
    c.add_argument("kind", choices=("package", "design", "decision", "spec", "spec-delta", "lesson"),
                   help="package: changes/NNN-name/ with proposal.md and tasks.md · design: design.md in a package "
                        "(title = package number) · decision: decisions/NNN-name.md · spec: specs/<name>.md · "
                        "spec-delta: '<package number>: <capability>' · lesson: '<area>: <title>' in lessons/ of the "
                        "project, outside a project in ~/.ppp/lessons/ for ppp feedback (then give its text with "
                        "--observation, --rule and --evidence), with area one of " + ", ".join(structure.AREAS))
    c.add_argument("title", help="title or name")
    for name, what in (("observation", "what exactly happened, without tenant names, URLs, IDs or person names"),
                       ("rule", "what agents do or avoid from now on"), ("evidence", "kind of proof"),
                       ("validity", "UI or connector state, limits"), ("tags", "tags, comma separated")):
        c.add_argument(f"--{name}", default=None, help=f"lesson: {what}")

    c = command("setupflow", cmd_setupflow, "Write the setup flow logic from schema.json into the exported scaffold "
                                            "<prefix>_Setup; it checks schema.json first (lists, fields, start values, "
                                            "setup parts), and with --check does only that.")
    c.add_argument("--flow", default="", help="part of the flow file name, if it is not <prefix>_Setup")
    c.add_argument("--schema", default="", help="schema.json (default: components/sharepoint/schema.json)")
    c.add_argument("--check", action="store_true", help="only check schema.json, write nothing (also outside a project)")

    c = command("archive", cmd_archive, "Close a finished package (all tasks checked): move it to changes/archive/, then "
                                        "tidy exchange/: the imported package with its report to exchange/archive/, the "
                                        "other packages and the older exports of each solution deleted, other files "
                                        "listed; exchange/tenant/ stays. A package of screens only (no ZIP) leaves "
                                        "exchange/ as it is.", False)
    c.add_argument("package", nargs="?", default="", help="package number (e.g. 003) or folder name")
    c.add_argument("--keep", nargs="+", default=None, metavar="ZIP",
                   help="packages to keep in exchange/archive/ (default: the newest of the transfer solution, else of "
                        "the main solution)")
    c.add_argument("--leftovers", action="store_true",
                   help="instead, without a package: remove local leftover folders that hold no files, outside git and "
                        "the structure and in changes/ (read-only ones too, links never followed); folders with files "
                        "are only listed")
    c.add_argument("--dry-run", action="store_true", help="show the plan for exchange/ (or the leftovers) only")

    c = command("checkpoint", cmd_checkpoint, "The stopping point (KERNREGELN): at the end of clarification, planning or a "
                                              "package, at the one of mode quick and after a break. Notes uncommitted and "
                                              "unpushed work, backs up a local project, and says whether a card comes (mode "
                                              "small runs to the first package in one chat), with what, and the start prompt "
                                              "of a new chat with the project folder. Exit 1 only when the backup failed.", False)
    c.add_argument("--after", choices=("clarify", "plan", "package"), default=None, help="what was reached (not in mode quick)")
    c.add_argument("--pause", action="store_true", help="the user is back after a break of hours or days")

    c = command("keep", cmd_keep, "Keep the user's own entries where they are, after a card (LEITPLANKEN L-6): one git "
                                  "tracks goes into extraEntries of project.json, one outside git into .gitignore, so no "
                                  "commit takes it and ppp backup does not wait for it; ppp check names them no more.", False)
    c.add_argument("paths", nargs="+", metavar="PATH", help="paths relative to the project, such as Vorlagen or components/notes")

    c = sub.add_parser("sessions", help="Upload the session logs of ppp projects that changed since the last upload to the "
                                        "sessions repository (for a learning session).",
                       description="Copy the Copilot session logs of ppp projects (working folder with project.json) that "
                                   "changed since the last upload of this computer into the clone of the sessions "
                                   "repository (sessionsRepo in ~/.ppp/settings.json), commit and push. Only projects on "
                                   "GitHub (storage github); local and Bitbucket projects are named as skipped. When the "
                                   "user asks to upload, save or share sessions or chats, run it as the first call, without "
                                   "a --dry-run and without reading the logs: the user's call is the permission, the "
                                   "repository is their own and private, and the logs go up whole (a summary in their place "
                                   "is no upload). No sessions repository set: ask on one card for the folder of the clone "
                                   "or the URL of the repository (git clone <url> beside the projects), then ppp settings "
                                   "--sessions <folder> and this command again. When git fails, show its message; the time "
                                   "of the last upload advances only after a push. Report in one line how many sessions of "
                                   "which projects went up and which were skipped (until 0.28.6 the skill ppp-sessions).",
                       epilog=EPILOG)
    c.add_argument("--repo", default="", help="folder of the clone (default: sessionsRepo from the settings)")
    c.add_argument("--since", default="", help="YYYY-MM-DD: take sessions changed on or after this day (default: the last upload)")
    c.add_argument("--dry-run", action="store_true", help="only list the sessions, copy and push nothing")
    c.add_argument("--home", default="", help="home folder with .copilot (default: the user's)")
    c.set_defaults(func=cmd_sessions)

    c = sub.add_parser("feedback", help="Report a problem with ppp: the user sends chosen Copilot chats to the maintainer "
                                        "of ppp, with consent, as a ZIP and a mail draft.",
                       description="The reporting path for problems with ppp (skill feedback). On Windows it opens a "
                                   "console window of its own and returns at once; there the user gives consent, picks "
                                   "the chats (chats with ppp first, other topics only when named) and confirms; then the "
                                   "ZIP goes into Downloads (split above 11 MB) and a mail draft to the maintainer opens "
                                   "with an Explorer window to drag the ZIP in. The user sends the mail. Run it when the user "
                                   "wants to report a problem with ppp or send chats to its maintainer; read no chat and no "
                                   "ZIP, and put nothing of the dialog on cards. The address is reportTo in the settings; "
                                   "without it the window asks for it and saves it. The window also takes the lessons "
                                   "kept outside a project (~/.ppp/lessons) and a description of the user; it starts "
                                   "without a chat from a terminal (the line it names at its end). Elsewhere than "
                                   "Windows it names the line the user runs in a terminal.",
                       epilog=EPILOG)
    c.add_argument("--to", default="", help="address for this call (default: reportTo from the settings)")
    c.add_argument("--here", action="store_true", help="run the dialog in this console instead of opening a window")
    c.add_argument("--home", default="", help="home folder with .copilot and AppData/Roaming (default: the user's)")
    c.add_argument("--out", default="", help="folder for the ZIP (default: Downloads)")
    c.add_argument("--no-mail", action="store_true", help="only the ZIP: no mail and no Explorer window")
    c.add_argument("--outlook", default="", choices=("", "neu", "klassisch"),
                   help="which Outlook opens the mail (default: detected, else asked)")
    c.add_argument("--part-mb", type=float, default=11.0, help="largest ZIP file in MB before it is split (default: 11)")
    c.add_argument("--pause", action="store_true", help=argparse.SUPPRESS)  # the window waits for Enter at the end
    c.set_defaults(func=cmd_feedback)

    c = command("walk", cmd_walk, "Run a walk file through the running app in Edge: clicks, pictures, measured layout findings, console and HTTP errors. Needs the package playwright.", False)
    c.add_argument("file", help="walk file (JSON), usually in docs/handbook/walks/ or tests/walks/")
    c.add_argument("--check", action="store_true", help="only check the walk file offline, no browser")
    c.add_argument("--allow-writes", action="store_true", help="run steps marked writes, after the user confirmed them on a card")
    c.add_argument("--diagnose", action="store_true", help="record every error of the app per step, with the bodies of failed responses, in exchange/walks/<name>/diagnosis.json")
    c.add_argument("--video", action="store_true", help="record the walk with captions and a click ring to exchange/walks/<name>/video/<name>.webm instead of taking pictures; needs ffmpeg from playwright")
    c.add_argument("--channel", default="msedge", help="installed browser (default: msedge)")
    c.add_argument("--headless", action="store_true", help="without a window; company sign-in usually needs the window")
    c.add_argument("--profile", default="", help="browser profile folder (default: ~/.ppp/edge-profile, per role ~/.ppp/edge-profile-<role>)")
    c.add_argument("--first-viewport", action="store_true", help="run in the first viewport only: enough for expected values; a layout review runs in all viewports of the walk. A further viewport is skipped anyway after errors in the first")
    c.add_argument("--timeout", type=float, default=90, help="upper bound in seconds of each wait, for the app at the start and for content or a control at a step (default: 90); a wait ends as soon as the app is quiet, so a lower value saves no time")
    c.add_argument("--signin", type=float, default=600, help="seconds to wait while a sign-in page stays open, for the user to sign in (default: 600); single sign-on passing through it needs no wait")

    c = command("guide", cmd_guide, "Build a Word guide from a handbook in Markdown that names its walks with <!-- walk: <name> -->, or from walk files, one chapter per walk; with the walks' pictures. From one handbook: the whole handbook, the handbook of a role (sections marked <!-- for: <roles> -->), a quick guide or an exercise sheet (chapters marked <!-- kind: quick|exercises -->), or the training deck of a role in PowerPoint (--kind deck). Needs the package python-docx.", False)
    c.add_argument("files", nargs="+", help="the handbook docs/handbook/<name>.md, or walk files in chapter order")
    c.add_argument("--out", default="", help="Word file (default: docs/handbook/<name>[-<kind>][-<role>].docx, for walks <first walk>.docx); deck: docs/training/<name>-deck[-<role>].pptx, its spec beside it")
    c.add_argument("--title", default="", help="document title (default: the handbook's # title, with ' – <role>' for a role)")
    c.add_argument("--role", default="", help="handbook: only the sections for this role; walks: only the walks of this role")
    c.add_argument("--kind", default="handbook", choices=("handbook", "quick", "exercises", "deck"), help="handbook (default), quick guide or exercise sheet, from the chapters of that kind; deck: a compact training deck of the role in the corporate design (handbook chapters with one slide per task, quick guide, exercises with hidden solutions), built with bippt of the plugin bi-design")
    c.add_argument("--bippt", default="", help="deck: path to bippt.py of the plugin bi-design (default: found from PPP_BIPPT or the installed plugins); - writes the spec only")
    c.add_argument("--orientation", default="", choices=("", "portrait", "landscape"), help="page orientation of every section (default: as the template has it; the neutral look is portrait)")
    c.add_argument("--word", action="store_true", help="then open the file in Microsoft Word (macOS or Windows), update table of contents and fields and save it; on Windows also draw every page as a picture to exchange/pages/<file>/ (page-NNN.png and overview-N.png)")
    c.add_argument("--template", default="", help="Word template to fill, its styles apply (default: docs/handbook/template.docx if the project has one, else the neutral look)")

    # one call of ppp --help shows every command with its options
    usages = "\n".join(c.format_usage().replace("usage: ", "  ", 1).rstrip() for c in sub.choices.values())
    p.epilog = f"Commands with their options (details: ppp <command> --help):\n{usages}\n\n{EPILOG}"
    p.formatter_class = argparse.RawDescriptionHelpFormatter
    return p


AFTER_CHANGE = "Rules for this project now, after this change:"


def _rules_after(args) -> None:
    """A command that changes a fact of the rules for this project (connect, storage, settings, init)
    prints them anew, so the chat holds the changed lines and not the ones of the session start (KERNREGELN stage 2)."""
    command = getattr(args, "command", "")
    if command not in ("connect", "storage", "settings", "init"):
        return
    from . import agent, situation
    try:
        start = Path(args.folder) if command == "init" and getattr(args, "folder", "") else getattr(args, "project", None)
        root = find_root(start)
        rules = situation.text(root, load_config(root), agent.read_settings())
    except (ToolError, OSError, ValueError):
        settings = agent.read_settings() if command == "settings" else None
        if isinstance(settings, dict) and settings.get("guidance"):     # no project yet: the guidance still arrives
            print(f"\n{AFTER_CHANGE}\n- {situation.guidance_line(settings)}")     # (review 28.11., K24)
        return
    if rules:
        print("\n" + rules.replace(situation.HEAD, AFTER_CHANGE, 1), end="")


# Commands that went into others in 0.28.6 (entwurf/WAS_KANN_WEG.md): one line naming the new way instead of argparse's
# "invalid choice", for an agent or a note that still knows the old name.
MERGED = {
    "formulas": "ppp canvas --de [<App.Formulas.en-US.txt>] [--out <file>]",
    "schema": "ppp setupflow --check [--schema <schema.json>]",
    "tidy": "ppp archive <package number> (it tidies exchange/ too; --keep, --dry-run), or ppp archive --leftovers",
    "team": "ppp projects --share [--confirmed <code>]",
    "usage": "python -I tools/usage.py in the ppp repository (a development tool since 0.28.6)",
}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    given = sys.argv[1:] if argv is None else argv
    if given and given[0] in MERGED:
        print(f"ERROR: ppp {given[0]} is gone since 0.28.6; instead: {MERGED[given[0]]}", file=sys.stderr)
        return 2
    args = build_parser().parse_args(argv)
    try:
        if args.func in (cmd_connect, cmd_export, cmd_import, cmd_tenant, cmd_members, cmd_runs):
            root = _project_or_none(getattr(args, "project", None))
            if root is not None:        # one call at a time against the tenant (projectlock)
                from . import projectlock
                with projectlock.held(root, f"ppp {args.command}"):
                    code = args.func(args)
                if code == 0:
                    _rules_after(args)
                return code
        code = args.func(args)
        if code == 0:
            _rules_after(args)
        return code
    except (ToolError, OSError) as ex:  # file errors too, as one line instead of a traceback
        print(f"ERROR: {ex}", file=sys.stderr)
        return 2
    finally:    # after every command, also a failed one: whether this chat should end (chatguard, 14.12.)
        from . import chatguard
        chatguard.after_command(args)
