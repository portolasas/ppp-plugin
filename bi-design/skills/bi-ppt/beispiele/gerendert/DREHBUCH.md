# Drehbuch: Besprechungsräume in drei Schritten buchen

Erfundenes Beispiel-Deck des gerenderten Wegs (bi-design). Folienbeschreibung: Der Skill bi-inhalt füllt sie im Dialog,
der Nutzer nimmt sie ab, erst dann wird gebaut. Die Spec `Raeume_buchen.spec.json` folgt ihr; `bippt html bauen` pflegt
unten den Abschnitt „Baustand“. Markierung: ✔ abgestimmt · ○ Vorschlag · ✗ verworfen · [offen] fehlt noch.

## 1. Auftrag

- **Ziel:** Nach dieser Präsentation sollen Mitarbeitende Räume über die Raumsuche im Kalender buchen und nicht benötigte
  Buchungen absagen. ✔
- **Publikum und Vorwissen:** Mitarbeitende eines Standorts; kennen den Kalender, nicht die Raumsuche. ✔
- **Termin, Dauer, Ort:** Teamrunde, 6 Minuten, Teams-Freigabe. ✔
- **Vortragender:** Vortragende Person (Rolle); Beteiligte als Rollen. ✔

## 2. Kernsatz

Räume über die Raumsuche buchen und nicht benötigte Buchungen absagen. ✔

Argumente, die ihn tragen:
1. Die Suche kostet mehr Zeit als die Buchung (12 Minuten je Buchung).
2. Die Raumsuche macht aus fünf Schritten drei.
3. Abgesagte Buchungen geben Räume frei (30 % bleiben heute leer).

## 3. Storyline und Gliederung

| # | Kapitel | Folie (Aussage als Satz) | Szene | Min. |
|---|---|---|---|---|
| 1 | – | Besprechungsräume in drei Schritten buchen | titel | 0,5 |
| 2 | – | Agenda | agenda | 0,5 |
| 3 | Ausgangslage | Die Suche nach einem Raum kostet mehr Zeit als die Buchung | zahlen | 1 |
| 4 | Ausgangslage | Aus fünf Schritten werden drei | vorher_nachher (eigene Szene) | 1 |
| 5 | So geht es | Der Raumplan zeigt freie Räume auf einen Blick | zoom | 1 |
| 6 | So geht es | Einen Raum für sechs Personen buchen | station (Clip S01) | 1,5 |
| 7 | Schluss | Raumsuche nutzen, nicht benötigte Buchungen absagen | schluss | 0,5 |
| A1 | Anhang | Räume im 3. Obergeschoss | folie (Tabelle) | – |

Summe: 6 Minuten.

## 4. Zahlen mit Quelle

| Zahl | Aussage | Quelle (Datei, Datum) | Angabe des Vortragenden? |
|---|---|---|---|
| 12 Min. | Suche je Buchung | erfunden, nur zur Vorführung | – |
| 30 % | gebuchte Räume bleiben leer | erfunden, nur zur Vorführung | – |
| 5 | Schritte bis zur Buchung | erfunden, nur zur Vorführung | – |

## 5. Ton und Begriffe

- Sachlich, knapp, konkret; Aussagen herleiten.
- „Raumsuche“ statt Produktnamen; Rollen statt Namen.

## 6. Folie für Folie

### Folie 3 · Die Suche nach einem Raum kostet mehr Zeit als die Buchung (`zahlen`)
- **Klickschritte:** [Klick 1] 12 Min. · [Klick 2] 30 % · [Klick 3] 5 Schritte · [Klick 4] Band „Daraus folgt“
- **Tonspur:** siehe Notizen in der Spec
- **Quelle:** erfundene Beispielzahlen

### Folie 4 · Aus fünf Schritten werden drei (`vorher_nachher`, eigene Szene in `szenen/`)
- **Klickschritte:** [Klick 1] neuer Ablauf rechts · [Klick 2] Band „Ergebnis“

### Folie 5 · Der Raumplan zeigt freie Räume auf einen Blick (`zoom`)
- **Klickschritte:** [Klick 1–3] je ein Punkt · [Klick 4] Raumplan zieht auf Vollbild
- **Bilder und Clips:** `bilder/raumplan.svg`

### Folie 6 · Einen Raum für sechs Personen buchen (`station`)
- **Klickschritte:** [Klick 1] Standbild zieht auf Vollbild, Clip S01 läuft
- **Bilder und Clips:** Clip S01, Ziel 1:30; bis zur Aufnahme ein Platzhalter-Clip (`bippt html clips . --platzhalter`)

## 7. Clips und Aufnahmen

Eine Station (S01). Aufnahme-Drehbuch: `bippt html aufnahmen .` legt `AUFNAHMEN.md` und `clips/schnitt.json` an.

## 8. Probelauf und Vortrag

- [ ] Vortrag einmal mit Stoppuhr sprechen: N öffnet die Notizen mit Uhr, T setzt sie auf null.
- [ ] Präsentation erst nach dem Start der Teams-Freigabe öffnen (oder mit F5 neu laden) und den ganzen Bildschirm teilen.
- [ ] Jeden Clip einmal anspielen; hängt einer, lädt R ihn neu.
