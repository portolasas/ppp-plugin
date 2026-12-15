"""ppp checkpoint: the stopping point as a command (entwurf/KERNREGELN.md, stage 1; LEITPLANKEN Q3, Q7, L-15).

At the end of clarification, planning or a package, at the one stopping point of mode quick, and after a break, the
agent runs it and shows what it prints. It decides whether a card comes at all: mode small runs from intake to the
first package in one chat (user, 26.11.), a new chat is recommended after a package, after a break and in mode quick.
It writes the start prompt for a new chat with the absolute project folder and the next step, and nothing that limits
the chat. It forces only the backup of a local project (class S); everything else is a note. It never refuses the card
or the prompt. The last checkpoint stands in the git folder (ppp-checkpoint.json), on this computer only.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from . import gitutil, storage, structure
from .project import ToolError, load_config

AFTER = ("clarify", "plan", "package")
OPUS, SOL = "Claude Opus 5.5", "GPT-6.2 Sol"
MODEL = {"clarify": f"{OPUS} for the planning", "plan": f"{SOL} for building the first package",
         "package": f"{SOL} for building a clear package; {OPUS} when it needs clarification or a diagnosis",
         "pause": f"{SOL} for building; {OPUS} for clarification, planning or a diagnosis",
         "quick": f"{SOL} for a clear change; {OPUS} for a diagnosis"}


def _mark_path(root: Path) -> Path | None:
    try:
        git_dir = gitutil.git(root, "rev-parse", "--git-dir").decode().strip()
    except ToolError:
        return None
    path = Path(git_dir)
    return (path if path.is_absolute() else root / path) / "ppp-checkpoint.json"


PLACEHOLDER = re.compile(r"^<[^<>]*>$")     # <one or two sentences> of the template


STEP_LIMIT = 600                            # characters of the next step the start prompt carries
BULLET = re.compile(r"^(?:[-*]|\d+[.)])\s+")


def _entries(body: str) -> list[tuple[str, int]]:
    """Paragraphs and list items of a section, each with its continuation lines joined (pilot 15.12.: STATE.md wrapped
    "Next step" over eight lines and the start prompt ended "... from the"), with the number of the heading above it;
    headings and code fences are left out (a fence in the prompt would break its code block)."""
    entries: list[tuple[str, int]] = []
    current: str | None = None
    part = 0
    for raw in body.splitlines():
        line = raw.strip()
        if line.startswith("```"):
            continue
        if not line or line.startswith("#"):
            if current:
                entries.append((current, part))
            current = None
            part += line.startswith("#")
            continue
        bullet = BULLET.match(line)
        if bullet:
            if current:
                entries.append((current, part))
            current = line[bullet.end():].strip()
        else:
            current = line if current is None else f"{current} {line}"
    if current:
        entries.append((current, part))
    return entries


def _shorten(text: str) -> tuple[str, bool]:
    """At most STEP_LIMIT characters, cut after the last full sentence within it, else after a word."""
    if len(text) <= STEP_LIMIT:
        return text, False
    head = text[:STEP_LIMIT]
    end = max(head.rfind(". "), head.rfind("; "), head.rfind("! "), head.rfind("? "))
    if end >= STEP_LIMIT // 3:
        return head[:end + 1], True
    head = text[:STEP_LIMIT - 4]
    return (head.rsplit(" ", 1)[0] if " " in head else head) + " ...", True


def _next_step(root: Path, quick: bool) -> tuple[str, bool]:
    """The first paragraph or list item of the next step with its continuation lines, and whether it was cut to
    STEP_LIMIT; empty while the template's placeholder stands there (final review 26.11.: the start prompt said "go on
    with the next step: <one or two sentences>")."""
    name = "CHANGE.md" if quick else "STATE.md"
    try:
        text = (root / name).read_text(encoding="utf-8")
    except OSError:
        return "", False
    entries = _entries(structure._section(text, "Current change" if quick else "Next step"))
    if not entries or PLACEHOLDER.match(entries[0][0]):
        return "", False
    # a lead-in is no step: a first line ending in "Next:" sent a new chat to a state of weeks before (learning
    # session 01.12.), so the entry after it comes along, not across a heading
    (first, part), rest = entries[0], entries[1:]
    step = f"{first} {rest[0][0]}" if first.endswith(":") and rest and rest[0][1] == part else first
    return _shorten(step)


def _oversize(root: Path, name: str, quick: bool) -> str | None:
    """The line for a state file over its budget: ppp check warned about it in six sessions and nobody shortened it,
    so the stopping point, where the file is overwritten anyway, names it first (learning session 01.12.)."""
    budget = structure.CHANGE_BUDGET if quick else structure.STATE_BUDGET
    try:
        size = len((root / name).read_text(encoding="utf-8"))
    except OSError:
        return None
    if size <= budget:
        return None
    return (f"DO FIRST: {name} has {size:,} characters, more than {budget:,}, and a new chat reads only its start. "
            "Overwrite it with the state now: what is finished goes out (git keeps it; evidence belongs in the package's "
            "tasks.md or in decisions/). Commit, then ppp checkpoint again.")


def _first_package_done(root: Path) -> bool:
    archive = root / "changes" / "archive"
    return archive.is_dir() and any(p.is_dir() and not p.name.startswith(".") for p in archive.iterdir())


def run(root: Path, after: str | None, pause: bool, now: datetime | None = None, chat=None) -> tuple[int, list[str]]:
    """chat: what the log of the running chat says (chatguard.Chat), or None when ppp found none."""
    config = load_config(root)
    mode = config.get("mode")
    quick = mode == "quick"
    if not quick and not pause and after not in AFTER:
        raise ToolError("ppp checkpoint needs what was reached: --after clarify, --after plan or --after package; after a "
                        "break of hours or days --pause.")
    kind = "quick" if quick else "pause" if pause else after
    out, code = [], 0
    repo = gitutil.is_repo(root)
    dirty = storage.uncommitted(root) if repo else []
    if dirty:
        out.append(f"WARNING: {len(dirty)} uncommitted changes, e.g. {dirty[0].strip()}: commit them first; a backup and a "
                   "new chat see commits only.")
    if repo and config.get("storage") in ("github", "bitbucket"):
        ahead = gitutil.git(root, "rev-list", "--count", "@{u}..HEAD", check=False).decode().strip()
        if ahead.isdigit() and int(ahead):
            out.append(f"WARNING: {ahead} commits not pushed yet: push them.")
    mark_path = _mark_path(root) if repo else None
    try:
        mark = json.loads(mark_path.read_text(encoding="utf-8")) if mark_path and mark_path.is_file() else {}
    except (OSError, ValueError):
        mark = {}
    state = "CHANGE.md" if quick else "STATE.md"
    oversize = _oversize(root, state, quick)
    if oversize:
        out.insert(0, oversize)
    if repo and not pause and mark.get("commit"):
        changed = gitutil.git(root, "diff", "--name-only", f"{mark['commit']}..HEAD", "--", state, check=False).strip()
        if not changed and not any(state in line for line in dirty):
            out.append(f"NOTE: {state} is unchanged since the last checkpoint ({mark.get('time', '?')}): overwrite it with "
                       "the state now, commit, then ppp checkpoint again.")
    if config.get("storage") == "local" and not quick and repo:   # mode quick keeps no backups (SCHNELLMODUS SM-14)
        if dirty:
            out.append("BACKUP NOT WRITTEN: uncommitted changes; commit, then ppp checkpoint again.")
            code = 1
        else:
            try:
                out += storage.backup(root)
            except ToolError as ex:
                out.append(f"BACKUP FAILED: {ex}")
                code = 1
    step, cut = _next_step(root, quick)
    if cut:
        out.append(f"NOTE: the next step in {state} is longer than {STEP_LIMIT} characters; the start prompt carries its "
                   "first sentences. Shorten it to one or two sentences when you overwrite the file next.")
    if not step:
        out.append(f"NOTE: {state} names no next step yet (the template's text stands there): write it under "
                   f"\"{'Current change' if quick else 'Next step'}\", commit, then ppp checkpoint again; the start prompt "
                   "takes it from there.")
        step = f"the next step in {state}"
    if kind in ("clarify", "plan") and mode == "small":
        out.append(f"NO CARD: mode small runs from intake to the first package in this one chat. Say in one line what was "
                   f"reached, then go on: {step}")
        new_chat = None
    else:
        # after a break mode small goes on in the same chat only before the first package and only in a short chat
        # after a short break, as the log shows; without a log a new chat (user, 14.12.: the colleague's chat of
        # 10.–14.12. was told "Continue here" for four days)
        from . import chatguard
        short = (chat is not None and chatguard.short(chat, (now or datetime.now()).astimezone())
                 and not chatguard.elsewhere(chat, root))
        new_chat = kind in ("package", "quick") or (kind == "pause" and not (
            mode == "small" and not _first_package_done(root) and short))
        answers = '"New chat (recommended)", "Continue here"' if new_chat else '"Continue here (recommended)", "New chat"'
        out.append(f"CARD: a stopping-point card with what was reached, the next step ({step}), the model for it "
                   f"({MODEL[kind]}) and the answers {answers}."
                   + (" Recommend \"New chat\" instead when this chat is long (a summary happened, or hours of work)."
                      if not new_chat else ""))
        why = chatguard.reasons(chat, root, (now or datetime.now()).astimezone()) if chat is not None else []
        if why:
            out.append("FROM THE LOG OF THIS CHAT, say it on the card: " + "; ".join(why) + "."
                       + (" Without the agent ppp the user picks it in the agent picker, in this chat or the new one."
                          if chat.agent != "ppp" else ""))
    if new_chat is not None:
        folder = root.resolve()
        prompt = (f"Project {config.get('name') or folder.name} in {folder}: read STATE.md and go on with the next step: {step}"
                  if not quick else f"Quick folder {folder}: read CHANGE.md and go on: {step}")
        # user 15.12.: above the card the prompt was folded away with the steps of the turn; at the end it stays in sight
        out += ["START PROMPT for a new chat, not above the card: only after the user answered \"New chat\", end your "
                "closing message with the next line and then the prompt unchanged as a code block, the last thing in the "
                "chat:",
                f"A new chat starts in that folder: File > Open Folder {folder}, then a new chat with the agent ppp.",
                "```text", prompt, "```"]
    if mark_path is not None and code == 0:
        head = gitutil.git(root, "rev-parse", "--verify", "HEAD", check=False).decode().strip()
        if head:
            try:
                mark_path.write_text(json.dumps({"commit": head, "time": f"{(now or datetime.now()):%Y-%m-%d %H:%M}",
                                                 "after": kind}) + "\n", encoding="utf-8")
            except OSError as ex:   # the checkpoint holds all the same; only the next one cannot compare (final review 26.11.)
                out.append(f"NOTE: the mark of this checkpoint could not be written ({ex}); the next ppp checkpoint "
                           f"cannot tell whether {state} changed.")
    return code, out
