"""Walks through a running canvas app: the walk file, its offline check and the layout findings. Standard library only;
the browser and Word parts run as child processes (tools/child/), because python -I hides packages installed with --user."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .project import ToolError
from .report import Report

ACTIONS = ("click", "type", "wait", "hover", "key", "scroll", "shot", "expect")
EXPECTATIONS = ("equals", "contains", "count", "absent")
TOP_KEYS = {"title", "intro", "url", "viewports", "ready", "mask", "ignore", "markColor", "testData", "out", "steps", "role"}
STEP_KEYS = set(ACTIONS) | set(EXPECTATIONS) | {"value", "nth", "writes", "text", "by", "marks", "crop", "check", "caption",
                                                "within", "scenario", "stop"}
DEFAULT_VIEWPORT = [1366, 800]
MIN_TARGET = 24  # px, WCAG 2.2 target size minimum; layout.md asks for icons of 24-32 px
MIN_CONTRAST = 4.5  # WCAG 2 AA for normal text
WRITING = re.compile(r"\b(SubmitForm\s*\(|\w+\.Run\s*\()")
CHANGING = re.compile(r"\b(?:Patch|RemoveIf|Remove|UpdateIf|Update)\s*\(((?:\s*[\w']+\s*\()*)\s*([\w']+)")
COLLECTION = re.compile(r"\b(?:ClearCollect|Collect)\s*\(\s*([\w']+)")


def load(path: Path) -> dict:
    try:
        walk = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as ex:
        raise ToolError(f"Walk file {path}: {ex}")
    if not isinstance(walk, dict):
        raise ToolError(f"Walk file {path}: expected an object")
    return walk


def name_of(path: Path) -> str:
    return path.name[:-5] if path.name.endswith(".json") else path.name


def out_dir(root: Path, path: Path, walk: dict) -> Path:
    return root / walk["out"] if walk.get("out") else root / "exchange" / "walks" / name_of(path)


def role_name(walk: dict) -> str:
    return str((walk.get("role") or {}).get("name", ""))


def profile_dir(folder: Path, walk: dict) -> Path:
    """Each role keeps its own sign-in in its own browser profile, in ppp's personal folder (agent.PPP_HOME: ~/.ppp or
    the folder the environment variable PPP_HOME names)."""
    slug = re.sub(r"[^a-z0-9]+", "-", role_name(walk).lower()).strip("-")
    return folder / (f"edge-profile-{slug}" if slug else "edge-profile")


def viewports(walk: dict) -> list[list[int]]:
    return walk.get("viewports") or [DEFAULT_VIEWPORT]


def action_of(step: dict) -> str:
    return next((a for a in ACTIONS if a in step), "")


def writes(walk: dict) -> bool:
    return any(s.get("writes") for s in walk.get("steps", []) if isinstance(s, dict))


def mark_parts(mark) -> tuple[str, int, str]:
    """A mark is a control name or {control, nth, label}."""
    if isinstance(mark, str):
        return mark, 0, ""
    return mark.get("control", ""), mark.get("nth", 0), mark.get("label", "")


def _screens_text(root: Path) -> str:
    folder = root / "components" / "power-apps" / "screens"
    if not folder.is_dir():
        return ""
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(folder.glob("*.y*ml")))


def used_controls(walk: dict) -> set[str]:
    ready, identity = walk.get("ready") or {}, ((walk.get("role") or {}).get("identity") or {})
    names = {ready.get("control"), ready.get("refresh"), identity.get("control"), *walk.get("mask", [])}
    for step in walk.get("steps", []):
        names.update(step.get(key) for key in ("click", "type", "wait", "hover", "scroll", "expect", "crop"))
        names.update(mark_parts(mark)[0] for mark in step.get("marks", []))
    return {n for n in names if isinstance(n, str) and n}


def screen_hashes(root: Path, walk: dict) -> dict[str, str]:
    """The screen YAML files that hold the walk's controls, with their SHA-256: a later change of one makes the pictures
    of the walk stale."""
    folder = root / "components" / "power-apps" / "screens"
    names = used_controls(walk)
    out = {}
    for p in sorted(folder.glob("*.y*ml")) if folder.is_dir() else []:
        data = p.read_bytes()
        text = data.decode("utf-8", "replace")
        if any(re.search(rf"^\s*-?\s*{re.escape(n)}:", text, re.M) for n in names):
            out[p.relative_to(root).as_posix()] = hashlib.sha256(data).hexdigest()
    return out


def stale_screens(root: Path, path: Path) -> list[str]:
    """Screens changed since the last complete run of the walk; empty when none changed or the run recorded none."""
    walk = load(path)
    try:
        report = json.loads((out_dir(root, path, walk) / "report.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not report.get("complete"):
        return []
    return [Path(rel).name for rel, digest in (report.get("screens") or {}).items()
            if not (root / rel).is_file() or hashlib.sha256((root / rel).read_bytes()).hexdigest() != digest]


def on_select(screens: str, control: str) -> str:
    """The OnSelect formula of a control in the screen YAML, found by indentation; empty when there is none."""
    lines = screens.splitlines()
    for i, line in enumerate(lines):
        if not re.fullmatch(rf"\s*(- )?{re.escape(control)}:\s*", line):
            continue
        own = len(line) - len(line.lstrip(" -"))
        for j in range(i + 1, len(lines)):
            text = lines[j]
            if text.strip() and len(text) - len(text.lstrip()) <= own and not text.lstrip().startswith("Control"):
                break
            if text.strip().startswith("OnSelect:"):
                prop = len(text) - len(text.lstrip())
                block = [text]
                for rest in lines[j + 1:]:
                    if rest.strip() and len(rest) - len(rest.lstrip()) <= prop:
                        break
                    block.append(rest)
                return "\n".join(block)
    return ""


def control_type(screens: str, control: str) -> str:
    """The Control: line of a control in the screen YAML, such as Classic/DatePicker@2.6.0; empty when there is none."""
    found = re.search(rf"^\s*(- )?{re.escape(control)}:\s*\n\s*Control:\s*(\S+)", screens, re.M)
    return found.group(2) if found else ""


def writes_data(formula: str, screens: str) -> bool:
    """SubmitForm, a flow's .Run, or Patch, Remove, RemoveIf, Update, UpdateIf on anything but a collection the app fills
    with Collect or ClearCollect; a collection lives only in the app (PAPPS-20261102-WIN-02)."""
    collections = set(COLLECTION.findall(screens))
    return bool(WRITING.search(formula)) or any(target not in collections for _, target in CHANGING.findall(formula))


def check(walk: dict, screens: str = "") -> Report:
    """Offline check of a walk file. screens: the text of the screen YAML, to catch wrong names and writing clicks."""
    rep = Report("ppp walk: walk file")
    for key in sorted(set(walk) - TOP_KEYS):
        rep.error(f"unknown key {key}")
    if not walk.get("url"):
        rep.error("url: the play URL of the app, or the path of a click mock-up in the project, is missing")
    ready = walk.get("ready")
    if not (isinstance(ready, dict) and ready.get("control")):
        rep.error("ready: {control, refresh} is missing; a walk starts by waiting for content, a fixed time is unreliable")
    steps = walk.get("steps")
    if not isinstance(steps, list) or not steps:
        rep.error("steps: missing or empty")
        steps = []
    for size in walk.get("viewports", []):
        if not (isinstance(size, list) and len(size) == 2 and all(isinstance(n, int) and n > 0 for n in size)):
            rep.error(f"viewports: {size} is not [width, height]")

    names: list[str] = [str(n) for n in walk.get("mask", [])]
    if "role" in walk:
        role = walk["role"] if isinstance(walk["role"], dict) else {}
        identity = role.get("identity") if isinstance(role.get("identity"), dict) else {}
        if not re.search(r"[A-Za-z0-9]", str(role.get("name", ""))):
            rep.error("role: name is missing")
        if not identity.get("control") or len([k for k in ("equals", "contains") if k in identity]) != 1:
            rep.error("role: identity {control, equals or contains} is missing; it proves the run is in this role's session")
        else:
            names.append(str(identity["control"]))
    if isinstance(ready, dict):
        names += [str(ready[k]) for k in ("control", "refresh") if ready.get(k)]
    ids: set[str] = set()
    for number, step in enumerate(steps, 1):
        where = f"step {number}"
        if not isinstance(step, dict):
            rep.error(f"{where}: expected an object")
            continue
        for key in sorted(set(step) - STEP_KEYS):
            rep.error(f"{where}: unknown key {key}")
        found = [a for a in ACTIONS if a in step]
        if len(found) != 1:
            rep.error(f"{where}: exactly one of {', '.join(ACTIONS)}, found {found or 'none'}")
            continue
        action = found[0]
        if action == "type" and "value" not in step:
            rep.error(f"{where}: type needs a value")
        if action == "type" and "DatePicker" in control_type(screens, str(step["type"])):
            rep.error(f"{where}: {step['type']} is a date picker, which takes no typed date: click it, choose with "
                      "key ArrowLeft/ArrowRight and Enter, then expect the date it shows (PAPPS-20261103-WIN-07)")
        if "stop" in step and (action != "expect" or step["stop"] is not True):
            rep.error(f"{where}: stop can only be true, on an expect")
        if action == "click" and step.get("writes") and "nth" in step:
            guard = steps[number - 2] if number > 1 else {}
            if not (isinstance(guard, dict) and "expect" in guard and guard.get("stop") is True and guard.get("nth") == step["nth"]):
                rep.error(f"{where}: a writing click on row {step['nth']} needs right before it an expect with \"stop\": true "
                          "and the same nth on the row's test mark; a plain expect lets the walk go on (PAPPS-20261105-WIN-03)")
        if action == "expect":
            wanted = [k for k in EXPECTATIONS if k in step]
            if len(wanted) != 1:
                rep.error(f"{where}: expect needs exactly one of {', '.join(EXPECTATIONS)}")
            elif wanted[0] == "count" and not (isinstance(step["count"], int) and step["count"] >= 0):
                rep.error(f"{where}: count must be a whole number")
            elif wanted[0] == "absent" and step["absent"] is not True:
                rep.error(f"{where}: absent can only be true")
        if action == "shot":
            shot = str(step["shot"])
            if not re.fullmatch(r"[A-Za-z0-9_-]+", shot):
                rep.error(f"{where}: shot id {shot!r} may hold letters, digits, _ and - only")
            if shot in ids:
                rep.error(f"{where}: shot id {shot} is used twice")
            ids.add(shot)
            names += [mark_parts(m)[0] for m in step.get("marks", [])]
            if step.get("crop"):
                names.append(str(step["crop"]))
        elif action == "key" and step["key"] in ("Home", "End"):
            rep.warn(f"{where}: key {step['key']} left a classic dropdown unchanged; move with a counted number of "
                     "ArrowUp or ArrowDown, then Enter, then expect the value (PAPPS-20261105-WIN-01)")
        elif action != "key":
            control = str(step[action])
            names.append(control)
            if action == "click" and not step.get("writes") and writes_data(on_select(screens, control), screens):
                rep.error(f"{where}: OnSelect of {control} writes data; mark the step with \"writes\": true")

    if writes(walk):
        data = walk.get("testData") or {}
        mark, cleanup = str(data.get("mark", "")).strip(), str(data.get("cleanup", "")).strip()
        if not mark or not cleanup:
            rep.error("testData: a walk that writes needs {mark, cleanup}: clearly identifiable test data and how it is removed")
        elif not any(mark in str(s.get("value", "")) for s in steps if isinstance(s, dict) and "type" in s):
            rep.error(f"testData: no typed value carries the mark {mark}, so the created data cannot be identified")
    if screens:
        for name in sorted({n for n in names if n}):
            if not re.search(rf"(^|\s){re.escape(name)}:", screens, re.M):
                rep.warn(f"control {name} is not in components/power-apps/screens/")
    if not rep.lines:
        rep.ok(f"{len(steps)} steps, {len(ids)} pictures")
    return rep


def is_local(url: str) -> bool:
    return not re.match(r"[a-z]+:", url)


def check_file(root: Path, path: Path) -> Report:
    walk = load(path)
    rep = check(walk, _screens_text(root))
    url = str(walk.get("url", ""))
    if url and is_local(url) and not (root / url.split("#")[0].split("?")[0]).is_file():
        rep.error(f"url: {url} is neither a web address nor a file in the project")
    return rep


def resolved_url(root: Path, url: str) -> str:
    """A click mock-up is named by its path in the project, so that the walk works on every computer."""
    if not is_local(url):
        return url
    file, sep, rest = url.partition("?") if "?" in url else url.partition("#")
    return (root / file).resolve().as_uri() + sep + rest


def slower(now: list[dict], before: list[dict]) -> list[str]:
    """Timings that clearly got worse against the last run: at least half as long again and three seconds more. With
    one second, arrow keys that took 1.2 to 3.2 s instead of 0.1 s warned in nearly every run, and the agent filtered
    all warnings out (2026-12-01)."""
    known = {(t["viewport"], t["what"]): t["seconds"] for t in before}
    out = []
    for t in now:
        last = known.get((t["viewport"], t["what"]))
        if last is not None and t["seconds"] > last * 1.5 and t["seconds"] - last > 3:
            out.append(f"{t['viewport']} {t['what']}: {t['seconds']:.1f} s, last run {last:.1f} s")
    return out


def expectation(step: dict, values: list[str]) -> tuple[bool, str]:
    """Compare the shown texts of all visible instances of a control with a step's expectation; (met, what was found).
    Without nth any instance may match, so a value in some gallery row counts."""
    shown = [" ".join(v.split()) for v in values]
    found = f"found {shown[:3]!r}" + (f" and {len(shown) - 3} more" if len(shown) > 3 else "")
    if "count" in step:
        return len(shown) == step["count"], f"found {len(shown)}"
    if "absent" in step:
        return not shown, found
    if "nth" in step:
        shown = shown[step["nth"]:step["nth"] + 1]
    if "equals" in step:
        want = " ".join(str(step["equals"]).split())
        return want in shown, found
    want = " ".join(str(step["contains"]).split())
    return any(want in v for v in shown), found


def contrast(foreground: list[float], background: list[float]) -> float:
    """Contrast ratio after WCAG 2 of two RGB colours, 1 to 21."""
    def luminance(rgb):
        linear = [c / 12.92 if c <= 10.31 else ((c / 255 + 0.055) / 1.055) ** 2.4 * 255 for c in rgb[:3]]
        return (0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]) / 255
    light, dark = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def layout_findings(controls: list[dict], viewport: list[int], ignore: list[str] | tuple = ()) -> list[str]:
    """Findings from the measured controls of one state. Each control: name, x, y, w, h, id, parent (id or None), px, py,
    pw, ph (box of the parent), scroller, transparent, truncated, text, broken, interactive, labelled, fg, bg, lines (of a clickable
    control's label), cut (the parent that cuts its painted border, with the sides), split (a word broken over two lines). Rows of a gallery repeat, so equal
    messages count once. The result is a hint for the look at the picture, not a verdict."""
    width, height = viewport
    seen = [c for c in controls if c["w"] > 0 and c["h"] > 0 and c["name"] not in ignore]
    out: list[str] = []

    def add(message: str) -> None:
        if message not in out:
            out.append(message)

    for c in seen:
        name = c["name"]
        if not c.get("scroller"):
            if c["x"] < -1 or c["y"] < -1 or c["x"] + c["w"] > width + 1 or c["y"] + c["h"] > height + 1:
                add(f"L1 {name}: reaches outside the window ({width}x{height})")
            if c.get("parent") is not None and (
                    c["x"] < c["px"] - 1 or c["y"] < c["py"] - 1 or c["x"] + c["w"] > c["px"] + c["pw"] + 1
                    or c["y"] + c["h"] > c["py"] + c["ph"] + 1):
                add(f"L2 {name}: reaches outside its parent {c.get('parentName', '')}".rstrip())
        if c.get("truncated"):
            add(f"L3 {name}: text is cut off: {c.get('text', '')!r}")
        if c.get("broken"):
            add(f"L5 {name}: image does not load")
        if c.get("lines", 0) > 1:
            add(f"L6 {name}: label on {c['lines']} lines: {c.get('text', '')!r}")
        if c.get("cut"):
            add(f"L7 {name}: border cut by {c['cut']}")
        if c.get("split"):
            add(f"L8 {name}: word broken over two lines: {c['split']!r}")
        if c.get("interactive"):
            if not c.get("labelled"):
                add(f"A1 {name}: can be clicked but has no text or AccessibleLabel")
            if c["w"] < MIN_TARGET or c["h"] < MIN_TARGET:
                add(f"A2 {name}: click area {round(c['w'])}x{round(c['h'])} px, smaller than {MIN_TARGET} px")
        if c.get("fg") and c.get("bg") and c.get("text"):
            ratio = contrast(c["fg"], c["bg"])
            if ratio < MIN_CONTRAST:
                add(f"A3 {name}: text contrast {ratio:.1f}:1, below {MIN_CONTRAST}:1")

    families: dict = {}
    for c in seen:
        if c.get("parent") is not None and not c.get("transparent"):
            families.setdefault(c["parent"], []).append(c)
    for family in families.values():
        for i, a in enumerate(family):
            for b in family[i + 1:]:
                overlap_w = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
                overlap_h = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
                if overlap_w > 1 and overlap_h > 1:
                    first, second = sorted((a["name"], b["name"]))
                    add(f"L4 {first} and {second}: overlap by {round(overlap_w)}x{round(overlap_h)} px")
    return sorted(out)


def summarize_findings(shots: list[dict]) -> list[str]:
    """Each finding once, at its first picture, with the number of further pictures that show it; a run of a hundred
    pictures had repeated the same findings 2528 times."""
    first: dict[str, str] = {}
    count: dict[str, int] = {}
    for shot in shots:
        for finding in shot.get("findings", []):
            first.setdefault(finding, f"{shot['viewport']} {shot['id']}")
            count[finding] = count.get(finding, 0) + 1
    return [f"{first[f]}: {f}" + (f" (and {count[f] - 1} more pictures)" if count[f] > 1 else "") for f in first]
