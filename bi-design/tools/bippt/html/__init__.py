"""Hülle für gerenderte Präsentationen (`bippt html …`): eine Bühne mit Szenen statt Folien, als eine `index.html`.

Die Hülle liegt einmal im Plugin; ein Deck-Ordner enthält nur Inhalt (Spec, Bilder, Clips, Aufnahmen, Drehbuch, optional
eigene Szenen in `szenen/`). Neu bauen nimmt immer die aktuelle Hülle; `index.html` vermerkt ihre Version
(`<meta name="bippt-huelle">`).

Aufbau
  bausteine.py   Helfer für Szenen und die Registrierung (`@szene`); eigene Szenen importieren von hier
  szenen.py      Standardszenen: titel, agenda, kapitel, karten, text_bild, zahlen, zoom, station, schluss, folie
  bauen.py       Spec → index.html (Bühne, Kopf- und Fußzeile, Bedienung, Schrift und Logo aus asset_root, Tokens)
  pruefen.py     Sichtprüfung mit Playwright und Edge/Chrome: Bilder je Szene, Kontaktbögen, Skriptfehler, Überlauf
  pptx.py        statische PowerPoint aus der HTML-Fassung (Bild je Szene, unsichtbarer Text, Videos)
  clips.py       Aufnahmen schneiden (ffmpeg): Ausschnitt 16:9, Wartezeiten gekürzt, Standbild; Platzhalter-Clips
  drehbuch.py    Markdown (Drehbuch, Aufnahmen) → PDF
  neu.py         neues Deck aus der Hülle, Aufnahme-Drehbuch aus den Stationen der Spec
  werkzeuge.py   Browser, ffmpeg und Playwright finden (bippt umgebung --gerendert)
  cli.py         Befehle `bippt html …`
  huelle/        stil.css, ablauf.js, seite.html; deck/ mit den Vorlagen für `bippt html neu`
"""

HUELLE_VERSION = "1.0.1"
