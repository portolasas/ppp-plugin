"""The chat guard: every ppp command says when this chat should end (docs/recherche/2026-12-14-ohne-hooks.md).

Since about 10.12. the hooks are off on the colleague's computer by a policy of the organization; the PreCompact note
and the SessionStart note on a parent folder went with them. The colleague's chat of 10.–14.12. ran four days, was
summarized twice, lost the agent ppp after a resume for 26 of 46 messages and ran in the parent folder of the project
(evaluation 14.12.). The agent of that chat still ran ppp commands, so a command is where the note reaches the chat.

After a command, ppp reads the log of the chat that ran it (~/.copilot/session-state/<id>/events.jsonl of the Agents
view and the Copilot CLI) and prints one block, once per user message, when one of these holds:
- the chat began on an earlier day, or this message came after a break of two hours or more;
- the context reached 60 % of the model's window, or the chat was summarized;
- the agent ppp is not selected in the chat;
- the chat runs in another folder than the project.
It never changes what the command did nor its exit code; any error leaves it silent. The log is read from where the
last call stopped (~/.ppp/chatguard.json), so a log of 40 MB costs its new lines only.
"""
from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

SESSION_STATE = Path.home() / ".copilot" / "session-state"
PAUSE_HOURS = 2
CONTEXT_SHARE = 0.6
RECENT_SECONDS = 2 * 3600       # a log changed earlier belongs to no running command (a command may take an hour)
TAIL_BYTES = 512 * 1024         # the pending tool call stands near the end
KEEP_SESSIONS = 8
SKIP_COMMANDS = {"checkpoint", "feedback", "sessions"}     # checkpoint gives the card itself; the others are the user's
OFF = "PPP_NO_CHATGUARD"
WATCHED = ('"session.start"', '"session.resume"', '"user.message"', '"subagent.selected"', '"subagent.deselected"',
           '"session.tool_baseline"', '"session.compaction_complete"', '"session.usage_record"')
# the work of the chat; a resume or a hook comes with the next message, so it marks no end of a break (log of 14.12.:
# session.resume two minutes before the first message after three days)
ACTIVITY = ('"assistant.turn_end"', '"assistant.message"', '"tool.execution_complete"')


@dataclass
class Chat:
    """What the log of one chat says about it; the fields are kept between calls in ~/.ppp/chatguard.json."""
    session: str
    cwd: str = ""
    first_user: str = ""            # ISO time of the first user message (UTC)
    last_user: str = ""             # ISO time and id of the latest user message
    last_user_id: str = ""
    gap_seconds: float = 0.0        # from the event before the latest user message to it
    last_event: str = ""            # ISO time of the last work of the chat (turn end, message, tool result)
    compactions: int = 0
    tokens: int = 0                 # inputTokens of the latest model call
    window: int = 0                 # maxPromptTokens of the latest model call
    agent: str = "ppp"              # "ppp", "" (none) or the name of another agent
    agent_since: str = ""
    agent_ids: dict = field(default_factory=dict)  # agentName -> agentDisplayName, from subagent.selected

    def to_json(self) -> dict:
        return dict(self.__dict__)

    @classmethod
    def from_json(cls, data: dict) -> "Chat":
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)


def _parse_time(text: str) -> datetime | None:
    if not text:
        return None
    try:
        value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _local(text: str) -> datetime | None:
    value = _parse_time(text)
    return value.astimezone() if value else None


def _apply(chat: Chat, event: dict) -> None:
    kind, data, stamp = event.get("type"), event.get("data") or {}, str(event.get("timestamp") or "")
    if kind in ("session.start", "session.resume"):
        chat.cwd = str((data.get("context") or {}).get("cwd") or chat.cwd)
    elif kind == "user.message":
        before = _parse_time(chat.last_event)
        now = _parse_time(stamp)
        chat.gap_seconds = (now - before).total_seconds() if before and now else 0.0
        chat.first_user = chat.first_user or stamp
        chat.last_user, chat.last_user_id = stamp, str(data.get("messageId") or event.get("id") or stamp)
    elif kind == "subagent.selected":
        name, display = str(data.get("agentName") or ""), str(data.get("agentDisplayName") or "")
        if name:
            chat.agent_ids[name] = display
        chat.agent, chat.agent_since = display or name or "?", stamp
    elif kind == "subagent.deselected":
        chat.agent, chat.agent_since = "", stamp
    elif kind == "session.tool_baseline":
        # after a resume the agent comes back or not: "agent=" without a name is the default agent (log of 14.12.)
        surface = str(data.get("surface") or "")
        if "agent=" in surface:
            name = surface.rsplit("agent=", 1)[1].strip()
            agent = chat.agent_ids.get(name, "ppp") if name else ""   # an unknown name: benefit of the doubt
            if agent != chat.agent:
                chat.agent, chat.agent_since = agent, stamp
    elif kind == "session.compaction_complete":
        if data.get("success") is not False:
            chat.compactions += 1
    elif kind == "session.usage_record":
        usage = data.get("usage") or {}
        if isinstance(usage.get("inputTokens"), int):
            chat.tokens = usage["inputTokens"]
        if isinstance(usage.get("maxPromptTokens"), int):
            chat.window = usage["maxPromptTokens"]
    if stamp and kind == "user.message":
        chat.last_event = stamp


def read(log: Path, chat: Chat, offset: int) -> int:
    """Apply the complete lines of the log from offset on; return the offset after the last complete line."""
    with log.open("rb") as f:
        f.seek(offset)
        for raw in f:
            if not raw.endswith(b"\n"):     # a line still being written: the next call reads it
                break
            offset += len(raw)
            line = raw.decode("utf-8", errors="replace")
            head = line[:80]
            if not any(tag in head for tag in WATCHED):
                if any(tag in head for tag in ACTIVITY):    # the time of the last work, for the break
                    stamp = line.rstrip().rsplit('"timestamp":"', 1)
                    if len(stamp) == 2:
                        chat.last_event = stamp[1].split('"', 1)[0]
                continue
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                _apply(chat, event)
    return offset


def _pending_ppp(log: Path) -> bool:
    """Whether a tool call of the log that runs ppp has not finished: then this command came from that chat. The model's
    request (assistant.message, toolRequests) and tool.execution_start stand in the log before the command runs (log of
    10.12.: the preToolUse hook comes after both)."""
    try:
        size = log.stat().st_size
        with log.open("rb") as f:
            f.seek(max(0, size - TAIL_BYTES))
            tail = f.read().decode("utf-8", errors="replace")
    except OSError:
        return False
    open_calls: dict[str, str] = {}
    for line in tail.splitlines():
        head = line[:80]
        if not any(tag in head for tag in ('"assistant.message"', '"tool.execution_start"', '"tool.execution_complete"')):
            continue
        try:
            data = json.loads(line).get("data") or {}
        except (ValueError, AttributeError):
            continue
        if '"tool.execution_complete"' in head:
            open_calls.pop(str(data.get("toolCallId")), None)
        elif '"tool.execution_start"' in head:
            open_calls[str(data.get("toolCallId"))] = json.dumps(data.get("arguments") or {}, ensure_ascii=False)
        else:
            for request in data.get("toolRequests") or []:
                if isinstance(request, dict) and request.get("toolCallId"):
                    open_calls.setdefault(str(request["toolCallId"]),
                                          json.dumps(request.get("arguments") or {}, ensure_ascii=False))
    return any("ppp" in arguments.lower() for arguments in open_calls.values())


def current_log(root: Path | None = None, now: float | None = None) -> Path | None:
    """The log of the chat that runs this command: the newest recent log with an unfinished tool call that runs ppp.
    None for a command the user typed in a terminal, so the note waits for the agent's next command."""
    root = root or SESSION_STATE
    now = time.time() if now is None else now
    try:
        logs = [(log.stat().st_mtime, log) for log in root.glob("*/events.jsonl")]
    except OSError:
        return None
    recent = sorted(((m, log) for m, log in logs if now - m <= RECENT_SECONDS), key=lambda pair: pair[0], reverse=True)
    for _, log in recent[:KEEP_SESSIONS]:
        if _pending_ppp(log):
            return log
    return None


def _cache_path() -> Path:
    from . import agent
    return agent.PPP_HOME / "chatguard.json"


def _load_cache() -> dict:
    try:
        data = json.loads(_cache_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_cache(cache: dict) -> None:
    sessions = cache.get("sessions") or {}
    if len(sessions) > KEEP_SESSIONS:
        newest = sorted(sessions, key=lambda s: str(sessions[s].get("seen", "")), reverse=True)[:KEEP_SESSIONS]
        cache["sessions"] = {s: sessions[s] for s in newest}
    path = _cache_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


def state(root: Path | None = None, now: float | None = None) -> tuple[Chat, dict] | None:
    """The chat that runs this command, read up to now, and the cache entry to save; None outside such a chat."""
    log = current_log(root, now)
    if log is None:
        return None
    cache = _load_cache()
    session = log.parent.name
    entry = (cache.get("sessions") or {}).get(session) or {}
    chat, offset = Chat.from_json(entry.get("chat") or {"session": session}), int(entry.get("offset") or 0)
    try:
        size = log.stat().st_size
    except OSError:
        return None
    if offset > size:   # a new log under the same name: read it anew
        chat, offset = Chat(session=session), 0
    try:
        offset = read(log, chat, offset)
    except OSError:
        return None
    entry = {**entry, "chat": chat.to_json(), "offset": offset, "seen": datetime.now(timezone.utc).isoformat()}
    cache.setdefault("sessions", {})[session] = entry
    return chat, cache


def _same_folder(a: str, b: Path) -> bool:
    try:
        return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(str(b.resolve())))
    except OSError:
        return False


def elsewhere(chat: Chat, project: Path | None) -> bool:
    """Whether the chat runs in another folder than the project; a chat cannot change its folder, only a new one can."""
    return project is not None and bool(chat.cwd) and not _same_folder(chat.cwd, project)


def reasons(chat: Chat, project: Path | None, today: datetime | None = None) -> list[str]:
    """Why this chat should end, in the agent's language (English); empty when it may go on."""
    out = []
    first = _local(chat.first_user)
    today = today or datetime.now().astimezone()
    if first and today.date() > first.date():
        out.append(f"this chat began on {first:%d.%m.} and it is {today:%d.%m.} now")
    elif chat.gap_seconds >= PAUSE_HOURS * 3600:
        hours = chat.gap_seconds / 3600
        out.append(f"the user's last message came after a break of {hours:.0f} hours" if hours >= 2.5
                   else f"the user's last message came after a break of {int(chat.gap_seconds // 60)} minutes")
    if chat.compactions:
        out.append(f"the chat was summarized {chat.compactions} time{'s' if chat.compactions > 1 else ''}: it knows "
                   "the earlier work only from a summary")
    elif chat.window and chat.tokens >= CONTEXT_SHARE * chat.window:
        out.append(f"the context holds {chat.tokens:,} of {chat.window:,} tokens ({chat.tokens / chat.window:.0%}); "
                   "each request costs more and a summary comes soon")
    if chat.agent != "ppp":
        since = _local(chat.agent_since)
        when = f" since {since:%d.%m. %H:%M}" if since else ""
        out.append(f"the agent ppp is not selected in this chat{when} (it runs with "
                   f"{'the default agent' if not chat.agent else chat.agent}): the rules of ppp are missing")
    if elsewhere(chat, project):
        out.append(f"the chat runs in the folder {chat.cwd}, the project is {project.resolve()}")
    return out


def short(chat: Chat, today: datetime | None = None) -> bool:
    """A short chat after a short break: begun today, the break under two hours, never summarized, the context under
    60 %. Only then may mode small go on in the same chat after a break (user, 14.12.)."""
    first = _local(chat.first_user)
    today = today or datetime.now().astimezone()
    return bool(first and first.date() == today.date() and chat.gap_seconds < PAUSE_HOURS * 3600
                and not chat.compactions and not (chat.window and chat.tokens >= CONTEXT_SHARE * chat.window))


def for_checkpoint(root: Path | None = None, now: float | None = None) -> Chat | None:
    """The chat that runs ppp checkpoint; its card carries the reasons, so the guard stays silent for this message."""
    if os.environ.get(OFF):
        return None
    try:
        found = state(root, now)
        if found is None:
            return None
        chat, cache = found
        if chat.last_user_id:
            cache["sessions"][chat.session]["noted"] = chat.last_user_id
        _save_cache(cache)
        return chat
    except Exception:       # the card comes all the same, as before the guard
        return None


def block(found: list[str], project: Path | None) -> str:
    lines = ["", "NEW CHAT RECOMMENDED (ppp chat guard, once per user message):"]
    lines += [f"- {reason}" for reason in found]
    folder = f"File > Open Folder {project.resolve()}, then " if project is not None else ""
    lines.append("Do this now, before further work: finish the current step and commit, run `ppp checkpoint --pause` "
                 "and show its card, the start prompt after the answer \"New chat\". Tell the user in their language why a new chat is better here, "
                 f"and how: {folder}a new chat with the agent ppp picked in the agent picker, the start prompt pasted "
                 "in; the old chat can be archived. If the user wants to go on here anyway, go on"
                 + (", but only after they picked the agent ppp in this chat." if any("agent ppp" in r for r in found)
                    else "."))
    return "\n".join(lines)


def note(command: str, project: Path | None, root: Path | None = None, now: float | None = None) -> str:
    """The block for this command, or "" when there is none or it was given for this user message already."""
    if os.environ.get(OFF) or command in SKIP_COMMANDS:
        return ""
    found = state(root, now)
    if found is None:
        return ""
    chat, cache = found
    entry = cache["sessions"][chat.session]
    why = reasons(chat, project)
    text = ""
    if why and chat.last_user_id and entry.get("noted") != chat.last_user_id:
        entry["noted"] = chat.last_user_id
        text = block(why, project)
    _save_cache(cache)
    return text


def after_command(args) -> None:
    """Called by cli.main after a command; prints the block to stderr, so output a caller reads stays as it was."""
    try:
        from .project import find_root, ToolError
        try:
            project = find_root(getattr(args, "project", None))
        except (ToolError, OSError, ValueError):
            project = None
        text = note(str(getattr(args, "command", "") or ""), project)
        if text:
            print(text, file=sys.stderr)
    except Exception:       # the guard must never break a command
        pass
