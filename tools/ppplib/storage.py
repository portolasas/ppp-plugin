"""Where a project lives and how a local one is backed up (entwurf/ABLAGE.md).

`storage` in project.json (structure version 2): github or bitbucket is git with the remote origin, pushed after each
step; local is git without a remote: commits only, backed up with ppp backup at each stopping point (AB-2, AB-3). Bitbucket is
prepared: a new project starts local and switches with ppp storage bitbucket --remote <url> (AB-6).

A backup is a git bundle with the whole history, <prefix>_<YYYYMMDD-hhmmss>_<commit>.bundle in
<folder of the projects>/ppp-sicherungen/<prefix>/, beside the project folder; ppp creates it (user, 2026-11-26, AB-5).
backupFolder in ~/.ppp/settings.json still overrides it, unless it points into a project. It is checked with git bundle verify before it gets its name; the newest
10 stay (AB-4). ppp check reminds when the last backup is older than 7 days and commits came after it. ppp restore clones
a bundle into a new folder and never overwrites (AB-8). Git prints localized messages, so only exit codes are read.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import NamedTuple

from . import gitutil
from .project import MOVED_NOTE, RETIRED, ToolError, holds_project, load_config
from .report import Report

STORAGES = ("github", "bitbucket", "local")
NAMES = {"github": "GitHub", "bitbucket": "Bitbucket"}
KEEP = 10
REMIND_DAYS = 7
STAMP = "%Y%m%d-%H%M%S"
BUNDLE = re.compile(r"^(?P<prefix>[A-Za-z][A-Za-z0-9]*)_(?P<stamp>\d{8}-\d{6})_(?P<commit>[0-9a-f]{7,40})\.bundle$")
BITBUCKET_LATER = ("Bitbucket is prepared, not connected yet (ABLAGE AB-6): start with --storage local and note "
                   "Bitbucket as the target in STATE.md; once it is connected, ppp storage bitbucket --remote <url> "
                   "switches and the first push takes the whole history.")
# the backups of all projects in one folder lie beside them (user, 2026-11-26): <projects>/ppp-sicherungen/<prefix>/
SIBLING = "ppp-sicherungen"
# lock and system files that Office, LibreOffice and Windows put beside the user's files, untracked: they come and go
# while a file is open, and a backup holds commits only (review 26.11.: Word open on the original stopped ppp backup)
SCRATCH_IGNORES = ("~$*", ".~lock.*#", "desktop.ini", "Thumbs.db")
SCRATCH = re.compile(r"(?:^|/)(?:~\$[^/]*|\.~lock\.[^/]*#|desktop\.ini|thumbs\.db)$", re.I)


def uncommitted(root: Path) -> list[str]:
    """The lines of git status, untracked files included, without SCRATCH files."""
    lines = [line for line in _out(root, "status", "--porcelain", "--untracked-files=all").splitlines() if line.strip()]
    return [line for line in lines if not (line.startswith("?? ") and SCRATCH.search(line[3:].strip().strip('"')))]


def merge_scratch_ignores(root: Path) -> list[str]:
    """Add the SCRATCH lines of the template to the .gitignore of a project made before them; the line ending of the file
    stays. The lines added."""
    path = root / ".gitignore"
    raw = path.read_bytes() if path.is_file() else b""
    eol = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8", "replace")
    missing = [line for line in SCRATCH_IGNORES if line not in text.splitlines()]
    if missing:
        path.write_bytes((((text.rstrip("\r\n") + eol) if text.strip() else "") + eol.join(missing) + eol).encode("utf-8"))
    return missing
NO_FOLDER = "No backup folder: the project folder is unknown here. Run the command in the project folder."

# exchange/ stays out of git (PROJEKTSTRUKTUR S-3) unless the project says "exchange": "git": then the ZIPs travel
# between the computer that builds and the one that reaches the tenant (user, 2026-11-14; three projects had put them
# into git by hand). Its work folders (walks, tenant) stay local either way.
EXCHANGES = ("local", "git")
IGNORE = {"local": ["exchange/"], "git": ["exchange/*/", "!exchange/archive/"]}
_IGNORE_LINE = re.compile(r"^!?/?exchange(/\*{0,2})?/?(archive/?)?$")


class Backup(NamedTuple):
    path: Path
    time: datetime
    commit: str


def of(config: dict) -> str:
    """The storage of a project; one without the field (structure version 1) lies on GitHub (AB-7, AB-9)."""
    return config.get("storage") or "github"


def exchange_of(config: dict) -> str:
    """Whether exchange/ travels through git; without the field it does not."""
    return "git" if config.get("exchange") == "git" else "local"


def write_ignore(root: Path, mode: str) -> bool:
    """Set the lines of .gitignore that decide about exchange/; True when the file changed. Other lines stay."""
    path = root / ".gitignore"
    text = path.read_bytes().decode("utf-8") if path.is_file() else ""
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(newline) if text else []
    at = next((i for i, line in enumerate(lines) if _IGNORE_LINE.match(line.strip())), None)
    kept = [line for line in lines if not _IGNORE_LINE.match(line.strip())]
    if at is None:  # no line yet: at the end, before the empty rest of a file that ends with a line break
        at = len(kept) - 1 if kept and kept[-1] == "" else len(kept)
    new = kept[:at] + IGNORE[mode] + kept[at:]
    if new and new[-1] != "":
        new.append("")
    if new == lines:
        return False
    path.write_bytes(newline.join(new).encode("utf-8"))
    return True


def set_exchange(root: Path, mode: str) -> list[str]:
    """Take exchange/ into git or out of it: project.json and .gitignore. Commits and untracks nothing."""
    if mode not in EXCHANGES:
        raise ToolError(f"exchange must be one of {', '.join(EXCHANGES)}")
    config = load_config(root)
    old = exchange_of(config)
    if mode == "git" and config.get("exchange") != "git":  # beside storage, where the project data lives
        config = {k: v for key, value in config.items() for k, v in
                  ([(key, value), ("exchange", "git")] if key == "storage" else [(key, value)]) if key != "exchange"}
        config.setdefault("exchange", "git")
        _write_config(root, config)
    elif mode == "local" and "exchange" in config:
        del config["exchange"]
        _write_config(root, config)
    ignore = write_ignore(root, mode)
    out = [f"exchange {old} -> {mode}" if old != mode else f"exchange {mode} (unchanged)"]
    if mode == "git":
        out.append("exchange/ and exchange/archive/ are in git from now on: exports, packages and their reports travel "
                   "with git pull and push. Its other folders (walks, tenant) stay on this computer. A ZIP that lies "
                   "elsewhere in git moves there with git mv.")
    elif gitutil.is_repo(root):
        tracked = [t for t in gitutil.git(root, "ls-files", "-z", "exchange").decode("utf-8").split("\0") if t]
        if tracked:
            out.append(f"{len(tracked)} files of exchange/ are still in git: take them out with "
                       "git rm -r --cached exchange (they stay on this computer).")
    if old != mode or ignore:
        out.append("Commit project.json and .gitignore.")
    return out


def remote_url(root: Path) -> str | None:
    if not gitutil.is_repo(root):
        return None
    return gitutil.git(root, "remote", "get-url", "origin", check=False).decode("utf-8", "replace").strip() or None


def kind_of(url: str) -> str | None:
    """github or bitbucket from a remote address; None for another server."""
    low = url.casefold()
    if "github.com" in low:
        return "github"
    if "bitbucket" in low:
        return "bitbucket"
    return None


def setting_in_project(root: Path | None) -> Path | None:
    """backupFolder of the settings when it points into a project: the project folder itself, a folder inside it, or a
    folder that holds a project.json. Such a setting does not count (the pilot's opened project folder had become the
    backup folder of the whole computer, 24.11.)."""
    from . import agent
    base = (agent.read_settings() or {}).get("backupFolder")
    if not base:
        return None
    folder = Path(base).expanduser().resolve()
    if any(holds_project(p) for p in (folder, *folder.parents)):
        return folder   # a project folder or a folder inside one, of this project or another
    if root is not None:
        project = root.resolve()
        if folder == project or project in folder.parents:
            return folder
    return None


def backup_folder(config: dict, root: Path | None = None) -> Path | None:
    """<folder of the projects>/ppp-sicherungen/<prefix>, beside the project (AB-5, 26.11.); backupFolder of the
    settings instead, when it is set and points into no project; for a local project shared with the team the folder of
    this person in the team folder (HOME HO-11), so the retention below never touches a colleague's backups. None only
    without the project folder and without a setting."""
    from . import agent, team
    shared = team.backup_folder(config)
    if shared is not None:
        return shared
    prefix = config.get("prefix")
    if not prefix:
        raise ToolError("project.json has no prefix")
    base = (agent.read_settings() or {}).get("backupFolder")
    if base and setting_in_project(root) is None:
        return Path(base).expanduser() / prefix
    if root is None:
        return None
    return root.resolve().parent / SIBLING / prefix


def is_beside(folder: Path, root: Path) -> bool:
    """True for the backup folder ppp creates itself beside the project."""
    return folder.resolve().parent == root.resolve().parent / SIBLING


def backups(folder: Path, prefix: str | None) -> list[Backup]:
    """The backups of a project (of every project with prefix None), newest first; within one second by file time."""
    found = []
    for p in folder.iterdir() if folder.is_dir() else []:
        m = BUNDLE.match(p.name)
        if m and prefix in (None, m["prefix"]) and p.is_file():
            found.append(Backup(p, datetime.strptime(m["stamp"], STAMP), m["commit"]))
    return sorted(found, key=lambda b: (b.time, b.path.stat().st_mtime_ns), reverse=True)


def _out(root: Path, *args: str) -> str:
    return gitutil.git(root, *args, check=False).decode("utf-8", "replace").strip()


def _head(root: Path) -> str | None:
    return _out(root, "rev-parse", "--verify", "-q", "HEAD") or None


def _since(root: Path, commit: str) -> int | None:
    """Commits after commit up to HEAD; None when commit is unknown here."""
    full = _out(root, "rev-parse", "--verify", "-q", commit + "^{commit}")
    count = _out(root, "rev-list", "--count", f"{full}..HEAD") if full else ""
    return int(count) if count.isdigit() else None


def _first_commit(root: Path) -> datetime:
    times = [int(t) for t in _out(root, "log", "--max-parents=0", "--format=%ct", "HEAD").split() if t.isdigit()]
    return datetime.fromtimestamp(min(times)) if times else datetime.now()


def _commits(n: int | str) -> str:
    return f"{n} commit" + ("" if str(n) == "1" else "s")


def _mb(size: int) -> str:
    return f"{size / 1e6:.1f} MB"


def _write_config(root: Path, config: dict) -> None:
    (root / "project.json").write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
                                       newline="\n")


# ------------------------------------------------------------------ backup, list, restore
def backup(root: Path, keep: int = KEEP) -> list[str]:
    config = load_config(root)
    prefix = config.get("prefix")
    if not prefix:
        raise ToolError("project.json has no prefix")
    if not gitutil.is_repo(root):
        raise ToolError("Not a git repository: nothing to back up (P7).")
    head = _head(root)
    if not head:
        raise ToolError("Nothing committed yet. A backup holds commits only: commit first.")
    dirty = uncommitted(root)
    if dirty:
        raise ToolError(f"{len(dirty)} uncommitted changes, e.g. {dirty[0].strip()}. A backup holds commits only: "
                        "commit them first; the user's own files stay outside git with ppp keep <path> after a card.")
    folder = backup_folder(config, root)
    if folder is None:
        raise ToolError(NO_FOLDER)
    if is_beside(folder, root):
        folder.parent.mkdir(parents=True, exist_ok=True)
    if not folder.parent.is_dir():
        raise ToolError(f"Backup folder not reachable: {folder.parent} (is the drive connected?)")
    if root.resolve() in (folder.resolve(), *folder.resolve().parents):
        raise ToolError(f"The backup folder {folder.parent} lies inside the project; choose one outside it.")
    folder.mkdir(exist_ok=True)
    existing = backups(folder, prefix)
    if existing and head.startswith(existing[0].commit):
        return [f"Nothing new since the last backup {existing[0].path.name}; no backup written."]
    target = folder / f"{prefix}_{datetime.now().strftime(STAMP)}_{head[:12]}.bundle"
    partial = target.with_name(target.name + ".partial")
    partial.unlink(missing_ok=True)
    work = Path(tempfile.mkdtemp(prefix="ppp-backup-"))  # built and checked outside the backup folder, which is often
    try:                                                  # synced: the sync never sees a bundle git is still writing
        built = work / target.name
        gitutil.git(root, "bundle", "create", "-q", str(built), "--all")
        gitutil.git(root, "bundle", "verify", "-q", str(built))
        shutil.copyfile(built, partial)
        os.replace(partial, target)
    except (ToolError, OSError):
        partial.unlink(missing_ok=True)
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
    removed = []
    for old in backups(folder, prefix)[keep:]:
        old.path.unlink()
        removed.append(old.path.name)
    out = [f"Backup: {target} ({_mb(target.stat().st_size)}, {_commits(_out(root, 'rev-list', '--count', 'HEAD'))}, "
           f"HEAD {gitutil.describe(root, 'HEAD')})",
           "Checked with git bundle verify; ppp restore brings back every committed state."]
    if removed:
        out.append(f"Removed {len(removed)} older backups beyond the newest {keep}: " + ", ".join(removed))
    return out


def listing(root: Path) -> list[str]:
    config = load_config(root)
    folder = backup_folder(config, root)
    if folder is None:
        raise ToolError(NO_FOLDER)
    items = backups(folder, config["prefix"])
    if not items:
        return [f"No backups of {config['prefix']} in {folder}."]
    out = [f"Backups of {config['prefix']} in {folder}, newest first ({len(items)}, the newest {KEEP} stay):"]
    for b in items:
        subject = _out(root, "log", "-1", "--format=%h %s", b.commit) or f"{b.commit} (commit unknown here)"
        out.append(f"  {b.time:%Y-%m-%d %H:%M}  {_mb(b.path.stat().st_size):>9}  {subject}  ({b.path.name})")
    since = _since(root, items[0].commit)
    out.append("Since the newest: " + (_commits(since) if since is not None else "its commit is unknown here"))
    return out


def restore(source: Path, target: Path) -> list[str]:
    """Clone a bundle, or the newest bundle in a folder, into a new folder."""
    source = source.expanduser().resolve()
    if source.is_dir():
        found = backups(source, None)
        if not found and (source / "catalog.json").is_file():
            # a project folder of the team folder: one folder of backups per person, the newest of all (HOME HO-13)
            found = sorted((b for sub in source.iterdir() if sub.is_dir() for b in backups(sub, None)),
                           key=lambda b: (b.time, b.path.stat().st_mtime_ns), reverse=True)
        if not found:
            raise ToolError(f"No backup <prefix>_<time>_<commit>.bundle in {source}; give the project's folder "
                            "inside the backup folder or one .bundle file.")
        prefixes = sorted({BUNDLE.match(b.path.name)["prefix"] for b in found})
        if len(prefixes) > 1:
            raise ToolError(f"Backups of several projects in {source} ({', '.join(prefixes)}); give one .bundle file.")
        bundle = found[0].path
    elif source.is_file():
        bundle = source
    else:
        raise ToolError(f"Not found: {source}")
    target = target.expanduser().resolve()
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise ToolError(f"{target} exists and is not empty. ppp restore never overwrites: name a new folder.")
    target.parent.mkdir(parents=True, exist_ok=True)
    gitutil.git(target.parent, "clone", "-q", str(bundle), str(target))
    gitutil.git(target, "remote", "remove", "origin")  # it points to the bundle file
    (target / "exchange").mkdir(exist_ok=True)
    kind = of(load_config(target))
    out = [f"Restored {bundle.name}" + (f" of {bundle.parent.name}" if bundle.parent != source and source.is_dir() else "")
           + f" to {target}: {_commits(_out(target, 'rev-list', '--count', 'HEAD'))}, "
           f"HEAD {gitutil.describe(target, 'HEAD')}. exchange/ is empty: it was never in git."]
    if kind != "local":
        out.append(f"storage {kind}: set the remote again with ppp storage {kind} --remote <url>, or ppp storage local.")
    out.append("Next: open the new folder as the workspace and run ppp check there. Keep working in one folder only; "
               "the old one stays as it is (ABLAGE AB-8).")
    return out


# ------------------------------------------------------------------ material and moving a project
# The user's own files in the folder that becomes the project stay where they are, outside git (user, 2026-11-26, L-16):
# the folder is the user's, ppp only adds its structure. ppp init and ppp move write them into .gitignore.
MATERIAL_HEAD = "# Material that lay in this folder before ppp: it stays where it is, outside git"


def _ignore_pattern(name: str, is_dir: bool) -> str:
    """A .gitignore line for exactly this top-level entry."""
    escaped = "".join("\\" + c if c in "*?[\\" else c for c in name)
    if escaped[:1] in "#!":
        escaped = "\\" + escaped
    if escaped.endswith(" "):
        escaped = escaped[:-1] + "\\ "
    return "/" + escaped + ("/" if is_dir else "")


def keep_material(root: Path, entries: list[Path]) -> list[str]:
    """Add the user's material in the project folder to .gitignore; the names of the entries added. Lock files of
    Office are no material: SCRATCH_IGNORES keeps them out (review 26.11.)."""
    entries = [p for p in entries if not SCRATCH.search(p.relative_to(root).as_posix())]
    if not entries:
        return []
    path = root / ".gitignore"
    raw = path.read_bytes() if path.is_file() else b""
    eol = "\r\n" if b"\r\n" in raw else "\n"     # the template has CRLF on Windows: keep the file's line ending
    text = raw.decode("utf-8")
    lines = text.splitlines()
    new = [(p.relative_to(root).as_posix(), _ignore_pattern(p.relative_to(root).as_posix(), p.is_dir())) for p in entries]
    new = [(name, line) for name, line in new if line not in lines]
    if not new:
        return []
    if MATERIAL_HEAD in lines:     # into the last material block, so it stays one block (kept_material reads blocks)
        end = len(lines) - lines[::-1].index(MATERIAL_HEAD)
        while end < len(lines) and lines[end].startswith("/"):
            end += 1
        lines[end:end] = [line for _, line in new]
        text = eol.join(lines) + eol
    else:
        block = [MATERIAL_HEAD] + [line for _, line in new]
        text = (text.rstrip("\r\n") + eol + eol if text.strip() else "") + eol.join(block) + eol
    path.write_bytes(text.encode("utf-8"))
    return [name for name, _ in new]


def kept_material(root: Path) -> list[str]:
    """The entries of every material block in .gitignore (init and ppp move each may add one), as paths relative to the
    project: what ppp check names as kept in the folder."""
    path = root / ".gitignore"
    if not path.is_file():
        return []
    out, inside = [], False
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line == MATERIAL_HEAD:
            inside = True
            continue
        if not (inside and line.startswith("/")):
            inside = False
            continue
        name = line[1:].rstrip("/")
        name = "".join(c for i, c in enumerate(name) if not (c == "\\" and i + 1 < len(name)))
        if name not in out:
            out.append(name)
    return out




def _inner_worktrees(root: Path) -> list[str]:
    """The linked worktrees inside the project folder, relative to it (such as .claude/worktrees/x): ppp move copies
    them along, so their new place is known before the move (final review 27.11.)."""
    listed = gitutil.git(root, "worktree", "list", "--porcelain", check=False).decode("utf-8", "replace")
    paths = [Path(line[9:]).resolve() for line in listed.splitlines() if line.startswith("worktree ")][1:]
    return [p.relative_to(root).as_posix() for p in paths if root in p.parents]


def _repair_worktrees(target: Path, inner: list[str] | None = None) -> list[str]:
    """After ppp move: a project with linked worktrees, or one that is a linked worktree itself. git worktree repair in
    the new folder points the links at it again (probe 27.11.: the linked worktree said "not a git repository" after the
    move; a moved worktree would be pruned from its main repository and lose its history there). A worktree inside the
    project came along with it: repair gets its new place, so both directions hold."""
    dot = target / ".git"
    if not (dot.is_file() or (dot / "worktrees").is_dir()):
        return []
    try:
        gitutil.git(target, "worktree", "repair", *[str(target / rel) for rel in inner or []])
    except ToolError as ex:
        return [f"WARNING: the git worktrees of this project still point to the old folder ({ex}). Run git worktree repair "
                f"in {target} before working in them."]
    if dot.is_file():
        common = gitutil.git(target, "rev-parse", "--path-format=absolute", "--git-common-dir", check=False).decode().strip()
        return [f"This folder is a linked worktree of {Path(common).parent if common else 'another repository'}; "
                "git worktree repair told it the new place."]
    listed = gitutil.git(target, "worktree", "list", "--porcelain", check=False).decode("utf-8", "replace")
    others = [line[9:] for line in listed.splitlines() if line.startswith("worktree ")][1:]
    return [f"The linked worktrees point to the new folder again (git worktree repair): {', '.join(others)}."] if others else []


def _plain(name: str) -> str:
    """A folder or project name to compare: Reinigungsübersicht and Reinigungsuebersicht are one."""
    name = name.casefold()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue")):
        name = name.replace(a, b)
    return re.sub(r"[^a-z0-9]", "", name)


def move(root: Path, target: Path, now: datetime | None = None, confirmed: bool | str | None = None) -> list[str]:
    """Move a project with its whole history and its local files into another folder (ppp move): copy, check that the
    copy has the same commit and nothing uncommitted, keep the material already in the target outside git, enter the
    new folder in the register, then rename the old folder to <name>.verschoben-<date> so no one works on in it.
    An empty folder that is there already and has another name than the project may be the folder of all projects:
    a card first (final review 26.11.)."""
    from . import agent, cards, registry, team
    from .solution import remove_tree
    root = root.resolve()
    target = target.expanduser().resolve()
    if target == root or root in target.parents or target in root.parents:
        raise ToolError(f"{target} lies inside the project or holds it; name a folder beside it.")
    if team.inside(target):
        raise ToolError(f"{target} lies in the team folder, which several people sync: a project lives outside it (HOME HO-9).")
    from .structure import broad_problem
    broad = broad_problem(target)
    if broad:   # the folder of all projects holds one folder per project (user, 26.11.)
        raise ToolError(f"{broad}. Name the project's own folder: ppp move \"{target / root.name}\".")
    names = {_plain(root.name), _plain(str(load_config(root).get("name") or ""))} - {""}
    empty = target.is_dir() and not any(not (p.name.startswith(".") or SCRATCH.search(p.name)) for p in target.iterdir())
    if empty and _plain(target.name) not in names:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ok = cards.confirm(f"CONFIRM FIRST (an empty folder with another name than the project): ppp move makes {target} "
                               f"itself the project's folder, it creates no folder inside it. If {target.name} is meant as "
                               f"the folder of all projects, the project needs its own folder in it, such as "
                               f"{target / root.name}. Show a decision card with the answers \"{target.name} itself\" and "
                               f"\"A folder {root.name} in it\". After \"{target.name} itself\": {cards.ASK}; after the "
                               f"other: ppp move \"{target / root.name}\".", confirmed, [str(target)])
        if not ok:
            return out.getvalue().rstrip("\n").splitlines()
    if not gitutil.is_repo(root):
        raise ToolError("Not a git repository: ppp move moves a project with its history.")
    head = _head(root)
    inner = _inner_worktrees(root)
    dirty = uncommitted(root)
    if dirty:
        raise ToolError(f"{len(dirty)} uncommitted changes, e.g. {dirty[0].strip()}. Commit them first, then move.")
    if (target / "project.json").exists() or (target / ".git").exists():
        raise ToolError(f"{target} is a project or a git repository already; name another folder.")
    target.mkdir(parents=True, exist_ok=True)
    entries = sorted(root.iterdir())
    clash = [p.name for p in entries if (target / p.name).exists()]
    if clash:
        raise ToolError(f"{target} already holds {', '.join(clash)}; rename or move these first, then run ppp move again.")
    prefix = load_config(root).get("prefix") or ""
    out = []
    old = target / prefix if prefix else None
    bundles = backups(old, prefix) if old is not None and old.is_dir() else []
    # the pilot's backups lie in the target, in <prefix>/: they move beside it after the copy, and are no material
    material = sorted(p for p in target.iterdir() if not (bundles and p == old))   # hidden ones too, such as .vscode
    copied = []
    try:
        for p in entries:
            dest = target / p.name
            if p.is_dir() and not p.is_symlink():
                shutil.copytree(p, dest, symlinks=True)
            else:
                shutil.copy2(p, dest, follow_symlinks=False)
            copied.append(dest)
    except OSError as ex:
        left = []
        for dest in copied + ([target / p.name for p in entries if (target / p.name).exists() and target / p.name not in copied]):
            try:
                if dest.is_dir() and not dest.is_symlink():
                    remove_tree(dest)   # git objects are read-only on Windows
                else:
                    dest.unlink(missing_ok=True)
            except OSError:
                pass
            if dest.exists():
                left.append(dest.name)
        raise ToolError(f"Copying into {target} failed ({ex}); the project stays in {root}."
                        + (f" Left over in the target, remove by hand: {', '.join(left)}." if left else " Nothing was left behind."))
    if _head(target) != head:
        raise ToolError(f"The copy in {target} does not show the commit {head[:12]}; the project stays in {root}. "
                        "Compare both folders before deleting anything.")
    # only now, with the copy in place: the setting that pointed into the target goes, its bundles move beside it
    settings = agent.read_settings() or {}
    base = settings.get("backupFolder")
    setting = Path(base).expanduser().resolve() if base else None
    if setting is not None and (setting == target or target in setting.parents):
        settings.pop("backupFolder")    # directly: write_settings would demand language and guidance
        agent.SETTINGS.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        out.append(f"backupFolder pointed into {target}; removed, backups go to {target.parent / SIBLING} from now on.")
    if bundles:
        beside = target.parent / SIBLING / prefix
        beside.mkdir(parents=True, exist_ok=True)
        for b in bundles:
            if not (beside / b.path.name).exists():
                shutil.move(str(b.path), str(beside / b.path.name))
        if not any(old.iterdir()):
            old.rmdir()
        out.append(f"Earlier backups in {old} moved to {beside}.")
    kept = keep_material(target, material)
    scratch = merge_scratch_ignores(target)     # a project made before 0.28.3 lacks them (review 26.11.)
    if kept or scratch:
        try:
            gitutil.git(target, "add", ".gitignore")
            gitutil.git(target, "commit", "-q", "-m", "Material in the folder stays outside git")
        except ToolError as ex:
            out.append(f"WARNING: .gitignore in {target} is not committed ({ex}); commit it before the next step.")
    rest = uncommitted(target)
    out.insert(0, f"Moved {root.name} to {target}: {_commits(_out(target, 'rev-list', '--count', 'HEAD'))}, HEAD "
                  f"{gitutil.describe(target, 'HEAD')}; exchange/ and the other local files came along.")
    if kept:
        out.append(f"Material already in {target.name} stays where it is, outside git (.gitignore): {', '.join(kept)}.")
    if rest:
        out.append(f"WARNING: {len(rest)} entries in the new folder are not committed, e.g. {rest[0].strip()}; look at them.")
    registry.note(target)
    try:
        registry.forget(str(root))
    except ToolError:
        pass  # the old folder was not in the register
    # the old folder is no project any more, even while it is open: no hook, no register, no ppp check takes it again
    (root / "project.json").rename(root / RETIRED)
    when = f"{(now or datetime.now()):%Y-%m-%d}"
    note = (f"# Verschoben\n\nDieses Projekt liegt seit {when} in\n{target}\n\nBitte dort weiterarbeiten. Dieser Ordner ist "
            "eine alte Kopie und kann gelöscht werden, sobald der neue Ordner funktioniert.\n"
            if str((agent.read_settings() or {}).get("language", "")).lower().startswith("de") else
            f"# Moved\n\nThis project lies in\n{target}\nsince {when}.\n\nPlease work on there. This folder is an old copy; "
            "delete it once the new folder works.\n")
    (root / MOVED_NOTE).write_bytes(note.encode("utf-8"))
    retired = root.with_name(f"{root.name}.verschoben-{(now or datetime.now()):%Y%m%d}")
    try:
        root.rename(retired)
        out.append(f"The old folder is now {retired}, no project any more; delete it once the new one works.")
    except OSError:
        out.append(f"The old folder {root} is no project any more ({RETIRED}, {MOVED_NOTE}); it could not be renamed "
                   "while it is open. Delete or rename it once the new one works.")
    out += _repair_worktrees(target, inner)
    old_backups = root.parent / SIBLING
    if old_backups.is_dir() and old_backups != target.parent / SIBLING:
        out.append(f"Earlier backups stay in {old_backups}; new ones go to {target.parent / SIBLING}.")
    out.append("Next: open the new folder in VS Code (File > Open Folder), start a new chat there and run ppp check.")
    return out


# ------------------------------------------------------------------ check and switch
def check(root: Path, config: dict, rep: Report, now: datetime | None = None) -> None:
    """Storage, remote and, for a local project, the backup reminder; part of ppp check. A project in OneDrive or
    another sync folder is fine (user, 2026-11-26: at work everyone works in OneDrive, without problems)."""
    kind = config.get("storage")
    if kind not in STORAGES:
        return  # reported by the validation of project.json
    url = remote_url(root)
    if kind != "local":
        if not url:
            rep.warn(f"S storage {kind}, but no remote origin: commits cannot be pushed; set it with "
                     f"ppp storage {kind} --remote <url>")
        elif kind == "github" and kind_of(url) != "github":
            rep.warn(f"S storage github, but the remote origin {url} is not on GitHub; correct it with ppp storage")
        elif kind == "bitbucket" and kind_of(url) == "github":
            rep.warn(f"S storage bitbucket, but the remote origin {url} is on GitHub; correct it with ppp storage")
        if kind == "bitbucket":
            rep.info("S storage bitbucket is prepared, not tested yet (ABLAGE AB-6)")
        return
    if url:
        rep.error(f"S storage local, but remote origin {url}: a push would put the project data on a server; "
                  "after a card remove it with ppp storage local, or switch with ppp storage github --remote <url>")
    wrong = setting_in_project(root)
    if wrong is not None:
        rep.warn(f"S backupFolder in the settings points into a project ({wrong}); it does not count, backups go to "
                 f"{root.resolve().parent / SIBLING}. ppp settings --backup default removes the setting.")
    _reminder(root, config, rep, now or datetime.now())


def _reminder(root: Path, config: dict, rep: Report, now: datetime) -> None:
    if not _head(root) or config.get("mode") == "quick":
        return  # nothing committed, nothing to back up; a quick folder has no backup reminder (SCHNELLMODUS SM-14)
    due = timedelta(days=REMIND_DAYS)
    folder = backup_folder(config, root)
    if folder is not None and not folder.parent.is_dir() and not is_beside(folder, root):
        rep.info(f"S storage local: backup folder {folder.parent} not reachable; the last backup is unknown")
        return
    items = backups(folder, config["prefix"]) if folder is not None else []
    if not items:
        first = _first_commit(root)
        if now - first <= due:
            rep.info(f"S storage local: no backup yet; ppp backup writes into {folder}")
        else:
            rep.warn(f"S storage local: no backup since the first commit on {first:%Y-%m-%d}; run ppp backup now "
                     f"(into {folder}, no card needed, ABLAGE AB-3)")
        return
    newest = items[0]
    since = _since(root, newest.commit)
    if since is None:
        rep.warn(f"S storage local: the newest backup {newest.path.name} holds a commit unknown here; compare the "
                 "backup folder with this project on a card before the next ppp backup")
        return
    text = f"last backup {newest.time:%Y-%m-%d %H:%M}, {_commits(since)} since"
    if since and now - newest.time > due:
        rep.warn(f"S storage local: {text}; run ppp backup now (no card needed, ABLAGE AB-3)")
    else:
        rep.info(f"S storage local: {text}")


def switch(root: Path, kind: str | None, remote: str | None) -> list[str]:
    """Show the storage, or switch it and set or remove the remote origin; never pushes."""
    config = load_config(root)
    if not isinstance(config.get("structureVersion"), int) or config["structureVersion"] < 2:
        raise ToolError("project.json is older than structure version 2: run ppp migrate first.")
    if not gitutil.is_repo(root):
        raise ToolError("Not a git repository (P7).")
    url = remote_url(root)
    if kind is None:
        rep = Report("")
        check(root, config, rep)
        return [f"storage {config.get('storage')}, remote origin {url or 'none'}, exchange {exchange_of(config)}"] \
            + [m for _, m in rep.lines]
    if kind not in STORAGES:
        raise ToolError(f"storage must be one of {', '.join(STORAGES)}")
    out = []
    if kind == "local":
        if remote:
            raise ToolError("A local project has no remote; leave out --remote.")
        if url:
            gitutil.git(root, "remote", "remove", "origin")
            out.append(f"Removed the remote origin {url}. What was pushed stays on the server: delete the repository "
                       "there if the project data must go.")
        out.append("From now on: commit after each step, never pull or push; ppp backup at each stopping point writes "
                   f"into {backup_folder({**config, 'storage': 'local'}, root) or root.resolve().parent / SIBLING}.")
    else:
        if remote:
            found = kind_of(remote)
            if kind == "github" and found != "github":
                raise ToolError(f"{remote} is not a GitHub address (github.com).")
            if kind == "bitbucket" and found == "github":
                raise ToolError(f"{remote} is a GitHub address; use ppp storage github.")
            gitutil.git(root, "remote", "set-url" if url else "add", "origin", remote)
            out.append(f"Remote origin: {remote}")
        elif not url:
            raise ToolError(f"storage {kind} needs a remote: create the empty repository on {NAMES[kind]}, then "
                            f"ppp storage {kind} --remote <url>.")
        found = credentials(root)
        if found:
            out.append(f"WARNING possible credentials in the history ({len(found)}), the values not shown: " + "; ".join(found[:10])
                       + (f" and {len(found) - 10} more" if len(found) > 10 else "") + ". Do not push: show these places on a "
                       "card; each one is removed from the history first or confirmed by the user as no credential.")
        else:
            out.append("Checked the whole history for credentials (keys, tokens, passwords, connection strings): none found.")
        out.append(f"Push the whole history after a card with git push -u origin main; from then on the project data "
                   f"lies on {NAMES[kind]}.")
        if kind == "bitbucket":
            out.append("Bitbucket is prepared, not tested yet (ABLAGE AB-6).")
    old = config.get("storage")
    if old != kind:
        config["storage"] = kind
        _write_config(root, config)
        out.append("Commit project.json.")
    return [f"storage {old} -> {kind}" if old != kind else f"storage {kind} (unchanged)"] + out


# ------------------------------------------------------------------ credentials in the history (SCHNELLMODUS SM-8)
# What a first push would put on a server for good. The value is never shown, only kind, file and commit; a hit is a
# reason for a card, not proof. A value that is an expression or a placeholder (@parameters(…), {{…}}, <…>) is none.
SECRETS = (
    ("private key", re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("storage key", re.compile(r"AccountKey=[A-Za-z0-9+/=]{20,}")),
    ("signature", re.compile(r"(?:SharedAccessSignature=|[?&]sig=)[A-Za-z0-9%+/=]{20,}")),
    ("token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("password or secret", re.compile(r"(?i)[\"']?\b(?:password|passwd|pwd|client_?secret|api_?key|secret)\b[\"']?\s*[:=]\s*"
                                      r"[\"']?(?![@$<{*])([^\s\"',;<>{}]{6,})")),
)


def credentials(root: Path) -> list[str]:
    """Places in the whole history of the repository that look like a credential: '<kind> in <file> (commit <id>)'."""
    try:
        log = gitutil.git(root, "log", "--all", "-p", "--no-color", "--no-ext-diff", "--format=commit %h", check=False)
    except ToolError:
        return []
    found, commit, path = [], "", ""
    for line in log.decode("utf-8", "replace").splitlines():
        if line.startswith("commit "):
            commit = line[7:].strip()
        elif line.startswith("+++ "):
            path = line[4:].removeprefix("b/")
        elif line.startswith("+") and not line.startswith("+++"):
            for kind, pattern in SECRETS:
                if pattern.search(line):
                    place = f"{kind} in {path} (commit {commit})"
                    if place not in found:
                        found.append(place)
    return found
