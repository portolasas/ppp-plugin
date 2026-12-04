# Inhalt für eine gerenderte Präsentation

Weg „Gerendert“ (Wahl in SKILL.md, Schritt 0): HTML-Präsentation mit Szenen, Klickschritten, Zoom und Clips, gebaut mit
`bippt html` aus der Hülle im Plugin ([../../bi-ppt/reference/gerendert.md](../../bi-ppt/reference/gerendert.md)). Der
Dialog ist ausführlicher als beim klassischen Weg, weil jede Folie auch Bewegung, Tonspur und Clips braucht.

**Rückfragen eine nach der anderen**, jede mit deiner Empfehlung zuerst und kurzer Begründung; „weiter“ heißt
Empfehlung annehmen. Jede Nachricht beginnt mit dem Stand („Schritt 4 von 9: Gliederung“). Was abgestimmt ist, steht
sofort in `DREHBUCH.md` (✔ abgestimmt · ○ Vorschlag · ✗ verworfen · [offen]). Zuerst das Deck anlegen:
`bippt html neu <Ordner> --titel "…"`; das Gerüst baut sofort und zeigt dem Nutzer früh, wie es aussehen wird.

## 1. Auftrag
Quellen lesen, dann fragen, was fehlt. Fertig, wenn bestätigt ist: **„Nach dieser Präsentation soll <Publikum>
<Handlung>.“** Dazu Termin, Dauer, Ort (Raum mit Beamer oder Teams-Freigabe), Vortragender (Namen nur für ihn).

## 2. Publikum
Wer sitzt im Raum, was weiß es schon, was erwartet es? Bei Leitungsgremien: welche Entscheidung oder Unterstützung?
Daraus folgen Tiefe, Fachwörter und Ton. Fertig, wenn Vorwissen und Erwartung je in einem Satz stehen.

## 3. Kernsatz
Zwei bis drei Vorschläge, je ein Satz, mit den drei Argumenten, die ihn tragen. Widersprüche zwischen Quellen hier
klären, beide Stellen zitieren. Fertig, wenn ein Kernsatz bestätigt ist.

## 4. Storyline und Gliederung mit Zeitplan
Kapitel mit Minuten (Spec `kapitel`), darunter die Folientitel als ganze Sätze; die Titel allein erzählen die Geschichte.
Theorie kurz, vor jedem Praxisteil eine Einordnung. Plan höchstens 85 bis 90 % der Zeit; je Folie 0,5 bis 2 Minuten, eine
Station so lang wie ihr Clip plus Einordnung. Fertig, wenn Reihenfolge, Titel und Minuten bestätigt sind.

## 5. Zahlen mit Quelle
Jede Zahl mit Datei und Datum; was nur der Vortragende weiß, als seine Angabe markieren. Fehlt eine Zahl, nachfragen
statt schätzen. Fertig, wenn die Tabelle „Zahlen mit Quelle“ in `DREHBUCH.md` vollständig ist.

## 6. Ton und Begriffe
Vorschlag nach Publikum: für Leitungsgremien sachlich, knapp, konkret, Aussagen herleiten, keine saloppen Wendungen aus
Transkripten, keine internen Versionsnamen, Klarnamen statt Kürzel. Fertig, wenn die Liste der Begriffe steht.

## 7. Folie für Folie
Immer zwei bis drei Folien auf einmal vorschlagen, je:
- **Aussage:** der Titel als Satz.
- **Szene:** ein Baustein (`titel`, `agenda`, `kapitel`, `karten`, `text_bild`, `zahlen`, `zoom`, `station`, `schluss`,
  `folie`) oder begründet eine eigene Szene. Gleich gebaute Inhalte bekommen dieselbe Szene.
- **Klickschritte:** was erscheint wann; 1 bis 3, höchstens 6. Was ohne Klick verständlich ist, erscheint beim Betreten.
- **Tonspur:** die Notizen als gesprochener Text, `[Klick]` an den Stellen der Schritte. Sie sind die Grundlage für den
  Probelauf und gehen nur mit `--mit-notizen` in die PowerPoint.
- **Bilder und Clips:** Datei in `bilder/` oder Clip-ID (S01 …) mit Ziellänge; Screenshots ohne Personendaten.
- **Quelle:** Datei und Abschnitt.

Nach jeder Gruppe Spec ergänzen, `bippt html bauen` und `bippt html pruefen`, den Kontaktbogen zeigen. Fertig, wenn jede
Folie bestätigt ist und jedes [offen] beantwortet oder bewusst stehen gelassen wurde.

## 8. Aufnahme-Drehbuch (nur mit Clips)
`bippt html aufnahmen <Ordner>` legt `AUFNAHMEN.md` aus den Stationen an. Gemeinsam füllen:
- **Stationen auf einen Blick:** ID, Folie, Inhalt, Ziellänge.
- **Technik:** 16:9, Lesbarkeit (Zoom), Sprache der Oberflächen, Benachrichtigungen aus, Maus ruhig halten, solange etwas
  lädt, eine Datei je Station, keine Personendaten.
- **Antwortbogen:** feste Antworten für Eingaben und Rückfragen im Clip.
- **Je Station:** Zeigt · Ablauf · Gut lesbar · Ende · Wenn es anders läuft.
Als PDF für die aufnehmende Person: `bippt html drehbuch <Ordner>/AUFNAHMEN.md`. Bis zur Aufnahme
`bippt html clips <Ordner> --platzhalter`.

## 9. Abnahme
`DREHBUCH.md` und Spec zeigen; der Nutzer nimmt beides ab, erst dann wird endgültig gebaut (Skill bi-ppt, Weg
gerendert). `STAND.md` auf den neuen Stand bringen.

## Feedbackrunden
Gibt der Nutzer Feedback zu einer Fassung (Gespräch, Transkript, Notizen), entsteht `UEBERARBEITUNG.md` im Deck:
- **Kopf:** Quelle (Datei, Fassung als Commit), Zweck, Markierung (✔ abgestimmt · ○ Vorschlag · ✗ verworfen),
  Wer (N Nutzer · C Claude im Dialog · S Subagent), Priorität (P1 vor dem nächsten Termin · P2 bis zum Vortrag · P3 wenn
  Zeit bleibt).
- **1. Kern des Feedbacks** in wenigen Punkten.
- **2. Allgemeine Vorgaben** als Tabelle `Nr. (G1 …) | Vorgabe | Betrifft`.
- **3. Storyline**, wenn sie sich ändert, als Tabelle `# | Kapitel | Frage im Kopf des Publikums | Inhalt | Folien heute`.
- **Folie für Folie** `F1 …` mit Vorgabe, Umsetzung und Markierung.
- **Weitere Runde** als eigener Abschnitt; die neueste Runde geht den älteren vor, wo sie abweicht.
Punkte einzeln mit dem Nutzer durchgehen, Abgestimmtes in Spec und `DREHBUCH.md` übernehmen und markieren.
