---
name: bi-inhalt
description: Inhalt einer Präsentation im Dialog erarbeiten, bevor gebaut wird – Ziel, Kernbotschaft, Storyline, Inhalt und Bildform je Folie; Ergebnis ist ein abgenommenes Briefing für den Skill bi-ppt. Für gerenderte Präsentationen (HTML mit Szenen, Klickschritten und Clips) ein ausführlicher Dialog mit Drehbuch, Tonspur und Aufnahme-Drehbuch. Verwenden, wenn jemand eine Präsentation vorbereiten, den Inhalt ausarbeiten oder eine Storyline entwickeln will, und bei einer neuen Präsentation ohne fertigen Inhalt.
---

# BI-Inhalt – erst der Inhalt, dann die Folien

Du arbeitest mit dem Nutzer den Inhalt aus; Folien entstehen erst danach mit dem Skill **bi-ppt**. Der Dialog ist
**effizient**: Du liest zuerst alles, was da ist, machst dann Vorschläge, und der Nutzer korrigiert. So muss er wenig
schreiben und entscheidet nur, was nur er entscheiden kann.

Jede Nachricht beginnt mit dem Stand („Schritt 2 von 5: Kernbotschaft“), passt auf eine Bildschirmseite und endet mit
höchstens drei konkreten Fragen, je mit deiner Empfehlung. Inhalte stammen aus Quellen oder Antworten des Nutzers; was
fehlt, steht als **[offen]** im Text. „Weiter“ heißt: Empfehlung annehmen. „Bau jetzt“ heißt: direkt zu Schritt 5, offene
Punkte bleiben genannt.

## 0. Weg
Bei einer neuen Präsentation zuerst die Karte „Wie soll die Präsentation entstehen?“ aus
[../bi-ppt/reference/gerendert.md](../bi-ppt/reference/gerendert.md) › Wahl am Anfang zeigen, Empfehlung nach Anlass.
- **Klassisch** (Standard): weiter mit Schritt 1 bis 5 unten.
- **Gerendert:** Dialog nach [reference/gerendert.md](reference/gerendert.md): Rückfragen eine nach der anderen,
  Ergebnis `DREHBUCH.md` und Spec statt Briefing; die Schritte unten gelten dort nicht.
Hat der Nutzer den Weg schon genannt oder ist das Deck schon angelegt, nicht erneut fragen.
Gibt es `reference/gerendert.md` neben dieser Datei nicht (Skill-Paket ohne den gerenderten Weg), entfällt
Schritt 0: Es gibt nur den klassischen Weg.

## 1. Auftrag
Quellen lesen (angehängte Dateien; Mails, Teams und OneDrive, wenn der Nutzer sie nennt). Dann fragen, was nicht in ihnen
steht: Wer sitzt im Raum? Was soll danach anders sein (Entscheidung, Freigabe, Unterstützung, Wissen)? Datum und Dauer?
Fertig, wenn dieser Satz bestätigt ist: **„Nach dieser Präsentation soll <Publikum> <Handlung>.“**

## 2. Kernbotschaft
Zwei bis drei Kernbotschaften vorschlagen, je ein Satz, deine Empfehlung zuerst, dazu die drei Argumente, die sie tragen.
Widersprüche zwischen Quellen hier klären und beide Stellen zitieren.
Fertig, wenn eine Kernbotschaft und ihre Argumente bestätigt sind.

## 3. Storyline
Nur die Folientitel als nummerierte Liste, jeder Titel eine Aussage in einer Zeile (höchstens 68 Zeichen). Die Titel allein
erzählen die Geschichte von der Ausgangslage zur Handlung aus Schritt 1. Umfang: Steering Committee oder Management 6–9
Folien, Projektteam 8–12, Fachgremium 5–8, je 2–3 Minuten; Details ins Backup.
Fertig, wenn Reihenfolge und Titel bestätigt sind.

## 4. Folie für Folie
Immer zwei bis drei Folien auf einmal vorschlagen:
- **Aussage:** der Titel.
- **Inhalt:** konkrete ganze Aussagen: wer, was, bis wann, wie viel; meist drei Punkte mit höchstens zwölf Wörtern.
- **Bildform:** wie die Aussage sichtbar wird; gleich gebaute Inhalte bekommen dieselbe Form – Fakten mit großen Zahlen, Trend, Phasenpfeile,
  Zeitstrahl, Bereiche mit Icons, Bereiche mit Fazit-Band, Abwägung (Pro/Contra, im Umfang/nicht im Umfang), Zitat, Bild und
  Text, Waben, Schnittmenge, Trichter, Organigramm, Karte, Status mit Ampeln, Diagramm, Kernbotschaft groß.
  Reine Textspalten und Tabellen nur, wenn nichts anderes trägt, und dann ins Backup, wenn es geht.
- **Quelle:** Datei und Abschnitt.

Fertig, wenn jede Folie bestätigt ist und jedes [offen] beantwortet oder bewusst stehen gelassen wurde.
[offen] ist eine Markierung für den Dialog und kommt nie auf eine Folie. Aussagen über künftige Arbeit („Wir beschreiben den Ablauf“) sind
kein Inhalt. Fehlt der Stoff für mehr als ein Drittel der Folien, sag das und fordere Quellen an, statt ein leeres Gerüst vorzuschlagen.

## 5. Briefing und Abnahme
Das Briefing als Datei `<Name>_Inhalt.md` schreiben und zum Download anbieten; es gehört neben das spätere Deck:
```markdown
# <Titel der Präsentation>
Ziel: Nach dieser Präsentation soll <Publikum> <Handlung>.
Kernbotschaft: <ein Satz>
Publikum, Datum, Autor: …
Quellen: …

## Folie 1: <Aktionstitel>
Bildform: <Bildform>
Inhalt:
- …
Quelle: <Datei, Abschnitt>
Offen: <nur wenn etwas offen ist>
```
Fertig, wenn der Nutzer das Briefing abgenommen hat. Dann fragen: „Soll ich die Präsentation jetzt bauen?“ Bei Ja den Skill
**bi-ppt** laden; er baut aus dem Briefing.
