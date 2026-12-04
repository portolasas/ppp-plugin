# Gerendert – Präsentation als HTML mit Szenen, Klickschritten, Zoom und Clips

Zweiter Weg neben dem klassischen (PowerPoint aus Spec und BI-Master). Ergebnis ist **eine `index.html`**, die offline
über `file://` in Edge oder Chrome läuft, dazu auf Wunsch eine **statische PowerPoint** zum Verteilen. Die Gestaltung
kommt aus einer festen **Hülle** im Plugin; ein Deck liefert nur Inhalt.

## 1. Wahl am Anfang

Bei jeder neuen Präsentation (Skill bi-ppt §1 und Skill bi-inhalt, Schritt 0) als Karte fragen, Empfehlung zuerst:

> **Wie soll die Präsentation entstehen?**
> - **Klassisch (Empfehlung für Status-Updates, Steering Committee, Projektteam):** PowerPoint im BI-Master aus Spec
>   und Generator; eine Datei, die jeder in PowerPoint weiterbearbeiten kann. Aufwand gering: eine Rückfragerunde,
>   1 bis 3 Baurunden, wenige Tokens. Braucht nur Python mit python-pptx.
> - **Gerendert (Empfehlung für Vorträge vor Leitungsgremien und Schulungen mit Clips):** HTML-Präsentation mit Szenen,
>   Klickschritten, Zoom und Vollbild-Clips, dazu eine statische PowerPoint zum Verteilen. Aufwand deutlich höher:
>   ausführlicher Dialog mit Drehbuch je Folie, mehrere Bau- und Sichtrunden, ein Vielfaches an Tokens und Zeit, für Clips
>   Aufnahmen und Schnitt. Braucht zusätzlich Playwright mit Edge oder Chrome und für Clips ffmpeg. Änderungen später
>   nur über Spec und Neubau, nicht in PowerPoint.

Empfehlung nach Anlass: Status, Entscheidungsvorlage, Gremium mit Tischvorlage → Klassisch (Standard). Vortrag mit
Geschichte, Leitungsrunde, Schulung oder Einführung mit Vorführung → Gerendert. Ohne klare Antwort: Klassisch.

## 2. Hülle und Deck

Die Hülle liegt einmal im Plugin und trägt eine eigene Version (`HUELLE_VERSION`, Hilfe-Overlay und
`<meta name="bippt-huelle">` in `index.html`). Neu bauen nimmt immer die aktuelle Hülle; ein Deck kopiert nichts davon.

```
<plugin>/tools/bippt/html/            Hülle (Version in __init__.py)
  bausteine.py   Registrierung @szene und Helfer (t, S, ul, fazit, titel, bild, icon, medien, zoom, platzhalter …)
  szenen.py      Standardszenen (Bausteine, Tabelle in §5)
  bauen.py       Spec → index.html; Tasten des Hilfe-Overlays (TASTEN); Baustand in der Folienbeschreibung
  pruefen.py     Sichtprüfung im Browser · pptx.py statische PowerPoint · clips.py Schnitt und Platzhalter-Clips
  drehbuch.py    Markdown → PDF · neu.py Gerüst und Aufnahme-Drehbuch · werkzeuge.py Browser, ffmpeg · cli.py Befehle
  huelle/        seite.html (Rahmen), stil.css (Gestaltung), ablauf.js (Bedienung); deck/ Vorlagen für neu

<Deck>/                               nur Inhalt
  <Name>.spec.json   einzige Quelle für Text, Zahlen, Notizen; je Folie eine Szene
  DREHBUCH.md        Folienbeschreibung: Auftrag, Kernsatz, Gliederung mit Minuten, Folie für Folie; Baustand
  STAND.md           Übergabe für den nächsten Chat
  AUFNAHMEN.md       Aufnahme-Drehbuch (nur mit Clips; bippt html aufnahmen)
  UEBERARBEITUNG.md  Feedbackrunden (sobald es welche gibt)
  bilder/            Bilder und Screenshots (ohne Personendaten)
  clips/             schnitt.json; fertig/<ID>.mp4, .jpg (Standbild), .json (Dauer, Kürzungen)
  aufnahmen/         Rohaufnahmen <ID>_<stichwort>.mp4, NOTIZEN.md
  szenen/            eigene Szenen (*.py, *.css), nur wenn kein Baustein passt
  .gitignore         index.html, fonts/, _render*/ (gebaut, Schrift eingebettet)
  index.html, <Name>_statisch.pptx, _render_html/   erzeugt
```

## 3. Ablauf

1. **Umgebung:** `bippt umgebung --gerendert` → `ERGEBNIS: OK`. Fehlt Playwright: Karte, nach Zustimmung
   `bippt einrichten --gerendert` (pip `--user`: playwright, imageio-ffmpeg). Edge oder Chrome muss installiert sein;
   Playwright lädt keinen eigenen Browser (`playwright install` ist nicht nötig).
2. **Anlegen:** `bippt html neu <Ordner> --titel "…" [--name N]`. Das Gerüst (Titel, Agenda, ein Kapitel mit
   Platzhalterfolie, Schluss, Anhang) baut sofort: `bippt html bauen <Ordner>`.
3. **Inhalt:** Skill bi-inhalt, Weg gerendert ([../../bi-inhalt/reference/gerendert.md](../../bi-inhalt/reference/gerendert.md)).
   Ergebnis: `DREHBUCH.md` und Spec, vom Nutzer abgenommen. Erst dann bauen.
4. **Bauen:** `bippt html bauen <Ordner>` → `GEBAUT`, `BESCHRIEBEN DREHBUCH.md`, `WARNUNG …`, `ERGEBNIS`. Jede Warnung
   in der Spec beheben (fehlende Notizen, unbekannte Felder, mehr als 6 Klickschritte, Bild oder Icon fehlt).
5. **Sehen:** `bippt html pruefen <Ordner> [--anhang] [--alle-schritte 4,7]` → Kontaktbogen
   `_render_html/kontaktbogen.png` ansehen, Befunde beheben, höchstens 3 Runden. Klickschritte einer Szene einzeln mit
   `--alle-schritte`.
6. **Clips** (nur mit Stationen): `bippt html aufnahmen <Ordner>` legt `AUFNAHMEN.md` und `clips/schnitt.json` an; bis
   zur Aufnahme `bippt html clips <Ordner> --platzhalter`. Nach der Aufnahme Schnitt in `clips/schnitt.json`, dann
   `bippt html clips <Ordner>`; als PDF für die aufnehmende Person `bippt html drehbuch <Ordner>/AUFNAHMEN.md`.
7. **Verteilen:** `bippt html pptx <Ordner>` (ohne Notizen; `--mit-notizen`, `--mit-anhang`, `--ohne-videos`).
8. **Probelauf** nach §10 und Git nach §9.
9. **Abschluss:** Pfade (`index.html`, Spec, `DREHBUCH.md`, statische PowerPoint, Kontaktbogen), Szenenliste (Vortrag
   und Anhang), Prüfergebnis, offene Punkte, Commit; `STAND.md` auf den neuen Stand bringen.

**Bestehendes gerendertes Deck ändern:** zuerst `STAND.md`, dann `DREHBUCH.md` mit dem Baustand (er ersetzt das Lesen
der `index.html`), bei Feedback `UEBERARBEITUNG.md`. Nur die betroffenen Folien in der Spec ändern, neu bauen,
`bippt html pruefen <Ordner> --szenen 3,7` für genau diese Szenen.

## 4. Spec

Kopf: `format: "gerendert"`, `titel`, `untertitel`, `anlass`, `vortragender`, `datum`, `vermerk` (Standard aus
`bippt konfig`, sonst „ONLY FOR INTERNAL USE“), `kopf` (Zeile oben links, Standard `titel`), `zweck`, `quellen`,
`kapitel: [{name, minuten, titel?}]`, `dokument` (Standard DREHBUCH.md), `pptx` (Name der statischen PowerPoint),
`schrift` (`einbetten` Standard, `daneben`, `lokal`), `zusatz` (weitere Specs, deren Folien angehängt werden).

Folie: `szene` plus deren Felder (§5). Für jede Folie: `titel`, `notizen` (Tonspur, `[Klick]` markiert die Schritte),
`kapitel` (gilt bis zum nächsten), `anhang: true` (nur über O erreichbar), `pptx` (Zustände für die PowerPoint:
`[1, "ende"]` oder `false`), `id`, `quelle`. `ab_hier_anhang: true` legt diese und alle folgenden Folien in den
Anhang. Ältere Specs mit einem Block `html: {szene: …}` je Folie gehen weiter; `typ: kapitel` wird Szene kapitel.

Texte: `**fett**`, `==hervorgehoben==` (Akzentgrün als Fläche hinter dunkelgrünem Text), `` `Code` ``, `\n` Umbruch.

## 5. Bausteine

`bippt html szenen [<Deck>]` listet alle mit Feldern (eigene Szenen des Decks mit `[Deck]`).

| Szene | Ton | Inhalt | Wichtige Felder | Klicks |
|---|---|---|---|---|
| `titel` | dunkel | Logo, Anlass, Titel, Untertitel, Vortragender; rechts Icon oder Bild | `untertitel`, `icon`, `bild` | 0 |
| `agenda` | hell | Kapitel der Spec nummeriert, mit Minuten und Summe | `jetzt`, `punkte`, `minuten`, `klick` | 0 / je Eintrag |
| `kapitel` | dunkel | Kapiteltrenner mit Fahrplan (aktuell in Akzentgrün) | `untertitel` | 0 |
| `karten` | hell | 2 bis 6 Karten mit Icon, Titel, Text oder Punkten; Band | `karten`, `lead`, `band`, `klick`, `quelle` | je Karte + Band |
| `text_bild` | hell | Text links, Bild oder Video (Schleife) rechts | `punkte`, `bild`, `video`, `adresse`, `seite` | je Punkt |
| `zahlen` | hell | 2 bis 4 Kennzahlen, zählen hoch | `zahlen`, `band`, `quelle` (Pflicht) | je Zahl + Band |
| `zoom` | hell | wie text_bild; der letzte Klick zieht das Bild auf Vollbild (FLIP), dort läuft `video` | `bild`, `video`, `punkte`, `klick` | Punkte + 1 |
| `station` | hell | was der Clip zeigt und wer handelt; Klick: Standbild auf Vollbild, Clip läuft mit Einblendungen und „Wartezeit gekürzt“ | `id`, `sehen`, `wer`, `achten`, `ziel`, `einblendungen`, `ersatz` | 1 |
| `schluss` | dunkel | Kernsatz groß, nummerierte Bitten, Kontakt | `eyebrow`, `punkte`, `kontakt`, `klick` | 0 / je Punkt |
| `folie` | hell | schlichte Folie für Anhang und Backup: Text, Punkte, Karten, Tabelle | `lead`, `punkte`, `karten`, `tabelle` | 0 |

Ohne Clip zeigt die Station „Aufnahme folgt“; ein Platzhalter-Clip oder ein vorläufiger Clip (`ersatz`) ist markiert.

## 6. Bewegung und Klickschritte

- Je Szene 1 bis 3 Klickschritte, höchstens 6 (bauen warnt darüber). Was ohne Klick verständlich ist, erscheint beim
  Betreten gestaffelt.
- Zwei Easings (`--ease` für Auftritte, `--weich` für Linien und Zoom), Wege bis 22 px, Auftritte 0,6 bis 0,8 s, Zoom
  0,95 s. Animiert wird nur über `opacity` und `transform`. Bei reduzierter Bewegung (Systemeinstellung) fast keine.
- Der Auftritt (`.rein`) endet auf der Deckkraft `--o` (Standard 1). Ein gedämpftes Element mit Auftritt setzt deshalb
  neben `opacity` auch `--o` mit demselben Wert (z. B. `.kp-k{opacity:.55;--o:.55}`), sonst steht es danach voll da.
- Ein Clip startet bei jedem Betreten frisch (`load()` und `play()`); R lädt ihn neu, P hält an, − und + ändern das Tempo.
- Gestaltung nur aus den Tokens von bi-designer: flächige Markenfarben, keine Abstufungen, keine Verläufe oder
  Schatten; Akzentgrün nur auf Dark Green oder als Fläche hinter dunkelgrünem Text.

## 7. Bedienung (Hilfe-Overlay mit H)

→ · Leertaste · Klick weiter · ← · Klick ins linke Fünftel zurück · Pos1 · Ende · F Vollbild · O Übersicht mit Anhang ·
N Notizen mit Uhr im eigenen Fenster · T Uhr auf null · P Video anhalten · R Clip neu laden · − + Tempo · H oder ?
Hilfe · Esc schließen · Direktlink `index.html#7`. Kopfzeile mit Titel und Kapitel, Fußzeile mit Kapitelleiste, Vermerk
und Nummer („5 / 12“, im Anhang „A2 / 4“), Fortschrittslinie.

## 8. Prüfen, PowerPoint, Clips

- **pruefen** nimmt jede Szene im Endzustand in 1920 × 1080 auf (Zoom-Szenen vor und nach dem Zoom) und misst:
  Skript- und Konsolenfehler, Inhalt außerhalb der Bühne, abgeschnittener Text, Inhalt in der Fußzeile, Titel mit mehr als
  zwei Zeilen, Bilder, die nicht laden, fehlende Clips. Platzhalter sind Hinweise. `ERGEBNIS: OK` oder `n BEFUNDE`.
  Den Kontaktbogen trotzdem ansehen: Leere Flächen, Gewichtung und Lesbarkeit misst kein Werkzeug.
  Endzustand heißt: Es wartet, bis jede endliche Animation zu Ende ist, auch bei Szenen, die sich nach Zeit abspielen
  (60 s nur als Sicherung); endlose Animationen zählen nicht.
- **pptx** nimmt die Szenen genauso auf und legt je Szene ein Bild auf die Folie und darüber jede Textzeile unsichtbar
  (markierbar, durchsuchbar).
  Zoom-Szenen werden zwei Folien; Clips liegen eingebettet und starten beim Betreten, das Standbild liegt für Druck obenauf.
- **clips** schneidet nach `clips/schnitt.json` (`quelle`, `ausschnitt`, `von`, `bis`, `schneiden`, `abschnitte`, `tempo`,
  `ruhe`, `standbild`; `bippt html clips -h`): Full HD, H.264, Ruhephasen ab 6 s auf 2 s gekürzt, gekürzte Wartezeiten ab
  30 s als Einblendung. `--analyse ID` zeigt Ruhephasen und einen Kontaktbogen, ohne zu schneiden.

## 9. Git

- Spec, DREHBUCH.md, STAND.md, AUFNAHMEN.md, UEBERARBEITUNG.md, `bilder/`, `szenen/`, `clips/schnitt.json` und
  `clips/fertig/` gehören ins Repo; Videos über Git LFS, wenn das Repo es nutzt. Rohaufnahmen nur über Git LFS, sonst
  außerhalb von Git.
- `index.html` bleibt draußen (`.gitignore` von `neu`), weil die Schrift eingebettet ist; Schriftdateien kommen nie ins
  Repo, sondern beim Bauen aus `asset_root`. Die statische PowerPoint darf ins Repo, wenn sie verteilt wird.
- Commit wie im Skill bi-ppt §5: ein Commit je abgeschlossenem Schritt (abgenommen, gebaut und geprüft, Clips fertig).

## 10. Lehren aus der Praxis

- **Teams:** Die Präsentation erst nach dem Start der Bildschirmfreigabe öffnen (oder mit F5 neu laden) und den ganzen
  Bildschirm teilen, nicht nur das Fenster. Clips starten bei jedem Betreten frisch; hängt einer, lädt R ihn neu.
- **Theorie kurz halten.** Vor jedem Praxisteil eine kurze Einordnung: worum es geht, was gleich zu sehen ist, worauf
  man achtet. Erst dann der Clip.
- **Wartezeiten aus Clips schneiden** (Laden, Rechnen); die Einblendung „Wartezeit gekürzt“ nennt die echte Dauer.
  Bei der Aufnahme die Maus still halten, solange etwas lädt: Daran erkennt der Schnitt die Ruhephasen.
- **Ton für Leitungsgremien sachlich:** knapp, konkret, Aussagen herleiten; keine saloppen Wendungen aus Transkripten,
  keine internen Versionsnamen. Das gilt auch für die Notizen, wenn die PowerPoint mit Notizen verteilt wird.
- Live wird nichts vorgeführt; die Clips ersetzen die Vorführung.
- Vor dem Termin einmal mit Stoppuhr sprechen (N, T); Plan höchstens 85 bis 90 % der Zeit.

## 11. Erweitern

**Eigene Szene eines Decks** (wenn kein Baustein passt): `szenen/<name>.py` im Deck, dazu `szenen/<name>.css`.

```python
from bippt.html.bausteine import S, fazit, liste, szene, t, titel

@szene("vorher_nachher", felder={"vorher": "Liste", "nachher": "Liste (Klick 1)", "band": "Kernaussage (Klick 2)"})
def sz_vorher_nachher(f, ctx):
    ...
    return "hell", titel(f) + inhalt + fazit(f.get("band"), 2), 2
```

- Rückgabe `(ton, html, schritte)`; Klickschritte über `S(n)` (`data-s="n"`), Zoom über `zoom(f, n)`.
- CSS-Klassen mit eigenem Präfix, Farben nur über die Variablen der Hülle (`--dg`, `--ag`, `--lg`, `--wg`, `--g7` …).
  Gedämpft und mit `.rein`: `opacity` und `--o` gleich setzen (§6).
- Eigene Szenen gelten nur für ihr Deck. Überschreibt eine den Namen eines Bausteins, warnt bauen.
- Beispiel: `skills/bi-ppt/beispiele/gerendert/szenen/vorher_nachher.py`.

**Vom Deck in die Hülle:** Eine Szene wandert als Baustein in die Hülle, wenn sie in einem zweiten Deck gebraucht wird
oder ein Muster zeigt, das allgemein trägt (Vergleich, Zeitstrahl, Ablauf), und ihr Inhalt ganz aus Feldern kommt. Szenen
mit fest verdrahtetem Inhalt bleiben im Deck. So geht es, im Repo von ppp (`plugin/bi-design/`):
1. Funktion nach `tools/bippt/html/szenen.py`, Felder in `felder={…}` mit Beschreibung, CSS mit Präfix in `huelle/stil.css`.
2. Zeile in §5 dieser Datei; Test in `tests/bidesign/test_html.py`; `tests/bidesign/run.py` grün.
3. `HUELLE_VERSION` erhöhen: neuer Baustein oder neues Feld = Minor, Korrektur am Aussehen = Patch, Änderung, die
   bestehende Specs bricht = Major. Eintrag im CHANGELOG von bi-design.
4. Im Deck `szenen/<name>.*` löschen und neu bauen; die Spec bleibt gleich.

Neue Taste: in `ablauf.js` (Funktion `taste`) und in `TASTEN` in `bauen.py`; der Test prüft, dass beide übereinstimmen.

## 12. Ein von Hand gebautes HTML-Deck umstellen

1. Neuen Ordner mit `bippt html neu` anlegen oder im alten Ordner arbeiten: eigene Bau-Skripte, CSS und JS des Decks
   werden nicht mehr gebraucht.
2. Spec übernehmen: Kopf auf `format: "gerendert"`; Folien mit `html: {szene: …}` gehen unverändert. Szenen, die einem
   Baustein entsprechen, auf dessen Namen und Felder umstellen (`bippt html szenen`).
3. Szenen ohne Baustein als eigene Szenen nach `szenen/` (Funktion plus CSS mit Präfix), Inhalt aus der Spec statt aus
   dem Code.
4. Clips nach `clips/fertig/<ID>.mp4` mit `.jpg` und `.json`; Bilder nach `bilder/`.
5. Bauen, prüfen, Kontaktbogen mit dem alten vergleichen; Abweichungen in der Spec oder der eigenen Szene beheben.
