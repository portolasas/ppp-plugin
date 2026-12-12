"""ppp feedback: send chosen Copilot chats to the maintainer of ppp (the reporting path for problems with ppp).

The agent calls `ppp feedback`; on Windows that opens a console window of its own (CREATE_NEW_CONSOLE) in which the user
answers, and returns at once. The model learns nothing of the chats: consent, list, choice and confirmation happen in
the window, never on cards. Elsewhere the command names the call for a terminal. In the window (`--here`):

1. Consent before anything is read (text confirmed by the user on 03.12.2026 for tools/sitzungen-exportieren.ps1): what
   is exported (the whole history), who gets it (the author of the plugin, by mail to the saved address), what for
   (evaluation together with an AI, to improve ppp) and how long (deleted when no longer needed). Only "ja" goes on.
2. The list of chats, read only: the Agents view and Copilot CLI (~/.copilot/session-state/<id>/events.jsonl) and the
   Chat view of VS Code (workspaceStorage/<hash>/chatSessions/, globalStorage/emptyWindowChatSessions/). Chats with ppp
   first (a working folder with project.json, or the log names the agent, a skill of the plugin, /ppp: or project.json),
   then "Andere Themen", newest first.
3. Choice: Enter = every chat with ppp; numbers such as 1,3,5-7; "alle" = also other topics; x = cancel. Then one
   confirmation.
4. Copy into a folder beside the ZIP (without files/ and lock files), ZIP into Downloads. Above the limit (11 MB, the
   Gmail connector of the recipient loads attachments up to 12,000,000 bytes) the ZIP is split by session into
   ppp-sitzungen_<stamp>_<k>von<n>.zip; a session alone above it has its largest file cut into pieces
   <file>.teil001von003 …, which tools/unpack_sessions.py joins again.
5. Mail draft: the classic Outlook with outlook.exe /a for one ZIP, otherwise mailto with subject and text plus an
   Explorer window with the ZIP to drag in (the new Outlook takes no attachment from a program). The user sends.

Since 0.34.6 (a colleague's sessions, 1.–8.12.: lessons without a project had no way to the maintainer, and with the
monthly quota spent /ppp:feedback could not start at all) the window also takes the lessons that `ppp new lesson` kept
outside a project in ~/.ppp/lessons/ (shown by ID and title, then moved to sent/) and a description of the user, both
into notes/ of the ZIP; "0" sends them without chats. It runs without a model from a terminal (terminal_line, through the
starter ~/.ppp/ppp.py) or, since 0.34.13, from the entry "ppp feedback" in the Start menu, and it
asks for the address itself when none is saved.

The address is `reportTo` in ~/.ppp/settings.json (`ppp settings --report-to`, or asked in the window), not in the
plugin: the release repository is public. Standard library only; python.exe runs under AppLocker where a .ps1 does not
(PLUGIN PL-27, hooks since 0.27.12).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, unquote, urlparse
from urllib.request import url2pathname

from .project import ToolError
from .sessions import SKIP_DIRS, SKIP_SUFFIXES, places

PLUGIN_ROOT = Path(__file__).resolve().parent.parent.parent
PPP_PY = PLUGIN_ROOT / "tools" / "ppp.py"
ADDRESS = re.compile(r"^[^@\s<>\"']+@[^@\s<>\"']+\.[^@\s<>\"']+$")
PART_MB = 11.0
BLOCK = 100_000
AGENT_PATTERNS = ('"agentDisplayName":"ppp"', '"pluginName":"ppp"', '"name":"ppp-', "/ppp:", 'project.json"')
VSCODE_PATTERNS = ('"agentDisplayName":"ppp"', "ppp:ppp", "/ppp:", "ppp-plugin", "project.json")
CANCEL = "Abgebrochen. Es wurde nichts gesammelt und nichts verschickt."
CANCEL_WORDS = ("x", "n", "nein", "abbrechen")
CRLF = "\r\n"
NOTES = "notes"          # in the ZIP: description.txt and lessons/<ID>.md
EXCERPT = 300            # characters of the description in the mail; mailto and outlook.exe /m have limits


def lessons_folder() -> Path:
    from .agent import PPP_HOME
    return PPP_HOME / "lessons"


def pending_lessons(folder: Path) -> list[tuple[Path, str]]:
    """The lessons ppp new lesson kept outside a project and not yet sent, with their titles."""
    out = []
    for f in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r"^title:\s*(.+)$", text, re.M)
        out.append((f, m.group(1).strip() if m else ""))
    return out


def terminal_line() -> str:
    """The line that starts this window from a terminal, without a chat (when the monthly quota is spent). It runs the
    starter ~/.ppp/ppp.py that the hooks and ppp setup keep current, so it survives an update of the plugin. python.exe
    runs a file, as for the hooks; no shell evaluates the content of a file (until 0.34.12 Invoke-Expression or eval
    on tool-call.txt, against the rule of the company computer: no iex from files; review 12.12.2026)."""
    from .agent import STARTER, python_call, tool_command
    if not STARTER.is_file():
        return f"{tool_command()} feedback --here"
    usual = STARTER == Path.home() / ".ppp" / "ppp.py"
    if os.name == "nt":
        where = "$HOME\\.ppp\\ppp.py" if usual else str(STARTER)
        return f'{python_call()} -I "{where}" feedback --here'
    where = "~/.ppp/ppp.py" if usual else f'"{STARTER}"'
    return f"{python_call()} -I {where} feedback --here"


# ------------------------------------------------------------------ the entry in the Start menu (Windows)
SHORTCUT_NAME = "ppp feedback.lnk"


def start_menu(env: dict | None = None) -> Path | None:
    """The Programs folder of the user's Start menu, below APPDATA."""
    appdata = (env if env is not None else os.environ).get("APPDATA", "")
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" if appdata else None


def _shell_link(action):
    """Runs action(link, persist, call) on a ShellLink object of Windows (IShellLinkW, IPersistFile), through ctypes and
    the vtables; no PowerShell and no COM object of a script (ConstrainedLanguage allows neither)."""
    import ctypes
    import uuid
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("raw", ctypes.c_ubyte * 16)]

    def guid(text: str) -> GUID:
        g = GUID()
        ctypes.memmove(g.raw, uuid.UUID(text).bytes_le, 16)
        return g

    ole32 = ctypes.OleDLL("ole32")
    ole32.CoInitializeEx.restype = ctypes.c_long        # S_FALSE or RPC_E_CHANGED_MODE are no errors here
    started = ole32.CoInitializeEx(None, 2) >= 0        # COINIT_APARTMENTTHREADED
    link, persist = ctypes.c_void_p(), ctypes.c_void_p()

    def call(obj, index, *args):
        """Method index of the vtable; a str goes as a wide string, an int as a number, anything else (byref, None) as
        a pointer."""
        types = [ctypes.c_void_p] + [wintypes.LPCWSTR if isinstance(a, str) else
                                     ctypes.c_int if isinstance(a, int) else ctypes.c_void_p for a in args]
        vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.HRESULT, *types)(vtable[index])(obj, *args)

    try:
        ole32.CoCreateInstance(ctypes.byref(guid("00021401-0000-0000-C000-000000000046")), None, 1,
                               ctypes.byref(guid("000214F9-0000-0000-C000-000000000046")), ctypes.byref(link))
        call(link, 0, ctypes.byref(guid("0000010B-0000-0000-C000-000000000046")), ctypes.byref(persist))
        return action(link, persist, call)
    finally:
        for obj in (persist, link):
            if obj.value:
                call(obj, 2)                            # Release
        if started:
            ole32.CoUninitialize()


def shortcut_target() -> tuple[str, str]:
    """Program and arguments of the entry: the console Python of the hooks (python.txt, else this one) with the starter;
    --pause keeps the window open at the end."""
    from .agent import STARTER, recorded_python
    exe = recorded_python() or sys.executable
    if Path(exe).name.lower() == "pythonw.exe":
        exe = str(Path(exe).with_name("python.exe"))
    return exe, f'-I "{STARTER}" feedback --here --pause'


def write_shortcut(folder: Path | None = None) -> Path | None:
    """Writes or renews the entry "ppp feedback" in the Start menu (since 0.34.13, decision of the user 12.12.2026): a
    shortcut to python.exe with the starter, so the window opens without a chat and without a terminal. Windows only;
    None when it cannot be written."""
    from .agent import STARTER
    folder = folder or start_menu()
    if os.name != "nt" or folder is None or not STARTER.is_file():
        return None
    exe, arguments = shortcut_target()
    target = folder / SHORTCUT_NAME

    def write(link, persist, call):
        call(link, 20, exe)                                     # SetPath
        call(link, 11, arguments)                               # SetArguments
        call(link, 9, str(Path.home()))                         # SetWorkingDirectory
        call(link, 7, "Problem mit ppp melden (ppp feedback)")  # SetDescription
        call(persist, 6, str(target), 1)                        # IPersistFile::Save, remember the name
        return target

    try:
        folder.mkdir(parents=True, exist_ok=True)
        return _shell_link(write)
    except (OSError, ValueError, AttributeError):
        return None


def read_shortcut(path: Path) -> tuple[str, str]:
    """Program and arguments of a shortcut (for ppp setup --check and the tests)."""
    import ctypes

    def read(link, persist, call):
        call(persist, 5, str(path), 0)                          # IPersistFile::Load, STGM_READ
        exe, arguments = ctypes.create_unicode_buffer(1024), ctypes.create_unicode_buffer(4096)
        call(link, 3, ctypes.byref(exe), 1024, None, 0)        # GetPath without the find data
        call(link, 10, ctypes.byref(arguments), 4096)          # GetArguments
        return exe.value, arguments.value

    return _shell_link(read)


def check_address(address: str) -> str:
    address = (address or "").strip()
    if not ADDRESS.match(address):
        raise ToolError(f"Not a mail address: {address!r}. Give it as name@domain.")
    return address


def maintainer() -> str:
    """The author of the plugin from its manifest; he receives the reports."""
    for manifest in (PLUGIN_ROOT / ".claude-plugin" / "plugin.json", PLUGIN_ROOT / "plugin.json"):
        try:
            name = (json.loads(manifest.read_text(encoding="utf-8")).get("author") or {}).get("name")
        except (OSError, ValueError, AttributeError):
            continue
        if name:
            return str(name)
    return ""


# ------------------------------------------------------------------ the chats on this computer
@dataclass
class Chat:
    kind: str               # agent | vscode
    source: Path            # session folder or chat file
    rel: str                # .copilot/session-state/<id> or vscode-chat/<hash> | vscode-chat/ohne-ordner
    sub: str = ""           # chatSessions below rel for a workspace chat
    workspace_json: Path | None = None
    when: datetime = field(default_factory=datetime.now)
    folder: str = "?"
    title: str = ""
    ppp: bool = False
    messages: str = "-"
    nr: int = 0


def _clean(title: str) -> str:
    for escape in ("\\r", "\\n", "\\t"):
        title = title.replace(escape, " ")
    return re.sub(" +", " ", title).strip()


def _leaf(path: str) -> str:
    path = path.rstrip("\\/")
    return re.split(r"[\\/]", path)[-1] or path


def _yaml_title(folder: Path) -> str:
    ws = folder / "workspace.yaml"
    if not ws.is_file():
        return ""
    for line in ws.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("name:"):
            title = line.split(":", 1)[1].strip()
            if re.match(r"^[|>][-+0-9]*$", title):     # a block scalar: the title follows on the next lines
                return ""
            if title.startswith('"'):
                return title.strip('"').replace('\\"', '"')
            if title.startswith("'"):
                return title.strip("'").replace("''", "'")
            return title
    return ""


def agent_chats(home: Path) -> list[Chat]:
    out = []
    root = home / ".copilot" / "session-state"
    for folder in sorted(root.iterdir()) if root.is_dir() else []:
        events = folder / "events.jsonl"
        if not folder.is_dir() or not events.is_file():
            continue
        text = events.read_text(encoding="utf-8", errors="replace")
        lines = [line for line in text.splitlines() if '"type":"user.message"' in line]
        title = _yaml_title(folder)
        if not title and lines:
            m = re.search(r'"content":"([^"]*)"', lines[0])
            title = m.group(1) if m else ""
        where = [p.strip().strip('"').strip("'") for p in places(folder)]
        where = [p for p in where if p]
        cwd = where[0] if where else ""
        shown = "ohne Ordner" if re.search(r"\.copilot.chats.", cwd) else (_leaf(cwd) if cwd else "?")
        ppp = any((Path(p) / "project.json").is_file() for p in where) or any(s in text for s in AGENT_PATTERNS)
        out.append(Chat("agent", folder, f".copilot/session-state/{folder.name}",
                        when=datetime.fromtimestamp(events.stat().st_mtime), folder=shown,
                        title=_clean(title) or "(ohne Titel)", ppp=ppp, messages=str(len(lines))))
    return out


def _workspace_folder(workspace_json: Path) -> str:
    try:
        url = json.loads(workspace_json.read_text(encoding="utf-8")).get("folder") or ""
    except (OSError, ValueError, AttributeError):
        return ""
    if not url.startswith("file:"):
        return ""
    return url2pathname(unquote(urlparse(url).path))


def _vscode_title(text: str) -> str:
    lines = text.splitlines()
    first = next((line for line in lines if "customTitle" in line), "")
    m = re.search(r'"customTitle": *"([^"]+)"', first) or re.search(r'"customTitle"\],"v": *"([^"]+)"', first)
    if m:
        return m.group(1)
    first = next((line for line in lines if '"text":' in line), "")
    m = re.search(r'"text": *"([^"]+)"', first)
    return m.group(1) if m else ""


def vscode_chats(appdata: Path) -> list[Chat]:
    out = []
    for base in (appdata / "Code" / "User", appdata / "Code - Insiders" / "User"):
        places_ = []
        storage = base / "workspaceStorage"
        for ws in sorted(storage.iterdir()) if storage.is_dir() else []:
            if (ws / "chatSessions").is_dir():
                places_.append((ws / "chatSessions", f"vscode-chat/{ws.name}", "chatSessions", ws / "workspace.json"))
        places_.append((base / "globalStorage" / "emptyWindowChatSessions", "vscode-chat/ohne-ordner", "", None))
        for folder, rel, sub, wj in places_:
            if not folder.is_dir():
                continue
            wj = wj if wj is not None and wj.is_file() else None
            path = _workspace_folder(wj) if wj else ""
            shown = ("?" if not path else _leaf(path)) if sub else "ohne Ordner"
            ws_ppp = bool(path) and (Path(path) / "project.json").is_file()
            for f in sorted(folder.iterdir()):
                if not f.is_file() or f.name.endswith(".lock"):
                    continue
                text = f.read_text(encoding="utf-8", errors="replace")
                if '"requestId"' not in text:      # a chat without a message
                    continue
                out.append(Chat("vscode", f, rel, sub, wj, datetime.fromtimestamp(f.stat().st_mtime), shown,
                                "Chat-Ansicht: " + (_clean(_vscode_title(text)) or "(ohne Titel)"),
                                ws_ppp or any(s in text for s in VSCODE_PATTERNS)))
    return out


def chats(home: Path, appdata: Path) -> list[Chat]:
    found = agent_chats(home) + vscode_chats(appdata)
    found.sort(key=lambda c: (not c.ppp, -c.when.timestamp()))
    for nr, chat in enumerate(found, 1):
        chat.nr = nr
    return found


def appdata_of(home: Path | None) -> Path:
    """Roaming application data: below a given home folder as on Windows; else the system's."""
    if home is not None:
        return home / "AppData" / "Roaming"
    if os.name == "nt" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"])
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    return Path.home() / ".config"


def count(n: int) -> str:
    return "1 Chat" if n == 1 else f"{n} Chats"


def lessons_count(n: int) -> str:
    return "1 Lesson" if n == 1 else f"{n} Lessons"


def row(chat: Chat) -> str:
    title = chat.title if len(chat.title) <= 60 else chat.title[:57] + "..."
    folder = chat.folder if len(chat.folder) <= 20 else chat.folder[:17] + "..."
    return f"{chat.nr:>4}  {chat.when:%d.%m.%Y %H:%M}  {folder:<20}  {chat.messages:>6}  {title}"


def choose(answer: str, found: list[Chat]) -> tuple[list[Chat], str, str]:
    """(chosen, kind, problem) for one answer; an empty problem and no chats means cancel."""
    answer = answer.strip().lower()
    with_ppp = [c for c in found if c.ppp]
    others = len(found) - len(with_ppp)
    if answer in CANCEL_WORDS:
        return [], "", ""
    if answer == "":
        if with_ppp:
            return with_ppp, "alle Chats mit ppp", ""
        return [], "", "Es gibt keine Chats mit ppp. Bitte Nummern oder alle eingeben."
    if answer == "alle":
        return list(found), "alle Chats, auch andere Themen" if others else "alle Chats mit ppp", ""
    numbers, wrong = [], []
    for token in re.split(r"[ ,;]+", answer):
        if not token:
            continue
        m = re.fullmatch(r"(\d{1,6})(?:-(\d{1,6}))?", token)
        first, last = (int(m.group(1)), int(m.group(2) or m.group(1))) if m else (0, 0)
        if not m or first < 1 or last > len(found) or first > last:
            wrong.append(token)
            continue
        numbers += [i for i in range(first, last + 1) if i not in numbers]
    if wrong:
        return [], "", (f"Das verstehe ich nicht: {' '.join(wrong)}. Möglich sind Nummern von 1 bis {len(found)}, "
                        "alle oder x.")
    if not numbers:
        return [], "", "Keine Nummer erkannt."
    return [c for c in found if c.nr in numbers], "ausgewaehlte Chats", ""


# ------------------------------------------------------------------ copy, ZIP, split
def _copy_tree(src: Path, dst: Path) -> bool:
    ok = True
    for root, dirs, names in os.walk(src):
        if Path(root) == src:
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in names:
            if name.endswith(SKIP_SUFFIXES):
                continue
            f = Path(root) / name
            target = dst / f.relative_to(src)
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, target)
            except OSError:
                ok = False
    return ok


def copy_chats(chosen: list[Chat], stage: Path) -> list[Chat]:
    """Copy the chosen chats below stage; returns those not copied completely."""
    gaps = []
    for chat in chosen:
        target = stage / chat.rel
        if chat.kind == "agent":
            ok = _copy_tree(chat.source, target)
        else:
            ok = True
            try:
                (target / chat.sub).mkdir(parents=True, exist_ok=True)
                if chat.workspace_json is not None and not (target / "workspace.json").exists():
                    shutil.copyfile(chat.workspace_json, target / "workspace.json")
                shutil.copyfile(chat.source, target / chat.sub / chat.source.name)
            except OSError:
                ok = False
        if not ok:
            gaps.append(chat)
    return gaps


@dataclass
class Entry:
    arc: str
    path: Path
    size: int
    offset: int = 0
    piece: bool = False


@dataclass
class Unit:
    rel: str
    entries: list[Entry]
    piece: int = 0

    @property
    def size(self) -> int:
        return sum(e.size for e in self.entries)


def units_of(stage: Path) -> list[Unit]:
    out = []
    for top in (".copilot/session-state", "vscode-chat"):
        base = stage / top
        for d in sorted(base.iterdir()) if base.is_dir() else []:
            if d.is_dir():
                files = sorted(f for f in d.rglob("*") if f.is_file())
                out.append(Unit(f"{top}/{d.name}", [Entry(f.relative_to(stage).as_posix(), f, f.stat().st_size)
                                                    for f in files]))
    notes = sorted(f for f in (stage / NOTES).rglob("*") if f.is_file()) if (stage / NOTES).is_dir() else []
    if notes:  # the description and the lessons: one small unit, never apart (review 9.12.)
        out.append(Unit(NOTES, [Entry(f.relative_to(stage).as_posix(), f, f.stat().st_size) for f in notes]))
    return out


def write_zip(target: Path, entries: list[Entry]) -> None:
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
        for e in entries:
            if not e.piece:
                z.write(e.path, e.arc)
                continue
            with open(e.path, "rb") as f:
                f.seek(e.offset)
                data = f.read(e.size)
            info = zipfile.ZipInfo(e.arc, datetime.fromtimestamp(max(e.path.stat().st_mtime, 315532800)).timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)


def pack(stage: Path, single: Path, limit: int) -> tuple[list[Path], list[str], list[str]]:
    """The ZIP files (one, or parts of at most limit bytes where possible), notes on parts above the limit, and one line
    per file cut into pieces. The algorithm of tools/sitzungen-exportieren.ps1: units are the session folders, by size
    into the lightest part; a part of several units above the limit means one part more; a unit alone above it has its
    largest file cut into pieces of at most 90 % of the limit."""
    units = units_of(stage)
    write_zip(single, [e for u in units for e in u.entries])
    total = single.stat().st_size
    if total <= limit or not units:
        return [single], [], []
    piece = max(int(limit * 0.9) // BLOCK * BLOCK, BLOCK)
    n = 2
    while n * limit < total:
        n += 1
    single.unlink()
    stem = single.with_suffix("")
    cut: list[str] = []
    while True:
        units = [u for u in units if u.entries]
        n = min(n, len(units))
        sums, counts, home = [0] * n, [0] * n, {}
        for u in sorted(units, key=lambda u: -u.size):
            k = min(range(n), key=lambda i: (sums[i], counts[i], i))
            home[id(u)] = k
            sums[k] += u.size
            counts[k] += 1
        parts, notes, too_big, to_cut = [], [], 0, []
        for k in range(n):
            mine = [u for u in units if home[id(u)] == k]
            part = Path(f"{stem}_{k + 1}von{n}.zip")
            write_zip(part, [e for u in mine for e in u.entries])
            parts.append(part)
            if part.stat().st_size <= limit:
                continue
            if len(mine) > 1:
                too_big += 1
                continue
            u = mine[0]
            whole = [e for e in u.entries if not e.piece]
            big = max(whole, key=lambda e: e.size) if whole and u.piece == 0 else None
            if big is not None and big.size > piece:
                to_cut.append((u, big))
            else:
                notes.append(f"Die Sitzung {u.rel} ist allein {part.stat().st_size / 1e6:.1f} MB groß und liegt deshalb "
                             f"allein im Teil {k + 1}; dieses Teil ist größer als {limit / 1e6:g} MB.")
        if to_cut:
            for part in parts:
                part.unlink()
            for u, big in to_cut:
                pieces = -(-big.size // piece)
                for i in range(pieces):
                    size = min(piece, big.size - i * piece)
                    units.append(Unit(u.rel, [Entry(f"{big.arc}.teil{i + 1:03d}von{pieces:03d}", big.path, size,
                                                    i * piece, True)], i + 1))
                u.entries.remove(big)
                cut.append(f"Die Datei {big.path.name} der Sitzung {u.rel} ist {big.size / 1e6:.1f} MB groß und geht in "
                           f"{pieces} Stücken auf die Teile (Endung .teil001von{pieces:03d} und folgende).")
            continue
        if too_big == 0 or n >= len(units):
            break
        for part in parts:
            part.unlink()
        n += 1
    if len(parts) == 1:
        parts[0].replace(single)
        parts = [single]
    return parts, notes, cut


# ------------------------------------------------------------------ Outlook and the mail
def _running(image: str) -> bool:
    if os.name != "nt":
        return False
    try:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}", "/NH", "/FO", "CSV"], capture_output=True,
                             text=True, errors="replace", timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return f'"{image.lower()}"' in out.lower()


def _reg(root: str, path: str, name: str = "") -> str | None:
    if os.name != "nt":
        return None
    import winreg
    try:
        with winreg.OpenKey(getattr(winreg, root), path) as key:
            return str(winreg.QueryValueEx(key, name)[0])
    except OSError:
        return None


def outlook_kind(given: str = "") -> tuple[str, str]:
    """(neu | klassisch | "", reason): the first signal that applies decides (as in tools/sitzungen-exportieren.ps1);
    "" when unclear. The classic Outlook's COM would start it even for a user of the new one, whose mail would then
    stay in an unused outbox."""
    if given in ("neu", "klassisch"):
        return given, "--outlook"
    if os.name != "nt":
        return "neu", "kein Windows"
    if _reg("HKEY_LOCAL_MACHINE", r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\OUTLOOK.EXE") is None:
        return "neu", "klassisches Outlook ist nicht installiert"
    if _reg("HKEY_CURRENT_USER", r"Software\Microsoft\Office\16.0\Outlook\Preferences", "UseNewOutlook") == "1":
        return "neu", "Umschalter Neues Outlook ist an"
    new_runs, old_runs = _running("olk.exe"), _running("OUTLOOK.EXE")
    if new_runs and not old_runs:
        return "neu", "das neue Outlook läuft"
    progid = _reg("HKEY_CURRENT_USER", r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\mailto\UserChoice",
                  "ProgId") or ""
    if progid.startswith("AppX") and "OutlookForWindows" in (
            _reg("HKEY_CURRENT_USER", rf"Software\Classes\{progid}\Application", "AppUserModelId") or ""):
        return "neu", "Standard-App für Mail ist das neue Outlook"
    if old_runs:
        return "klassisch", "das klassische Outlook läuft"
    if progid.startswith("Outlook.URL.mailto"):
        return "klassisch", "Standard-App für Mail ist das klassische Outlook"
    return "", ""


def _open(target: str, arguments: str = "") -> bool:
    try:
        if os.name == "nt":
            os.startfile(target, arguments=arguments) if arguments else os.startfile(target)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", target])
        else:
            subprocess.Popen(["xdg-open", target])
        return True
    except OSError:
        return False


def _reveal(path: Path) -> None:
    try:
        if os.name == "nt":
            subprocess.Popen(f'explorer.exe /select,"{path}"')
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path.parent)])
    except OSError:
        pass


def ascii_text(text: str) -> str:
    """For outlook.exe and mailto: whether percent-encoded umlauts arrive as UTF-8 is open."""
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss")):
        text = text.replace(a, b)
    return text


# ------------------------------------------------------------------ the dialog in the window
def dialog(address: str, home: Path | None = None, out_dir: Path | None = None, mail: bool = True, outlook: str = "",
           part_mb: float = PART_MB, ask=input, say=print, now: datetime | None = None,
           lessons: Path | None = None, save_address=None) -> int:
    """The whole export in this console. Exit 0 done or cancelled by the user, 1 nothing found or no ZIP. lessons is
    the folder of the lessons outside a project (default ~/.ppp/lessons); save_address keeps an address asked here."""
    lessons = lessons if lessons is not None else lessons_folder()

    def answer(prompt: str) -> str | None:
        try:
            return ask(prompt)
        except EOFError:
            return None

    if not address:  # also without a chat: the window asks itself (review 9.12.), before anything is read
        say("")
        say("Die Adresse des Betreuers von ppp fehlt noch. Sie steht auf der Seite PPP Hub.")
        for _ in range(5):
            given = answer("Adresse (x = abbrechen): ")
            if given is None or given.strip().lower() in CANCEL_WORDS:
                say(CANCEL)
                return 0
            try:
                address = check_address(given)
                break
            except ToolError:
                say("Das ist keine Mail-Adresse. Bitte in der Form name@domain.")
        else:
            say(CANCEL)
            return 0
        if save_address is None:
            from .agent import save_report_to as save_address
        try:
            save_address(address)
            say("Gespeichert: Beim nächsten Mal fragt ppp nicht mehr danach.")
        except (ToolError, OSError) as ex:
            say(f"Nicht gespeichert ({ex}); die Adresse gilt für diesen Export.")
    address = check_address(address)
    name = maintainer()
    first = name.split()[0] if name else ""
    limit = int(part_mb * 1_000_000)
    src_home = home or Path.home()
    target = out_dir or Path.home() / "Downloads"
    if out_dir is None and not target.is_dir():
        target = Path.home()
    now = now or datetime.now()
    stamp = f"{now:%Y-%m-%d_%H%M}"

    say("")
    say("ppp: Export der Copilot-Chats")
    say("")
    say("Bevor etwas gesammelt wird: Was passiert mit deinen Chats?")
    for line in ("",
                 "Was exportiert wird: der vollständige Verlauf der Chats, die du",
                 "gleich auswählst. Das ist alles, was du geschrieben und auf Karten",
                 "geantwortet hast, die Antworten der KI und alles, was sie dabei",
                 "gelesen oder ausgeführt hat (Dateiinhalte, Ergebnisse von Befehlen,",
                 "Ordnernamen).",
                 "Dazu, wenn du sie gleich mitnimmst: deine Beschreibung und die Lessons,",
                 "die ppp außerhalb eines Projekts für den Betreuer festgehalten hat.",
                 "",
                 f"Wer die Daten bekommt: {name + ', ' if name else 'der '}Betreuer von ppp, per Mail",
                 f"an {address}. Die Mail schickst du",
                 "selbst ab.",
                 "",
                 "Wozu: Er wertet die Chats gemeinsam mit einer KI aus, um ppp zu",
                 "verbessern.",
                 "",
                 "Wie lange: Die Chats werden gelöscht, sobald sie für die Auswertung",
                 "nicht mehr gebraucht werden; sie bleiben nicht dauerhaft irgendwo",
                 "liegen.",
                 "",
                 "Deine Wahl: Du bestimmst, welche Chats mitgehen. Chats zu anderen",
                 "Themen gehen nur mit, wenn du sie ausdrücklich dazunimmst. Bis zum",
                 "Senden kannst du jederzeit abbrechen.",
                 ""):
        say(line)
    say("Einverstanden? Tippe ja und Enter. Alles andere bricht ab, ohne dass")
    say("etwas gesammelt wird.")
    if (answer("Deine Antwort: ") or "").strip().lower() != "ja":
        say(CANCEL)
        return 0
    consent = f"{datetime.now():%d.%m.%Y %H:%M}"
    say("")
    say("Danke. Ich suche die Chats auf diesem Rechner (nur lesen) ...")
    found = chats(src_home, appdata_of(home))
    waiting = pending_lessons(lessons)
    if not found and not waiting:
        say("Keine Chats gefunden. Es wurde nichts gesammelt.")
        return 1
    if waiting:  # the model wrote them: here the user sees what goes (review 9.12.)
        say("")
        say(f"Lessons ohne Projekt ({len(waiting)}), von ppp für den Betreuer festgehalten:")
        for f, title in waiting:
            say(f"  {f.stem}  {title}")
    n_ppp = sum(c.ppp for c in found)
    n_other = len(found) - n_ppp
    chosen, kind = [], "keine Chats"
    if found:
        say("")
        say(f"{'Nr':>4}  {'Zuletzt':<16}  {'Ordner':<20}  {'Nachr.':>6}  Titel")
        if n_ppp:
            say(f"Chats mit ppp ({n_ppp}):")
        for chat in found:
            if not chat.ppp and chat.nr == n_ppp + 1:
                say(f"Andere Themen ({n_other}), gehen nur mit, wenn du sie ausdrücklich wählst:")
            say(row(chat))
        say("Nachr. = deine Nachrichten im Chat (nur in der Agents-Ansicht gezählt)")
        for _ in range(5):
            say("")
            say("Welche Chats sollen mit?")
            if n_ppp == 1:
                say("  Enter     den Chat mit ppp (Nr. 1)")
            elif n_ppp > 1:
                say(f"  Enter     alle {n_ppp} Chats mit ppp (Nr. 1 bis {n_ppp})")
            say("  Nummern   nur diese, zum Beispiel 1,3,5-7 (auch Nummern unter Andere Themen)")
            if n_other:
                say(f"  alle      alle {len(found)} Chats, auch {n_other} zu anderen Themen")
            say("  0         keine Chats, nur deine Beschreibung" + (" und die Lessons" if waiting else ""))
            say("  x         abbrechen")
            given = answer("Auswahl: ")
            if given is not None and given.strip() == "0":
                chosen, kind = [], "keine Chats"
                break
            chosen, kind, problem = choose("x" if given is None else given, found)
            if chosen:
                break
            if not problem:
                say(CANCEL)
                return 0
            say(problem)
        else:
            say(CANCEL)
            return 0
    send_lessons = []
    if waiting:
        given = answer(("Die Lesson" if len(waiting) == 1 else f"Die {len(waiting)} Lessons") + " mitschicken? (Enter = ja, n = nein): ")
        if given is None:
            say(CANCEL)
            return 0
        send_lessons = [f for f, _ in waiting] if given.strip().lower() not in CANCEL_WORDS else []
    say("")
    say("Was ist passiert, oder was wünschst du dir? Mehrere Zeilen gehen, auch eingefügter")
    say("Text mit Absätzen; eine Zeile nur mit einem Punkt (.) beendet. Enter überspringt.")
    written: list[str] = []
    while len(written) < 500:
        line = answer("> ")
        if line is None or line.strip() == "." or (not written and not line.strip()):
            break
        written.append(line.rstrip())
    description = "\n".join(written).strip()
    if not chosen and not send_lessons and not description:
        say("Nichts ausgewählt. " + CANCEL)
        return 0
    chosen_other = sum(not c.ppp for c in chosen)
    say("")
    say(f"Ausgewählt: {count(len(chosen))}" + (f", davon {chosen_other} zu anderen Themen" if chosen_other else "")
        + (f", {lessons_count(len(send_lessons))}" if send_lessons else "") + (", deine Beschreibung" if description else ""))
    if len(chosen) <= 25:
        for chat in chosen:
            say(row(chat))
    else:
        say("  Nr. " + ", ".join(str(c.nr) for c in chosen))
    go = answer("Exportieren? (Enter = ja, x = abbrechen): ")
    if go is None or go.strip().lower() not in ("", "ja", "j"):
        say(CANCEL)
        return 0

    stage = target / f"ppp-sitzungen_{stamp}"
    single = target / f"ppp-sitzungen_{stamp}.zip"
    for old in [single, *target.glob(f"ppp-sitzungen_{stamp}_*von*.zip")]:
        old.unlink(missing_ok=True)
    shutil.rmtree(stage, ignore_errors=True)
    say(f"Kopiere {count(len(chosen))} ...")
    stage.mkdir(parents=True)
    gaps = copy_chats(chosen, stage)
    for chat in gaps:
        say(f"Nicht vollständig kopiert: Nr. {chat.nr} {chat.title}")
    if description:
        (stage / NOTES).mkdir(exist_ok=True)
        (stage / NOTES / "description.txt").write_text(description + "\n", encoding="utf-8", newline="\n")
    copied = []
    for f in send_lessons:
        try:
            (stage / NOTES / "lessons").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, stage / NOTES / "lessons" / f.name)
            copied.append(f)
        except OSError:
            say(f"Lesson nicht kopiert: {f.name}")
    try:
        attachments, notes, cut = pack(stage, single, limit)
    except (OSError, zipfile.BadZipFile) as ex:
        for z in [single, *target.glob(f"ppp-sitzungen_{stamp}_*von*.zip")]:
            z.unlink(missing_ok=True)
        say(f"Die ZIP-Datei ging nicht ({ex}). Bitte den Ordner {stage} selbst als ZIP packen (Rechtsklick, In ZIP-Datei "
            "komprimieren) und schicken.")
        if mail:
            _reveal(stage)
        return 1
    shutil.rmtree(stage, ignore_errors=True)
    moved = 0
    for f in copied:  # only after the ZIP is there, each on its own: OneDrive or an editor may hold one
        try:
            (lessons / "sent").mkdir(exist_ok=True)
            shutil.move(str(f), str(lessons / "sent" / f.name))
            moved += 1
        except OSError:
            say(f"Lesson nicht verschoben, sie bleibt für das nächste Mal: {f.name}")
    for line in notes + cut:
        say(line)
    if cut:
        say("Beim Empfänger setzt tools/unpack_sessions.py die Stücke wieder zusammen.")
    n_agent = sum(c.kind == "agent" for c in chosen)
    n_vscode = len(chosen) - n_agent
    total = sum(p.stat().st_size for p in attachments)
    mb = f"{total / 1e6:.1f}"
    sizes = [f"{p.name} ({p.stat().st_size / 1e6:.1f} MB)" for p in attachments]
    extra = (f", {lessons_count(len(copied))}" if copied else "") + (", deine Beschreibung" if description else "")
    if len(attachments) == 1:
        say(f"FERTIG: {count(len(chosen))} ({kind}){extra}, {mb} MB in {attachments[0]}")
    else:
        say(f"FERTIG: {count(len(chosen))} ({kind}){extra}, {mb} MB, geteilt in {len(attachments)} ZIP-Dateien zu je höchstens "
            f"{part_mb:g} MB, in {target}:")
        for s in sizes:
            say(f"  {s}")
    if gaps:
        say(f"{len(gaps)} Chats sind nicht vollständig kopiert (oben genannt); der Rest ist im Archiv.")
    if total > 20 * 1024 * 1024:
        say("Die Anhänge sind zusammen größer als 20 MB und passen vielleicht nicht in eine Mail. Dann bitte per Teams "
            "oder als OneDrive-Freigabe schicken.")
    say(f"Nach dem Senden kannst du die ZIP-Datei{'en' if len(attachments) > 1 else ''} in {target} löschen.")
    if moved:
        say(("Die Lesson liegt" if moved == 1 else f"Die {moved} Lessons liegen") + f" jetzt in {lessons / 'sent'}.")
    say("")
    say("Ohne Chat, etwa wenn dein Kontingent aufgebraucht ist, startest du dieses Fenster "
        + ("über den Eintrag „ppp feedback“ im Startmenü oder in PowerShell mit:" if os.name == "nt"
           else "im Terminal mit:"))
    say("  " + terminal_line())
    say("")

    which, reason = outlook_kind(outlook)
    if not which and mail:
        say("Welches Outlook benutzt du für deine Mails?")
        say("  1  Das neue Outlook (Standard)")
        say("  2  Das klassische Outlook")
        which, reason = ("klassisch" if (answer("Auswahl (1 oder 2, Enter = 1): ") or "").strip() == "2" else "neu",
                         "deine Auswahl")
    if not which:
        which, reason = "neu", "nicht eindeutig, daher der Weg ohne Postausgang des klassischen Outlook"
    say(f"Outlook: {which} ({reason})")
    if not mail:
        return 0
    parts = f", {len(attachments)} Teile" if len(attachments) > 1 else ""
    subject = f"ppp: Export meiner Copilot-Chats ({kind}, {count(len(chosen))}{parts})"
    names = ", ".join(p.name for p in attachments)
    the_files = f"die {len(attachments)} Dateien {names}" if len(attachments) > 1 else f"die Datei {names}"
    body = [f"Hallo {first}," if first else "Hallo,", "", "anbei der Export meiner Copilot-Chats für die Auswertung von ppp.",
            "", f"Auswahl: {kind}", f"Sitzungen der Agents-Ansicht: {n_agent}", f"Chats der Chat-Ansicht: {n_vscode}",
            f"Davon zu anderen Themen: {chosen_other}"]
    body += ([f"In {len(attachments)} ZIP-Dateien, zusammen {mb} MB:", *sizes] if len(attachments) > 1
             else [f"Größe der Datei: {mb} MB"])
    excerpt = description if len(description) <= EXCERPT else description[:EXCERPT].rstrip() + " ..."
    if copied:
        body += [f"Lessons ohne Projekt: {len(copied)} (notes/lessons/)"]
    if description:
        body += ["", "Beschreibung" + (" (Auszug, vollständig in notes/description.txt)" if excerpt != description
                                       else " (auch in notes/description.txt)") + ":", excerpt, ""]
    body += [f"Nicht vollständig kopiert: {len(gaps)}", f"Einwilligung: in ppp feedback erteilt am {consent}",
             f"Erstellt: {stamp}", "", "Viele Grüße"]
    opened = False
    if which == "klassisch" and len(attachments) == 1:
        m = f"{address}?subject={quote(ascii_text(subject), safe='')}&body={quote(ascii_text(CRLF.join(body)), safe='')}"
        opened = _open("outlook.exe", f'/c ipm.note /m "{m}" /a "{attachments[0]}"')
        if opened:
            say(f"Outlook öffnet eine Mail an {address} mit der ZIP-Datei. Fehlt der Anhang, zieh die Datei aus dem "
                "Explorer-Fenster hinein.")
    if not opened:
        text = (f"Hallo{' ' + first if first else ''}, anbei der Export meiner Copilot-Chats ({kind}, {count(len(chosen))}, davon {chosen_other} "
                f"zu anderen Themen{', ' + lessons_count(len(copied)) if copied else ''}, {mb} MB). Einwilligung in "
                f"ppp feedback erteilt am {consent}. Bitte {the_files} anhängen."
                + (f" Beschreibung: {excerpt}" if description else ""))
        ok = _open(f"mailto:{address}?subject={quote(ascii_text(subject), safe='')}&body={quote(ascii_text(text), safe='')}")
        say("")
        say(f"Eine neue Mail an {address} mit Betreff und Text ist offen, aber noch OHNE Anhang." if ok else
            f"Die Mail ließ sich nicht öffnen. Bitte selbst eine neue Mail an {address} schreiben.")
        say(f"JETZT: {the_files} aus dem Explorer-Fenster in die Mail ziehen, dann Senden.")
        if which != "klassisch":
            say("Das neue Outlook nimmt keinen Anhang von einem Programm an; deshalb der Schritt von Hand.")
    _reveal(attachments[0])
    return 0


# ------------------------------------------------------------------ the call of the agent
def window_command(address: str, extra: list[str]) -> list[str]:
    """Without an address the window asks for it (since 0.34.6)."""
    return [sys.executable, "-I", str(PPP_PY), "feedback", "--here", "--pause", *(["--to", address] if address else []),
            *extra]


def launch(address: str, extra: list[str]) -> list[str]:
    """Open the dialog in a console window of its own and return at once; the lines are for the agent."""
    cmd = window_command(address, extra)
    if os.name == "nt":
        subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_CONSOLE, close_fds=True, cwd=str(Path.home()))
        return ["OPENED: a window of ppp feedback is open on the user's screen. The user answers there: consent, the "
                "chats, a confirmation; then a mail draft to the maintainer and an Explorer window with the ZIP open.",
                "Tell the user in one line: answer in the window, drag the ZIP into the mail and send it. Read no chat "
                "and no ZIP; wait for the user.",
                "Name once, in the user's language, how to start the same window without a chat, e.g. when the "
                f"monthly quota is spent: the entry 'ppp feedback' in the Start menu, or in PowerShell: {terminal_line()}"]
    shown = " ".join(f'"{c}"' if " " in c else c for c in cmd)
    return ["RUN BY THE USER: no window here (only on Windows). The user runs this line in a terminal and answers there:",
            shown]
