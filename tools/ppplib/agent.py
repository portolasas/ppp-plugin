"""The core rules of ppp: one source (plugin/com.github.copilot/agents/ppp.agent.md) for VS Code and Claude Code.

VS Code loads it as the plugin agent ppp (PLUGIN PL-4, PL-17); Claude Code gets the same text from the SessionStart
hook (PL-5). The tool call comes from the hook and is kept in ~/.ppp/tool-call.txt for sessions without hooks (PL-16);
beside it the starter ~/.ppp/ppp.py runs the current copy, a fixed line for a terminal without a chat (since 0.34.13).
Before 0.2.0 `ppp setup` copied the agent to ~/.copilot/agents/; such a copy would hide the plugin agent.
Personal settings: ~/.ppp/settings.json (ARBEITSWEISE A-14). The environment variable PPP_HOME, when set and not empty,
names another folder for ~/.ppp (for trials and tests; the ordinary user does not set it).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import VERSION
from .project import (ToolError, check_option_prefix, check_publisher_display, check_publisher_name,
                      check_publisher_prefix)

PLUGIN = Path(__file__).resolve().parent.parent.parent
SOURCE = PLUGIN / "com.github.copilot" / "agents" / "ppp.agent.md"
TOOL = PLUGIN / "tools" / "ppp.py"
REPO = PLUGIN.parent
AGENT_COPY = Path.home() / ".copilot" / "agents" / "ppp.agent.md"


def home_folder() -> Path:
    """The personal folder of ppp: the environment variable PPP_HOME when it is set and not empty (made absolute, ~
    resolved), else ~/.ppp. Settings, tool call, usage and card guard notes and the sessions mark are derived from
    PPP_HOME below."""
    given = os.environ.get("PPP_HOME", "").strip()
    return Path(os.path.abspath(os.path.expanduser(given))) if given else Path.home() / ".ppp"


PPP_HOME = home_folder()
SETTINGS = PPP_HOME / "settings.json"
TOOL_CALL = PPP_HOME / "tool-call.txt"
STARTER = PPP_HOME / "ppp.py"  # runs tools/ppp.py of the current copy: a fixed path although the copy moves (0.34.13)
PYTHON_FILE = PPP_HOME / "python.txt"  # the Python for the hooks and the tool call on Windows (PL-27)
HOOKS_SEEN = PPP_HOME / "hooks-seen.json"  # when a SessionStart hook of each tool ran last (PL-27, ppp setup --check)
MARKETPLACE = "portolasas/ppp-plugin"
GUIDANCE = ("beginner", "standard", "experienced")
MARK = re.compile(r"<!-- ppp agent (\S+) source ([0-9a-f]{12}) -->")  # the mark of the copies before 0.2.0


def _store_stub(path: str) -> bool:
    """The placeholder of the Microsoft Store in WindowsApps: it starts no Python, it offers to install one."""
    return "windowsapps" in path.replace("\\", "/").lower().split("/")


def recorded_python() -> str | None:
    """The Python that ppp setup recorded in ~/.ppp/python.txt (PL-27), when the file names one that exists. The hook
    line of VS Code reads the same file; it serves a Python outside PATH, such as a conda or mamba environment."""
    try:
        raw = PYTHON_FILE.read_bytes()
    except OSError:
        return None
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("oem" if sys.platform == "win32" else "latin-1", errors="replace")
    given = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return given if given and Path(given).is_file() else None


def _for_cmd(exe: str) -> bytes | None:
    """The path as the hook line of VS Code reads it from python.txt (Get-Content -Encoding Oem; in 0.27.2 to 0.27.11
    cmd.exe, which also reads the OEM code page; review 17.11.: a UTF-8 ü was not found): ASCII as it is, else the short
    8.3 path when it is ASCII, else the OEM bytes; None when none of these can name it."""
    if exe.isascii():
        return exe.encode("ascii")
    try:
        import ctypes
        size = ctypes.windll.kernel32.GetShortPathNameW(exe, None, 0)
        buffer = ctypes.create_unicode_buffer(size)
        if size and ctypes.windll.kernel32.GetShortPathNameW(exe, buffer, size) and buffer.value.isascii():
            return buffer.value.encode("ascii")
    except (AttributeError, OSError, ValueError):
        pass
    try:
        return exe.encode("oem")
    except (LookupError, UnicodeEncodeError):
        return None


def record_python() -> str | None:
    """Keeps the Python this command runs in for the hooks and the tool call (PL-27), in one line with CRLF, in the OEM
    code page as the hook line reads it. A running Python is never the Store placeholder, also not one installed from the
    Store under WindowsApps."""
    exe = sys.executable
    data = _for_cmd(exe) if sys.platform == "win32" and exe else None
    if not data:
        return None
    try:
        if PYTHON_FILE.is_file() and PYTHON_FILE.read_bytes() == data + b"\r\n":
            return exe
        PPP_HOME.mkdir(parents=True, exist_ok=True)
        PYTHON_FILE.write_bytes(data + b"\r\n")
    except OSError:
        return None
    return exe


def _same_file(a: str, b: str) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


_PLAIN = re.compile(r"[A-Za-z0-9_./:-]+")  # a path that PowerShell, cmd and bash all take unquoted


def python_call(shell: str = "powershell") -> str:
    """The Python part of a call. On Windows `python` when it starts the recorded Python (or this one); otherwise that
    Python by its path, for a conda or mamba environment outside PATH (PL-27). A plain path with forward slashes works in
    PowerShell, cmd and bash; any other is quoted for the given shell: `& '…'` for PowerShell, the terminal of the agent
    in VS Code (also tool-call.txt), `"…"` for bash, the shell tool of Claude Code."""
    if sys.platform == "win32":
        exe = recorded_python() or sys.executable
        on_path = shutil.which("python")
        if not exe or (on_path and not _store_stub(on_path) and _same_file(on_path, exe)):
            return "python"
        exe = Path(exe).as_posix()
        if _PLAIN.fullmatch(exe):
            return exe
        if shell == "posix":
            return '"' + exe.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("`", "\\`") + '"'
        return "& '" + exe.replace("'", "''") + "'"
    return "python3" if shutil.which("python3") else "python"


def tool_command(shell: str = "powershell") -> str:
    """The call of the command line with absolute paths, as the agent uses it in a terminal."""
    return f'{python_call(shell)} -I "{TOOL}"'


def starter_text() -> str:
    """The starter ~/.ppp/ppp.py: it runs tools/ppp.py of this copy with the arguments it gets. A file that python.exe
    runs, like the hooks; nothing reads a file into a shell (no Invoke-Expression or eval, review 12.12.2026).
    tool-call.txt names it since 0.34.15, so the line stays valid when the copy moves. When the copy is gone (VS Code
    removed the folder after an update), it runs the newest copy of the same source folder or of the Copilot runtime
    instead; that copy then writes the starter anew (ppp.py, write_tool_call). Standard library only."""
    return ("# Starter of ppp: runs the current copy of the plugin. The hooks and ppp setup rewrite it; do not edit.\n"
            "import glob\nimport json\nimport os\nimport re\nimport runpy\nimport sys\n\n"
            f"TOOL = {str(TOOL)!r}\n"
            f"PLACES = {[str(TOOL.parent.parent.parent / '*'), str(COPILOT_PLUGINS / MARKETPLACE_NAME / 'ppp')]!r}\n\n\n"
            "def newest():\n"
            "    best = (None, ())\n"
            "    for folder in (f for place in PLACES for f in glob.glob(place)):\n"
            "        try:\n"
            "            with open(os.path.join(folder, 'plugin.json'), encoding='utf-8') as f:\n"
            "                data = json.load(f)\n"
            "        except (OSError, ValueError):\n"
            "            continue\n"
            "        tool = os.path.join(folder, 'tools', 'ppp.py')\n"
            "        version = data.get('version') if isinstance(data, dict) else None\n"
            "        if data.get('name') == 'ppp' and isinstance(version, str) and os.path.isfile(tool):\n"
            "            key = tuple(int(n) for n in re.findall(r'\\d+', version)[:3])\n"
            "            if key > best[1]:\n"
            "                best = (tool, key)\n"
            "    return best[0]\n\n\n"
            "if not os.path.isfile(TOOL):\n"
            "    TOOL = newest() or sys.exit('ppp: ' + TOOL + ' is gone and no other copy of ppp was found. Start a chat '\n"
            "                                'with ppp once, or run ppp setup, then try again.')\n"
            f"    os.environ[{FORWARDED!r}] = 'starter'  # the copy found writes this starter anew\n"
            "sys.argv[0] = TOOL\n"
            "runpy.run_path(TOOL, run_name='__main__')\n")


def starter_call(shell: str = "powershell") -> str:
    """The call of tool-call.txt: the starter by its absolute path (0.34.15). The hook output and ppp setup keep naming
    this copy itself (tool_command)."""
    return f'{python_call(shell)} -I "{STARTER}"'


def _keep(path: Path, text: str) -> None:
    try:
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            PPP_HOME.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
    except (OSError, UnicodeDecodeError):
        pass


def write_tool_call() -> None:
    """Keeps the tool call of this copy of the plugin in ~/.ppp/tool-call.txt for sessions without hooks (PL-16) and the
    starter ~/.ppp/ppp.py for a terminal without a chat (0.34.13). Since 0.34.15 tool-call.txt names the starter, not
    this copy: without hooks nobody rewrites the file after an update, and VS Code may remove the old folder (14.12.)."""
    _keep(STARTER, starter_text())
    _keep(TOOL_CALL, starter_call() + "\n")


def note_hook(tool: str, now=None) -> None:
    """Notes that a SessionStart hook of this copy ran for tool (copilot, claude): time, version, plugin folder. ppp setup
    --check reads it to tell whether hooks run at all; a launcher that is blocked says nothing (PL-27, 18.11.). Never
    raises: a hook must not fail because of this note."""
    from datetime import datetime
    try:
        try:
            seen = json.loads(HOOKS_SEEN.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            seen = {}
        seen = seen if isinstance(seen, dict) else {}
        seen[tool] = {"time": (now or datetime.now()).isoformat(timespec="seconds"), "version": VERSION,
                      "plugin": str(PLUGIN)}
        PPP_HOME.mkdir(parents=True, exist_ok=True)
        # through a temporary file: two sessions that start at once must not read half a note (audit 18.11.)
        tmp = HOOKS_SEEN.with_name(f"{HOOKS_SEEN.name}.{os.getpid()}.tmp")
        try:
            tmp.write_text(json.dumps(seen, indent=2) + "\n", encoding="utf-8", newline="\n")
            os.replace(tmp, HOOKS_SEEN)
        finally:
            tmp.unlink(missing_ok=True)  # left only when replacing failed, e.g. while another session reads the note
    except (OSError, TypeError, ValueError):
        pass


def hooks_seen() -> dict:
    """The notes of note_hook per tool; empty when none could be read."""
    try:
        seen = json.loads(HOOKS_SEEN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return seen if isinstance(seen, dict) else {}


def body() -> str:
    """The rules without the front matter, for the Claude Code hook."""
    text = SOURCE.read_text(encoding="utf-8")
    if text.startswith("---"):
        text = text[text.index("\n---", 3) + 4:]
    return text.strip() + "\n"


def _development_clone() -> bool:
    return (REPO / ".claude-plugin" / "marketplace.json").is_file()


def setup() -> list[str]:
    """Removes an agent copy of ppp before 0.2.0 and shows the entries for the installation (PL-17)."""
    lines = []
    if AGENT_COPY.is_file():
        if MARK.search(AGENT_COPY.read_text(encoding="utf-8", errors="replace")):
            AGENT_COPY.unlink()
            lines += [f"Removed the old agent copy {AGENT_COPY}: the agent ppp now comes with the plugin.", ""]
        else:
            lines += [f"Not removed: {AGENT_COPY} has no mark of ppp but hides the agent ppp of the plugin; "
                      "rename or remove it yourself.", ""]
    python = record_python()
    write_tool_call()
    if python:
        lines += [f"Python for the VS Code hooks and the tool call: {python} (kept in {PYTHON_FILE}; run ppp setup "
                  "with another Python to change it)"]
    lines += [f"Tool call: {tool_command()} (for sessions without hooks {TOOL_CALL} names the starter {STARTER}, "
              "which runs the current copy)"]
    if sys.platform == "win32":
        from .feedback import write_shortcut
        link = write_shortcut()
        lines += [f"Start menu: 'ppp feedback' opens the window of ppp feedback without a chat ({link})" if link else
                  "Start menu: the entry 'ppp feedback' could not be written; the line of ppp feedback still works"]
    lines += ["",
              f"VS Code: Settings > chat.plugins.marketplaces > 'Add Item' > {MARKETPLACE} (if not there yet;",
              "or Customizations > Browse > Configure Marketplaces > Add Marketplace), install ppp from the marketplace,",
              "then 'Developer: Reload Window' and choose the agent 'ppp' once in the agent picker (it stays chosen)."]
    if _development_clone():
        lines.append(f'  development clone instead of the marketplace: "chat.pluginLocations": {{ {json.dumps(str(PLUGIN))}: true }}')
    lines += ["", "Claude Code: once per computer", f"  /plugin marketplace add {MARKETPLACE}", "  /plugin install ppp@ppp"]
    if _development_clone():
        lines.append(f"  development clone instead: /plugin marketplace add {REPO}, then /plugin install ppp@ppp-dev")
    market = "ppp-dev" if _development_clone() else "ppp"
    lines += ["", "Optional, from the same marketplace, installed the same way:",
              f"  bi-design: the corporate design (skill bi-designer, agent bi-ppt for PowerPoint; Claude Code: /plugin install bi-design@{market})",
              f"  bi-deneb: Deneb visuals for Power BI, if you build custom visuals (Claude Code: /plugin install bi-deneb@{market})"]
    return lines


def agent_note() -> str | None:
    """A warning for ppp check: a file ~/.copilot/agents/ppp.agent.md hides the agent ppp of the plugin (PL-17)."""
    if not AGENT_COPY.is_file():
        return None
    if MARK.search(AGENT_COPY.read_text(encoding="utf-8", errors="replace")):
        return f"S the old agent copy {AGENT_COPY} hides the agent ppp of the plugin; run ppp setup, it removes the copy"
    return f"S {AGENT_COPY} hides the agent ppp of the plugin; rename or remove it"


def _git(*args: str, timeout: float) -> subprocess.CompletedProcess:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")  # never wait for a login prompt
    return subprocess.run(["git", "-C", str(REPO), *args], env=env, capture_output=True, text=True, timeout=timeout)


def _version_in(repo: Path) -> str:
    init = repo / "plugin" / "tools" / "ppplib" / "__init__.py"
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"', init.read_text(encoding="utf-8"), re.M) if init.is_file() else None
    return m.group(1) if m else "?"


def update_clone(timeout: float = 10) -> str | None:
    """ppp check brings the ppp clone this tool runs from up to date at the start of a session: git pull --ff-only when
    it is behind its upstream, has no local changes and no own commits; otherwise a warning. Reason: on 2026-10-23/24
    the company computer still ran 0.0.1 a day after 0.0.2. Silent offline, outside a clone (a copy of the plugin from a
    marketplace) and with PPP_NO_FETCH=1 (tests)."""
    if os.environ.get("PPP_NO_FETCH") or not (REPO / ".git").exists() or not shutil.which("git"):
        return None
    try:
        _git("fetch", "--quiet", timeout=timeout)
        behind = _git("rev-list", "--count", "HEAD..@{u}", timeout=timeout).stdout.strip()
        if not behind.isdigit() or behind == "0":
            return None
        ahead = _git("rev-list", "--count", "@{u}..HEAD", timeout=timeout).stdout.strip()
        dirty = _git("status", "--porcelain", "--untracked-files=no", timeout=timeout).stdout.strip()
        if ahead != "0" or dirty:
            return (f"S ppp {VERSION} in {REPO} is {behind} commits behind its upstream and has local "
                    + ("commits" if ahead != "0" else "changes") + "; tell the user to update ppp by hand (AKTUALISIEREN.md)")
        pull = _git("pull", "--ff-only", "--quiet", timeout=4 * timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if pull.returncode:
        return f"S ppp {VERSION} in {REPO} could not be updated ({pull.stderr.strip()[:200]}); tell the user (AKTUALISIEREN.md)"
    return (f"S ppp updated from {VERSION} to {_version_in(REPO)} (git pull); it applies from the next session. "
            "Tell the user: in VS Code 'Developer: Reload Window' brings the new agent, skills and hooks")


RELEASES = "https://github.com/portolasas/ppp-plugin.git"


def _semver(text: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", text)[:3])


def latest_release(timeout: float = 5) -> str | None:
    """The newest vX.Y.Z tag of the release repo (git ls-remote, no login); None offline or without an answer."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    try:
        out = subprocess.run(["git", "ls-remote", "--tags", "--refs", RELEASES], env=env, capture_output=True,
                             text=True, timeout=timeout).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    versions = [tuple(int(n) for n in m.groups()) for m in re.finditer(r"refs/tags/v(\d+)\.(\d+)\.(\d+)$", out, re.M)]
    return ".".join(map(str, max(versions))) if versions else None


def update_way(plugin: Path = PLUGIN) -> str:
    """How the user updates the copy of the plugin this tool runs from, by where it lies."""
    where = str(plugin).lower().replace("\\", "/")
    # the copy of the Copilot runtime, also its mirror agentPlugins/file-…-copilot-installed-plugins-… of VS Code 1.146:
    # "Update Plugins" does not reach it (pilot 27.11., review)
    if "installed-plugins" in where:
        return ("type /plugin update ppp in a chat of the Agents view, then 'Developer: Reload Window' (this copy lies in "
                "~/.copilot/installed-plugins, which the circular arrow under Customizations > Plugins does not reach)")
    # a copy VS Code manages: the circular arrow 'Check for and Apply Updates' runs 'Chat: Update Plugins'; here
    # /plugin update ppp answers that the plugin is not found (company computer 03.12., VS Code 1.148)
    if "agentplugins" in where or "agent-plugins" in where:
        return ("in the Agents view Customizations > Plugins, the circular arrow 'Check for and Apply Updates' (or 'Chat: "
                "Update Plugins' in the Command Palette), then 'Developer: Reload Window'")
    if "/.claude/" in where:
        return "in Claude Code /plugin marketplace update ppp, /plugin uninstall ppp@ppp, /plugin install ppp@ppp"
    return "update ppp as its README says (Updates)"


COPILOT_PLUGINS = Path.home() / ".copilot" / "installed-plugins"
MARKETPLACE_NAME = "ppp"  # the name of ppp's marketplace (tools/release.py): the Copilot runtime keeps <marketplace>/<plugin>


# Folders under agentPlugins/ that hold copies of ppp: its marketplace (…-github-com-portolasas-ppp-plugin, also
# github.com-portolasas-ppp-plugin) and the mirror of the Copilot runtime (…-copilot-installed-plugins-ppp-ppp)
TRUSTED_SOURCES = ("portolasas-ppp-plugin", "installed-plugins-ppp-ppp")


def _trusted(folder: Path, plugin: Path = PLUGIN) -> bool:
    """A copy another copy may hand a command to: beside this one (the same source), in a folder of ppp's marketplace
    or its mirror under agentPlugins, or ~/.copilot/installed-plugins/ppp/ppp. Not a plugin of another marketplace that
    calls itself ppp, nor a copy someone put somewhere with a higher version (review of 14.12.)."""
    if folder.parent == plugin.parent:
        return True
    if folder == COPILOT_PLUGINS / MARKETPLACE_NAME / "ppp":
        return True
    source = folder.parent.name.lower()
    return folder.parent.parent != COPILOT_PLUGINS and any(name in source for name in TRUSTED_SOURCES)


def newer_copy(plugin: Path = PLUGIN) -> tuple[str, Path] | None:
    """(version, folder) of another installed copy of ppp newer than this one, by its plugin.json. VS Code keeps each
    copy in its own folder agentPlugins/<source>/<id>/, so an old copy can stay beside the new one; a colleague's agent
    called ppp.py by a path from a summary of the chat and ran the old copy after the update (4.12.). Looks beside this
    copy, one level further up and in ~/.copilot/installed-plugins, only in folders of ppp's own sources (_trusted):
    forward runs the copy it finds, and that copy writes tool-call.txt on itself (review of 14.12.)."""
    best = None
    for root, pattern in ((plugin.parent, "*/plugin.json"), (plugin.parent.parent, "*/*/plugin.json"),
                          (COPILOT_PLUGINS, "*/*/plugin.json")):
        try:
            manifests = list(root.glob(pattern))
        except OSError:
            continue
        for manifest in manifests:
            if not _trusted(manifest.parent, plugin):
                continue
            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            version = data.get("version") if isinstance(data, dict) else None
            if (data.get("name") == "ppp" and isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+", version)
                    and _semver(version) > _semver(best[0] if best else VERSION)
                    and (manifest.parent / "tools" / "ppp.py").is_file()):
                best = (version, manifest.parent)
    return best


FORWARDED = "PPP_FORWARDED_FROM"  # set by an old copy for the newest one it starts: the version it came from


def forward_target(plugin: Path = PLUGIN) -> tuple[str, Path] | None:
    """(version, tools/ppp.py) of the newest installed copy when this copy is an old one and should hand the command on
    (decision of the user 14.12.2026). Reason: tool-call.txt names the copy whose hook ran last; when the hooks stop
    running without a sign (company computer: none since 03.12.), every call without a hook went to that old copy,
    ppp 0.31.0 beside an installed 0.34.13. None in a clone (it is pulled, not updated), when this copy was started by an
    older one already (no loop) and with PPP_NO_FORWARD=1 (tests)."""
    if os.environ.get("PPP_NO_FORWARD") or os.environ.get(FORWARDED):
        return None
    if (plugin / ".git").exists() or (plugin.parent / ".git").exists():
        return None
    found = newer_copy(plugin)
    return (found[0], found[1] / "tools" / "ppp.py") if found else None


def forward(argv: list[str], plugin: Path = PLUGIN, run=subprocess.run) -> int | None:
    """Runs the command in the newest installed copy (forward_target) with this Python and returns its exit code; None
    when there is none, then this copy runs the command itself. One line on stderr says so; the newest copy renews
    tool-call.txt and the starter (ppp.py, FORWARDED)."""
    target = forward_target(plugin)
    if not target:
        return None
    version, tool = target
    print(f"ppp: {VERSION} is an old copy; the command runs in the installed {version} ({tool}), which also renews "
          f"{TOOL_CALL}", file=sys.stderr)
    try:
        return run([sys.executable, "-I", str(tool), *argv], env=dict(os.environ, **{FORWARDED: VERSION})).returncode
    except OSError:
        return None     # the newer copy did not start: this one runs the command as before


def heal_tool_call(plugin: Path = PLUGIN) -> bool:
    """The newest copy renews tool-call.txt and the starter when they name something else, on any command (decision of
    the user 14.12.2026). Reason: company computer 14.12., tool-call.txt named the copy of 03.12. (0.31.0), which has
    no forward; the agent takes that file before the newest copy, and only ppp setup of the newest copy rewrote it, so
    every chat reported 0.31.0 although 0.34.15 was installed and had run ppp feedback. True when it wrote. Not when the
    file is missing (the agent then finds the newest copy itself), not in a clone, not when a newer copy is installed,
    not with PPP_NO_FORWARD=1 (tests)."""
    if os.environ.get("PPP_NO_FORWARD") or (plugin / ".git").exists() or (plugin.parent / ".git").exists():
        return False
    try:
        if not TOOL_CALL.is_file():
            return False
        current = TOOL_CALL.read_text(encoding="utf-8")
        starter = STARTER.read_text(encoding="utf-8") if STARTER.is_file() else None
    except (OSError, UnicodeDecodeError):
        return False
    if current == starter_call() + "\n" and starter == starter_text():
        return False
    if newer_copy(plugin):
        return False    # forward did not start that copy: this old one must not become the target
    write_tool_call()
    print(f"ppp: {TOOL_CALL} named another copy; it now names the starter {STARTER}, which runs {VERSION}",
          file=sys.stderr)
    return True


def newer_copy_note(plugin: Path = PLUGIN) -> str | None:
    found = newer_copy(plugin)
    if not found:
        return None
    version, folder = found
    return (f"ppp {VERSION} runs from an older copy; ppp {version} is installed: call {folder / 'tools' / 'ppp.py'} "
            f"from now on (a path from a summary of the chat points to the old copy)")


def update_copy(timeout: float = 5, latest=latest_release, plugin: Path = PLUGIN) -> str | None:
    """ppp check: a copy of the plugin from the marketplace (no clone) older than the newest release names the way to
    update it. Pilot 27.11.: the copy of the Copilot runtime stayed on 0.27.x, 'Update Plugins' found nothing, and only
    /plugin update ppp in the chat brought 0.28.4. Company computer 03.12.: for a copy VS Code manages, /plugin update
    ppp found no plugin, the circular arrow under Customizations > Plugins brought 0.31.0. Silent offline, in a clone
    (update_clone does that) and with PPP_NO_FETCH=1 (tests)."""
    if (plugin.parent / ".git").exists():
        return None
    newer = newer_copy_note(plugin)     # no update is missing then, the old copy is called (colleague 4.12.)
    if newer:
        return "S " + newer
    if os.environ.get("PPP_NO_FETCH") or not shutil.which("git"):
        return None
    newest = latest(timeout)
    if not newest or _semver(newest) <= _semver(VERSION):
        return None
    return f"S ppp {VERSION} is older than the release {newest}; tell the user how to update: {update_way(plugin)}"


def read_settings() -> dict | None:
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save_report_to(address: str) -> None:
    """Only reportTo into the settings: the window of ppp feedback asks for it on a computer whose settings may hold
    nothing else yet (write_settings needs language and guidance, review 9.12.). A file that is no JSON stays."""
    from .feedback import check_address
    current = read_settings()
    if current is None and SETTINGS.exists():
        raise ToolError(f"{SETTINGS} is no valid JSON; ppp leaves it as it is")
    current = current if isinstance(current, dict) else {}
    current["reportTo"] = check_address(address)
    PPP_HOME.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def publisher_of(settings: object) -> dict | None:
    """The publisher in the settings (uniqueName, displayName, prefix, optionValuePrefix) when all four values are valid;
    None when there is none, it is no object or a value is wrong. Never raises: the hook relies on that."""
    given = settings.get("publisher") if isinstance(settings, dict) else None
    if not isinstance(given, dict):
        return None
    try:
        return {"uniqueName": check_publisher_name(given.get("uniqueName")),
                "displayName": check_publisher_display(given.get("displayName")),
                "prefix": check_publisher_prefix(given.get("prefix")),
                "optionValuePrefix": check_option_prefix(given.get("optionValuePrefix"))}
    except ToolError:
        return None


def merge_publisher(current: object, given: dict) -> dict:
    """The publisher after a change: the saved one with the given values (None means not given) put over it. Without a
    saved publisher, name, prefix and option value prefix must come together; the display name is then the name."""
    saved = publisher_of(current)
    merged = dict(saved or {})
    merged.update({k: v for k, v in given.items() if v is not None})
    if not saved:
        missing = [flag for key, flag in (("uniqueName", "--publisher-name"), ("prefix", "--publisher-prefix"),
                                          ("optionValuePrefix", "--publisher-option-prefix")) if key not in merged]
        if missing:
            raise ToolError("No publisher saved yet: give --publisher-name, --publisher-prefix and --publisher-option-prefix "
                            "together (missing: " + ", ".join(missing) + "), or --publisher-from <unpacked solution>.")
        merged.setdefault("displayName", merged["uniqueName"])
    return {"uniqueName": check_publisher_name(merged["uniqueName"]),
            "displayName": check_publisher_display(merged["displayName"]),
            "prefix": check_publisher_prefix(merged["prefix"]),
            "optionValuePrefix": check_option_prefix(merged["optionValuePrefix"])}


def quick_home() -> Path:
    """Where ppp init --mode quick creates a quick folder when the opened one is none (SCHNELLMODUS SM-3)."""
    given = (read_settings() or {}).get("quickHome")
    return Path(given).expanduser() if isinstance(given, str) and given.strip() else Path.home() / "ppp" / "schnell"


def write_settings(language: str | None, guidance: str | None, sessions: str | None = None,
                   backup: str | None = None, publisher: dict | None = None, team: str | None = None,
                   person: str | None = None, quick_home: str | None = None, report_to: str | None = None) -> dict:
    current = read_settings() or {}
    if language:
        current["language"] = language
    if guidance:
        if guidance not in GUIDANCE:
            raise ToolError(f"guidance must be one of {', '.join(GUIDANCE)}")
        current["guidance"] = guidance
    if sessions:
        folder = Path(sessions).expanduser().resolve()
        if not folder.is_dir():
            raise ToolError(f"Folder not found: {folder}")
        current["sessionsRepo"] = str(folder)
    if backup == "default":  # back to ppp-sicherungen beside the projects (ABLAGE AB-5, 26.11.)
        current.pop("backupFolder", None)
    elif backup:
        folder = Path(backup).expanduser().resolve()
        if not folder.is_dir():
            raise ToolError(f"Folder not found: {folder}")
        from .project import holds_project
        if any(holds_project(p) for p in (folder, *folder.parents)):
            raise ToolError(f"{folder} is a project folder or lies in one; backups lie beside the projects "
                            "(ppp-sicherungen), or in a folder of their own.")
        current["backupFolder"] = str(folder)  # overrides ppp-sicherungen beside the projects, ABLAGE AB-5
    if publisher:  # uniqueName, displayName, prefix, optionValuePrefix; None for a value not given
        current["publisher"] = merge_publisher(current, publisher)
    if team or person:  # the team folder and the name of this person in it (HOME HO-8); one needs the other
        from . import team as teamfolder
        if person:
            current["person"] = teamfolder.check_person(person)
        if team:
            if not current.get("person"):
                raise ToolError("--team needs --person <name>: your name in the team folder.")
            current["teamHome"] = str(teamfolder.prepare(team))
    if quick_home:  # also in OneDrive (user, 2026-11-26; SM-3)
        folder = Path(quick_home).expanduser().resolve()
        folder.mkdir(parents=True, exist_ok=True)
        current["quickHome"] = str(folder)
    if report_to:  # the maintainer's address for ppp feedback, from a card (user, 2026-12-04): not in the public plugin
        from .feedback import check_address
        current["reportTo"] = check_address(report_to)
    missing = [k for k in ("language", "guidance") if k not in current]
    if missing:
        raise ToolError("missing: " + ", ".join(f"--{k}" for k in missing))
    PPP_HOME.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return current
