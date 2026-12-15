"""Project structure: create the core (init), report deviations (check), bring projects to a new version (migrate),
create files from templates (new) and archive packages (archive). Rules: entwurf/PROJEKTSTRUKTUR.md.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import stat
from datetime import date
from pathlib import Path

from . import catalog, gitutil, solution, storage, tenant
from .project import holds_project
from . import walk as walkfile
from .project import ToolError, check_publisher_name
from .report import Report

STRUCTURE_VERSION = 2  # 2 since 09.11.: storage in project.json (ABLAGE AB-9)
TEMPLATES = Path(__file__).resolve().parent.parent.parent / "templates"
MODULES = ("power-automate", "power-apps", "sharepoint", "power-bi", "copilot-studio", "office-scripts")
MODES = ("small", "medium", "large", "quick")
PROJECT_MODES = ("small", "medium", "large")  # quick: one change to existing material, without the project core (SCHNELLMODUS)
TRAINING_FORMATS = ("word", "powerpoint", "both")  # optional; the skill docs asks before the documents for users are built
ROLES = ("main", "transfer", "read-only")
# A connected project (VERBUNDEN VB-1, VB-2, VB-11): project.json names its environment by an alias, and
# environments/<alias>.json says where it is, what it is for and whether the solution is in productive use there
ENVIRONMENT_ROLES = ("development", "test", "production")
NO_ROLE = "No role for the environment yet: pac does not name it, and ppp import waits for it."
ALIAS = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
ENVIRONMENT_URL = re.compile(r"https://[A-Za-z0-9.-]+/?")
CORE_FILES = ("README.md", "AGENTS.md", "CLAUDE.md", "STATE.md", "ROADMAP.md", "project.json")
# mode quick (SCHNELLMODUS SM-4, SM-7): CHANGE.md is the only document; folders only for the material and the tenant
QUICK_FILES = ("project.json", "CHANGE.md", ".gitignore", ".gitattributes")
QUICK_DIRS = ("solution", "exchange", "lessons", "components", "environments")
QUICK_SECTIONS = ("Manual changes in the tenant", "Open points", "Current change", "Completed changes")
CHANGE_BUDGET = 6_000  # like STATE.md: the session start passes about 3,000 characters in Claude Code
CORE_DIRS = ("specs", "changes", "changes/archive", "decisions", "components", "solution")
OPTIONAL_DIRS = ("exchange", "inputs", "environments", "tests", "prototype", "lessons", "docs", "legacy")
DOCS_DIRS = ("handbook", "training", "six-sigma", "project")
STATE_SECTIONS = ("Mode", "Active package", "Next step", "Open questions and assumptions to confirm",
                  "Manual changes in the tenant", "Last export")
# STATE.md holds the current state only; the session start passes about 3,000 characters of it in Claude Code and 9,000
# in VS Code, the sections that matter first (ppp_hook). Above this a warning (review 07.11.: projects with 9 and 22 KB).
STATE_BUDGET = 6_000
MODULE_PARTS = {
    "power-automate": {"README.md", "templates", "generator", "connectors"},
    "power-apps": {"README.md", "screens", "theme", "assets", "generator"},
    "sharepoint": {"README.md", "schema.json", "generator"},
    "office-scripts": {"README.md", "APPROACH.md", "generator"},  # and <script>.ts (OFFICE_SCRIPTS OS-1)
}
NUMBERED = re.compile(r"^(\d{3})-[a-z0-9]+(?:-[a-z0-9]+)*$")
AREAS = {"power-automate": "PA", "power-apps": "PAPPS", "sharepoint": "SP", "power-bi": "PBI", "copilot-studio": "CS",
         "office-scripts": "OS", "solutions": "SOL", "vscode": "VSC", "general": "GEN"}


def fill(text: str, values: dict) -> str:
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", str(value))
    return text


def slug(title: str) -> str:
    s = title.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if not s:
        raise ToolError(f"No usable name in {title!r}")
    return s[:50].rstrip("-")


# ------------------------------------------------------------------ init
LANGUAGE_CODE = re.compile(r"[a-z]{2}(-[A-Z]{2})?")


def file_language(given: str | None = None) -> str:
    """The language of the files for people, handbook and training included (user, 26.11.; one field since 0.28.6,
    WAS_KANN_WEG): the one given to ppp init, else the chat language of ~/.ppp/settings.json, else de. Code,
    identifiers and template headings stay English."""
    from . import agent
    if given and LANGUAGE_CODE.fullmatch(given):
        return given
    chat = str((agent.read_settings() or {}).get("language") or "")
    return chat if LANGUAGE_CODE.fullmatch(chat) else "de"


def handbook_language(config: dict) -> str:
    """The language of handbook and training: handbookLanguage where it differs (set by hand; ppp writes it no more
    since 0.28.6), else fileLanguage, else the chat language, else en."""
    from . import agent
    for value in (config.get("handbookLanguage"), config.get("fileLanguage"), (agent.read_settings() or {}).get("language")):
        if isinstance(value, str) and LANGUAGE_CODE.fullmatch(value):
            return value
    return "en"


def init(root: Path, name: str, prefix: str, modules: list[str], mode: str, language: str | None,
         solution: str | None, kind: str = "github", environment: str | None = None, *,
         publisher: str | None = None, role: str | None = None, exchange: str = "local") -> list[str]:
    """Create the missing core of a project with its storage (ABLAGE AB-1); existing files stay untouched. With the
    display name of an environment the project is connected to it (VERBUNDEN VB-1 to VB-3); without one it is offline.
    The role of the environment is written only when it is given: pac does not name it, and none is assumed.
    With the unique name of the Publisher project.json names it (the four values are in ~/.ppp/settings.json).
    With exchange git the folder exchange/ travels through git (PROJEKTSTRUKTUR S-3). Returns the lines to print."""
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", prefix):
        raise ToolError(f"Prefix must be letters and digits, starting with a letter: {prefix}")
    from . import registry
    if prefix.casefold() in registry.prefixes(root):    # init --mode quick and --from-quick refused it already
        raise ToolError(f"The prefix {prefix} belongs to another project of this computer (ppp projects): ppp backup "
                        f"would mix their backups in ppp-sicherungen/{prefix} and keep only the newest of both, and both "
                        f"would share the transfer solution {prefix}Transfer. Choose another prefix (final review 26.11.).")
    if role is not None and role not in ENVIRONMENT_ROLES:
        raise ToolError(f"role must be one of {', '.join(ENVIRONMENT_ROLES)}")
    if role and not environment:
        raise ToolError("--role needs --environment <name>: an offline project has no environment.")
    if publisher:
        check_publisher_name(publisher)
    unknown = [m for m in modules if m not in MODULES]
    if unknown:
        raise ToolError(f"Unknown modules {unknown}; known: {', '.join(MODULES)}")
    if mode not in PROJECT_MODES:
        raise ToolError(f"Mode must be one of {', '.join(PROJECT_MODES)}" + ("; mode quick has its own init (init_quick)"
                                                                          if mode == "quick" else ""))
    if kind == "bitbucket":
        raise ToolError(storage.BITBUCKET_LATER)
    if kind not in storage.STORAGES:
        raise ToolError("Storage must be github or local")
    if exchange not in storage.EXCHANGES:
        raise ToolError(f"exchange must be one of {', '.join(storage.EXCHANGES)}")
    root.mkdir(parents=True, exist_ok=True)
    if (root / "project.json").exists():
        raise ToolError(f"{root / 'project.json'} exists already; this is a ppp project. Use ppp check.")
    broad = broad_problem(root)
    if broad:
        raise ToolError(f"{broad}. Create the project in a subfolder: ppp init \"{root / '<name>'}\" …, then open that folder "
                        "in VS Code (File > Open Folder) and start a new chat there.")
    alias = slug(environment) if environment else None
    # the user's own files in the opened folder stay where they are, outside git (L-16, 26.11.); in a git repository
    # already, only what git does not track (tracked files stay tracked)
    structure_names = set(CORE_FILES) | {d.split("/")[0] for d in CORE_DIRS} | set(OPTIONAL_DIRS)
    material = sorted(p for p in root.iterdir() if not p.name.startswith(".") and p.name not in structure_names)
    if material and gitutil.is_repo(root):
        material = [p for p in material if not gitutil.git(root, "ls-files", "--", p.name, check=False).strip()]
    config = {"structureVersion": STRUCTURE_VERSION, "name": name, "prefix": prefix,
              **({"publisher": publisher} if publisher else {}), "mode": mode, "storage": kind,
              **({"exchange": "git"} if exchange == "git" else {}), **({"environment": alias} if alias else {}), "modules": modules,
              "solutions": [{"uniqueName": solution, "role": "main"}] if solution else [],
              "fileLanguage": file_language(language)}
    module_lines = "\n".join(f"  - {m}: [components/{m}/README.md](components/{m}/README.md)" for m in modules) or "  - none yet"
    values = {"name": name, "mode": mode, "module_lines": module_lines}
    created, kept = [], []

    def write(rel: str, text: str):
        path = root / rel
        if path.exists():
            kept.append(rel)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        created.append(rel)

    write("project.json", json.dumps(config, indent=2, ensure_ascii=False) + "\n")
    if alias:  # the environment the work starts in; its address comes from the tenant, the plugin holds none
        write(f"environments/{alias}.json", json.dumps(_environment_file(environment, role),
                                                       indent=2, ensure_ascii=False) + "\n")
    for tpl in sorted((TEMPLATES / "project").iterdir()):
        target = {"gitignore": ".gitignore", "gitattributes": ".gitattributes"}.get(tpl.name, tpl.name)
        write(target, fill(tpl.read_text(encoding="utf-8"), values))
    for d in ("specs", "changes/archive", "decisions", "solution") + (() if modules else ("components",)):
        if not any((root / d).glob("*")):
            write(f"{d}/.gitkeep", "")
    for m in modules:
        write(f"components/{m}/README.md", (TEMPLATES / "components" / m / "README.md").read_text(encoding="utf-8"))
    (root / "exchange").mkdir(exist_ok=True)
    if exchange == "git":
        storage.write_ignore(root, "git")
    kept_material = storage.keep_material(root, material)
    out = [f"Created ({len(created)}): " + ", ".join(created)]
    if kept_material:
        out.append(f"Material in the folder stays where it is, outside git (.gitignore): {', '.join(kept_material)}. "
                   "Copy into inputs/ what the project works from.")
    if kept:
        out.append(f"Kept as they are ({len(kept)}): " + ", ".join(kept))
    if not gitutil.is_repo(root):
        gitutil.git(root, "init", "-q", "-b", "main")
        out.append("Initialized a git repository on main.")
    if kind == "github":
        out.append("Storage github: set the remote origin (gh repo create --private --source . --remote origin, or "
                   "ppp storage github --remote <url>), then commit and push.")
    else:
        out.append("Storage local: git without a remote; commit after each step, never push. ppp backup at each "
                   f"stopping point writes into {storage.backup_folder(config, root)}.")
    if alias:
        out.append(f"Connected to the environment {environment}: environments/{alias}.json "
                   + (f"with role {role}" if role else "without a role yet") + "; "
                   "its address (environmentUrl) is still missing. Card before each import: always (the default).")
        if not role:
            out.append(f"{NO_ROLE} ppp connect \"{environment}\" --role development|test|production sets it.")
    return out


def _environment_file(environment: str, role: str | None) -> dict:
    """The file of the environment ppp init writes: name and the role when given. No imports: the default card needs no
    field (ppp connect --imports sets another); no inUse since 0.28.6 (WAS_KANN_WEG)."""
    return {"name": environment, **({"role": role} if role else {})}


# ------------------------------------------------------------------ mode quick (SCHNELLMODUS)
# Folders that hold many other things are never a quick folder: every subfolder would become a ppp project for the hooks
# (SM-12). Their names under the user's home, compared without case.
BROAD = ("documents", "dokumente", "desktop", "schreibtisch", "downloads", "developer", "projects", "projekte", "repos",
         "source", "github", "library", "onedrive")
# what the user may hand over in the opened folder (SM-5): a solution export, screens for "paste code", a report as PBIP
MATERIAL_FILES = (".zip", ".yaml", ".yml", ".pbip")
MATERIAL_DIRS = (".semanticmodel", ".report", ".dataset")


def _material(path: Path) -> str | None:
    """Where a piece of material goes in a quick folder: exchange, power-apps or power-bi; None for anything else."""
    low = path.name.lower()
    if path.is_file() and low.endswith(".zip"):
        return "exchange"
    if path.is_file() and low.endswith((".yaml", ".yml")):
        return "power-apps"
    if (path.is_file() and low.endswith(".pbip")) or (path.is_dir() and low.endswith(MATERIAL_DIRS)):
        return "power-bi"
    return None


def broad_problem(folder: Path) -> str | None:
    """Why a folder is too broad to be one project or one quick folder: the home folder or above it, Documents, Desktop
    and the like, also the root of OneDrive and the folders redirected into it; or the folder of several projects,
    which holds ppp projects or the backups beside them (user, 26.11.: one folder for all projects, one subfolder each)."""
    folder = folder.expanduser().resolve()
    home = Path.home().resolve()
    if folder == home or folder in home.parents or folder.parent == folder:
        return f"{folder} is the home folder or above it"
    name, parent = folder.name.casefold(), folder.parent
    in_onedrive_root = parent.parent == home and parent.name.casefold().startswith("onedrive")
    if (parent == home and (name in BROAD or name.startswith("onedrive"))) or (in_onedrive_root and name in BROAD):
        # also "OneDrive - <company>" and Documents or Desktop redirected into it
        return f"{folder} is a broad folder that holds other work"
    if folder.is_dir():
        below = sorted(d.name for d in folder.iterdir() if d.is_dir() and holds_project(d))
        if below or (folder / storage.SIBLING).is_dir():
            return (f"{folder} is the folder of several projects ({', '.join(below[:4]) or storage.SIBLING}); a new project "
                    "gets a folder of its own inside it")
    return None


def folder_problem(folder: Path) -> str | None:
    """Why a folder cannot be a quick folder (SM-12), or None: it is empty or holds only material, is in no git
    repository and is not a broad folder (broad_problem). OneDrive is fine (user, 2026-11-26)."""
    folder = folder.expanduser().resolve()
    broad = broad_problem(folder)
    if broad:
        return broad
    existing = next((p for p in (folder, *folder.parents) if p.is_dir()), None)
    top = gitutil.git(existing, "rev-parse", "--show-toplevel", check=False).decode("utf-8", "replace").strip() if existing else ""
    if top:
        return f"{folder} lies in the git repository {top}; its commits would go there"
    if folder.is_dir():
        other = [p.name for p in sorted(folder.iterdir()) if not p.name.startswith(".") and _material(p) is None]
        if other:
            return f"{folder} holds more than the material ({', '.join(other[:4])})"
    return None


def quick_folder(base: Path, title: str) -> Path:
    """<quickHome>/<slug of the solution>, without a date (SM-3)."""
    return base.expanduser() / slug(title)


def derive_prefix(title: str, root: Path | None = None) -> str:
    """The provisional prefix of a quick folder (SM-4): the letters and digits of the title, umlauts written out, a letter
    first, at most 20; a number is added when another project of the register has it, so ppp backup keeps them apart."""
    from . import registry
    base = title
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss")):
        base = base.replace(a, b)
    base = re.sub(r"[^A-Za-z0-9]", "", base)[:20] or "Quick"
    if not base[0].isalpha():
        base = ("Q" + base)[:20]
    taken = registry.prefixes(root)
    candidate, n = base, 1
    while candidate.casefold() in taken:
        n += 1
        candidate = f"{base[:20 - len(str(n))]}{n}"
    return candidate


def _place_material(root: Path) -> tuple[list[str], list[str]]:
    """Move the material of the opened folder to its place: ZIPs to exchange/, screens to components/power-apps/screens/,
    a PBIP to components/power-bi/. Returns the lines and the modules it needs."""
    moved, modules = [], []
    for p in sorted(root.iterdir()) if root.is_dir() else []:
        if p.name.startswith("."):
            continue
        place = _material(p)
        target = {"exchange": root / "exchange", "power-apps": root / "components" / "power-apps" / "screens",
                  "power-bi": root / "components" / "power-bi"}.get(place)
        if target is None:
            continue
        target.mkdir(parents=True, exist_ok=True)
        if (target / p.name).exists():
            raise ToolError(f"{gitutil.rel(root, target / p.name)} exists already; move {p.name} by hand.")
        shutil.move(str(p), str(target / p.name))
        moved.append(f"{p.name} -> {gitutil.rel(root, target / p.name)}")
        if place != "exchange" and place not in modules:
            modules.append(place)
    return moved, modules


def _merge_lines(path: Path, text: str, first: bool = False) -> bool:
    """Write the template's lines into a file that exists already (a PBIP brings its own .gitignore); True when written."""
    old = path.read_text(encoding="utf-8") if path.is_file() else None
    if old is None:
        path.write_bytes(text.encode("utf-8"))
        return True
    missing = [line for line in text.splitlines() if line.strip() and line not in old.splitlines()]
    if not missing:
        return False
    added = "\n".join(missing) + "\n"
    path.write_bytes(((added + old) if first else (old.rstrip("\n") + "\n" + added)).encode("utf-8"))
    return True


def init_quick(root: Path, solution: str | None = None, name: str | None = None, prefix: str | None = None,
               modules: list[str] | None = None, language: str | None = None, environment: str | None = None,
               role: str | None = None) -> list[str]:
    """A quick folder (SCHNELLMODUS SM-3, SM-4): project.json in mode quick with storage local, CHANGE.md, .gitignore,
    .gitattributes and git without a remote. The material in the folder goes to its place. The prefix is provisional
    and derived without a question; the environment is written with its role. No publisher: in mode quick it comes
    from the solution only (SM-13)."""
    modules = list(modules or [])
    if role is not None and role not in ENVIRONMENT_ROLES:
        raise ToolError(f"role must be one of {', '.join(ENVIRONMENT_ROLES)}")
    if role and not environment:
        raise ToolError("--role needs --environment <name>: an offline quick folder has no environment.")
    unknown = [m for m in modules if m not in MODULES]
    if unknown:
        raise ToolError(f"Unknown modules {unknown}; known: {', '.join(MODULES)}")
    if (root / "project.json").exists():
        raise ToolError(f"{root / 'project.json'} exists already; this is a ppp project. Use ppp check.")
    problem = folder_problem(root)
    if problem:
        raise ToolError(f"Not a quick folder: {problem}. Leave out the folder: ppp init --mode quick --solution <name> then "
                        "creates <quickHome>/<solution> (ppp settings --quick-home).")
    if prefix is not None and not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", prefix):
        raise ToolError(f"Prefix must be letters and digits, starting with a letter: {prefix}")
    from . import registry
    if prefix and prefix.casefold() in registry.prefixes(root):
        raise ToolError(f"The prefix {prefix} belongs to another project of this computer (ppp projects); ppp backup would mix "
                        "their backups. Leave out --prefix, and init derives a free one.")
    title = solution or name or root.name
    root.mkdir(parents=True, exist_ok=True)
    moved, needed = _place_material(root)
    modules = sorted(set(modules) | set(needed), key=MODULES.index)
    prefix = prefix or derive_prefix(title, root)
    alias = slug(environment) if environment else None
    config = {"structureVersion": STRUCTURE_VERSION, "name": name or title, "prefix": prefix, "mode": "quick",
              "storage": "local", **({"environment": alias} if alias else {}),
              "modules": modules, "solutions": [{"uniqueName": solution, "role": "main"}] if solution else [],
              "fileLanguage": file_language(language)}
    created = []
    (root / "project.json").write_bytes((json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    created.append("project.json")
    if alias:
        path = root / "environments" / f"{alias}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes((json.dumps(_environment_file(environment, role),
                                     indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        created.append(f"environments/{alias}.json")
    change = root / "CHANGE.md"
    if not change.exists():
        change.write_bytes(fill((TEMPLATES / "quick" / "CHANGE.md").read_text(encoding="utf-8"),
                                {"name": name or title}).encode("utf-8"))
        created.append("CHANGE.md")
    for tpl, target, first in (("gitignore", ".gitignore", False), ("gitattributes", ".gitattributes", True)):
        if _merge_lines(root / target, (TEMPLATES / "project" / tpl).read_text(encoding="utf-8"), first):
            created.append(target)
    (root / "exchange").mkdir(exist_ok=True)
    out = [f"Quick folder {root}: " + ", ".join(created)]
    if moved:
        out.append("Material moved to its place: " + "; ".join(moved))
    if not gitutil.is_repo(root):
        gitutil.git(root, "init", "-q", "-b", "main")
        out.append("Initialized a git repository on main, without a remote.")
    out.append(f"Prefix {prefix}: provisional, for this folder only; it is fixed by P5 when the folder is taken up as a project "
               "(ppp init --from-quick).")
    out.append("Mode quick: CHANGE.md instead of STATE.md and ROADMAP.md; commit after each step, never push; no backup card.")
    if alias:
        out.append(f"Connected to the environment {environment}: environments/{alias}.json "
                   + (f"with role {role}" if role else "without a role yet") + ".")
        if not role:
            out.append(f"{NO_ROLE} ppp connect \"{environment}\" --role development|test|production sets it.")
    others = [line for line in registry.with_solution(solution, root)] if solution else []
    if others:
        out.append(f"WARNING other projects of this computer work on {solution}; offer them first: " + "; ".join(others))
    return out


def _sections(text: str) -> list[tuple[str, str]]:
    """The ## sections of a file as (title, body)."""
    parts = re.split(r"^## ", text, flags=re.M)[1:]
    return [(part.split("\n", 1)[0].strip(), part.split("\n", 1)[1] if "\n" in part else "") for part in parts]


DATED = re.compile(r"^\d{4}-\d{2}-\d{2}\s+")  # ### <date> <title> of a completed change


def _placeholder(text: str) -> bool:
    return not text.strip() or bool(re.fullmatch(r"\s*<[^>]*>\s*", text))


def quick_changes(text: str) -> list[tuple[str, str]]:
    """The changes of CHANGE.md, oldest first: the completed ones in file order, then the current one, each as
    (title, text). A current change still holding the template's title is none."""
    changes, current = [], None
    for title, body in _sections(text):
        if title.startswith("Current change"):
            name = title.partition(":")[2].strip()
            if not _placeholder(name):
                current = (name, body.strip() + "\n")
        elif title.startswith("Completed changes"):
            for block in re.split(r"^### ", body, flags=re.M)[1:]:
                head, _, rest = block.partition("\n")
                if head.strip():
                    changes.append((head.strip(), rest.strip() + "\n"))
    return changes + ([current] if current else [])


def _section(text: str, title: str) -> str:
    return next((body.strip() for t, body in _sections(text) if t.startswith(title)), "")


def from_quick(root: Path, name: str, prefix: str, modules: list[str], mode: str, language: str, kind: str) -> list[str]:
    """Take a quick folder up as a project (SM-8): set the facts in project.json, add the core files and folders, make
    every change of CHANGE.md an archived package 001…NNN with proposal.md, tasks.md and a ROADMAP.md row, and carry the
    manual changes and open points into STATE.md. CHANGE.md goes; git keeps it, and the history and solution/ stay."""
    path = root / "project.json"
    config = json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {}
    if config.get("mode") != "quick":
        raise ToolError("ppp init --from-quick takes up a quick folder (mode quick in project.json); this folder is "
                        + (f"in mode {config.get('mode')}" if config else "no ppp project") + ".")
    if mode not in PROJECT_MODES:
        raise ToolError(f"--mode must be one of {', '.join(PROJECT_MODES)} for the project")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", prefix):
        raise ToolError(f"Prefix must be letters and digits, starting with a letter: {prefix}")
    from . import registry
    if prefix.casefold() in registry.prefixes(root):
        raise ToolError(f"The prefix {prefix} belongs to another project of this computer (ppp projects).")
    unknown = [m for m in modules if m not in MODULES]
    if unknown:
        raise ToolError(f"Unknown modules {unknown}; known: {', '.join(MODULES)}")
    if kind == "bitbucket":
        raise ToolError(storage.BITBUCKET_LATER)
    if kind not in storage.STORAGES:
        raise ToolError("Storage must be github or local")
    text = (root / "CHANGE.md").read_text(encoding="utf-8") if (root / "CHANGE.md").is_file() else ""
    headings = re.findall(r"^## (.+?)\s*$", text, re.M)
    missing = [s for s in ("Manual changes in the tenant", "Open points") if text and not any(h.startswith(s) for h in headings)]
    if missing:     # a renamed section would lose its notes, the manual changes in the tenant among them (review 26.11.)
        raise ToolError("CHANGE.md lacks the sections " + ", ".join(f"'## {s}'" for s in missing) + ": ppp init --from-quick "
                        "carries them into STATE.md. Bring the headings back as in the template, then again.")
    changes = quick_changes(text)
    modules = list(dict.fromkeys([*(config.get("modules") or []), *modules]))
    new = {}
    for key, value in config.items():
        new[key] = value
    new.update(name=name, prefix=prefix, mode=mode, storage=kind, modules=modules)
    if language or "fileLanguage" not in new:
        new["fileLanguage"] = file_language(language)
    path.write_bytes((json.dumps(new, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    module_lines = "\n".join(f"  - {m}: [components/{m}/README.md](components/{m}/README.md)" for m in modules) or "  - none yet"
    values = {"name": name, "mode": mode, "module_lines": module_lines}
    created = []
    for tpl in sorted((TEMPLATES / "project").iterdir()):
        if tpl.name in ("gitignore", "gitattributes", "STATE.md", "ROADMAP.md"):
            continue
        if not (root / tpl.name).exists():
            (root / tpl.name).write_bytes(fill(tpl.read_text(encoding="utf-8"), values).encode("utf-8"))
            created.append(tpl.name)
    for m in modules:
        readme = root / "components" / m / "README.md"
        if not readme.exists():
            readme.parent.mkdir(parents=True, exist_ok=True)
            readme.write_bytes((TEMPLATES / "components" / m / "README.md").read_bytes())
            created.append(gitutil.rel(root, readme))
    rows, archive, folder = [], root / "changes" / "archive", None
    archive.mkdir(parents=True, exist_ok=True)
    for n, (title, body) in enumerate(changes, 1):
        folder = archive / f"{n:03d}-{slug(DATED.sub('', title) or title)}"
        folder.mkdir()
        (folder / "proposal.md").write_bytes(
            f"# {n:03d} {title}\n\nTaken over from CHANGE.md of mode quick (ppp init --from-quick); git keeps the full text.\n\n"
            f"{body}".encode("utf-8"))
        (folder / "tasks.md").write_bytes(
            f"# Tasks {n:03d} {title}\n\n## 1. Mode quick\n- [x] 1.1 Proposed, built, checked, imported and tested in mode "
            "quick; what was tested stands in proposal.md\n".encode("utf-8"))
        request = _section(body.replace("### ", "## "), "Request") or body
        goal = next((line.strip() for line in request.splitlines() if line.strip()), "")
        goal = re.sub(r"^(?:-\s*)?Request:\s*", "", goal).replace("|", "/")[:120]
        rows.append(f"| {n:03d} | [{title}](changes/archive/{folder.name}/proposal.md) | {goal} | done |")
    roadmap = (TEMPLATES / "project" / "ROADMAP.md").read_text(encoding="utf-8")
    roadmap = roadmap.replace("|---|---|---|---|\n", "|---|---|---|---|\n" + "".join(r + "\n" for r in rows))
    (root / "ROADMAP.md").write_bytes(roadmap.encode("utf-8"))
    manual, points = _section(text, "Manual changes in the tenant"), _section(text, "Open points")
    manual = "\n".join(line for line in manual.splitlines() if line.startswith("- ")) or "- none"
    points = "\n".join(line for line in points.splitlines() if line.startswith("- ")) or "- none"
    state = fill((TEMPLATES / "project" / "STATE.md").read_text(encoding="utf-8"), {"mode": mode})
    state = state.replace("<one or two sentences>", "Step 3 of the intake (inventories, drafts in specs/), then the skill clarify.")
    state = state.replace("## Open questions and assumptions to confirm\n- none", "## Open questions and assumptions to confirm\n" + points)
    state = state.replace("needs the state.\n- none", "needs the state.\n" + manual)
    state = state.replace('<solution, version, date, or "none yet">',
                          f"see changes/archive/{folder.name}/proposal.md, Starting point" if folder else "none yet")
    (root / "STATE.md").write_bytes(state.encode("utf-8"))
    for d in ("specs", "decisions") + (() if modules else ("components",)):
        if not any((root / d).glob("*")):
            (root / d).mkdir(parents=True, exist_ok=True)
            (root / d / ".gitkeep").write_bytes(b"")
    if not any(archive.iterdir()):
        (archive / ".gitkeep").write_bytes(b"")
    (root / "solution").mkdir(exist_ok=True)
    if not any((root / "solution").iterdir()):
        (root / "solution" / ".gitkeep").write_bytes(b"")
    if (root / "CHANGE.md").is_file():
        (root / "CHANGE.md").unlink()
    out = [f"Taken up as a project in mode {mode}, prefix {prefix}, storage {kind}: "
           + (f"{len(changes)} archived packages (001…{len(changes):03d}) with ROADMAP.md rows" if changes else "no change in CHANGE.md")
           + "; STATE.md with the manual changes and open points; CHANGE.md removed (git keeps it). History and solution/ stay.",
           "Created: " + ", ".join(created + ["ROADMAP.md", "STATE.md"])]
    if kind == "github":
        out.append("Storage github: set the remote with ppp storage github --remote <url> (it checks the history for credentials), "
                   "then push after a card.")
    out.append("Next: step 3 of the skill intake (inventories, drafts in specs/), then the skill clarify. Commit now.")
    return out


# ------------------------------------------------------------------ check
def _validate_config(config: dict, rep: Report) -> None:
    def need(key, kind):
        if not isinstance(config.get(key), kind):
            rep.error(f"S project.json: {key} missing or not {kind.__name__}")
            return False
        return True

    if need("structureVersion", int):
        v = config["structureVersion"]
        if v < STRUCTURE_VERSION:
            rep.error(f"S project.json: structureVersion {v} is outdated; run ppp migrate")
        elif v > STRUCTURE_VERSION:
            rep.error(f"S project.json: structureVersion {v} is newer than this ppp ({STRUCTURE_VERSION}); update ppp")
    need("name", str)
    if need("prefix", str) and not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", config["prefix"]):
        rep.error(f"S project.json: prefix {config['prefix']!r} is not letters and digits")
    if need("mode", str) and config["mode"] not in MODES:
        rep.error(f"S project.json: mode {config['mode']!r} is not one of {', '.join(MODES)}")
    if need("modules", list):
        for m in config["modules"]:
            if m not in MODULES:
                rep.error(f"S project.json: unknown module {m!r}")
    if need("solutions", list):
        roles = [s.get("role") for s in config["solutions"] if isinstance(s, dict)]
        if len(roles) != len(config["solutions"]) or any(not s.get("uniqueName") for s in config["solutions"]):
            rep.error("S project.json: each solution needs uniqueName and role")
        if any(r not in ROLES for r in roles):
            rep.error(f"S project.json: role must be one of {', '.join(ROLES)}")
        for role in ("main", "transfer"):
            if roles.count(role) > 1:
                rep.error(f"S project.json: more than one solution with role {role}")
        if "transfer" in roles and "main" not in roles:
            rep.error("S project.json: a transfer solution needs a main solution")
    # one language since 0.28.6 (WAS_KANN_WEG): fileLanguage, with handbookLanguage only where the handbook differs
    if "handbookLanguage" in config and not isinstance(config["handbookLanguage"], str):
        rep.error("S project.json: handbookLanguage must be a language code such as de or en")
    if config.get("structureVersion", 0) >= 2 or "storage" in config:
        if need("storage", str) and config["storage"] not in storage.STORAGES:
            rep.error(f"S project.json: storage {config['storage']!r} is not one of {', '.join(storage.STORAGES)}")
    # optional, without a new structure version: exchange/ in git, so that ZIPs reach another computer (S-3)
    if "exchange" in config and config["exchange"] not in storage.EXCHANGES:
        rep.error(f"S project.json: exchange {config['exchange']!r} is not one of {', '.join(storage.EXCHANGES)}")
    if "trainingFormat" in config and config["trainingFormat"] not in TRAINING_FORMATS:
        rep.error(f"S project.json: trainingFormat {config['trainingFormat']!r} is not one of {', '.join(TRAINING_FORMATS)}")
    # optional, without a new structure version (like trainingFormat): a project without environment is offline
    if "environment" in config and not (isinstance(config["environment"], str) and ALIAS.fullmatch(config["environment"])):
        rep.error(f"S project.json: environment {config['environment']!r} is not an alias of lower-case letters, digits and "
                  "hyphens (the name of its file in environments/)")
    # optional, without a new structure version: the unique name of the Publisher of the solutions (its four values are
    # kept once per computer in ~/.ppp/settings.json); the prefix above is the project's own, not the Publisher's
    if "publisher" in config:
        try:
            check_publisher_name(config["publisher"])
        except ToolError:
            rep.error(f"S project.json: publisher {config['publisher']!r} is not the unique name of a Publisher: a text of "
                      "letters, digits and underscores, not starting with a digit")
    # confirmImport of before is no error any more: _environments warns, since the card follows imports alone (26.11.)
    # optional, without a new structure version (HOME HO-5, HO-10): what proved itself, and the ID in the team folder
    for problem in catalog.problems(config):
        rep.error("S project.json: " + problem)
    if "teamId" in config and not (isinstance(config["teamId"], str) and re.fullmatch(r"[0-9a-f]{8}", config["teamId"])):
        rep.error(f"S project.json: teamId {config['teamId']!r} is not the ID ppp projects --share wrote (8 hex digits)")
    if config.get("pacDirect") == "ask":    # 0.28.3 offered it; the agents view of VS Code did not ask (probe 27.11.)
        rep.warn("project.json: pacDirect ask is gone: the agents view of VS Code ran pac without asking. ppp "
                 "counts it as deny. Ask the user on a card: ppp connect --pac-direct deny, or allow on its own card")
    elif "pacDirect" in config and config["pacDirect"] not in tenant.PAC_DIRECT:
        rep.error(f"S project.json: pacDirect {config['pacDirect']!r} is not one of deny, allow")
    if "fileLanguage" in config and not (isinstance(config["fileLanguage"], str) and re.fullmatch(r"[a-z]{2}(-[A-Z]{2})?",
                                                                                                     config["fileLanguage"])):
        rep.warn(f"S project.json: fileLanguage {config['fileLanguage']!r} is not a language code such as de or en; "
                 "files follow the chat language until it is")
    if "extraEntries" in config:
        given = config["extraEntries"]
        bad = [e for e in given if not _relative(e)] if isinstance(given, list) else None
        if bad is None or bad:
            rep.error("S project.json: extraEntries must be a list of paths inside the project, relative with /, such as "
                      "Vorlagen or components/notes" + (f" (not: {', '.join(map(repr, bad[:3]))})" if bad else ""))
    known = {"structureVersion", "name", "prefix", "mode", "storage", "exchange", "modules", "solutions", "handbookLanguage",
             "trainingFormat", "environment", "confirmImport", "publisher", "proven", "teamId", "pacDirect", "fileLanguage",
             "extraEntries", "connectedFor"}
    extra = sorted(set(config) - known)
    near = {k: m[0] for k in extra for m in [difflib.get_close_matches(k.casefold(), [n.casefold() for n in known], 1, 0.8)] if m}
    for key, match in near.items():   # enviroment: the project would be offline, and the pac hook would let pac through
        rep.warn(f"S project.json: {key} is no field ppp knows; meant {next(n for n in known if n.casefold() == match)}? "
                 "Ask the user before changing it")
    extra = [k for k in extra if k not in near]
    if extra:   # a field of a newer ppp or one the user added: it changes nothing here
        rep.warn("S project.json: fields this ppp does not know: " + ", ".join(extra))


def _relative(entry: object) -> bool:
    """An entry of extraEntries: a path inside the project, relative, with /."""
    return (isinstance(entry, str) and bool(entry.strip("/ ")) and "\\" not in entry and ":" not in entry
            and not entry.startswith("/") and ".." not in entry.split("/"))


def _kept(root: Path, rel: str) -> bool:
    """rel, or a folder above it, is the user's to keep (LEITPLANKEN L-6, L-16): in extraEntries of project.json, or
    in a material block of .gitignore (ppp keep). Without regard to case, as Windows and macOS name files."""
    try:
        given = json.loads((root / "project.json").read_text(encoding="utf-8-sig")).get("extraEntries")
    except (OSError, ValueError, AttributeError):
        given = None
    kept = {e.strip("/").casefold() for e in given if _relative(e)} if isinstance(given, list) else set()
    kept |= {e.casefold() for e in storage.kept_material(root)}
    parts = rel.strip("/").split("/")
    return any("/".join(parts[:i]).casefold() in kept for i in range(1, len(parts) + 1))


def _environments(root: Path, config: dict, rep: Report) -> None:
    """environments/<alias>.json holds the IDs of an environment as the project needs them. Four keys have a fixed
    meaning: environmentUrl, role, inUse (a description: the solution is in productive use there) and imports (alone
    what decides the card before an import, tenant.imports_of); ppp writes inUse no more since 0.28.6 and reads it in
    old files. The role and the address may still be missing (ppp connect sets both; pac does not name the role).
    Three more hold the bindings, values and switches: connectionReferences, environmentVariables and flowSwitches. The
    file of a move target (ppp connect --target) lies beside that of the project's environment and is checked the same
    way. confirmImport in project.json, a field of before, gives a warning."""
    alias = config.get("environment") if isinstance(config.get("environment"), str) else None
    folder = root / "environments"
    files = {p.stem: p for p in sorted(folder.glob("*.json"))} if folder.is_dir() else {}
    if alias and alias not in files:
        rep.error(f"S environments/{alias}.json missing: project.json names {alias} as the environment of this project")
    own_data = {}
    for name, path in files.items():
        where = f"S environments/{path.name}"
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except ValueError as ex:
            rep.error(f"{where} is not valid JSON: {ex}")
            continue
        if not isinstance(data, dict):
            rep.error(f"{where} must be a JSON object")
            continue
        own, before = name == alias, rep.errors
        if "role" in data and data.get("role") not in ENVIRONMENT_ROLES:
            rep.error(f"{where}: role must be one of {', '.join(ENVIRONMENT_ROLES)}")
        elif "role" not in data and own:
            rep.warn(f"{where}: {NO_ROLE} ppp connect --role development|test|production sets it.")
        if "inUse" in data and not isinstance(data.get("inUse"), bool):     # written no more since 0.28.6, read
            rep.error(f"{where}: inUse must be true or false (true: the solution is in productive use there)")
        if "imports" in data and data["imports"] not in tenant.IMPORTS:
            rep.error(f"{where}: imports must be card, auto or never (ppp connect --imports sets it); until then ppp only "
                      "reads there")
        url = data.get("environmentUrl")
        if url is not None and not (isinstance(url, str) and ENVIRONMENT_URL.fullmatch(url)):
            rep.error(f"{where}: environmentUrl must be the address of the environment, https://<name>.crm<n>.dynamics.com")
        elif url is None and own:
            rep.warn(f"{where}: environmentUrl missing; nothing reaches the tenant until the address of the environment is known")
        # what a move into the environment needs (ERWEITERUNGEN C.4), and what ppp tenant --write keeps; each where it occurs
        texts = lambda value, empty: isinstance(value, dict) and all(isinstance(k, str) and (isinstance(v, str) or (empty and v is None))
                                                                     for k, v in value.items())
        if "connectionReferences" in data and not texts(data["connectionReferences"], False):
            rep.error(f"{where}: connectionReferences must be an object of logical names, each with the ID of its connection "
                      "(a text)")
        if "environmentVariables" in data and not texts(data["environmentVariables"], True):
            rep.error(f"{where}: environmentVariables must be an object of schema names, each with its value (a text) or null "
                      "(the default applies)")
        switches = data.get("flowSwitches")
        if "flowSwitches" in data and not (isinstance(switches, dict)
                                           and all(isinstance(switches.get(k, []), list) and all(isinstance(n, str) for n in switches.get(k, []))
                                                   for k in ("on", "off"))
                                           and isinstance(switches.get("readOn", ""), str)):
            rep.error(f"{where}: flowSwitches must be an object with the lists on and off (names of flows) and readOn (a date)")
        if own:
            own_data = data
        if own and rep.errors == before:
            card = {"never": "no import, ppp only reads (imports never)", "card": "always",
                    "auto": "only on a deviation in the tenant"}[tenant.imports_of(data, config)]
            rep.info(f"S connected project: environment {alias}, role {data.get('role') or 'not set yet'}"
                     + (", in productive use" if data.get("inUse") is True else "")
                     + f"; card before each import: {card}. The tenant through ppp connect, export, import, tenant, runs "
                       "and members; pac for local work (solution pack, unpack) is fine.")
    if "confirmImport" in config:   # a field of before: the card before an import follows imports alone (26.11.)
        if alias:
            rep.warn(f"S project.json: confirmImport is gone: the card before an import follows imports in "
                     f"environments/{alias}.json alone (now: {tenant.imports_of(own_data, config)}); ppp connect --imports "
                     "card|auto writes it and removes confirmImport")
        else:
            rep.warn("S project.json: confirmImport is gone, and an offline project imports nothing: remove it")


def _numbered(root: Path, entries: list[str], where: str, rep: Report, suffix: str = "", active: frozenset = frozenset()) -> None:
    """Names NNN-name: ppp new counts on, ppp reads only these as packages and decisions. A number twice among the
    active packages is an error, since ppp archive and the package by number then fail; the rest a warning."""
    numbers: dict[str, str] = {}
    # sorted, the active packages first: the same findings on every file system (iterdir follows it), and two
    # active ones with one number stay an error even when an archived one sorts between them
    for e in sorted(entries, key=lambda e: (e not in active, e)):
        stem = e[:-len(suffix)] if suffix and e.endswith(suffix) else e
        m = NUMBERED.match(stem) if (not suffix or e.endswith(suffix)) else None
        if not m:
            if not _kept(root, f"{where}/{e}"):
                rep.warn(f"S {where}/{e}: name is not NNN-name{suffix} (three digits, lower case, hyphens), so ppp does not "
                         f"read it as one of {where}/; the user's file? keep it with ppp keep {where}/{e}, or rename it")
            continue
        if m.group(1) in numbers:
            both = {numbers[m.group(1)], e} <= active
            (rep.error if both else rep.warn)(f"S {where}: number {m.group(1)} used twice ({numbers[m.group(1)]}, {e})"
                                              + ("; ppp archive and the package by number need one each" if both else ""))
        numbers[m.group(1)] = e


def _outside(root: Path, quick: bool = False) -> list[tuple[Path, bool]]:
    """Top-level entries outside the structure, each with True when git does not track it."""
    allowed = (set(QUICK_FILES) | set(QUICK_DIRS)) if quick else \
        set(CORE_FILES) | {d.split("/")[0] for d in CORE_DIRS} | set(OPTIONAL_DIRS)
    repo = gitutil.is_repo(root)
    # the user's entries kept on purpose (ppp keep, L-6) and the lock files of Office beside them are no leftovers
    found = [p for p in sorted(root.iterdir()) if not p.name.startswith(".") and p.name not in allowed
             and not storage.SCRATCH.search(p.name) and not _kept(root, p.name)]
    if repo and found:  # the user's material that .gitignore keeps outside git is no leftover (L-16)
        names = "\0".join(p.name for p in found).encode("utf-8")
        ignored = set(gitutil.git(root, "check-ignore", "-z", "--stdin", check=False, data=names)
                      .decode("utf-8", "replace").split("\0"))
        found = [p for p in found if p.name not in ignored]
    # a leftover outside git stays on one computer only, e.g. after a transition done on the other one
    return [(p, repo and not gitutil.git(root, "ls-files", "--", p.name).strip()) for p in found]


def _is_link(path: Path) -> bool:
    return path.is_symlink() or getattr(os.path, "isjunction", lambda _: False)(path)


def _empty_tree(path: Path) -> int | None:
    """Number of folders of a tree without files and links, hidden entries included; None otherwise."""
    if _is_link(path):
        return None
    folders = 0
    for top, dirs, files in os.walk(path, followlinks=False):
        if files or any(_is_link(Path(top, d)) for d in dirs):
            return None
        folders += 1
    return folders


def package_leftovers(root: Path) -> list[Path]:
    """Folders in changes/ that hold no file. Git tracks no empty folder: where a pull archived a package, an empty
    subfolder of it stays behind under the old name. Such a folder is no package."""
    changes = root / "changes"
    if not changes.is_dir():
        return []
    return [p for p in sorted(changes.iterdir())
            if p.is_dir() and p.name != "archive" and not p.name.startswith(".") and _empty_tree(p) is not None]


def keep(root: Path, names: list[str]) -> list[str]:
    """ppp keep <path> …, after a card (LEITPLANKEN L-6, L-16): the user keeps these entries where they are, and ppp check
    names them no more. One that git tracks goes into extraEntries of project.json; one outside git into a material
    block of .gitignore, so no commit takes it and ppp backup does not wait for it (review 26.11.: an untracked entry in
    extraEntries stopped ppp backup, and the way out was committing the user's file)."""
    path = root / "project.json"
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    given = config.get("extraEntries")
    extra = [e for e in given if _relative(e)] if isinstance(given, list) else []
    repo = gitutil.is_repo(root)
    listed, outside, changed = [], [], False
    for name in names:
        rel = name.replace("\\", "/").strip().strip("/")
        while rel.startswith("./"):
            rel = rel[2:]
        if not _relative(rel):
            raise ToolError(f"{name}: a path inside the project, relative, such as Vorlagen or components/notes")
        rel = _on_disk(root, rel)
        target = root / rel
        if not target.exists():
            raise ToolError(f"{rel} does not exist in {root}")
        parts = rel.split("/")
        if (parts[0] == "components" and len(parts) > 1 and parts[1] in MODULES     # an inactive module (final review 26.11.)
                and parts[1] not in (config.get("modules") or [])):
            raise ToolError(f"{rel} is the folder of the module {parts[1]}: kept outside git it would stay there after the "
                            f"module is activated. To work with it, add {parts[1]} to modules in project.json; ppp check "
                            "then checks it. Material of the user goes into a folder of its own, such as inputs/.")
        tracked = not repo or bool(gitutil.git(root, "ls-files", "--", rel).strip())
        # a ZIP the user committed on purpose is what ppp check names too (learning session 01.12.: a transfer ZIP kept
        # in git for the second computer stayed an error for six sessions, and the agent stopped before the import)
        zip_in_git = repo and tracked and target.is_file() and rel.lower().endswith(".zip")
        if not zip_in_git and not _deviation(root, rel, config):
            raise ToolError(f"{rel} is part of the structure: ppp keep takes only what ppp check names as outside it, so "
                            "no working copy, package, decision or environment file drops out of git and the backup.")
        if tracked:
            same = [e for e in extra if e.strip("/").casefold() == rel.casefold()]
            if not same:
                extra.append(rel)
                listed.append(rel)
                changed = True
            elif same != [rel]:     # notizen for Notizen/: the spelling on disk, which git knows
                extra = [e for e in extra if e not in same] + [rel]
                changed = True
        else:
            outside.append(target)
            same = [e for e in extra if e.strip("/").casefold() == rel.casefold()]
            if same:    # listed by hand before: outside git it belongs into .gitignore
                extra = [e for e in extra if e not in same]
                changed = True
    ignored = storage.keep_material(root, outside)
    if changed:
        config = {k: v for k, v in config.items() if k != "extraEntries"}
        if extra:
            config["extraEntries"] = extra
        path.write_bytes((json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    out = []
    if listed:
        out.append("Kept in the project, in extraEntries of project.json (ppp check names them no more): " + ", ".join(listed))
    if ignored:
        out.append("Kept in the folder, outside git (.gitignore): " + ", ".join(ignored) + "; no commit takes them, and ppp "
                   "backup does not wait for them.")
    if not (listed or ignored):
        out.append("Kept already: " + ", ".join(names))
    files = [f for f, on in (("project.json", changed), (".gitignore", bool(ignored))) if on]
    if files:
        out.append(f"Commit {' and '.join(files)}.")
    return out


def _deviation(root: Path, rel: str, config: dict) -> bool:
    """rel, or a folder above it, is what ppp check names as outside the structure (review 26.11.: ppp keep took
    solution/<Name>, a package and an environment file out of git and the backup)."""
    parts = rel.split("/")
    quick = config.get("mode") == "quick"
    allowed = (set(QUICK_FILES) | set(QUICK_DIRS)) if quick else \
        set(CORE_FILES) | {d.split("/")[0] for d in CORE_DIRS} | set(OPTIONAL_DIRS)
    top = parts[0]
    if top.startswith(".") or storage.SCRATCH.search(top):
        return False
    if top not in allowed:
        return True
    if len(parts) < 2 or parts[1].startswith("."):
        return False
    second, here = parts[1], root / top / parts[1]
    if top == "components":
        if second not in [m for m in config.get("modules") or [] if m in MODULES]:
            return True
        known = MODULE_PARTS.get(second)
        if known is None or len(parts) < 3 or parts[2].startswith("."):
            return False
        third, path = parts[2], here / parts[2]
        if third in known:      # only a loose file among the custom connectors
            return third == "connectors" and len(parts) >= 4 and (path / parts[3]).is_file()
        return not ((second == "power-automate" and path.suffix == ".md" or second == "office-scripts" and path.suffix == ".ts")
                    and path.is_file())
    if quick:
        return False
    if top == "specs":
        return not (here.is_file() and here.suffix == ".md")
    if top == "docs":
        return second not in DOCS_DIRS
    if top == "changes":
        if second == "archive":
            return len(parts) >= 3 and not (NUMBERED.match(parts[2]) and (here / parts[2]).is_dir())
        return not (NUMBERED.match(second) and here.is_dir())
    if top == "decisions":
        return not (second.endswith(".md") and NUMBERED.match(second[:-3]))
    return False


def _on_disk(root: Path, rel: str) -> str:
    """rel with its names as they are on disk: Windows and macOS find vorlagen as Vorlagen, git does not."""
    here, parts = root, []
    for part in rel.split("/"):
        names = [p.name for p in here.iterdir()] if here.is_dir() else []
        hit = part if part in names else next((n for n in names if n.casefold() == part.casefold()), part)
        parts.append(hit)
        here = here / hit
    return "/".join(parts)


def remove_leftovers(root: Path, dry_run: bool = False) -> list[str]:
    """Remove local leftover trees outside git that hold no files (GEN-20261025-WIN-01), and the folders in changes/
    without files."""
    removed, kept = [], []
    try:
        quick = json.loads((root / "project.json").read_text(encoding="utf-8-sig")).get("mode") == "quick"
    except (OSError, ValueError, AttributeError):
        quick = False
    trees = [(p, p.name + "/") for p, local in _outside(root, quick) if local and p.is_dir()]
    for p, label in trees + [(p, f"changes/{p.name}/") for p in package_leftovers(root)]:
        count = _empty_tree(p)
        if count is None:
            kept.append(label)
            continue
        removed.append(f"{label} ({count} folders)")
        if dry_run:
            continue
        for top, _, _ in os.walk(p, topdown=False):
            try:
                os.rmdir(top)
            except PermissionError:
                # OneDrive folders on Windows carry the read-only attribute; clear only that, never the access rights
                os.chmod(top, os.stat(top).st_mode | stat.S_IWRITE)
                os.rmdir(top)
    out = [("Plan, nothing changed yet. " if dry_run else "") + "Local leftovers without files "
           + ("to remove" if dry_run else "removed") + ": " + (", ".join(removed) or "-")]
    if kept:
        out.append("Leftovers with files or links, untouched, perhaps the user's: ask on a card whether to keep them "
                   "(ppp keep <path>) or move them: " + ", ".join(kept))
    return out


def _leftovers(root: Path, copies: list, rep: Report, quick: bool = False) -> None:
    """Entries outside the structure; a local one without files can go with ppp archive --leftovers."""
    for p, local in _outside(root, quick):
        if p.name in {c for c, _, _ in copies}:
            continue
        empty = _empty_tree(p) if local and p.is_dir() else None
        if empty is not None:
            rep.warn(f"S not part of the structure: {p.name}/ (not in git: a local leftover without files, {empty} folders; "
                     "ppp archive --leftovers removes it after a card)")
        else:
            rep.warn(f"S not part of the structure{' of mode quick' if quick else ''}: {p.name}{'/' if p.is_dir() else ''}"
                     + (" (not in git; " if local else " (")
                     + f"the user's? ask on a card: keep it here, ppp keep {p.name}"
                     + (", outside git" if local else "") + ("" if quick else "; or move it into inputs/, legacy/ or docs/")
                     + ")")


def _publisher(root: Path, config: dict, in_settings: str | None, rep: Report) -> None:
    """The Publisher in project.json against the unpacked solutions of the project and against the settings of this
    computer; at most one line for each. Silent when the settings have none (the session start says so)."""
    named = config.get("publisher") if isinstance(config.get("publisher"), str) and config.get("publisher") else None
    found = []  # (solution, unique name of its Publisher), in the order of project.json
    for entry in config.get("solutions") or []:
        name = entry.get("uniqueName") if isinstance(entry, dict) else None
        if isinstance(name, str) and name and (root / "solution" / name / solution.SOLUTION_XML).is_file():
            try:
                publisher = solution.read_publisher(root / "solution" / name)
            except (ToolError, OSError):
                continue
            if publisher:
                found.append((name, publisher["uniqueName"]))
    if "publisher" not in config and found:
        rep.info(f"S solution/{found[0][0]} has the Publisher {found[0][1]}, project.json names none: add "
                 f'"publisher": "{found[0][1]}" to project.json')
    elif named:
        other = [(n, p) for n, p in found if p != named]
        if other:
            rep.warn(f"S solution/{other[0][0]} has the Publisher {other[0][1]}, project.json names {named}"
                     + (f" (and {len(other) - 1} more solutions with another Publisher)" if len(other) > 1 else "")
                     + ": fix the publisher in project.json, or the solution was created under the wrong Publisher")
        if in_settings and in_settings != named:
            rep.info(f"S project.json names the Publisher {named}, the settings of this computer {in_settings}: the project's "
                     "publisher stands for this project (ppp settings --publisher-name changes the settings)")


def _components(root: Path, config: dict, rep: Report, quick: bool = False) -> list[str]:
    """components/: one folder per module of project.json; in mode quick without the inventory README."""
    modules = [m for m in config.get("modules") or [] if m in MODULES]
    comp = root / "components"
    if comp.is_dir():
        for p in sorted(comp.iterdir()):
            if p.name.startswith("."):
                continue
            if p.name not in modules and not _kept(root, f"components/{p.name}"):
                rep.warn(f"S components/{p.name}: not an active module in project.json (add the module, keep it with ppp "
                         f"keep components/{p.name}, or move it)")
        for m in modules:
            folder = comp / m
            if not quick and not (folder / "README.md").is_file():
                rep.warn(f"S components/{m}/README.md missing (inventory of the module)")
            parts = MODULE_PARTS.get(m)
            if parts and folder.is_dir():
                for p in sorted(folder.iterdir()):
                    if p.name.startswith(".") or p.name in parts:
                        continue
                    if m == "power-automate" and p.is_file() and p.suffix == ".md":
                        continue  # <flow>.md
                    if m == "office-scripts" and p.is_file() and p.suffix == ".ts":
                        continue  # <script>.ts
                    if not _kept(root, f"components/{m}/{p.name}"):
                        rep.warn(f"S components/{m}/{p.name}: not part of the module structure (a script belongs in "
                                 f"generator/ or tests/; the user may keep it here: ppp keep components/{m}/{p.name})")
                # a custom connector is a component of its own that other projects reuse: one folder each with its
                # definition, script, test bodies and README (GEN-20261110-MAC-02)
                loose = [p.name for p in sorted((folder / "connectors").iterdir())
                         if p.is_file() and not p.name.startswith(".") and not _kept(root, f"components/{m}/connectors/{p.name}")
                         ] if (folder / "connectors").is_dir() else []
                if loose:
                    rep.warn(f"S components/{m}/connectors/{loose[0]}: a custom connector has its own folder, "
                             f"components/{m}/connectors/<name>/")
            if m == "office-scripts" and folder.is_dir() and (folder / "README.md").is_file():
                _script_inventory(folder, rep)
    return modules


SCRIPT_CELL = re.compile(r"(?<![\w./-])([\w.-]+\.ts)(?![\w.])")


def script_rows(readme: str) -> list[str]:
    """The scripts the inventory of components/office-scripts/ names: the .ts file in the first cell of a table row."""
    names = []
    for line in readme.splitlines():
        cells = line.strip().strip("|").split("|") if line.lstrip().startswith("|") else []
        found = SCRIPT_CELL.search(cells[0]) if cells else None
        if found and found.group(1) not in names:
            names.append(found.group(1))
    return names


def _script_inventory(folder: Path, rep: Report) -> None:
    """components/office-scripts/README.md is the inventory: a row per script, a file per row (OFFICE_SCRIPTS OS-1)."""
    listed = script_rows((folder / "README.md").read_text(encoding="utf-8"))
    files = sorted(p.name for p in folder.glob("*.ts") if p.is_file())
    for name in files:
        if name not in listed:
            rep.warn(f"S components/office-scripts/{name}: not in the inventory; add its row to README.md (file in the "
                     "library, parameters, returns, since)")
    for name in listed:
        if name not in files:
            rep.warn(f"S components/office-scripts/README.md names {name}, the file is missing")


def _solution_folders(root: Path, config: dict, rep: Report) -> None:
    """solution/: one folder per solution of project.json."""
    names = [s.get("uniqueName") for s in config.get("solutions") or [] if isinstance(s, dict)]
    sol = root / "solution"
    if sol.is_dir():
        for p in sorted(sol.iterdir()):
            if not p.name.startswith(".") and p.name not in names:
                rep.error(f"S solution/{p.name}: not a solution in project.json; the commands that take the only folder "
                          "of solution/ could take the wrong one. ppp unpack registers a solution; another folder moves out "
                          "after a card")
        for n in names:
            if n and not (sol / n).is_dir():
                rep.info(f"S solution/{n}: not exported yet")


def _git_settings(root: Path, config: dict, modules: list[str], in_git: bool, repo: bool, rep: Report) -> None:
    """git: settings and no ZIPs, and the storage."""
    if repo:
        attrs = (root / ".gitattributes").read_text(encoding="utf-8") if (root / ".gitattributes").is_file() else ""
        if not re.search(r"^\*\s+-text\s*$", attrs, re.M):
            rep.error("S .gitattributes needs '* -text' (exported files must stay byte-identical)")
        ignored = gitutil.git(root, "check-ignore", "exchange/x.zip", check=False).strip()
        if in_git and ignored:
            rep.error("S project.json: exchange git, but .gitignore ignores exchange/; ppp storage --exchange git sets "
                      "its lines")
        elif not in_git and not ignored:
            rep.error("S exchange/ must be in .gitignore; when its ZIPs must reach another computer: "
                      "ppp storage --exchange git")
        tracked = gitutil.git(root, "ls-files", "-z").decode("utf-8").split("\0")
        zips = [t for t in tracked if t.lower().endswith(".zip") and not (in_git and t.startswith("exchange/"))
                and not _kept(root, t)]
        if zips:
            rep.error(f"S ZIPs in git ({len(zips)}), e.g. {zips[0]}; ZIPs belong in exchange/"
                      + ("" if in_git else ", which travels through git only with ppp storage --exchange git")
                      + f"; one the user keeps in git on purpose: ppp keep {zips[0]}")
        data = [t for t in tracked if t.endswith((".pbi/cache.abf", ".pbi/localSettings.json"))]
        if data:
            rep.error(f"S Power BI data files in git ({len(data)}), e.g. {data[0]}; remove them with git rm --cached")
        probe = "components/power-bi/x.SemanticModel/.pbi/"
        if "power-bi" in modules and not all(gitutil.git(root, "check-ignore", "--no-index", probe + n, check=False).strip()
                                             for n in ("cache.abf", "localSettings.json")):
            rep.error("S .gitignore needs the lines **/.pbi/cache.abf and **/.pbi/localSettings.json "
                      "(Power BI Desktop keeps the imported data and local settings there)")
        # meeting transcripts name people: only their findings go into git (TRANSKRIPT TR-7); a warning, the user decides
        talks = [t for t in tracked if t.lower().endswith(".vtt") or t.rsplit("/", 1)[-1] == "speakers.md"
                 or re.search(r"\.prepared(-\d+)?\.md$", t)
                 or (t.startswith("inputs/transcripts/") and not t.endswith(".findings.md"))]
        if talks:
            rep.warn(f"S transcripts in git ({len(talks)}), e.g. {talks[0]}: they name people. git rm --cached takes them "
                     "out of the next commit; the history keeps them")
        if (root / "inputs" / "transcripts").is_dir() and not gitutil.git(
                root, "check-ignore", "--no-index", "inputs/transcripts/x.vtt", check=False).strip():
            rep.warn("S .gitignore needs the lines inputs/transcripts/* and !inputs/transcripts/*.findings.md "
                     "(transcripts name people; only the findings go into git)")
        if config:
            storage.check(root, config, rep)
    else:
        rep.error("S not a git repository (P7)")


def _change_file(root: Path, rep: Report) -> None:
    """CHANGE.md of mode quick: its sections, which the session start reads in this order, and its budget (SM-7)."""
    path = root / "CHANGE.md"
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    headings = re.findall(r"^## (.+?)\s*$", text, re.M)
    for s in QUICK_SECTIONS:
        if not any(h.startswith(s) for h in headings):
            rep.warn(f"S CHANGE.md: section '## {s}' missing (a heading of the template; ppp init --from-quick reads it)")
    if len(text) > CHANGE_BUDGET:
        rep.warn(f"S CHANGE.md: {len(text):,} characters, more than {CHANGE_BUDGET:,}: condense the completed changes to a few "
                 "lines each and leave the rest to git")


def _check_quick(root: Path, config: dict, rep: Report, notes) -> Report:
    """ppp check in mode quick (SM-4): the four core files, the folders of material and tenant, CHANGE.md."""
    for f in QUICK_FILES:
        if not (root / f).is_file():
            rep.error(f"S core file of mode quick missing: {f}")
    if not (root / "exchange").exists():
        (root / "exchange").mkdir()
        rep.info("S exchange/ was missing and is created (not in git)")
    repo = gitutil.is_repo(root)
    copies = gitutil.conflict_copies(root) if repo else []
    for copy, original, missing in copies:
        rep.warn(f"S {copy}: conflict copy of a sync service (OneDrive, iCloud) beside {original}: compare both, keep the "
                 f"right content in {original}, delete the copy after a card")
    _leftovers(root, copies, rep, quick=True)
    _environments(root, config, rep)
    modules = _components(root, config, rep, quick=True)
    _solution_folders(root, config, rep)
    _change_file(root, rep)
    _git_settings(root, config, modules, storage.exchange_of(config) == "git", repo, rep)
    for note in notes:
        if note:
            rep.warn(note)
    if not rep.errors:
        rep.ok("S structure of mode quick as in SCHNELLMODUS, version " + str(STRUCTURE_VERSION))
    return rep


def check(root: Path, *notes: str | None, settings_publisher: str | None = None) -> Report:
    rep = Report(f"ppp check | {root.name} | structure version {STRUCTURE_VERSION}")
    try:
        config = json.loads((root / "project.json").read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        rep.error("S project.json missing")
        config = {}
    except json.JSONDecodeError as ex:
        rep.error(f"S project.json is not valid JSON: {ex}")
        config = {}
    if config:
        _validate_config(config, rep)
    if config.get("mode") == "quick":
        return _check_quick(root, config, rep, notes)

    for f in CORE_FILES:
        if not (root / f).is_file():    # README, ROADMAP and CLAUDE.md block no step (review 26.11.)
            (rep.warn if f in ("README.md", "ROADMAP.md", "CLAUDE.md") else rep.error)(f"S core file missing: {f}")
    for d in CORE_DIRS:
        if not (root / d).is_dir():     # ppp new needs changes/, changes/archive/ and decisions/
            (rep.error if d in ("changes", "changes/archive", "decisions") else rep.warn)(f"S core folder missing: {d}/")
    in_git = storage.exchange_of(config) == "git"
    if not (root / "exchange").exists():  # not in git or empty there, so a fresh clone lacks it
        (root / "exchange").mkdir()
        rep.info("S exchange/ was missing and is created" + ("" if in_git else " (not in git)"))
    repo = gitutil.is_repo(root)
    copies = gitutil.conflict_copies(root) if repo else []
    for copy, original, missing in copies:
        # a project in OneDrive or iCloud Drive: two computers changed the same file before it synced
        text = f"S {copy}: conflict copy of a sync service (OneDrive, iCloud) beside {original}"
        if missing:
            rep.error(f"{text}, and {original} is missing: restore it with git checkout -- {original}, compare it with "
                      f"the copy, keep the right content in {original}, delete the copy after a card")
        else:
            rep.warn(f"{text}: compare both, keep the right content in {original}, delete the copy after a card")
    _leftovers(root, copies, rep)
    kept = storage.kept_material(root)
    if kept:   # the user's own files, outside git on purpose (L-16, 26.11.)
        rep.info(f"S material kept in the folder, outside git: {', '.join(kept[:6])}" + (" …" if len(kept) > 6 else ""))
    for name in OPTIONAL_DIRS:
        if (root / name).exists() and not (root / name).is_dir():
            rep.error(f"S {name} must be a folder")
    if config:
        _environments(root, config, rep)

    modules = _components(root, config, rep)

    # changes/, decisions/, specs/
    changes = root / "changes"
    if changes.is_dir():
        leftovers = {p.name for p in package_leftovers(root)}
        for name in sorted(leftovers):
            rep.warn(f"S changes/{name}/: a leftover without files, no package (a pull that archived the package leaves it); "
                     "ppp archive --leftovers removes it")
        # sorted: iterdir gives the order of the file system (ext4 differs from NTFS and APFS), the findings do not
        entries = sorted(p.name for p in changes.iterdir() if not p.name.startswith(".") and p.name != "archive" and p.name not in leftovers)
        archived = sorted(p.name for p in (changes / "archive").iterdir() if not p.name.startswith(".")) if (changes / "archive").is_dir() else []
        _numbered(root, entries + archived, "changes", rep, active=frozenset(entries))
        for name in entries + archived:
            folder = changes / name if name in entries else changes / "archive" / name
            if _kept(root, gitutil.rel(root, folder)):
                continue
            if not folder.is_dir():
                if NUMBERED.match(name) and not _kept(root, gitutil.rel(root, folder)):    # a misnamed one is named already
                    rep.warn(f"S {gitutil.rel(root, folder)}: a package is a folder; the user's file? keep it with ppp keep "
                             f"{gitutil.rel(root, folder)}, or move it")
                continue
            for f in ("proposal.md", "tasks.md"):
                if not (folder / f).is_file():
                    rep.warn(f"S {gitutil.rel(root, folder)}/{f} missing (a light package may do with tasks.md)"
                             if f == "proposal.md" else f"S {gitutil.rel(root, folder)}/{f} missing")
    decisions = root / "decisions"
    if decisions.is_dir():
        _numbered(root, sorted(p.name for p in decisions.iterdir() if not p.name.startswith(".")), "decisions", rep, ".md")
    specs = root / "specs"
    if specs.is_dir():
        for p in sorted(specs.iterdir()):
            if not p.name.startswith(".") and not (p.is_file() and p.suffix == ".md") and not _kept(root, f"specs/{p.name}"):
                rep.warn(f"S specs/{p.name}: specs/ holds one .md file per capability (ppp keep specs/{p.name} keeps it)")

    _solution_folders(root, config, rep)

    if config:
        _publisher(root, config, settings_publisher, rep)

    # docs/
    docs = root / "docs"
    if docs.is_dir():
        for p in sorted(docs.iterdir()):
            if not p.name.startswith(".") and p.name not in DOCS_DIRS and not _kept(root, f"docs/{p.name}"):
                rep.warn(f"S docs/{p.name}: docs/ usually holds {', '.join(DOCS_DIRS)} (ppp keep docs/{p.name} keeps it)")

    # one line for all stale walks: they wait for the last open package (GEN-20261201-WIN-01), and 33 lines of them
    # stood at every session start of a delivery (learning session 01.12.)
    handbook = root / "docs" / "handbook" / "walks"
    stale = []
    for p in sorted(handbook.glob("*.json")) if handbook.is_dir() else []:
        try:
            changed = walkfile.stale_screens(root, p)
        except (ToolError, ValueError):
            continue
        if changed:
            stale.append((p, changed))
    if stale:
        p, changed = stale[0]
        more = [q.stem for q, _ in stale[1:]]
        rep.warn(f"S handbook walk {p.stem}: {', '.join(changed)} changed since its pictures"
                 + (f"; so did the screens of {len(more)} more walks ({', '.join(more)})" if more else "")
                 + "; at the close of the last open package in the delivery, run each again (ppp walk "
                 f"{gitutil.rel(root, p.parent)}/<name>.json) and rebuild the handbook outputs with ppp guide")

    # STATE.md, CLAUDE.md
    state = root / "STATE.md"
    if state.is_file():
        text = state.read_text(encoding="utf-8")
        headings = re.findall(r"^## (.+?)\s*$", text, re.M)
        for s in STATE_SECTIONS:
            if s not in headings:
                rep.warn(f"S STATE.md: section '## {s}' missing (a heading of the template)")
        if len(text) > STATE_BUDGET:
            extra = [h for h in headings if h not in STATE_SECTIONS]
            rep.warn(f"S STATE.md: {len(text):,} characters, more than {STATE_BUDGET:,}: keep only the current state, "
                     "move evidence and history to the package's tasks.md, to decisions/ or leave them to git"
                     + (f"; sections beyond the template: {', '.join(extra[:4])}" if extra else ""))
        m = re.search(r"^## Mode\s*\n+(\w+)", text, re.M)
        if m and config.get("mode") and m.group(1) != config["mode"]:
            rep.warn(f"S STATE.md: mode {m.group(1)} differs from project.json ({config['mode']})")
    claude = root / "CLAUDE.md"
    if claude.is_file() and "AGENTS.md" not in claude.read_text(encoding="utf-8"):
        rep.warn("S CLAUDE.md does not refer to AGENTS.md: Claude Code then misses the project rules")

    _git_settings(root, config, modules, in_git, repo, rep)
    if config:
        catalog.check(root, config, rep)

    for note in notes:
        if note:
            rep.warn(note)
    if not rep.errors:
        rep.ok("S structure as in PROJEKTSTRUKTUR, version " + str(STRUCTURE_VERSION))
    return rep


# ------------------------------------------------------------------ migrate
def _storage_from_remote(root: Path, config: dict) -> list[str]:
    """1 -> 2: storage from the remote origin (ABLAGE AB-9); a value written by hand stays."""
    if config.get("storage") in storage.STORAGES:
        return [f"storage {config['storage']} kept"]
    url = storage.remote_url(root)
    kind = storage.kind_of(url) if url else "local"
    if kind is None:
        raise ToolError(f"The remote origin {url} is neither on GitHub nor on Bitbucket: write \"storage\" into "
                        "project.json by hand (github, bitbucket or local), then run ppp migrate again.")
    items = list(config.items())
    config.clear()
    for key, value in items:
        config[key] = value
        if key == "mode":
            config["storage"] = kind
    config.setdefault("storage", kind)
    return [f"storage {kind}: " + (f"from the remote origin {url}" if url else
                                   "no remote, so a local folder; if it belongs on GitHub: ppp storage github --remote <url>")]


MIGRATIONS: dict = {1: _storage_from_remote}  # from version n to n + 1: function(root, config) -> list of lines


def migrate(root: Path) -> list[str]:
    path = root / "project.json"
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    version = config.get("structureVersion")
    if not isinstance(version, int):
        raise ToolError("project.json has no structureVersion")
    if version == STRUCTURE_VERSION:
        return [f"Structure version {version} is current; nothing to migrate."]
    if version > STRUCTURE_VERSION:
        raise ToolError(f"structureVersion {version} is newer than this ppp ({STRUCTURE_VERSION}); update ppp")
    out = []
    while version < STRUCTURE_VERSION:
        step = MIGRATIONS.get(version)
        if step is None:
            raise ToolError(f"No migration from structure version {version}")
        out += step(root, config)
        version += 1
        config["structureVersion"] = version
        path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        out.append(f"Now at structure version {version}.")
    return out


def register_solution(root: Path, unique_name: str) -> str | None:
    """Add a newly unpacked solution to project.json: the first as main, <prefix>Transfer as transfer, further ones
    read-only (S-10)."""
    path = root / "project.json"
    if not path.is_file():
        return None
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    solutions = config.setdefault("solutions", [])
    if any(s.get("uniqueName") == unique_name for s in solutions):
        return None
    roles = [s.get("role") for s in solutions]
    if "main" not in roles:
        role = "main"
    elif unique_name == f"{config.get('prefix')}Transfer" and "transfer" not in roles:
        role = "transfer"
    else:
        role = "read-only"
    solutions.append({"uniqueName": unique_name, "role": role})
    path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    note = {"main": "",
            "transfer": " (packages are built from it; the main solution stays the complete reference)",
            "read-only": " (there is a main solution already; change the role there if this one is the main solution)"}
    return f"Added to project.json as {role} solution: {unique_name}" + note[role]


# ------------------------------------------------------------------ new, archive
def _next_number(names: list[str]) -> str:
    used = [int(n[:3]) for n in names if re.match(r"^\d{3}-", n)]
    return f"{max(used, default=0) + 1:03d}"


LESSON_FIELDS = {"observation": "**Observation:**", "rule": "**Rule:**", "evidence": "**Evidence:**",
                 "validity": "**Validity:**", "tags": "tags:"}


def _lesson(title: str, machine: str, taken: list[str], fields: dict | None) -> tuple[str, str]:
    """ID and text of a lesson: <AREA>-<yyyymmdd>-<machine>-<nn>, the next number after the taken names; the fields
    given replace the placeholders of the template."""
    area, _, rest = title.partition(":")
    if area.strip() not in AREAS or not rest.strip():
        raise ToolError("Lesson title as '<area>: <title>' with area one of " + ", ".join(AREAS))
    today = date.today().isoformat()
    code = f"{AREAS[area.strip()]}-{today.replace('-', '')}-{machine}"
    n = 1 + max((int(Path(name).stem.rsplit("-", 1)[1]) for name in taken
                 if Path(name).name.startswith(f"{code}-") and name.endswith(".md")), default=0)
    lesson_id = f"{code}-{n:02d}"
    text = fill((TEMPLATES / "files" / "lesson.md").read_text(encoding="utf-8"),
                {"id": lesson_id, "title": rest.strip(), "date": today}).replace(
        "area: <power-automate | power-apps | sharepoint | power-bi | copilot-studio | office-scripts | solutions | vscode | general>",
        f"area: {area.strip()}")
    for key, label in LESSON_FIELDS.items():
        value = " ".join(str((fields or {}).get(key) or "").split())
        if value:
            text = re.sub(rf"^{re.escape(label)} <[^>\n]*>$", lambda m: f"{label} {value}", text, count=1, flags=re.M)
    return lesson_id, text


def personal_lesson(folder: Path, title: str, machine: str, fields: dict | None = None) -> Path:
    """A lesson outside a ppp project, in ~/.ppp/lessons/; ppp feedback takes it to the maintainer and moves it to
    sent/, whose names stay taken. Its text comes as options: the agent edits nothing outside its workspace (review
    9.12.)."""
    missing = [f"--{k}" for k in ("observation", "rule", "evidence") if not (fields or {}).get(k)]
    if missing:
        raise ToolError("Outside a ppp project the lesson needs its text as options: " + ", ".join(missing)
                        + " (no tenant names, URLs, IDs or person names).")
    taken = [p.name for p in folder.rglob("*.md")] if folder.is_dir() else []
    lesson_id, text = _lesson(title, machine, taken, fields)
    path = folder / f"{lesson_id}.md"
    folder.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def new(root: Path, kind: str, title: str, machine: str = "MAC", fields: dict | None = None) -> Path:
    today = date.today().isoformat()
    if kind == "package":
        changes = root / "changes"
        names = [p.name for p in changes.iterdir()] + [p.name for p in (changes / "archive").iterdir()]
        roadmap = root / "ROADMAP.md"
        rows = re.findall(r"^\|\s*(\d{3})\s*\|([^|\n]*)\|", roadmap.read_text(encoding="utf-8"), re.M) if roadmap.is_file() else []
        # a row that plans this very package keeps its number: the same name and no folder yet (GEN-20261110-MAC-01)
        started = {n[:3] for n in names if re.match(r"^\d{3}-", n)}
        planned = [n for n, cell in rows if n not in started and slug(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell)) == slug(title)]
        # every other number planned in the roadmap is taken (GEN-20261102-WIN-01)
        number = planned[0] if planned else _next_number(names + [f"{n}-" for n, _ in rows])
        folder = changes / f"{number}-{slug(title)}"
        folder.mkdir(parents=True)
        for f in ("proposal.md", "tasks.md"):
            (folder / f).write_bytes(fill((TEMPLATES / "files" / f).read_text(encoding="utf-8"),
                                          {"number": number, "title": title}).encode("utf-8"))
        return folder
    if kind == "design":
        folder = _package(root, title)
        path = folder / "design.md"
        number = folder.name[:3]
        text = fill((TEMPLATES / "files" / "design.md").read_text(encoding="utf-8"), {"number": number, "title": folder.name[4:]})
    elif kind == "decision":
        number = _next_number([p.name for p in (root / "decisions").iterdir()])
        path = root / "decisions" / f"{number}-{slug(title)}.md"
        text = fill((TEMPLATES / "files" / "decision.md").read_text(encoding="utf-8"), {"number": number, "title": title, "date": today})
    elif kind == "spec":
        path = root / "specs" / f"{slug(title)}.md"
        text = fill((TEMPLATES / "files" / "spec.md").read_text(encoding="utf-8"), {"title": title})
    elif kind == "lesson":
        area, _, rest = title.partition(":")
        if area.strip() not in AREAS or not rest.strip():
            raise ToolError("Lesson title as '<area>: <title>' with area one of " + ", ".join(AREAS))
        code = f"{AREAS[area.strip()]}-{today.replace('-', '')}-{machine}"
        folder = root / "lessons"
        folder.mkdir(exist_ok=True)
        names = [p.name for p in folder.glob(f"{code}-*.md")]
        if gitutil.is_repo(root):  # a learning session removes answered proposals; their IDs stay taken, and so do the
            # IDs it archived them as, which only its commit message names (PAPPS-20261103-WIN-05 twice)
            history = gitutil.git(root, "log", "--all", "--format=%B", "--name-only", "--", "lessons/",
                                  check=False).decode("utf-8", "replace")
            names += [f"{found}.md" for found in re.findall(rf"\b{re.escape(code)}-\d+\b", history)]
        lesson_id, text = _lesson(title, machine, names, fields)
        path = folder / f"{lesson_id}.md"
    else:
        raise ToolError(f"Unknown kind {kind}")
    if path.exists():
        raise ToolError(f"Exists already: {gitutil.rel(root, path)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    # .gitkeep stays: its deletion stayed uncommitted beside the new file (LEITPLANKEN Q11), and ppp check skips it
    return path


def spec_delta(root: Path, package: str, capability: str) -> Path:
    folder = _package(root, package)
    path = folder / "specs" / f"{slug(capability)}.md"
    if path.exists():
        raise ToolError(f"Exists already: {gitutil.rel(root, path)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(fill((TEMPLATES / "files" / "spec-delta.md").read_text(encoding="utf-8"),
                          {"title": capability, "capability": slug(capability)}).encode("utf-8"))
    return path


def _package(root: Path, ref: str) -> Path:
    """An active package by number (003) or folder name."""
    hits = [p for p in (root / "changes").iterdir() if p.is_dir() and p.name != "archive" and (p.name == ref or p.name[:3] == ref.zfill(3))]
    if len(hits) != 1:
        raise ToolError(f"No unique active package {ref!r} in changes/")
    return hits[0]


def archive_ready(root: Path, ref: str) -> Path:
    """The active package by number, every task checked; else a ToolError (also for the dry run of ppp archive)."""
    folder = _package(root, ref)
    tasks = (folder / "tasks.md").read_text(encoding="utf-8") if (folder / "tasks.md").is_file() else ""
    open_tasks = re.findall(r"^\s*- \[ \] (.+)$", tasks, re.M)
    if open_tasks:
        raise ToolError(f"{len(open_tasks)} open tasks in {folder.name}/tasks.md, e.g. {open_tasks[0]!r}")
    return folder


def archive(root: Path, ref: str) -> list[str]:
    folder = archive_ready(root, ref)
    deltas = sorted((folder / "specs").glob("*.md")) if (folder / "specs").is_dir() else []
    target = root / "changes" / "archive" / folder.name
    if target.exists():
        raise ToolError(f"{gitutil.rel(root, target)} exists already; not overwritten.")
    if gitutil.is_repo(root) and gitutil.git(root, "ls-files", gitutil.rel(root, folder)).strip():
        old, new = gitutil.rel(root, folder), gitutil.rel(root, target)
        try:
            gitutil.git(root, "mv", old, new)
        except ToolError as ex:
            # in OneDrive folders on Windows git mv was denied while a plain move worked (SOL-20261024-WIN-01)
            try:
                shutil.move(str(folder), str(target))
            except OSError as move_error:
                raise ToolError(f"{ex}; a plain move failed too ({move_error}). Ask the user.") from move_error
            gitutil.git(root, "add", "-A", "--", old, new)
    else:
        shutil.move(str(folder), str(target))
    out = [f"Archived {folder.name} to changes/archive/."]
    if deltas:
        out.append("Spec changes to merge into specs/ (if not done yet): " + ", ".join(d.name for d in deltas))
    out.append("Set the package to done in ROADMAP.md.")
    out.append("What the user calls proven on a card: ppp catalog --add <path under components/> --note \"<one sentence>\".")
    return out
