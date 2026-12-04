# Stand: {{TITEL}}

Übergabe für den nächsten Chat zu diesem Deck. Stand {{HEUTE}}, angelegt mit `bippt html neu` (Hülle {{HUELLE}}).

## Zuerst lesen

1. Diese Datei.
2. `DREHBUCH.md`: Auftrag, Kernsatz, Gliederung mit Minuten, Folie für Folie; unten der Baustand.
3. `UEBERARBEITUNG.md`, sobald es Feedbackrunden gibt; die neueste Runde geht den älteren vor.

## Was es gibt

| Datei | Inhalt |
|---|---|
| `{{NAME}}.spec.json` | einzige Quelle für Text, Zahlen und Notizen; je Folie eine Szene |
| `DREHBUCH.md` | Folienbeschreibung: Drehbuch je Folie; Baustand von `bippt html bauen` |
| `index.html` | gebaute Präsentation: eine Datei, Schrift eingebettet, läuft über `file://`; nicht in Git (`.gitignore`) |
| `{{NAME}}_statisch.pptx` | statische PowerPoint zum Verteilen (`bippt html pptx`) |
| `bilder/` | Bilder und Screenshots (ohne Personendaten) |
| `clips/` | fertige Clips in `clips/fertig/` (`.mp4`, Standbild `.jpg`, Kürzungen `.json`), Schnitt in `clips/schnitt.json` |
| `aufnahmen/` | Rohaufnahmen `<ID>_<stichwort>.mp4`, Notizen dazu in `aufnahmen/NOTIZEN.md` |
| `szenen/` | eigene Szenen des Decks (`*.py`, `*.css`), nur wenn kein Baustein der Hülle passt |

## Bauen und prüfen

`bippt` steht für den Aufruf, den `bippt umgebung --gerendert` nennt.

```
bippt html bauen .                 index.html, Baustand in DREHBUCH.md
bippt html pruefen .               _render_html/: Bild je Szene, Kontaktbogen, Skriptfehler, Überlauf
bippt html pptx .                  statische PowerPoint (ohne Notizen; --mit-notizen)
bippt html clips . [IDs]           Aufnahmen schneiden nach clips/schnitt.json
bippt html aufnahmen .             Aufnahme-Drehbuch AUFNAHMEN.md aus den Stationen der Spec
bippt html drehbuch AUFNAHMEN.md   als PDF für die Person, die aufnimmt
```

## Offen

1. Inhalt im Dialog ausarbeiten (Skill bi-inhalt, Weg „gerendert“) und `DREHBUCH.md` abnehmen lassen.
