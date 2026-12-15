"""The rules of this project now (entwurf/KERNREGELN.md, stage 1): a few lines from the facts of project.json, the file
of its environment and the settings of this computer. The same lines stand at the start of a session (hook) and at
the top of ppp check, before anything slow, so they arrive with and without hooks. Each line is a fact with what
follows from it; what holds in every project stays in the core rules, and every line has a hold in a command or is
harmless when forgotten (review 26.11.)."""
from __future__ import annotations

import json
from pathlib import Path

HEAD = "Rules for this project now:"
# from the core rules in 0.28.7 (K24): a line of its own wherever these lines go (ppp check, session start, the
# commands that print them anew, ppp settings even before a project exists)
GUIDANCE = ("the guidance level sets how much you explain and how small card steps are; the mode how much you clarify, "
            "plan and document")


def _environment(root: Path, config: dict) -> dict | None:
    alias = config.get("environment")
    if not isinstance(alias, str) or not alias:
        return None
    try:
        data = json.loads((root / "environments" / f"{alias}.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        data = {}
    return {"alias": alias, **(data if isinstance(data, dict) else {})}


def _pac_hint() -> str:
    """The full path of pac when the shell has none, only for pacDirect allow; never raises (the hook relies on it)."""
    try:
        from . import solution
        return solution.pac_hint()
    except Exception:  # noqa: BLE001 - a missing module or folder must not cost the session start its lines
        return ""


def guidance_line(settings: dict) -> str:
    return f"Guidance {settings.get('guidance') or 'standard'}: {GUIDANCE}."


def lines(root: Path, config: dict, settings: dict | None = None) -> list[str]:
    """The lines, without the heading; empty for a folder that is no project."""
    from . import tenant
    if not isinstance(config, dict) or not config:
        return []
    out = []
    mode = config.get("mode")
    if mode == "quick":
        out.append("Mode quick (skill quick): CHANGE.md instead of STATE.md, ROADMAP.md and packages; one checkpoint once "
                   "CHANGE.md stands.")
    elif mode == "small":
        out.append("Mode small: intake, clarification, planning and the first package run in this one chat; ppp checkpoint "
                   "says when a new chat helps. A package is the main solution without apps (ppp pack).")
    elif mode == "large":   # the transfer solution only where project.json names one (user, 15.12.)
        if any(isinstance(s, dict) and s.get("role") == "transfer" for s in config.get("solutions") or []):
            out.append("Mode large: a package carries the transfer solution of project.json (ppp pack chooses it).")
        else:
            out.append("Mode large: a package is the main solution without apps (ppp pack); a transfer solution only "
                       "when the user asks for one.")
    elif mode == "medium":
        out.append("Mode medium: a package is the main solution without apps (ppp pack).")
    if config.get("storage") == "local":     # mode quick keeps no backups (SCHNELLMODUS SM-14)
        out.append("Storage local: commit after each step, never pull or push"
                   + ("." if mode == "quick" else "; ppp checkpoint backs up beside the project."))
    elif config.get("storage") in ("github", "bitbucket"):
        out.append("Storage with a remote: git pull at the start, push after each commit.")
    env = _environment(root, config)
    if env is None:
        out.append("Offline: the user exports and imports by hand, guided by your tenant-step cards. When the user asks "
                   "you to export, import or create in the tenant yourself, offer on a card to connect the project "
                   "(skill package, references/connected.md, \"Setting the connection\").")
    else:
        card = {"never": "ppp only reads there (imports never)", "card": "a card before each import",
                "auto": "a card only on drift and the first import"}[tenant.imports_of(env, config)]
        # probe 28.11. (6b): with "only through ppp commands" alone the agent refused twice and offered no choice
        direct = (f" (pacDirect {config['pacDirect']}: the user's choice{_pac_hint()})" if config.get("pacDirect") == "allow"
                  else "; when the user wants pac directly, offer it: ppp connect --pac-direct allow puts that choice on its "
                       "own card")
        out.append(f"Connected to {env.get('name') or env['alias']} (role {env.get('role') or 'not set'}; {card}): you run "
                   "ppp export and ppp import and show only the cards they ask for; pac against the tenant only through "
                   "ppp commands" + direct + "."
                   + (" Connected for one task only (the user's choice): when it is done, ppp connect --off."
                      if config.get("connectedFor") == "once" else ""))
    language = config.get("fileLanguage") or (settings or {}).get("language")
    if language:
        out.append(f"Files for people in {language}"
                   + (f", handbook and training in {config['handbookLanguage']}"
                      if config.get("handbookLanguage") and config.get("handbookLanguage") != language else "")
                   + "; code, identifiers and template headings in English.")
    modules = [m for m in config.get("modules") or [] if isinstance(m, str)]
    if modules:
        out.append("Modules: " + ", ".join(modules) + (" (skills of the same name)" if len(modules) > 1 else
                                                       " (skill of the same name)")
                   + "; load a module's skill before building in components/<module>/."
                   + (" App changes reach Studio by \"paste code\" from components/power-apps/screens/; you walk a "
                      "running app yourself (skill app-walk); Power Fx notation: skill power-apps."
                      if "power-apps" in modules else ""))
    if isinstance(settings, dict) and settings.get("guidance"):    # from the core rules in 0.28.7 (K24)
        out.append(guidance_line(settings))
    return out


def text(root: Path, config: dict, settings: dict | None = None) -> str:
    found = lines(root, config, settings)
    return (HEAD + "\n" + "".join(f"- {line}\n" for line in found)) if found else ""
