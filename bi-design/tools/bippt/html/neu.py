"""Neues Deck aus der Hülle und Aufnahme-Drehbuch aus den Stationen der Spec.

bippt html neu <Ordner> [--titel T] [--name N] [--beispiel]
  legt an: <Name>.spec.json (Titel, Agenda, ein Kapitel mit Platzhalterfolie, Schluss, Anhang), DREHBUCH.md
  (Folienbeschreibung, füllt bi-inhalt), STAND.md, .gitignore, leere Ordner bilder/, clips/, aufnahmen/, szenen/.
  --beispiel kopiert stattdessen das erfundene Beispiel-Deck aus skills/bi-ppt/beispiele/gerendert/.
  Danach baut `bippt html bauen <Ordner>` sofort eine lauffähige Präsentation mit Platzhaltern.
bippt html aufnahmen <Ordner>
  schreibt AUFNAHMEN.md (Muster: Stationen auf einen Blick, Technik, Antwortbogen, je Station Zeigt/Ablauf/Gut lesbar/
  Ende/Wenn es anders läuft) aus den Folien mit Szene station; überschreibt nichts.
"""
import datetime as dt
import json
import re
import shutil
from pathlib import Path

from .. import PLUGIN, konfig
from . import HUELLE_VERSION

DECK = Path(__file__).resolve().parent / "huelle" / "deck"
BEISPIEL = PLUGIN / "skills" / "bi-ppt" / "beispiele" / "gerendert"
GITIGNORE = """# erzeugt von bippt html (Hülle von bi-design)
_render*/
# Schriftdateien sind lizenziert: fonts/ (--schrift daneben) und index.html (Schrift eingebettet) bleiben draußen
fonts/
index.html
"""
NOTIZEN = "# Notizen zu den Aufnahmen\n\nJe Station eine Zeile, wenn etwas anders lief als im Aufnahme-Drehbuch.\n"


def _heute():
    return dt.date.today().strftime("%d.%m.%Y")


def _name(ordner, name):
    n = name or Path(ordner).resolve().name
    return re.sub(r"[^\w.-]+", "_", n).strip("_") or "Praesentation"


def _fuellen(text, werte):
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(werte.get(m.group(1), m.group(0))), text)


def geruest(titel, name):
    """Spec als Gerüst: Titel, Agenda, ein Kapitel mit Platzhalterfolie, Schluss, Anhang."""
    vermerk = konfig.laden().get("vertraulichkeit") or "ONLY FOR INTERNAL USE"
    return {
        "format": "gerendert",
        "titel": titel,
        "untertitel": "Platzhalter: Untertitel in einer Zeile",
        "anlass": "Platzhalter: Anlass",
        "vortragender": "",
        "datum": "",
        "vermerk": vermerk,
        "zweck": "Nach dieser Präsentation soll [Publikum] [Handlung]. (bi-inhalt, Schritt Auftrag)",
        "quellen": [],
        "dokument": "DREHBUCH.md",
        "pptx": f"{name}_statisch.pptx",
        "kapitel": [{"name": "Kapitel 1", "minuten": 3}, {"name": "Schluss", "minuten": 1.5}],
        "folien": [
            {"szene": "titel", "titel": titel, "notizen": "Begrüßung, Anlass, worum es heute geht."},
            {"szene": "agenda", "titel": "Agenda", "notizen": "Der Ablauf in Kapiteln, mit Minuten."},
            {"szene": "kapitel", "kapitel": "Kapitel 1", "titel": "Kapitel 1",
             "untertitel": "Platzhalter: worum es in diesem Kapitel geht", "notizen": "Überleitung in das Kapitel."},
            {"szene": "karten", "kapitel": "Kapitel 1", "titel": "Platzhalter: Aussage dieser Folie als ganzer Satz",
             "klick": True, "karten": [
                 {"icon": "lightbulb-radiate", "titel": "Erster Punkt", "text": "Ein Satz, der den Punkt trägt."},
                 {"icon": "flag", "titel": "Zweiter Punkt", "text": "Ein Satz, der den Punkt trägt."},
                 {"icon": "check-circle", "titel": "Dritter Punkt", "text": "Ein Satz, der den Punkt trägt."}],
             "band": {"label": "Daraus folgt:", "text": "Platzhalter für die Kernaussage der Folie."},
             "notizen": "[Klick] erster Punkt … [Klick] zweiter … [Klick] dritter … [Klick] Kernaussage."},
            {"szene": "schluss", "kapitel": "Schluss", "eyebrow": "Zum Schluss", "titel": "Platzhalter: Kernsatz des Vortrags",
             "punkte": ["Platzhalter: erste Bitte oder nächster Schritt", "Platzhalter: zweite Bitte oder nächster Schritt"],
             "notizen": "Kernsatz wiederholen, Bitte nennen, Fragen einladen."},
            {"szene": "folie", "anhang": True, "titel": "Anhang: Quellen",
             "punkte": ["Platzhalter: Quelle 1 (Datei, Datum)", "Platzhalter: Quelle 2 (Datei, Datum)"]},
        ],
    }


def neu(ordner, titel=None, name=None, beispiel=False):
    ziel = Path(ordner).resolve()
    if ziel.exists() and any(ziel.iterdir()):
        raise SystemExit(f"FEHLER: {ziel} ist nicht leer; einen neuen oder leeren Ordner angeben")
    if beispiel:
        shutil.copytree(BEISPIEL, ziel, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "_render*",
                                                                                           "index.html"))
        (ziel / ".gitignore").write_text(GITIGNORE, encoding="utf-8", newline="\n")
        for u in ("bilder", "clips", "aufnahmen"):
            (ziel / u).mkdir(exist_ok=True)
        print(f"NEU: Beispiel-Deck in {ziel}")
        return ziel
    name = _name(ziel, name)
    titel = titel or ziel.name.replace("_", " ")
    ziel.mkdir(parents=True, exist_ok=True)
    werte = {"TITEL": titel, "NAME": name, "HEUTE": _heute(), "HUELLE": HUELLE_VERSION}
    (ziel / f"{name}.spec.json").write_text(json.dumps(geruest(titel, name), indent=2, ensure_ascii=False) + "\n",
                                            encoding="utf-8", newline="\n")
    for datei in ("DREHBUCH.md", "STAND.md"):
        (ziel / datei).write_text(_fuellen((DECK / datei).read_text(encoding="utf-8"), werte), encoding="utf-8", newline="\n")
    (ziel / ".gitignore").write_text(GITIGNORE, encoding="utf-8", newline="\n")
    for u in ("bilder", "clips", "aufnahmen", "szenen"):
        (ziel / u).mkdir(exist_ok=True)
    (ziel / "aufnahmen" / "NOTIZEN.md").write_text(NOTIZEN, encoding="utf-8", newline="\n")
    print(f"NEU: {ziel}\n  {name}.spec.json, DREHBUCH.md, STAND.md, .gitignore, bilder/, clips/, aufnahmen/, szenen/\n"
          f"  weiter: bippt html bauen \"{ziel}\"")
    return ziel


def aufnahmen(ordner):
    """AUFNAHMEN.md aus den Stationen der Spec (überschreibt nichts)."""
    from .bauen import folien, spec_laden
    spec_pfad, spec = spec_laden(ordner)
    ziel = spec_pfad.parent / "AUFNAHMEN.md"
    if ziel.exists():
        raise SystemExit(f"FEHLER: {ziel} gibt es schon; nicht überschrieben")
    fs = folien(spec)
    stationen = [(nr, f) for nr, f in enumerate(fs, 1) if f["szene"] == "station"]
    if not stationen:
        raise SystemExit("FEHLER: keine Folie mit Szene station in der Spec")
    zeilen, bloecke = [], []
    for nr, f in stationen:
        sid = f.get("id") or f"S{nr:02d}"
        sehen = "; ".join(f.get("sehen") or []) or "[offen]"
        zeilen.append(f"| **{sid}** | {f.get('titel', '')} | {sehen} | {f.get('ziel', '[offen]')} |")
        ablauf = "\n".join(f"  {i}. {s}" for i, s in enumerate(f.get("sehen") or ["[offen]"], 1))
        bloecke.append(f"**{sid} · {f.get('titel', '')}**\n- **Zeigt:** [offen]\n- **Ablauf:**\n{ablauf}\n"
                       f"- **Gut lesbar:** [offen]\n- **Ende:** [offen]\n- **Wenn es anders läuft:** [offen]\n")
    werte = {"TITEL": spec.get("titel", ""), "HEUTE": _heute(), "UEBERSICHT": "\n".join(zeilen),
             "STATIONEN": "\n".join(bloecke).rstrip()}
    ziel.write_text(_fuellen((DECK / "AUFNAHMEN.md").read_text(encoding="utf-8"), werte), encoding="utf-8", newline="\n")
    schnitt = spec_pfad.parent / "clips" / "schnitt.json"
    if not schnitt.exists():
        schnitt.parent.mkdir(exist_ok=True)
        eintraege = {"_hinweis": "Je Clip-ID: quelle (Datei in aufnahmen/), ausschnitt [x, y, b, h], von, bis, schneiden, "
                                 "ruhe, standbild – bippt html clips -h"}
        for nr, f in stationen:
            sid = f.get("id") or f"S{nr:02d}"
            eintraege[sid] = {"quelle": f"aufnahmen/{sid}_aufnahme.mp4"}
        schnitt.write_text(json.dumps(eintraege, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"AUFNAHMEN: {ziel} – {len(stationen)} Stationen" + (f"; {schnitt.relative_to(spec_pfad.parent)}" if schnitt.exists() else ""))
    return ziel
