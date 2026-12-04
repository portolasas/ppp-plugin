# Aufnahme-Drehbuch: Besprechungsräume in drei Schritten buchen

Stand 04.12.2026. Für die Person, die die Clips aufnimmt. Angelegt mit `bippt html aufnahmen` aus den Stationen der Spec;
bi-inhalt füllt es im Dialog. Mit **[prüfen]** markiert ist, was die Quellen offenlassen: dort trotzdem aufnehmen und
notieren, wie es tatsächlich lief.

**Worum es geht.** Im Vortrag zeigt jede Station zuerst eine Folie: worum es geht, was gleich zu sehen ist, worauf man
achtet. Ein Klick zieht das Standbild auf Vollbild, und der Clip läuft. Wartezeiten werden herausgeschnitten; eine
Einblendung nennt die echte Dauer. Live vorgeführt wird nichts.

## 1. Stationen auf einen Blick

Die Längen sind Ziellängen nach dem Schnitt; die Aufnahme selbst darf beliebig lang sein.

| Station | Folie | Inhalt | Ziel |
|---|---|---|---|
| **S01** | Einen Raum für sechs Personen buchen | Neuen Termin anlegen; Raumsuche öffnen, sechs Plätze und Bildschirm wählen; Freien Raum wählen, Termin senden; Die Bestätigung erscheint im Kalender | 1:30 |

## 2. Vor der ersten Aufnahme

### 2.1 Technik

- **Format 16:9:** Die Clips laufen im Vortrag im Vollbild 16:9.
  - Monitor 16:9: Fenster maximieren, den ganzen Bildschirm aufnehmen.
  - Breiter Monitor: alle beteiligten Fenster an dieselbe Stelle legen (gleiche Größe, Wechsel mit Alt+Tab); aufgenommen
    wird nur dieses Feld oder der ganze Bildschirm, der Schnitt nimmt das Feld heraus.
  - Während einer Aufnahme kein Fenster verschieben oder in der Größe ändern.
- **Lesbarkeit:** Anwendungen eine Stufe größer (Strg+Plus, zurück mit Strg+0); Browser auf 110 %. [prüfen]
- **Sprache der Oberflächen:** so, wie das Publikum arbeitet. [offen]
- **Ruhe:** Benachrichtigungen aus (Teams, Outlook, Windows: Nicht stören); fremde Tabs und Fenster schließen.
- **Maus:** langsam bewegen, vor jedem Klick kurz auf dem Ziel halten. **Während etwas lädt oder rechnet, die Maus nicht
  bewegen:** Der Schnitt erkennt Wartezeiten daran, dass sich nichts bewegt, und kürzt sie.
- **Eine Datei je Station:** `aufnahmen/<ID>_<stichwort>.mp4`, z. B. `S01_einstieg.mp4`; der zweite Teil einer
  unterbrochenen Station bekommt `_2`.
- **Größe:** etwa 1 GB je 10 Minuten Bildschirm. Im Git-Repo nur über Git LFS, sonst außerhalb von Git ablegen.
- **Notizen:** In `aufnahmen/NOTIZEN.md` je Station eine Zeile, wenn etwas anders lief als hier beschrieben
  („S03: Laden 6 Min., Warnung beim Speichern“). Daraus werden Einblendungen.
- **Keine Personendaten** im Bild: Testkonten und erfundene Werte.

### 2.2 Umgebung und Ausgangslage

[offen: Was muss vor der ersten Aufnahme bereitstehen (Konto, Daten, Dateien), und in welchem Zustand?]

## 3. Antwortbogen

Nur nötig, wenn im Clip Eingaben oder Rückfragen vorkommen. Grundregel: die vorgeschlagene Antwort nehmen, wenn sie
diesem Bogen nicht widerspricht.

| Feld oder Frage | Antwort |
|---|---|
| [offen] | |

## 4. Die Stationen

Für jede Station gilt dieser Aufbau:
- **Zeigt:** was die Zuschauer danach verstanden haben sollen.
- **Ablauf:** was die aufnehmende Person tut und was die Anwendung tut.
- **Gut lesbar:** was im Clip 2 bis 3 Sekunden ruhig stehen muss.
- **Ende:** wann die Aufnahme endet.
- **Wenn es anders läuft:** was dann zu tun ist.

**S01 · Einen Raum für sechs Personen buchen**
- **Zeigt:** Die Raumsuche steckt im Termin und zeigt nur freie Räume.
- **Ablauf:**
  1. Neuen Termin anlegen
  2. Raumsuche öffnen, sechs Plätze und Bildschirm wählen
  3. Freien Raum wählen, Termin senden
  4. Die Bestätigung erscheint im Kalender
- **Gut lesbar:** die Liste der freien Räume, 3 Sekunden ruhig.
- **Ende:** wenn die Bestätigung im Kalender steht.
- **Wenn es anders läuft:** Ist kein Raum frei, die Uhrzeit um eine Stunde verschieben und notieren.

## 5. Nach den Aufnahmen

1. Dateien nach `aufnahmen/` legen und `aufnahmen/NOTIZEN.md` ergänzen.
2. Schnitt je Station in `clips/schnitt.json` (Quelle, Ausschnitt, von/bis), dann `bippt html clips .`:
   Ausschnitt 16:9 in Full HD, Ruhephasen gekürzt, die echte Dauer als Einblendung, Standbild für die Folie.
3. Einblendungen je Station in der Spec (`einblendungen`), bauen, prüfen.

**Probelauf vor dem Vortrag:**
- Präsentation erst nach dem Start der Teams-Freigabe öffnen (oder mit F5 neu laden); den ganzen Bildschirm teilen.
- Jeden Clip einmal anspielen; hängt einer, lädt R ihn neu.
