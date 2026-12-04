"""ppp transcript: a Teams meeting transcript (.vtt, .docx, .txt) as numbered lines with roles instead of names
(TRANSKRIPT TR-2).

Teams gives a transcript as WebVTT (cues, often with an id "GUID/NN-0", speakers in <v Name>…</v>; older files have no
<v>) or as Word (a head with title, date and duration, then blocks "Name  m:ss" with the text below; an older form has
a time line "0:0:0.0 --> 0:0:1.250", then the speaker, then the text). Only the standard library.

The speakers are replaced through speakers.md beside the transcript ("Name = Role"); an unknown speaker becomes
"Person <n>" and is added there. People only mentioned are entered there by the user. In the text a name is replaced
as written in full, as "First Last" and "Last, First", after a title (Herr, Frau, Dr. …) and as a first name that only
one person of the list has; a first name of several becomes "[Name]". A surname alone stays: many are nouns
(audit 04.12.: "der Koch"). Consecutive speech of one role becomes one line "L<n> [h:mm:ss] Role: text" of at most
LINE_LIMIT characters; the lines are cut into parts of at most --part-size bytes, as the read tool of VS Code cuts files
at 20 KB. Each part names its last line, so the main chat can check what a subagent says it read.
"""
from __future__ import annotations

import hashlib
import html
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from . import VERSION
from .project import ToolError

PART_SIZE = 18_000
LINE_LIMIT = 1_000  # characters per line, so a line given as evidence stays short
SPEAKERS = "speakers.md"
SPEAKERS_HEAD = (
    "# Speakers of the transcripts in this folder\n\n"
    "Names of people: this file stays outside git. One line per person: the name as in the transcript, an equals\n"
    "sign, a role (for example Process owner, Key user, IT). People who are only mentioned belong here too, so their\n"
    "names are replaced in the text as well. ppp transcript replaces the names by the roles; run it again after a\n"
    "change.\n\n")
GITIGNORE = ("# meeting transcripts name people: only the findings go into git (TRANSKRIPT TR-7)\n"
             "inputs/transcripts/*\n!inputs/transcripts/*.findings.md\n")

_TIME = r"(?:(\d+):)?(\d{1,2}):(\d{1,2})(?:[.,](\d{1,3}))?"
CUE = re.compile(rf"^\s*{_TIME}\s*-->\s*{_TIME}")
VOICE = re.compile(r"<v(?:\.[^\s>]*)?\s+([^>]*)>(.*?)(?=<v[\s.]|$)", re.S)
TAG = re.compile(r"</?[^>]+>")
STAMP = re.compile(r"^(?P<name>\S.*?)\s+(?P<t>\d{1,2}:\d{2}(?::\d{2})?)\s*$")
CONTROL = re.compile(r"(started|stopped) transcription|transcription (started|stopped)|"
                     r"Transkription (gestartet|beendet|angehalten)|hat die Transkription", re.I)
DURATION = re.compile(r"^\s*(?:(\d+)\s*h\s*)?(?:(\d+)\s*m(?:in)?\s*)?(?:(\d+)\s*s)?\s*$")
DATE = re.compile(r"\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}-\d{2}-\d{2}|[A-Z][a-z]+ \d{1,2}, \d{4}|"
                  r"\d{1,2}\. [A-ZÄÖÜ][a-zäöü]+ \d{4}")
TITLES = r"(?:Herr|Frau|Hr\.|Fr\.|Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Prof\.?)"
PARTICLES = {"von", "van", "de", "der", "den", "du", "la", "le", "da", "di", "zu", "zur", "vom", "y", "al", "bin", "ter"}
SPEAKER_LINE = re.compile(r"^\s*([^#>\s][^=]*?)\s*=\s*(.*?)\s*$")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


@dataclass
class Speech:
    start: float | None
    speaker: str
    text: str


def _seconds(groups) -> float:
    h, m, s, ms = groups
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + (int(ms.ljust(3, "0")) / 1000 if ms else 0)


def _clock(seconds: float | None) -> str:
    if seconds is None:
        return ""
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAG.sub("", text))).strip()


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def read_vtt(text: str) -> list[Speech]:
    out: list[Speech] = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").replace("\r", "\n")):
        lines = block.split("\n")
        at = next((i for i, line in enumerate(lines) if CUE.match(line)), None)
        if at is None:
            continue
        start = _seconds(CUE.match(lines[at]).groups()[:4])
        body = " ".join(lines[at + 1:])
        voices = [(m.group(1).strip(), _clean(m.group(2))) for m in VOICE.finditer(body)]
        for speaker, said in voices or [("", _clean(body))]:
            if said:
                out.append(Speech(start, speaker, said))
    return out


def _docx_paragraphs(path: Path) -> list[str]:
    try:
        with zipfile.ZipFile(path) as z:
            root = ElementTree.fromstring(z.read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as e:
        raise ToolError(f"not a readable Word document: {path.name} ({e})") from None
    out = []
    for p in root.iter(W + "p"):
        parts = []
        for node in p.iter():
            if node.tag == W + "t":
                parts.append(node.text or "")
            elif node.tag == W + "tab":
                parts.append("\t")
            elif node.tag in (W + "br", W + "cr"):
                parts.append("\n")
        out.extend("".join(parts).split("\n"))
    return out


def _looks_like_name(name: str) -> bool:
    """A speaker of the Word layout: short, no sentence marks, every word capitalised, a digit, a bracket or a particle
    (a room device "Raum B110-R2.05" passes, "Treffen am Freitag um" does not)."""
    if re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", name):  # a guest who joined with a mail address
        return True
    if len(name) > 60 or len(name.split()) > 6 or name[0].isdigit() or re.search(r"[?!:;]|\.$", name):
        return False
    return all(w[0].isupper() or w[0].isdigit() or w[0] in "(/&-" or w.lower() in PARTICLES for w in name.split())


def _stamp(line: str) -> tuple[str, float] | None:
    m = STAMP.match(line)
    if not m or not _looks_like_name(m.group("name").strip()):
        return None
    t = [int(x) for x in m.group("t").split(":")]
    return m.group("name").strip(), float(t[0] * 60 + t[1]) if len(t) == 2 else float(t[0] * 3600 + t[1] * 60 + t[2])


def _speaker_rows(lines: list[str]) -> dict[int, tuple[str, float]]:
    """Rows of the Word layout that open a block. A candidate counts when its time is not before the last block and
    either its name opens other blocks too or no later such name lies before it in time: a line ending on a time of day
    would jump ahead of the blocks that follow, and a single wrong line must not push out a real speaker (audit 04.12.)."""
    found = [(i, s) for i, line in enumerate(lines) if (s := _stamp(line))]
    names: dict[str, int] = {}
    for _, (name, _) in found:
        names[name] = names.get(name, 0) + 1
    later = [float("inf")] * (len(found) + 1)
    for k in range(len(found) - 1, -1, -1):
        later[k] = min(later[k + 1], found[k][1][1]) if names[found[k][1][0]] > 1 else later[k + 1]
    rows, last = {}, None
    for k, (i, (name, t)) in enumerate(found):
        if last is not None and t < last:
            continue
        if names[name] > 1 or t <= later[k + 1]:
            rows[i] = (name, t)
            last = t
    return rows


def read_paragraphs(paragraphs: list[str]) -> tuple[list[Speech], dict]:
    """Word or plain text: the head before the first block, then blocks in the new or the old layout."""
    lines = [p.strip() for p in paragraphs if p.strip() and not CONTROL.search(p)]
    rows = _speaker_rows(lines)
    head: list[str] = []
    out: list[Speech] = []
    current: Speech | None = None
    pending: float | None = None
    expect_speaker = False
    for i, line in enumerate(lines):
        arrow = CUE.match(line)
        if arrow:
            pending, expect_speaker, current = _seconds(arrow.groups()[:4]), True, None
        elif expect_speaker:
            current, expect_speaker = Speech(pending, line, ""), False
            out.append(current)
        elif i in rows:
            current = Speech(rows[i][1], rows[i][0], "")
            out.append(current)
        elif current is not None:
            current.text = f"{current.text} {line}".strip()
        else:
            head.append(line)
    speeches = [s for s in out if s.text]
    info: dict = {}
    if not speeches:  # plain text without blocks: every paragraph is speech of nobody known
        return [Speech(None, "", _clean(h)) for h in head if _clean(h)], info
    for h in head:
        d = DURATION.match(h)
        if d and any(d.groups()):
            info["duration"] = h
        elif DATE.search(h) and "date" not in info:
            info["date"] = h
        elif "title" not in info:
            info["title"] = h
    return speeches, info


def _parts(name: str) -> tuple[str, str, str]:
    """The name without additions in brackets, appended initials and titles; its first name and surname."""
    base = re.sub(r"\(.*?\)", "", name).strip()
    base = re.sub(r"\s+[A-Z]{2,4}$", "", base).strip()
    base = re.sub(rf"^(?:{TITLES}\s+)+", "", base).strip()
    if "," in base:
        last, first = [x.strip() for x in base.split(",", 1)]
    else:
        words = base.split()
        first, last = (words[0], words[-1]) if len(words) > 1 else ("", "")
    first = first.split()[0] if first else ""
    return base, ("" if "." in first or len(first) < 2 else first), ("" if "." in last or len(last) < 2 else last)


def replacements(roles: dict[str, str]) -> list[tuple[re.Pattern, str]]:
    """(pattern, role) for every name of the list, longest first; see the module text for the forms."""
    firsts: dict[str, int] = {}
    split = {n: _parts(n) for n in roles}
    for _, first, _ in split.values():
        if first:
            firsts[first] = firsts.get(first, 0) + 1
    found: list[tuple[str, str]] = []
    for name, role in roles.items():
        base, first, last = split[name]
        whole = {name, base} | ({f"{first} {last}", f"{last}, {first}"} if first and last else set())
        found += [(rf"(?<!\w){re.escape(w)}(?!\w)", role) for w in whole if w]
        if last:
            found.append((rf"(?<!\w){TITLES}\s+{re.escape(last)}(?!\w)", role))
        if first:
            found.append((rf"(?<!\w){re.escape(first)}(?!\w)", role if firsts[first] == 1 else "[Name]"))
    found.sort(key=lambda x: len(x[0]), reverse=True)
    return [(re.compile(p), r) for p, r in found]


def _names_in(stem: str, roles: dict[str, str]) -> bool:
    """Whether a file name holds a name of the list, in any case, with - _ . as spaces."""
    words = re.sub(r"[-_.\s]+", " ", stem).lower().split()
    flat = " " + " ".join(words) + " "
    for name in roles:
        base, first, last = _parts(name)
        plain = " ".join(re.sub(r"[,\s]+", " ", base).lower().split())
        if (plain and f" {plain} " in flat) or (first and last and first.lower() in words and last.lower() in words):
            return True
    return False


def _replace(text: str, subs: list[tuple[re.Pattern, str]]) -> str:
    for pattern, role in subs:
        text = pattern.sub(role.replace("\\", "\\\\"), text)
    return text


def load_speakers(path: Path) -> dict[str, str]:
    """name -> role; a name with an empty role is known but has none yet."""
    if not path.is_file():
        return {}
    roles = {}
    for line in _decode(path.read_bytes()).splitlines():
        m = SPEAKER_LINE.match(line)
        if m and ":" not in m.group(1) and not m.group(1).endswith(".") and len(m.group(1).split()) <= 8:
            roles[m.group(1)] = m.group(2)  # a sentence of an older head of this file is no name (audit 04.12.)
    return roles


def _add_speakers(path: Path, new: dict[str, str]) -> None:
    text = _decode(path.read_bytes()) if path.is_file() else SPEAKERS_HEAD
    if text and not text.endswith("\n"):
        text += "\n"
    text += "".join(f"{name} = {role}\n" for name, role in new.items())
    path.write_bytes(text.encode("utf-8"))


def _read(path: Path) -> tuple[list[Speech], dict, str]:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        speeches, info = read_paragraphs(_docx_paragraphs(path))
        return speeches, info, "docx"
    if suffix not in (".vtt", ".txt"):
        raise ToolError(f"{path.name}: ppp transcript reads .vtt, .docx and .txt")
    text = _decode(path.read_bytes())
    if text.lstrip().startswith("WEBVTT") or suffix == ".vtt":
        return read_vtt(text), {}, "vtt"
    speeches, info = read_paragraphs(text.splitlines())
    return speeches, info, "txt"


def _chunks(text: str) -> list[str]:
    """Text of at most LINE_LIMIT characters per piece, cut after sentences, else between words."""
    if len(text) <= LINE_LIMIT:
        return [text]
    out, cur = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        while len(sentence) > LINE_LIMIT:
            cut = sentence.rfind(" ", 0, LINE_LIMIT)
            cut = cut if cut > 0 else LINE_LIMIT
            if cur:
                out.append(cur)
                cur = ""
            out.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if cur and len(cur) + 1 + len(sentence) > LINE_LIMIT:
            out.append(cur)
            cur = ""
        cur = f"{cur} {sentence}".strip()
    if cur:
        out.append(cur)
    return out


def _lines(speeches: list[Speech], roles: dict[str, str], subs) -> list[tuple[float | None, str, str]]:
    merged: list[list] = []
    for s in speeches:
        role = roles.get(s.speaker, "") if s.speaker else ""
        for piece in _chunks(_replace(s.text, subs)):
            if merged and merged[-1][1] == role and len(merged[-1][2]) + 1 + len(piece) <= LINE_LIMIT:
                merged[-1][2] += " " + piece
            else:
                merged.append([s.start, role, piece])
    return [(a, b, c) for a, b, c in merged]


def outputs(folder: Path, stem: str) -> list[Path]:
    """The prepared files of a transcript: <stem>.prepared.md or <stem>.prepared-NN.md."""
    pattern = re.compile(re.escape(stem) + r"\.prepared(?:-\d+)?\.md")
    return sorted(p for p in folder.iterdir() if pattern.fullmatch(p.name)) if folder.is_dir() else []


def prepare(path: Path, speakers: Path | None = None, part_size: int = PART_SIZE, out: Path | None = None) -> list[str]:
    path = Path(path)
    if not path.is_file():
        raise ToolError(f"file not found: {path}")
    speeches, info, kind = _read(path)
    if not speeches:
        raise ToolError(f"{path.name}: no speech found (an empty transcript, or a layout ppp does not know yet)")
    speakers = Path(speakers) if speakers else path.parent / SPEAKERS
    listed = load_speakers(speakers)
    numbers = [int(m.group(1)) for r in listed.values() if (m := re.fullmatch(r"Person (\d+)", r))]
    nxt = max(numbers, default=0) + 1
    new: dict[str, str] = {}
    for s in speeches:
        if s.speaker and s.speaker not in listed and s.speaker not in new:
            new[s.speaker] = f"Person {nxt}"
            nxt += 1
    if new:
        _add_speakers(speakers, new)
    roles = {**listed, **new}
    for name in [n for n, r in roles.items() if not r]:  # listed without a role: a number for this run only
        roles[name] = f"Person {nxt}"
        nxt += 1
    subs = replacements(roles)
    lines = _lines(speeches, roles, subs)
    numbered = [f"L{i} " + (f"[{_clock(t)}] " if t is not None else "") + (f"{r}: " if r else "") + text
                for i, (t, r, text) in enumerate(lines, 1)]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    ends = [t for t, _, _ in lines if t is not None]
    duration = info.get("duration") or (f"about {_clock(max(ends))} (last speech)" if ends else "unknown")
    count: dict[str, int] = {}
    for _, r, _ in lines:
        count[r or "(no speaker)"] = count.get(r or "(no speaker)", 0) + 1
    head = [f"- Source: {path.name}, sha256 {digest}, ppp {VERSION}"]
    head += [f"- {k.capitalize()}: {_replace(info[k], subs)}" for k in ("title", "date") if k in info]
    head += [f"- Duration: {duration}",
             "- Roles (lines): " + ", ".join(f"{r} ({n})" for r, n in count.items())]
    parts: list[list[int]] = [[]]
    budget = part_size - 700 - sum(len(h.encode("utf-8")) + 1 for h in head)
    used = 0
    for i, line in enumerate(numbered):
        size = len(line.encode("utf-8")) + 1
        if parts[-1] and used + size > budget:
            parts.append([])
            used = 0
        parts[-1].append(i)
        used += size
    folder = Path(out) if out else path.parent
    folder.mkdir(parents=True, exist_ok=True)
    stem = path.stem
    for old in outputs(folder, stem):
        old.unlink()
    written = []
    for k, part in enumerate(parts, 1):
        name = f"{stem}.prepared.md" if len(parts) == 1 else f"{stem}.prepared-{k:02d}.md"
        first, last = part[0] + 1, part[-1] + 1
        t, r, _ = lines[part[-1]]
        end = f"L{last}" + (f" [{_clock(t)}]" if t is not None else "") + (f" {r}" if r else "")
        text = "\n".join([f"# Transcript {stem}, prepared"] + head
                         + [f"- Part {k} of {len(parts)}: L{first}-L{last} of L{len(numbered)}; last line {end}", ""]
                         + [numbered[i] for i in part]) + "\n"
        (folder / name).write_bytes(text.encode("utf-8"))
        written.append(f"{name} (L{first}-L{last}, last line {end})")
    out_lines = [f"Prepared {path.name} ({kind}): {len(speeches)} pieces of speech into {len(numbered)} lines, "
                 f"{len(parts)} part{'s' if len(parts) > 1 else ''} of at most {part_size // 1000} KB in {folder}:",
                 *[f"  {w}" for w in written],
                 f"Duration {duration}; sha256 {digest}; roles: " + ", ".join(count)]
    if new:
        out_lines.append(f"{speakers.name}: {len(new)} new speaker{'s' if len(new) > 1 else ''} as "
                         + ", ".join(new.values()) + f"; the user gives each a role in {speakers}, adds people who "
                         "are only mentioned, and runs this again (names stay outside git)")
    if not any(s.speaker for s in speeches):
        out_lines.append("No speaker names in the file (an older export or a room device): the lines carry no role")
    if _names_in(stem, roles):
        out_lines.append(f"WARN the file name {path.name} names a person, and it travels into the findings and specs: "
                         "rename the file, e.g. <yyyy-mm-dd>-<topic>" + path.suffix + ", and run again")
    out_lines.append(f"Next: findings into {stem}.findings.md beside it (skill clarify, references/transcripts.md)")
    return out_lines
