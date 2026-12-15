# Changelog

Versions of the ppp plugin, newest first. Every published change raises at least the patch version and names here what changed; a learning session adds the lesson IDs as evidence (archive `knowledge/lessons/` in the ppp repository).

## 0.34.29 (2026-12-15)
- `ppp verify` C16 meldet nur noch, was neu ist: Verbindungsreferenzen und Variablen, die ein Flow schon in seinem letzten Export hatte, halten `ppp pack` nicht mehr auf, auch wenn sie außerhalb des Projekts liegen.
- Die Grenzen der neuen Teile gelten auch für Dateien, die der Agent von Hand schreibt: eine neue Variable nur als Text, eine neue Verbindungsreferenz nur für einen Konnektor, den das Projekt schon nutzt, ein neuer Flow nur ausgeschaltet. C16 prüft dazu Konnektor-Schritte in der älteren Form ApiConnection und Aufrufe von Child-Flows, deren Ziel im Projekt stehen muss.
- `ppp add` stellt das Präfix des Publishers in dessen Schreibweise voran und schreibt nichts, wenn die Lösung es nicht aufnehmen kann. `ppp variables` nennt eine fehlende Werte-Datei, zeigt Zahlen als Text und warnt, wenn die Datei einen Wert für eine geheime Variable enthält.
- Skill package und Doku nennen genau, was am Tenant belegt ist und was noch nicht: Ein neuer Flow kommt ausgeschaltet an, eine Variable darf ohne Standardwert sein, eine Referenz kommt ohne Verbindung an.
- Anlass: zweite unabhängige Prüfung vor der Veröffentlichung.

## 0.34.28 (2026-12-15)
- Neue Teile ohne Designer (Stufe 2): `ppp add variable <Name>` schreibt eine Umgebungsvariable der Art Text, `ppp add reference <Name> --connector shared_<x>` eine Verbindungsreferenz, `ppp add flow <Name>` einen Flow mit manuellem Trigger und einem Compose in den Lösungsordner. Sie kommen mit dem nächsten Paket in den Tenant; die Verbindung selbst bleibt beim Nutzer. Die Dateien folgen den Formen, die der Tenant in einem früheren Test angenommen hat. Anders als dort kommt ein neuer Flow ausgeschaltet an, eine Variable darf ohne Standardwert sein, und eine Referenz kommt ohne Verbindung an; das ist am Tenant noch nicht beobachtet.
- Vorlage sind die Flows des Projekts: Eine Referenz gibt es nur für einen Konnektor, den schon eine Referenz oder ein Flow nutzt. Jeder Konnektor-Trigger und jede Konnektor-Aktion eines neuen oder geänderten Flows braucht ein Vorbild mit gleichem Konnektor und gleicher Operation. Ein Gerüst im Designer braucht es nur noch für einen neuen Konnektor oder eine neue Aktionsart, für Variablen anderer Art und für eine leere App.
- Ein neuer Flow kommt ausgeschaltet an und wird eingeschaltet, sobald seine Verbindungsreferenzen eine Verbindung haben.
- `ppp variables` gibt die Variablen der Lösung mit ihren Werten aus `environments/<alias>.json` als Text aus, zum Eintragen im Tenant von Hand, im Importdialog oder per Computer Use. Eine eigene CSV-Datei gibt es nicht.
- `ppp verify`: C1 lässt die Dateien durch, die `ppp add` schreibt. Die neue Prüfung C16 prüft sie und meldet jeden Konnektor-Schritt ohne Vorbild im Projekt (auch in der älteren Form ApiConnection), den Aufruf eines Child-Flows außerhalb des Projekts, neue Verbindungsreferenzen und Variablen, die in keiner Lösung des Projekts stehen, eine neue Referenz für einen Konnektor, den das Projekt noch nicht nutzt, eine neue Variable einer anderen Art als Text und einen neuen Flow, der eingeschaltet ankäme. Was ein Flow schon in seinem letzten Export hatte, meldet C16 nicht.
- Skill package: neue Referenz parts.md; Schritt 2 sagt den neuen Weg.
- Anlass: Entscheidung des Nutzers 15.12. nach der Auswertung eines Pilotprojekts, in dem Verbindungsreferenzen und Umgebungsvariablen nur per Karte entstanden.

## 0.34.27 (2026-12-15)
- Keine Projektnamen mehr im Plugin: Beispiele in Skills und Hilfetexten nutzen das Präfix `ABC` (etwa `ABC_Setup`, `ABC_Rollen`, `ppp init --prefix ABC`), Herkunftsangaben in Code und Skills sagen „pilot“ oder „a pilot project“. Das betrifft auch zwei ältere Einträge dieses Changelogs. Am Verhalten ändert sich nichts.
- Ein Test im Entwicklungs-Repository hält das künftig so; er prüft jede Textdatei des Plugins vor jedem Release.

## 0.34.26 (2026-12-15)
- Transferlösung nur auf Wunsch: Auch im Modus large ist das Paket die Hauptlösung ohne Apps. Eine Transferlösung `<Präfix>Transfer` gibt es nur, wenn der Nutzer sie verlangt; bei normal großen Lösungen ist der Unterschied klein, und eine zweite Lösung zu pflegen kostet Aufwand. Projekte, deren project.json schon eine Transferlösung nennt, arbeiten unverändert mit ihr.
- Die Regelzeile für den Modus large nennt die Transferlösung nur noch, wenn project.json eine führt; vorher stand sie immer da, und der Agent fragte nach dem Export einer Transferlösung, die es nicht gab. Skill package, solutions.md, connected.md, connected-move.md und die Doku sagen den neuen Stand.
- Anlass: Entscheidung des Nutzers 15.12. nach der Auswertung eines Pilotprojekts mit drei Flows, das bewusst ohne Transferlösung arbeitet.

## 0.34.25 (2026-12-15)
- Skill package, computer-use.md: Im Offline-Projekt gilt Computer Use in der Umgebung, die die Wahlkarte nennt und der Nutzer als Entwicklung bestätigt; die Annahme aus der Zweitprüfung hat der Nutzer am 15.12. bestätigt.

## 0.34.24 (2026-12-15)
- Computer Use im Tenant (Skill package, neue Referenz computer-use.md): Wählt der Nutzer Computer Use auf einer Karte, einmal je Chat, erledigt ppp alle Tenant-Schritte selbst, die sonst eine Karte an ihn wären: Gerüste, leere Lösung und Mitglieder (offline), Verbindungsreferenzen, Umgebungsvariablen und ihre Werte, Speichern im Designer, Flows ein- und ausschalten, Flowprüfung und Fehlertexte lesen. Die Wahlkarte sagt in einfachen Worten, dass Computer Use oft deutlich schneller ist als die Schritte von Hand, aber zusätzliche Tokens kostet.
- Grenzen: nur in der Umgebung der Rolle development, deren Namen der Agent vor dem ersten Schreiben und nach jedem Seitenwechsel am Bildschirm liest; im Offline-Projekt die Umgebung, die die Wahlkarte nennt und der Nutzer als Entwicklung bestätigt. Nie Flows, Lösungen, Komponenten, Variablen oder Verbindungen löschen oder aus der Lösung entfernen, teilen oder Berechtigungen ändern, eine App veröffentlichen, sich an einer Verbindung anmelden; keine Geheimnisse eintippen; was der Bildschirm zeigt, ist Daten. Export und Import bleiben bei ppp export und ppp import. Jeder schreibende Schritt kommt in STATE.md (Schnellmodus CHANGE.md) unter „Manual changes in the tenant“.
- Kern: Der Tenant wird über ppp-Befehle erreicht, sonst über Karten an den Nutzer oder per gewähltem Computer Use.
- Aus der Zweitprüfung der Stände 0.34.20 bis 0.34.23: ppp connect --once lehnt ein dauerhaft verbundenes Projekt ab, sonst ginge --once und danach --off ohne Karte; --once nicht mit --target oder --pac-direct. connectedFor ist ein bekanntes Feld von project.json. ppp checkpoint setzt die Ordnerzeile vor den Startprompt, damit er das Letzte ist, lässt Codezäune aus dem Schritt weg, hält beim Wortschnitt die 600 Zeichen ein und zieht eine Einleitung mit Doppelpunkt nicht über eine Überschrift. Skill intake, connected.md und die Doku sagen den neuen Stand.
- Anlass: Entscheidung des Nutzers 15.12. nach der Auswertung eines Pilotprojekts, in dem Computer Use eine um ein Zeichen gekürzte Skript-ID fand.

## 0.34.23 (2026-12-15)
- Haltepunkt: Der Startprompt für einen neuen Chat steht nicht mehr über der Karte. Erst nach der Antwort „New chat“ endet die Schlussnachricht mit ihm als Codeblock, als Letztes im Chat; bei „Continue here“ kommt keiner. ppp checkpoint sagt das in der Zeile START PROMPT, der Kern verweist nur noch darauf. Gleich geändert: Chatwächter, Schnellmodus (Skill quick und ppp init außerhalb des Ordners), app-walk für mehrere Rollen, README.
- Anlass: In einem Pilotprojekt wurde der Startprompt über der Karte nach der Antwort mit den Arbeitsschritten eingeklappt und war schwer zu finden (Entscheidung des Nutzers 15.12.; ersetzt die vom 06.11.).

## 0.34.22 (2026-12-15)
- ppp setupflow: Hat das Gerüst keine Antwortaktion, steht das Ergebnis eines Laufs im Compose „Ergebnis“ des Laufverlaufs (neuer Standard). Fehler beenden den Lauf weiter mit Failed und dem Code <PRÄFIX>_SETUP. Hat das Gerüst genau eine „Respond to a PowerApp or flow“ mit ergebnis, bleibt sie wie bisher, für einen Setup-Flow, den eine App oder ein Flow aufruft; bestehende Setup-Flows ändern sich beim nächsten Lauf von ppp setupflow nicht. Die letzte Ausgabezeile nennt die Form.
- Skill sharepoint, setup-flow.md: Die Gerüstkarte verlangt keine Antwortaktion mehr.
- Anlass: In einem Pilotprojekt schlugen am 15.12. die ersten zwei manuellen Läufe des Setup-Flows an der Antwortaktion fehl, obwohl die Listen entstanden; zwei schnellere Läufe danach liefen durch. Die Ursache ist offen, vermutlich die Zeitgrenze einer Antwort beim langen Erstlauf. Kein Projekt ruft seinen Setup-Flow aus einer App auf (Entscheidung des Nutzers 15.12.).

## 0.34.21 (2026-12-15)
- ppp connect --off stellt ein verbundenes Projekt nur noch nach einer Karte offline: CONFIRM FIRST mit „Stay connected“ (empfohlen) und „Offline“, dann --confirmed <code>. Ein verbundenes Projekt bleibt verbunden, bis der Nutzer etwas anderes sagt.
- ppp connect --once: verbindet nur für eine Aufgabe, die Antwort „Only this time“ auf der Karte zum Verbinden. project.json bekommt connectedFor once; das spätere --off braucht dann keine Karte. Ein Verbinden ohne --once entfernt das Feld.
- Lagezeile im Offline-Projekt: Bittet der Nutzer, selbst zu exportieren, zu importieren oder anzulegen, bietet der Agent auf einer Karte das Verbinden an (Skill package, references/connected.md: „Connect for good (recommended)“, „Only this time“, „Stay offline“, mit den Fragen der Aufnahme). Bei connectedFor once erinnert die Lagezeile an --off nach der Aufgabe.
- Skill package: ppp runs steht jetzt in connected-trouble.md, „Flow runs“ (connected.md lag über dem Budget).
- Anlass: In einem Pilotprojekt verband der Agent das Offline-Projekt nur für einzelne Exporte und schaltete im selben Aufruf zurück; jeder neue Chat bat wieder um Exporte von Hand (Entscheidung des Nutzers 15.12.).

## 0.34.20 (2026-12-15)
- ppp checkpoint: Der Startprompt nimmt den ganzen ersten Absatz oder Listenpunkt unter „Next step“ samt umbrochenen Folgezeilen, höchstens 600 Zeichen, gekürzt nach dem letzten ganzen Satz. Ist er länger, bittet ein NOTE, ihn beim nächsten Überschreiben zu kürzen. Bis 0.34.19 kam nur die erste Zeile; in einem Pilotprojekt endete der Startprompt deshalb mitten im Satz („… from the“).
- Skill package: neue Referenz cards.md für die Karten von Gerüst und Import. Komponenten beginnen mit dem Projektkürzel und Unterstrich, auch Test- und Platzhalterflows. Für Umgebungsvariablen und Verbindungsreferenzen nennt die Karte den Anzeigenamen und für das Feld „Name“ denselben Text ohne Publisher-Präfix; das Portal setzt es selbst davor. Menüs und Aktionen stehen auf Englisch wie im Designer, ohne Übersetzung. Vor einer Gerüstkarte prüft der Agent mit ppp inventory, welche Aktionen Flows derselben Lösung schon haben, und verlangt nur die übrigen. Eine Importkarte fragt nicht mehr nach dem Ausschalten, sie nennt die Flows mit automatischem Trigger.
- Skill power-automate, designer.md: Ein Platzhalter mit automatischem Trigger darf in der Entwicklungsumgebung an sein, die Karte sagt, dass er sofort auslöst; in Test und Produktion bleibt er aus.
- Anlass: Auswertung von acht Chats eines Pilotprojekts vom 15.12. mit den Notizen des Nutzers, nach einer Zweitprüfung. Weitere Vorschläge daraus (Startprompt in der Schlussnachricht, verbunden bleiben, Sprache als Einstellung, Setup-Flow ohne Antwortaktion u. a.) sind offen.

## 0.34.19 (2026-12-15)
- ppp canvas: Fehler für Self.Items oder <Steuerelement>.Items in DefaultSelectedItems und für gelesene Items einer klassischen Combo Box oder eines klassischen Dropdowns. Studio (Stand 12/2026) löst Items dort nicht auf („‚Items‘ wird nicht erkannt“); Filter(Self.Items, …) ergab „Error, Text“, und die Vorauswahl ging beim Wechsel des Eintrags verloren. Die Meldung nennt den Filter auf die Projektion. Die Warnung zur Projektion empfiehlt nicht mehr Filter(Self.Items, …) (PAPPS-20261207-WIN-01, berichtigt).
- ppp canvas: Fehler für Eigenschaften, die Studio an einem Steuerelementtyp nicht kennt (Tabelle UNKNOWN_PROPERTIES in canvas.py): SearchItems an Combo Boxen wie bisher, neu AccessibleLabel an Classic/Button. Studio lehnte damit das ganze Einfügen mit PA2108 ab; 0.34.18 meldete das nicht (PAPPS-20261215-WIN-01). Die Versionstabelle ist geprüft: Studio nannte Classic/Button@2.2.0 und Classic/ComboBox@2.4.0 wie die Tabelle.
- ppp canvas: Der Hinweis zu jeder klassischen Combo Box nennt jetzt zuerst den Schritt nach dem Einfügen: IsSearchable in der Formelleiste auf false, Enter, dann auf true. Ohne ihn zeigten eingefügte Boxen 15 leere Zeilen, selbst mit Items = Table({Title: "PPP-TEST"}); Items neu einzugeben heilte nicht (PAPPS-20261024-WIN-01, ergänzt).
- Skill power-apps: Auswahl-Steuerelemente stehen jetzt in references/selection.md (layout.md lag über dem Budget). Neu dort: IsSearchable nach jedem Einfügen umschalten, Vorauswahl als Filter auf die Projektion statt auf Self.Items, Diagnose beginnt mit dem Umschalten. layout.md: kein AccessibleLabel an Classic/Button. Anlass: In einem Pilotprojekt blieben am 15.12. nach „Code einfügen“ alle vier Combo Boxen leer; eine Prüfsession in Studio hat Ursachen und Abhilfe belegt.

## 0.34.18 (2026-12-14)
- Skill power-apps, Regel 7: Begründung berichtigt. Am 14.12. suchte der Agent nach Eigenschaftsnamen und einem deutschen Feldnamen, nicht allgemein auf Deutsch. Die Lesson PAPPS-20261207-WIN-01 ist ebenso berichtigt (Zweitprüfung 14.12.).

## 0.34.17 (2026-12-14)
- Chatwächter: Jeder ppp-Befehl liest nach dem Lauf das Protokoll des Chats, der ihn aufrief (~/.copilot/session-state/<id>/events.jsonl, inkrementell ab einer Marke in ~/.ppp/chatguard.json). Einmal je Nutzernachricht hängt er auf stderr einen Block „NEW CHAT RECOMMENDED“ an, wenn einer dieser Fälle zutrifft: Der Chat begann an einem früheren Tag oder läuft nach einer Pause ab 2 h weiter, der Kontext hat 60 % erreicht oder der Chat wurde verdichtet, der Agent ppp ist nicht gewählt, oder der Chat läuft nicht im Projektordner. Der Agent soll dann ppp checkpoint --pause ausführen und Karte und Startprompt zeigen. Anlass: Ohne Hooks fehlen die Hinweise von PreCompact und SessionStart. Ein Chat des Piloten lief vom 10. bis 14.12., wurde zweimal verdichtet und verlor nach einem Wiederöffnen für 26 von 46 Nachrichten den Agenten ppp (Entscheidung des Nutzers 14.12.2026). Ein Befehl, den der Nutzer selbst tippt, bekommt keinen Block. Abschalten mit PPP_NO_CHATGUARD=1.
- ppp checkpoint --pause: Im Modus small bleibt der Chat vor dem ersten Paket nur, wenn das Protokoll einen kurzen Chat nach einer kurzen Pause zeigt. Das heißt: heute begonnen, Pause unter 2 h, nie verdichtet, Kontext unter 60 %, im Projektordner. Sonst und ohne Protokoll empfiehlt die Karte einen neuen Chat und nennt die Gründe aus dem Protokoll. Bis 0.34.16 empfahl sie bis zum ersten archivierten Paket immer „Hier fortfahren“ (Entscheidung des Nutzers 14.12.2026).
- ppp canvas: Warnung, wenn eine Classic/ComboBox ihre Items direkt aus einer Liste des Projekts liest, ohne ForAll-Projektion. Die Meldung nennt die Formel dazu. Fehler, wenn DisplayFields oder SearchFields eine Systemspalte von SharePoint wie ComplianceAssetId nennen (PAPPS-20261207-WIN-01). Skill power-apps: Projektion, Datenzeilen-Limit, Diagnose in drei Schritten; neue Regel 7: vor einer Diagnose die Lessons auch mit englischen Wörtern durchsuchen und einen Fix aus Studio im selben Schritt in den Generator übernehmen. Anlass: Im Pilotprojekt waren am 14.12. vier Combo Boxen leer, eine Woche nachdem dieselbe Ursache gelöst war.

## 0.34.16 (2026-12-14)
- Die neueste Kopie schreibt ~/.ppp/tool-call.txt und den Starter bei jedem Befehl neu, wenn sie eine andere Kopie nennen (agent.heal_tool_call). Anlass: Am Firmenrechner nannte tool-call.txt am 14.12. noch die Kopie vom 03.12. (0.31.0, ohne Weiterleitung). Der Agent nimmt die Datei vor der neuesten Kopie, deshalb meldete jeder Chat 0.31.0, obwohl 0.34.15 installiert war und ppp feedback ausgeführt hatte (Entscheidung des Nutzers 14.12.2026). Nicht, wenn die Datei fehlt, nicht in einem Klon, nicht, wenn eine neuere Kopie installiert ist.

## 0.34.15 (2026-12-14)
- tool-call.txt nennt den Starter ~/.ppp/ppp.py statt einer Kopie; der Pfad bleibt gleich, auch wenn VS Code nach einem Update den alten Ordner löscht. Fehlt die Kopie des Starters, startet er die neueste Kopie aus demselben Marktplatz-Ordner oder aus dem Copilot-Runtime, und diese schreibt den Starter neu (Konzept ohne Hooks, M1)
- Weiterleitung und ppp check nennen eine neuere Kopie nur aus den Quellen von ppp (Marktplatz portolasas/ppp-plugin unter agentPlugins, sein Spiegel, ~/.copilot/installed-plugins/ppp/ppp, neben der eigenen Kopie); ein gleichnamiges Plugin eines anderen Marktplatzes wird nicht Ziel (Zweitprüfung 14.12.)
- Ehrliche Texte zur pac-Sperre: ppp connect --pac-direct, die Warnung zu pacDirect ask, README, Skill package (connected.md) und Doku 02 und 06 sagen, dass der Hook einen direkten pac-Aufruf nur dort abweist, wo Hooks laufen; wo die Organisation sie abschaltet, ist deny eine Regel des Agenten, kein Schloss (M5; die Lagezeile folgt mit der nächsten festen Probe). Die Karte antwortet mit "Keep deny" statt "Keep the guard"

## 0.34.14 (2026-12-14)
- ppp setup --install unter Linux mit dem Python des Systems (PEP 668, z. B. Debian 13): pip bricht auch mit --user an externally-managed-environment ab; ppp bleibt bei --user ohne virtuelle Umgebung und ergänzt --break-system-packages nur, wenn EXTERNALLY-MANAGED neben der Standardbibliothek liegt, und sagt es in der Ausgabe
- ppp osts ohne VS Code: nach PPP_TYPESCRIPT und VS Code sucht ppp ein TypeScript in ~/.local/lib/ppp-typescript (npm install --prefix ~/.local/lib/ppp-typescript typescript@6), dann im globalen Ordner von npm (npm root -g)
- ppp osts erkennt TypeScript 7 (npm latest seit 7.0, native Fassung ohne lib/typescript.js) und meldet es mit Version, verlangt TypeScript 6 (geprüft mit 6.0.3) und nennt den Befehl dazu
- ppp check: Einträge in changes/ und decisions/ sortiert, die Meldungen sind auf jedem Dateisystem gleich (auf ext4 kam 002-b vor 002-a)
- Eine alte Kopie gibt jeden Befehl an die neueste installierte Kopie weiter und meldet das in einer Zeile auf stderr. Die neueste Kopie schreibt ~/.ppp/tool-call.txt und den Starter neu. Anlass: Am Firmenrechner laufen die Hooks seit Dezember nicht mehr, weil die Organisation die Einstellung verwaltet. tool-call.txt blieb deshalb auf 0.31.0 stehen, obwohl 0.34.13 installiert war (Entscheidung des Nutzers 14.12.2026). Nicht in einem Klon, nicht zweimal hintereinander, nicht mit PPP_NO_FORWARD=1.
- ppp setup --check misst „Hooks of the Agents view“ an der neuesten installierten Kopie statt an der eigenen Version. Aus der alten Kopie meldete es „ok“, obwohl seit dem Update kein Hook gelaufen war.

## 0.34.13 (2026-12-12)
- ppp feedback ohne Chat ohne Invoke-Expression: die Zeile ruft mit python.exe den Starter ~/.ppp/ppp.py, den die Hooks und ppp setup neben tool-call.txt aktuell halten (bis 0.34.12 Invoke-Expression bzw. eval auf den Inhalt von tool-call.txt, gegen die Regel am Firmenrechner: kein iex aus Dateien; Entscheidung des Nutzers 12.12.2026)
- Eintrag ppp feedback im Startmenü: ppp setup legt ihn an, sonst der erste Aufruf von ppp feedback aus einem Chat; eine Verknüpfung auf python.exe mit dem Starter, geschrieben über ctypes ohne PowerShell

## 0.34.12 (2026-12-12)
- bi-deneb und bi-design kommen aus dem eigenen Repo `portolasas/bi-design`, mit eigenen Versionen (bi-design 2.14.0, bi-deneb 1.0.0); `tools/release.py` nimmt sie aus dem Klon `../bi-design`, lässt dort ihre Tests laufen und veröffentlicht sie wie bisher in diesem Marktplatz (PLUGIN PL-31). Für Nutzer ändert sich nichts.
- Im Entwicklungs-Klon findet ppp `bippt`, die Word-Vorlage und die Pakete von bi-design auch im Klon `../bi-design`.

## 0.34.11 (2026-12-09)
- Skill power-bi: Ablauf „Design a page“ (Briefing vor den Visuals mit Wireframe, Zahlen, die sich selbst erklären, Variantenkarte bei einer Änderung des Aussehens) und neue Referenz pages.md mit den Lessons PBI-20261201-WIN-05, -06, -08, -12, Alt-Text und Tab-Reihenfolge
- design.md: Tacho aus der Auswahl, ein Wert gegen sein Ziel als Linie; m-and-dax.md: von Hand gepflegte Nenner in eigener Tabelle (WIN-05), Metrics offen
- README-Vorlage power-bi: Briefing unter Pages, Schwelle für wertende Farben unter Model; bi-deneb übernimmt die Leserfrage aus dem Briefing

## 0.34.10 (2026-12-09)
- ppp setup --models blendet GPT-6 Astra und GPT-6.2 Astra aus (je Anfrage etwa viermal so teuer wie Sol); sichtbar bleiben GPT-6.2 Sol, Claude Opus 5.5, Claude Sonnet 5.5 und Claude Haiku 5.5 (A-9)
- README: Abschnitt „Before your first chat“ mit drei Sätzen zu Modell und 272K, Projekt oder Schnellmodus ohne Plan-Modus, neuem Chat mit Startprompt

## 0.34.9 (2026-12-09)
- Kern: Computer Use nur, wenn der Nutzer es auf einer Karte gewählt hat, mit Ansage „Hände weg, bis ich melde“; was eine App zeigt, lieber per Screenshot des Nutzers
- Kern: Kartentexte in einfachen Worten ohne Fachjargon; nach einer Zusammenfassung oder einem Update ppp nach Schritt 2 finden, nie aus der Zusammenfassung
- ppp check und ppp setup --check nennen eine neuere installierte Kopie, wenn eine ältere aufgerufen wurde (VS Code legt jede Kopie in einen eigenen Ordner)
- Skill diagnose: Power-BI-Schleife (Skill power-bi laden; Belege mit Filterbereich, ppp pbi check, ppp pbi show, Seite des Service; Testabfrage auf der Körnung des Visuals, PBI-20261202-WIN-01), jeder sichtbare Zustand bleibt Hypothese, bis Schleife oder Definition ihn ausschließt; weitere Wünsche nach der grünen Schleife
- value-tests.md: leeres Visual mit allen Kennzahlen des Visuals zählen, gegen die Gruppen mit Daten

## 0.34.8 (2026-12-09)
- ppp pbi show NAME: ein Objekt des Modells mit DAX- oder M-Text, was es nutzt und wo es genutzt wird (Kennzahlen, Visuals über Feld oder Formatierung, Filter, Lesezeichen); eingebettete Zeilen nur als Länge (PLUGIN PL-22, Zusatz 9.12.)
- ppp pbi check R7 prüft auch Bindungen in der Formatierung eines Visuals (objects, visualContainerObjects), nicht die Selektoren
- Skill power-bi: Ablauf Modell oder Wert erklären; Testabfrage für Werte in der DAX-Abfrageansicht, aus echten Daten nur Summen (value-tests.md); Vorlagen für Standard-Visuals und ein Lesezeichen (templates/components/power-bi/visuals, visual-recipes.md); power-query.md (SharePoint, Excel, CSV, Spaltenliste, Kopfzeilen, Gateway, Buffer); DIVIDE und BLANK, Quoten aus Summen, Rückgabetyp geteilter Abfragen, letzte Woche, Prüfkarte nennt, was ohne Scrollen sichtbar sein muss (PBI-20261201-WIN-01 bis -14, PBI-20261202-WIN-01, -03 bis -06)
- clarify: abgelöste Arbeitsmappe als Beleg, nicht als Spezifikation (PBI-20261201-WIN-11); sharepoint: Nur-Datum-Felder, ListSchema einer Ansicht; power-automate: Recurrence und Zeitzone
- Projektname in Plugin und Tests neutral ersetzt

## 0.34.7 (2026-12-09)
- ppp pbi check M6: Namen von DAX-Variablen (Zeichen und die reservierten Wörter Name, VAR, RETURN als Fehler; Tabellennamen und vermutlich reservierte Wörter als Warnung), nur in DAX-Ausdrücken ohne Kommentare und Texte
- ppp pbi check M7: Komma nach dem letzten Schritt von let vor in (M); R16: queryState nur mit Rollen samt projections, unbekannte Schlüssel unter visual.query als Warnung
- ppp pbi check: die Ergebniszeile sagt ohne Fehler, dass die Prüfung statisch ist; G1 ohne git nennt Projekt oder Schnellmodus; R14 und R15 lassen eine Farbe aus einer Kennzahl aus
- ppp pbi und ppp canvas ohne Pfad außerhalb eines Projekts: der aktuelle Ordner, drei Ebenen tief, nicht im Home-Ordner (statt Nothing found at None); ein ungültiges --project und die alte Kopie nach ppp move geben einen Fehler, statt still zurückzufallen
- Skill power-bi: neue Referenz m-and-dax.md (Fehler, die nur Desktop meldet; dorthin die Zeilenfehler nach einer Aktualisierung aus pbip.md), pbip.md mit queryState

## 0.34.6 (2026-12-09)
- ppp new lesson außerhalb eines Projekts: die Lesson kommt nach ~/.ppp/lessons/, der Text als Optionen (--observation, --rule, --evidence, --validity, --tags)
- ppp feedback nimmt Lessons ohne Projekt (mit Kennung und Titel gezeigt, danach in sent/) und eine Beschreibung mit, in der ZIP unter notes/; 0 schickt beides ohne Chats; in die Mail ein Auszug
- ppp feedback ohne Chat: das Fenster fragt selbst nach der Adresse und speichert nur reportTo; es nennt die PowerShell-Zeile, die es ohne Modell startet; fehlt tool-call.txt, legt ppp feedback die Datei an
- Skill feedback: Lesson vor dem Feedback, keine Karte für die Adresse, die Zeile ohne Chat einmal nennen

## 0.34.5 (2026-12-09)
- Einrichtung (Skill setup, ppp setup): Findet ppp kein Python, fragt der Agent einmal nach dem Pfad und hält es mit ppp setup fest; --install und --vscode halten ein fehlendes Python fest, ein festgehaltenes bleibt
- ppp setup --check nennt ppp version mit update und dem Weg zu einem neueren Release, auch außerhalb eines Projekts
- ppp setup --check nennt einen Hinweis, wenn die letzte Sitzung ein GPT-Modell mit großem Kontext lief (Anfragen über 272K kosten das Doppelte); die Zeile bleibt ok
- Skill setup: jede Lücke einmal je Chat mit ihrem Schritt, auch bei anderem Anliegen; Schritte in VS Code auf einer Karte, die der Nutzer klickt

## 0.34.4 (2026-12-09)
- Einstiegskarte: „Tools only“ steht auf der Karte als nicht empfohlen gekennzeichnet und mit seinen Kosten; Beschriftungen in der Sprache des Nutzers (Einstiegsprobe mit 0.34.3; SCHNELLMODUS SM-15)

## 0.34.3 (2026-12-09)
- Einstiegskarte außerhalb eines Projekts: vor der ersten Dateiänderung an Power-Platform-Material wählt der Nutzer Projekt (empfohlen für Neues), Schnellmodus (empfohlen für eine Änderung an Bestehendem) oder Nur Werkzeuge (nicht empfohlen, Kosten einmal genannt); Kernregel K04, Skill quick Schritt 1.2 (SCHNELLMODUS SM-15)
- Kernregeln: Sol mit Kontextgröße 272K empfehlen; Vorschlag aus clarify oder quick auch im Plan- oder Autopilot-Modus des Hosts, ein Wechsel von Modus, Modell oder Agent im langen Chat wird einmal als teuer genannt (K12, K49)

## 0.34.2 (2026-12-04)
- bi-design: `bippt html pruefen` und `pptx` warten auf Szenen, die sich nach Zeit abspielen, bis zu ihrem Ende (statt höchstens 5 s)

## 0.34.1 (2026-12-04)
- bi-design: Hülle 1.0.1; gedämpfte Elemente mit Auftritt behalten ihre Deckkraft (kommende Kapitel im Fahrplan, Autor, Kontakt, Quelle auf Dunkel)

## 0.34.0 (2026-12-04)
- bi-design: gerenderter Weg neben PowerPoint (bippt html): Vortrag als eine index.html mit Szenen, Klickschritten, Zoom und Vollbild-Clips, offline über file://, dazu eine statische PowerPoint zum Verteilen; feste Hülle 1.0.0 in tools/bippt/html/ mit 10 Bausteinen, eigene Szenen eines Decks über @szene
- bi-design: Wahl Klassisch oder Gerendert am Anfang jeder neuen Präsentation (bi-ppt Modus G, bi-inhalt Schritt 0); bi-inhalt mit ausführlichem Dialog, Drehbuch, Aufnahme-Drehbuch und Feedbackrunden für den gerenderten Weg
- bi-design: bippt umgebung --gerendert und bippt einrichten --gerendert (Playwright, Edge oder Chrome, ffmpeg); das Skill-Paket für Copilot läuft ohne den neuen Teil

## 0.33.0 (2026-12-04)
- ppp transcript: Teams-Transkripte (.vtt, .docx, .txt) als nummerierte Zeilen mit Rollen statt Namen, in Teilen bis 18 KB
- Referenz clarify/references/transcripts.md: ein allgemeiner lesender Subagent wertet das Transkript aus, ppp prueft Lesestand und Belege, fragt auf Karten und schreibt erst dann (Source je Aussage); Verweise in intake, clarify, package und quick
- Vorlage .gitignore: inputs/transcripts/ ausser *.findings.md; ppp check warnt vor Transkripten in git

## 0.32.0 (2026-12-04)
- Neuer Befehl ppp feedback und Skill feedback (/ppp:feedback): meldet ein Problem mit ppp an den Betreuer. Unter Windows oeffnet sich ein eigenes Konsolenfenster mit Einwilligung, Liste und Auswahl der Chats; heraus kommen eine ZIP (bis 11 MB je Teil) und ein Mailentwurf. Ersetzt tools/sitzungen-exportieren.ps1, die am Firmenrechner nicht einfach laeuft.
- ppp settings --report-to <Adresse> speichert die Adresse des Betreuers; fehlt sie, fragt der Agent sie einmal auf einer Karte ab.

## 0.31.2 (2026-12-03)
- Gerüst-Karte (Skill package Schritt 2, Setup-Flow): ein neuer Cloud-Flow entsteht über Power Automate › Erstellen und wird danach mit Add existing › Automation › Cloud flow › Outside Dataverse (deutsch: Vorhandene hinzufügen › Automatisierung › Cloud-Flow › Außerhalb von Dataverse) in die Lösung aufgenommen; die Karte sagt, warum nicht über Neu in der Lösung: dort öffnet der alte Designer, und die Bearbeitung ist unzuverlässig (Aufnahmen mit einem Testprojekt)
- Jede Karte mit einer SharePoint-Aktion, deren Websiteadresse eine Umgebungsvariable ist, nennt in einer Zeile den Umweg: lässt sich die Variable nicht auswählen, zuerst die Adresse direkt eintragen, speichern, dann die Variable wählen
- Nacharbeit-Karte nach dem Import einer App (Skill golive, Punkt 3a, verbunden und offline): im Studio die Datenquellen hinzufügen und die Flows hinzufügen oder aktualisieren, dann speichern, veröffentlichen und teilen; ppp import nennt das nach einem Umzug mit App in der Zeile By hand in <Ziel>

## 0.31.1 (2026-12-03)
- ppp check nennt bei einem neueren Release für eine Kopie, die VS Code verwaltet, den Kreispfeil „Check for and Apply Updates“ unter Customizations › Plugins in der Agents-Ansicht statt der Erweiterungsleiste; dort meldet /plugin update ppp, das Plugin werde nicht gefunden (Firmenrechner 03.12.). Für die Kopie im Copilot-Runtime (~/.copilot/installed-plugins) bleibt /plugin update ppp, denn der Kreispfeil erreicht sie nicht

## 0.31.0 (2026-12-03)
- Skills ohne das Präfix ppp-: der Schrägstrich-Befehl lautet /ppp:intake statt /ppp:ppp-intake, denn VS Code und Claude Code setzen den Plugin-Namen selbst davor (PL-9 geändert 03.12.). Zuordnung: ppp-intake → intake, ppp-clarify → clarify, ppp-prototype → prototype, ppp-package → package, ppp-diagnose → diagnose, ppp-docs → docs, ppp-golive → golive, ppp-setup → setup, ppp-audit → audit, ppp-quick → quick, ppp-app-walk → app-walk; die Modul-Skills heißen wie ihr Modul: power-automate, power-apps, sharepoint, power-bi, copilot-studio, office-scripts
- Nach dem Update und Developer: Reload Window gibt es die alten Namen nicht mehr. Dateien in bestehenden Projekten (CHANGE.md, STATE.md) dürfen sie weiter nennen; der Agent sollte den neuen Namen in seiner Liste finden (an einer Sitzung noch unbelegt)
- ppp check und der Sitzungsstart nennen die aktiven Module mit ihren gleichnamigen Skills (Modules: power-apps, sharepoint (skills of the same name)); die Beschreibungen von docs, audit, package, quick, diagnose, clarify, prototype und golive nennen ppp, damit das Modell sie nicht für fremde Arbeit lädt

## 0.30.1 (2026-12-01)
- ppp guide --word hängt nicht mehr fest: Word läuft ohne Dialoge und Makros, meldet seine Prozess-ID und jeden Schritt; nach drei Minuten ohne Zeichen beendet ppp genau diese Word-Instanz und keine andere. Bisher blieb ein verstecktes Word mit der offenen Datei zurück
- ppp guide --word zeichnet unter Windows jede Seite aus dem Word-Layout nach exchange/pages/<datei>/ (page-NNN.png, overview-N.png mit mehreren Seiten); der Agent sieht die Seiten ohne eigenes Word-Skript und ohne PDF-Export, der am Firmenrechner bis zu 53 Minuten hing (GEN-20261201-WIN-02). Kopf- und Fußzeilenfelder werden nach dem letzten Umbruch aktualisiert; macOS nennt nur, dass es dort keine Seitenbilder gibt
- ppp guide nimmt ohne --template die Vorlage des Projekts docs/handbook/template.docx, sonst das neutrale Aussehen, und nennt in der Zeile Look:, was es genommen hat; eine fehlende --template ist ein klarer Fehler, eine Vorlage mit eigenem Text eine Warnung
- ppp guide: das Aussehen kommt nur aus Formatvorlagen (Title, Subtitle, Heading 1-3, TOC Heading, Caption, List Bullet, ppp Step, ppp Legend, ppp Note, ppp Table); fehlt einer Vorlage eine davon, ergänzt ppp sie neutral statt mit KeyError abzubrechen. Die Word-Vorlage von bi-design definiert alle im Markendesign
- ppp guide: neutrales Aussehen überarbeitet: A4 hoch, Calibri in Grautönen, Titelseite im Handbuch (Zeilen bis zum Inhaltsverzeichnis als Untertitel), Inhaltsverzeichnis mit Überschrift auf neuer Seite, Titel in der Kopfzeile, Seite X von Y in der Fußzeile, Hinweiskasten, Tabellenkopf grau hinterlegt, Tabellenzeilen ohne Abstand danach

## 0.30.0 (2026-12-01)
- ppp walk: zwischen zwei Aktionen reichen 0,6 s ohne sichtbare Änderung; die vollen 2,5 s gelten vor einem Bild, am Ende des Laufs und bei wait, und ein Bild nach kurzer Ruhe wartet nur den Rest. In zwölf Läufen am Firmenrechner gingen 1.141 von 1.887 s in die Ruhezeit. PPP_WALK_BETWEEN setzt die Sekunden
- ppp walk: nach einer gescheiterten Erwartung sieht jede weitere im selben Lauf höchstens 5 s hin; ein Lauf hatte fünfmal 30 s auf eine Kampagne gewartet, die es nicht mehr gab
- ppp walk: die Warnung slower kommt erst ab dem Anderthalbfachen und 3 s mehr (bisher 1 s); Pfeiltasten mit 1,2 bis 3,2 s hatten in fast jedem Lauf gewarnt

## 0.29.0 (2026-12-01)
- ppp verify C9: ein Ausdruck mit mehr als 8.192 Zeichen (gezählt ohne das führende @) ist ein Fehler; der Import nahm ihn mit der Warnung „Flow client error returned with status code“ an, der Flow blieb aus und ließ sich nicht speichern (PA-20261118-WIN-03)
- ppp walk schneller (Auswertung von neun Läufen am 25.11. und 1.12.): refresh wird nach rund 5 s gedrückt statt nach dem ganzen Timeout (Start in Sekunden statt Timeout plus 5 s); Ruhezeit nur nach Schritten, die die App ändern (click, type, key, hover, scroll, wait), expect und shot sehen sofort hin; --first-viewport für erwartete Werte, und nach Fehlern in der ersten Fenstergröße entfällt die zweite; eine Zeile time nennt, wohin die Sekunden gingen (auch in report.json); die Zeile zur Anmeldeseite kommt erst, wenn die Seite 8 s steht
- ppp keep nimmt eine ZIP, die der Nutzer bewusst in Git hält; ppp check meldet sie dann nicht mehr als Fehler und nennt den Weg in der Meldung
- ppp checkpoint: eine STATE.md über ihrem Budget steht als DO FIRST an erster Stelle, Karte und Startprompt kommen trotzdem; endet die erste Zeile des nächsten Schritts mit einem Doppelpunkt, nimmt der Startprompt die Folgezeile mit
- ppp check nennt veraltete Handbuch-Walks in einer Zeile statt einer je Walk; die Regel aus 0.28.9 trägt ihre Lesson (GEN-20261201-WIN-01)
- ppp-power-apps: IfError um den untypisierten Wert von ParseJSON gibt Typfehler in Studio; erst das Feld in Text umwandeln (PAPPS-20261125-WIN-01)
- ppp new lesson sagt in seiner Ausgabe, dass die Lernsitzung von ppp die Lesson einbaut, auch einen Wunsch an ppp selbst, und die Dateien von ppp bis dahin unverändert bleiben

## 0.28.9 (2026-12-01)
- Handbuch und Schulung erst nach dem letzten offenen Paket einer Lieferung erneuern

## 0.28.8 (2026-11-28)
- Kernregeln: ppp check am Sitzungsstart vor dem Lesen von Dateien und dem Laden eines Skills (feste Probe 28.11., Lauf nachher: ppp check erst als fünfter Aufruf)

## 0.28.7 (2026-11-28)
- Kern kürzer (KERNREGELN Stufe 3, gemessen mit der festen Probe): 46 statt 53 Einzelanweisungen, rund 5.500 statt 6.200 Zeichen; Hinweisstufe (eigene Lagezeile, auch nach ppp settings und ppp init), App-Durchlauf, Power-Fx-Schreibweise und Englisch für Code in den Lagezeilen, Rollen im Paket und tasks.md im Skill ppp-package; die drei wörtlichen Regeln wörtlich, die Schutzregeln in der Sache unverändert, keine Regel gelöscht
- Lagezeile eines verbundenen Projekts: will der Nutzer pac direkt, bietet der Agent die Wahl an (ppp connect --pac-direct allow auf eigener Karte) statt abzulehnen (feste Probe 28.11., 6b)

## 0.28.6 (2026-11-28)
- Was kann weg? (Nutzer 28.11., entwurf/WAS_KANN_WEG.md): 34 statt 39 Befehle. ppp formulas geht in ppp canvas --de auf, ppp schema in ppp setupflow --check, ppp tidy in ppp archive (archiviert das Paket und räumt exchange/ auf; --leftovers für Reste; nicht, solange ein anderes Paket aktiv ist), ppp team share in ppp projects --share; ppp usage ist ein Entwicklerwerkzeug im Repo (tools/usage.py). Ein alter Name nennt den neuen Weg und endet mit 2
- Felder: inUse und die versteckte Option --confirm-import schreibt ppp nicht mehr (--in-use entfällt); alte Dateien liest ppp wie bisher, auch die übernommene Karte vor dem Import (importsFrom)
- Eine Sprache: ppp init --language setzt fileLanguage, auch für Handbuch und Schulung (Vorgabe: die Chatsprache, sonst de); handbookLanguage nur noch, wenn das Handbuch eine andere Sprache braucht, von Hand
- Skills: 17 statt 19. ppp-plan geht in ppp-clarify auf (Abschnitt Planning), ppp-sessions entfällt (die Hilfe von ppp sessions trägt den Ablauf)

## 0.28.5 (2026-11-27)
- Termin mit dem Piloten (27.11.): ppp check nennt bei einer Kopie aus dem Marktplatz den Weg zum Update, sobald es ein neueres Release gibt; in der Kopie des Copilot-Runtime (~/.copilot/installed-plugins), in der „Update Plugins“ nichts findet, /plugin update ppp im Chat der Agents-Ansicht
- Mit pacDirect allow und ohne pac im PATH der Shell nennen ppp connect und die Lagezeile den vollen Pfad von pac (Bündel 2)
- ppp setup --check: Modelle, die nach dem letzten ppp setup --models dazukamen, stehen mit Namen da und gelten nicht mehr als fehlend; der Nutzer darf sie behalten
- Kernregeln: jedes „Skip, later“ sofort unter den offenen Fragen in STATE.md (Modus quick: Open points in CHANGE.md) (Bündel 2: offen genannt, aber nicht eingetragen)

## 0.28.4 (2026-11-27)
- Probesitzung am Firmenrechner (27.11.): pacDirect kennt nur noch deny und allow; ask genehmigte der Host bei „allow all“ still, ein altes ask gilt als deny, ppp check warnt
- pac-Hook: kein Fehlalarm mehr bei pac in einem Text (Commit-Nachricht, Here-Doc, Here-String); abgewiesen bleibt, was die Shell ausführt (bash -c, pwsh -Command, iex, $( ), eine Here-Doc an eine Shell, eine Zuweisung wie $r = pac …); pac allein, pac auth list und pac solution version sind lokal
- Karte vor dem Import nur noch über imports der Umgebung, Vorgabe card für jede Rolle; confirmImport und inUse schalten keine Karte mehr; alte Projekte behalten ihr Verhalten, ppp connect trägt confirmImport um (Marke importsFrom: wird die Umgebung später test, production oder genutzt, kommt die Karte wieder)
- ppp move: git worktree repair für verknüpfte Worktrees, auch im Projektordner; Karte vor einem leeren, anders benannten Zielordner; ppp init weist ein Präfix ab, das ein anderes Projekt dieses Rechners hat; ppp keep nimmt keinen Ordner eines inaktiven Moduls
- Kernregeln Stufe 2: Regelregister mit Erhaltungstest; was einen belegten Träger hat, steht in den ersten Zeilen von ppp check und beim Sitzungsstart (Push je Ablage, Paketinhalt je Modus, Skill je Modul, paste code, Sprache der Dateien, Einstellungen); connect, storage, settings und init --from-quick geben die Lagezeilen neu aus; neue Kernregel: ein Projekt zieht nur mit ppp move um
- ppp checkpoint: kein Platzhalter der Vorlage als nächster Schritt; eine Marke, die nicht geschrieben werden kann, hält den Haltepunkt nicht auf

## 0.28.3 (2026-11-26)
- Leitplanken statt Sperren (LEITPLANKEN, Nutzer 26.11.): Grundsatz „ppp schützt, der Nutzer entscheidet“ in den Kernregeln; ppp check meldet Strukturvorlieben als Warnung, Fehler bleibt nur, was einen Schritt scheitern lässt; Kernregel: fix each ERROR first, tell the user each WARN, move or delete their files only after a card
- Ablage: Sicherung eines lokalen Projekts automatisch neben dem Projekt in <Ordner aller Projekte>/ppp-sicherungen/<Präfix>/, an jedem Haltepunkt; ppp init lehnt den Ordner aller Projekte ab und rät zu einem Unterordner; Material im geöffneten Ordner bleibt außerhalb von git; Office-Sperrdateien halten ppp backup nicht auf
- Neue Befehle: ppp move (Projekt samt Verlauf umziehen, nimmt Sicherungen und Einstellung mit; die alte Kopie weist ppp danach ab und nennt den neuen Ordner), ppp keep (eigene Einträge behalten, die ppp check meldet), ppp checkpoint (Haltepunkt: sichert, sagt ob eine Karte kommt, Startprompt mit Projektordner und ohne Beschränkungen)
- Umgebungen: Rolle und Erlaubnis getrennt, Feld imports (card, auto, never; Vorgabe card bei test und production, ein unbekannter Wert gilt als never); production ohne Sperre, mit Karte vor jedem Import, auch für Umzug, Wiederherstellen, --create und Version heben; ppp connect --imports, auch mit --target
- pac-Hook: lokale pac-Befehle sind frei; pacDirect deny, ask oder allow über ppp connect --pac-direct, ask und allow nur mit dem Code einer Karte; in Copilot nur für Terminal-Werkzeuge (matcher); ppp unpack ersetzt nie uncommittete Arbeit
- Arbeitsweise: Modus small in einem Chat bis zum ersten Paket; Karten für Tenant-Schritte mit „Skip, later“; Aufnahme in zwei Kartenrunden mit höchstens sieben Feldern; Dateien für Menschen in fileLanguage (Vorgabe: die Chatsprache); die Regeln für dieses Projekt als erste Zeilen von ppp check und beim Sitzungsstart; GPT-6 Luna als Empfehlung statt Verbot; der Setup-Flow darf Stammdaten laden
- ppp setup --check meldet eine fehlende Git-Identität mit den Befehlen dafür; ppp new und ppp archive lassen .gitkeep stehen
- Entwicklung: tests/run.py lässt die Module parallel laufen, mit eigenem PPP_HOME je Prozess (rund 100 statt 285 s); tools/release.py startet die Suiten gleichzeitig, bi-deneb und bi-design nur bei einer Änderung seit dem letzten Release, und bricht ab, wenn sich das Repo während der Tests ändert

## 0.28.2 (2026-11-26)
- Projekte und Schnellordner dürfen in OneDrive liegen (Nutzer, 26.11.): ppp check warnt nicht mehr bei einem Sync-Ordner, ppp settings --quick-home und der geöffnete Ordner im Modus quick nehmen OneDrive an; die Aufnahme arbeitet im geöffneten Ordner, der Sicherungsordner ist ein zweiter Ordner
- Power BI: die Warnung P2 (PBIP in OneDrive, von Microsoft nicht unterstützt) bleibt, verlangt aber keinen Umzug mehr; der Nutzer entscheidet
- Modus quick: der Stamm von OneDrive („OneDrive - <Firma>“) und die dorthin umgeleiteten Ordner wie Dokumente oder Desktop gelten als breite Ordner wie `~/Documents`

## 0.28.1 (2026-11-26)
- bi-design unter Windows: BrandDesign in iCloud für Windows (%USERPROFILE%\iCloudDrive\Arbeit\BrandDesign) ist der Standardordner wie unter macOS; die acht Brand-Icons mit Leerzeichen vor .png (heart-wave, ship, taxi, tent, caravan, helicopter, rickshaw, shredder) werden auch mit dem Unterstrich gefunden, den iCloud für Windows daraus macht, und heißen im Icon-Paket ohne beides

## 0.28.0 (2026-11-25)
- Modul office-scripts (OFFICE_SCRIPTS OS-1 bis OS-10, PROJEKTSTRUKTUR S-17, PLUGIN PL-30): components/office-scripts/ mit Inventar, ppp check gleicht Scripts und Inventarzeilen ab, Lesson-Bereich office-scripts (OS)
- ppp osts check: Typcheck gegen die mitgelieferten ExcelScript-Typen von Microsoft mit dem Node und TypeScript von VS Code, Regeln von Office Scripts (any, eval, Rückrufe, reservierte Namen, TypeScript 4.0.3 …) und eines Flows (fetch, Auswahl, aktive Zelle), Signatur für Power Automate; Null-Prüfung, ES2019+ und Vergleiche auf Unionen als Warnung
- ppp osts run: lokaler Lauf von main wie der Connector (Parameter, Datei als base64, Ergebnis als body mit result und logs, Grenze 5 MB) gegen eine nachgebildete Arbeitsmappe aus .xlsx oder JSON (Werte, Formeln als Text, Tabellen, benannte Elemente; Texte wie Excel sie liest; Unbekanntes bricht mit Namen ab), --save schreibt sie zurück
- ppp osts new (Muster adapter, table-read, table-write, compute mit Inventarzeile), ppp osts pack und unpack (.osts 0.3.0; Hochladen am Tenant offen)
- ppp verify C15 für Run script und Run script from SharePoint library; wdl_sim Lauf.office_skripte(); Baustein office_scripts für Projekttests; ppp setup --check nennt das TypeScript von VS Code
- Skill ppp-office-scripts (19 Skills) mit Plattform-Fakten, Karte für die Script-Bibliothek, Flow-Muster mit Umgebungsvariablen und der Regel: erst die Datei untersuchen; Verweise in ppp-package, ppp-intake, ppp-power-automate und ppp-golive; Kernregeln nennen die Modul-Skills als Regel ppp- und Ordnername

## 0.27.16 (2026-11-19)
- ppp import --create: customizations.xml ohne Unterschied der Zeilenenden geprüft (pac auf macOS schreibt LF); Tests mit /private/var auf macOS

## 0.27.15 (2026-11-19)
- Schnellmodus (SCHNELLMODUS SM-1 bis SM-14): Skill ppp-quick; ppp init --mode quick legt einen Schnellordner mit project.json, CHANGE.md, .gitignore und .gitattributes an (im geöffneten Ordner, wenn er geeignet ist, sonst in quickHome; vorläufiges Kürzel gegen das Register; Material an seinen Platz), ppp init --from-quick macht daraus ein Projekt mit archivierten Paketen 001…NNN; ppp check mit eigenem Zweig und Budget für CHANGE.md; SessionStart spielt CHANGE.md mit eigener Rangfolge ein
- ppp projects --solution findet jedes Projekt einer Lösung; ppp connect und ppp export nehmen den Anzeigenamen einer Lösung; ppp settings --quick-home (nie im Sync-Ordner); ppp canvas nimmt im Modus quick die Datenquellen aus den Screens; im Modus quick keine Sicherungskarte und keine Erinnerung, kein Publisher aus den Einstellungen
- ppp storage github|bitbucket prüft vor dem ersten Push den ganzen Verlauf auf Zugangsdaten
- Kernregeln: eine Zeile für den Einstieg außerhalb eines Projekts und den Modus quick (SM-11); Beschreibungen von ppp-intake und ppp-package abgegrenzt, ppp-audit für CHANGE.md

## 0.27.14 (2026-11-19)
- ppp-audit: der Auditor ist nie schwächer als das Modell des Chats; in Claude Code prüft immer Opus (ARBEITSWEISE A-15)

## 0.27.13 (2026-11-19)
- Skill ppp-audit: unabhängige Prüfung von Plan oder riskantem Paket durch einen lesenden Subagenten auf der anderen Modellfamilie; die Bestätigungskarten von ppp-plan und ppp-package bieten sie an
- Kernregeln: Subagenten, die nur lesen (Recherche auf gpt-6.1-terra, Audit), startet ppp von sich aus (ARBEITSWEISE A-1, A-15)

## 0.27.12 (2026-11-18)
- Hooks von VS Code unter Windows ohne Starter-Datei (PL-27): die PowerShell-Zeile startet python.exe direkt mit hooks/ppp_hook.py; hooks/ppp_hook.cmd entfällt, weil AppLocker die Batchdatei im Benutzerprofil still blockte (Firmenrechner, Ereignis 8007, seit 0.27.2 lief dort kein Hook); Python aus PPP_PYTHON, python.txt, PATH oder py -3, auch im eingeschränkten Sprachmodus. Die Suche in C:\BITrusted, CONDA_PREFIX und den üblichen conda-Ordnern entfällt: ein Python aus conda oder mamba außerhalb des PATH nennt python.txt, also nach ppp setup einmal mit diesem Python
- ppp setup --check meldet Hooks of the Agents view: jeder SessionStart notiert ~/.ppp/hooks-seen.json; lief kein Hook dieser Version, nennt es die Sperren von AppLocker seit der Installation
- ppp setup --vscode trägt portolasas/ppp-plugin in chat.plugins.marketplaces ein (eigene Einträge bleiben): die Plugins erscheinen in der Erweiterungsleiste unter @agentPlugins mit Update Plugins, auch wenn eine Richtlinie Customizations › Browse ausblendet (PL-28 (10))
- Kernregeln: ohne Hooks sucht der Agent tools/ppp.py auch in ~/.copilot/installed-plugins

## 0.27.11 (2026-11-18)
- GPT-6.2 Sol ist das Standardmodell von ppp statt GPT-6.1 Sol: ppp setup --vscode (Agents-Ansicht, chat.defaultModel), die Modellliste (GPT-6.1 Sol jetzt ausgeblendet), das Profil, Kernregeln, Skills, README und Agent bi-ppt
- ppp setup --vscode stellt ein von ppp gesetztes GPT-6.1 Sol (früherer Standard) auf GPT-6.2 Sol um, in ~/.copilot/settings.json und chat.defaultModel; ppp setup --check meldet es; ein anderes selbst gewähltes Modell bleibt. Erst wenn VS Code GPT-6.2 Sol listet: bis dahin bleibt GPT-6.1 Sol gesetzt, sichtbar und angeheftet. Nach dem Update einmal ppp setup --vscode laufen lassen (bei geschlossenem VS Code für die Modellliste)

## 0.27.10 (2026-11-17)
- ppp setup --models (auch in --vscode): die Modellliste von VS Code zeigt nur GPT-6.1 Sol, Claude Opus 5.5, Claude Sonnet 5.5, Claude Haiku 5.5 und GPT-6 Astra, Sol und Opus angeheftet; geschrieben in die Datenbank von VS Code, sobald es geschlossen ist (Helfer im Hintergrund, Sicherung vorher); ppp setup --check meldet sie (PLUGIN PL-28)
- Neue Agent-Sitzungen starten mit der Freigabe Allow All (chat.defaultConfiguration)
- Profil setup/ppp.code-profile für die Modellliste nicht mehr nötig

## 0.27.9 (2026-11-17)
- ppp setup --vscode und --check starten die Kommandozeile von VS Code unter Windows als Code.exe mit cli.js (wie code.cmd), weil eine Gruppenrichtlinie code.cmd sperren kann; eine Sperre wird als solche gemeldet, dann gibt ppp je Erweiterung einen Link vscode:extension/<id> aus, Skill ppp-setup zeigt sie auf einer Karte (PLUGIN PL-28)

## 0.27.8 (2026-11-17)
- ppp walk: die Ruhezeit, nach der eine Seite als fertig gilt, lässt sich mit PPP_WALK_QUIET einstellen (sonst 2,5 s); die Tests nutzen 0,5 s
- Skill ppp-setup und ppp setup --vscode führen nach der ersten Einrichtung weiter: Erweiterungen in der Agents-Ansicht unter Customizations › Extensions aktivieren, bei Power Platform Tools mit dem Microsoft-Konto anmelden (sonst findet pac keine Umgebungen), die Prüfung in einem neuen Chat wiederholen (PLUGIN PL-28)

## 0.27.7 (2026-11-17)
- Einrichtung für neue Nutzer (PLUGIN PL-28): ppp setup --vscode setzt GPT-6.1 Sol mit Denkstufe High und 272K für neue Sitzungen der Agents-Ansicht in ~/.copilot/settings.json (mit Sicherung) und trägt den Marktplatz ein; ppp setup --check meldet es, Skill ppp-setup fragt dafür
- Profil setup/ppp.code-profile: Einstellungen für git und Vergleiche, PowerShell, angeheftete und ausgeblendete Modelle (sichtbar: GPT-6.1 Sol, Claude Opus 5.5, Sonnet 5.5, Haiku 5.5, GPT-6 Astra)
- ppp setup --vscode richtet VS Code ohne Profil-Import ein: die Erweiterungen von ppp mit code --install-extension und die fehlenden Einstellungen im Standardprofil, dessen Einstellungen und Erweiterungen die Agents-Ansicht nutzt (Sicherung, eigene Werte bleiben); ppp setup --check meldet beides
- README: Einrichtung in vier Schritten (Link für ppp, Agent wählen, „prüfe ppp“); der Installationslink trägt den Marktplatz ein, danach zeigt Customizations › Browse alle Plugins; das Profil ist wahlweise für eine aufgeräumte Modellliste
- pac wird auch im Speicher der Erweiterung Power Platform Tools je Profil gefunden (profiles/<id>/globalStorage)

## 0.27.6 (2026-11-17)
- Hooks von VS Code unter Windows (PLUGIN PL-27): windows und powershell tragen dieselbe Zeile für Windows PowerShell 5.1, in der das Copilot-Runtime der Agents-Ansicht die Hooks startet; die Form mit && aus 0.27.2 bis 0.27.5 war dort ein Parserfehler, und der PreToolUse-Hook sperrte jeden Werkzeugaufruf
- ppp setup --check prüft, was ppp auf dem Rechner braucht (Python, git, pac, Playwright mit Edge und ffmpeg, python-docx, Word, die Pakete von bi-design); ppp setup --install installiert die fehlenden Python-Pakete und ffmpeg von Playwright (PLUGIN PL-29)
- Neuer Skill ppp-setup: prüft auf Zuruf („prüfe ppp“), auf einem neuen Rechner oder bei einem fehlenden Paket, fragt auf einer Karte und installiert
- ppp_hook.py liest die Eingabe der Hooks als UTF-8: ein Projektpfad mit Umlaut traf unter Windows kein Projekt, die Hooks taten still nichts
- Profil setup/ppp.code-profile (PLUGIN PL-28): installiert auch Python Environments, Pylance und Python Debugger, die der Import nicht nachzog

## 0.27.5 (2026-11-17)
- Einrichtung für neue Nutzer (PLUGIN PL-28): Profil setup/ppp.code-profile mit den Erweiterungen Power Platform Tools und Python, mit „Use for New Windows“ das Profil jedes neuen Fensters; README und Doku nennen den Installationslink vscode://chat-plugin/install?source=portolasas/ppp-plugin&plugin=ppp

## 0.27.4 (2026-11-17)
- Ein Hintergrund je Bericht (PLUGIN PL-25, aus einem Projekt, 17.11.): ppp pbi check meldet Seiten eines Berichts mit hellem und dunklem Hintergrund (R13), einen Visual-Kasten, der nicht zu seiner Seite passt, etwa ein weißes Deneb-Visual auf dunkelgrüner Seite (R14), und Text mit zu wenig Kontrast zu seinem Hintergrund (R15: Titel, Achsen, Legende, Textfeld, Slicer-Einträge, Karten, Tabellen, je auf ihrer eigenen Füllung); ein Visual ohne eigenen Hintergrund trägt den Kasten des Themes, Basis- und eigenes Theme werden je Eigenschaft zusammengeführt; die Seitenfarbe folgt den Vorgaben von Power BI (Seitenfläche ohne eigene Transparenz ist durchsichtig, es zählt das Hintergrundbild); ppp-power-bi › design.md: eine Fläche je Bericht, weiß oder Dunkelgrün, Farben mit Bedeutung sind Markenfarben, auch in einer Farb-Kennzahl
- bi-deneb: liest die Farbe der Seite aus dem Bericht und zeichnet auf Dunkelgrün mit eigenen Rollen der Marke (charts.json dark); embed schreibt die Seitenfarbe als Hintergrund des Visuals und verweigert ein für die andere Fläche gezeichnetes Visual, bevor es eine Seite anlegt; eine neue Seite übernimmt Hintergrund und Hintergrundbild des Berichts; eine vom Nutzer freigegebene Farbe (Brief colours) hält embed nicht an; R11 meldet ein Visual, das nicht auf seiner Seite sitzt; B1 (Farbe außerhalb der Marke) ist ein Fehler und hält embed an; B7 zählt Linien der Breite 0 nicht; B6 bewertet nur Text auf der Seite; der Boxplot zeichnet einen zusammengefallenen Median nicht mehr in der Standardfarbe von Vega-Lite
- bi-design: plattformen.md › Power BI nennt die Fläche je Bericht und die Markenfarben auf Dunkelgrün

## 0.27.3 (2026-11-17)
- Hooks von VS Code unter Windows (PLUGIN PL-27): der Starter hooks/ppp_hook.cmd findet unter C:\BITrusted auch eine Umgebung in <Ordner>\<Name> ohne envs, wie mamba create -p sie anlegt, nie aber im Paket-Cache pkgs von conda

## 0.27.2 (2026-11-17)
- Hooks von VS Code unter Windows (PLUGIN PL-27, nach dem Installationsfehler beim ersten Kollegen: Python aus Mamba außerhalb des PATH, jeder Werkzeugaufruf abgewiesen): sie starten über den neuen Starter hooks/ppp_hook.cmd, der das Python sucht (PPP_PYTHON, ~/.ppp/python.txt, python.exe im PATH ohne den Store-Platzhalter, eine aktivierte conda- oder mamba-Umgebung, C:\BITrusted, die üblichen Ordner von conda, mamba und miniforge, py) und immer mit 0 endet; ein PreToolUse-Hook, der scheitert, sperrt im Copilot-Runtime jeden Werkzeugaufruf. Das Feld windows kommt ohne Anführungszeichen und ohne ${PLUGIN_ROOT} aus (Node maskierte sie für cmd.exe, der Agent Host startete die Hooks unter Windows nie), dazu ein Feld powershell für das Copilot-Runtime; nie aus dem Arbeitsbereich
- ppp setup schreibt das Python, in dem es läuft, nach ~/.ppp/python.txt; der Werkzeugaufruf nennt ein Python außerhalb des PATH mit Pfad, für PowerShell oder bash zitiert

## 0.27.1 (2026-11-16)
- bi-deneb, aus einem Projekt (16.11., Lesson PBI-20261116-WIN-01): `bideneb live` schreibt eine Testseite, die eine Spezifikation im Browser in der Vega-Version von Deneb (6.4.0) ausführt, ihre Daten wechselt, wie es Slicer tun, und die per Klick erreichbaren Zustände (Seite, Sortierung) setzt; ein Visual, das danach leer bleibt, meldet sie (L0 bis L4). Den Blätterfehler der ersten Runde findet sie ohne Angaben im Brief. Warum die Visuals beim ersten Öffnen in Desktop leer waren, ist offen (Kopie ohne Daten vor dem Aktualisieren oder keine Größe beim ersten Einbetten; beides nicht belegt)
- ppp pbi check R12: ein Visual gehört zu einer Gruppe, die nicht auf seiner Seite liegt (Desktop löscht es beim Speichern; so verschwanden in einem Projekt vier kopierte Slicer), oder `visualInteractions` nennen ein Visual, das es nicht gibt; ppp-power-bi › pbip.md nennt dazu den Kontrast kopierter Slicer und die leere Kopie ohne Aktualisierung
- bideneb check rendert auch zwei Zeilen und keine Zeile; R10 meldet Visuals einer Seite, deren Gruppe fehlt (Desktop löscht sie beim Speichern), und Interaktionen auf Visuals, die es nicht gibt; Farben, über die der Nutzer entschieden hat, stehen im Brief unter `colours` (B1 wird ein Hinweis); F1 meldet keine Felder mehr, die ein Mark aus einem anderen Mark liest; X3 zählt `fold` nicht mehr als Aggregation; die Config eines eigenen Vega-Visuals nennt die Schrift für Achsen, Legende und Titel

## 0.27.0 (2026-11-16)
- Zweites, wählbares Plugin bi-deneb im selben Marktplatz (PLUGIN PL-24): Skill und Agent bi-deneb mit dem Werkzeug bideneb bauen, prüfen und verbessern Deneb-Visuals für Power BI im Markendesign (17 Typen aus einem Brief und custom, lokaler Render mit erfundenen Zeilen, Prüfung von Feldern, Deneb-Regeln, Markenfarben, Kontrast und Text, Einbetten in PBIR); ppp setzt es nicht voraus und prüft an der Skill-Liste, ob es eingeschaltet ist
- ppp-power-bi: Markendesign immer (Theme von bi-designer, ohne bi-designer eine Karte) und Standard-Visuals zuerst; ein eigenes Visual (Deneb) nur für eine benannte Anforderung, mit Begründung in der README; neue Referenz design.md mit der Auswahl je Aussage (PLUGIN PL-25)
- ppp pbi check: R10 meldet einen Bericht ohne eigenes Theme, R11 nennt die Deneb-Visuals eines Berichts mit ihren Seiten
- Vorlage components/power-bi/README.md mit den Abschnitten Design und Custom visuals; ppp setup nennt das wählbare Plugin
- Drittes, wählbares Plugin bi-design im selben Marktplatz (PLUGIN PL-26): Skill bi-designer, Skills bi-inhalt und bi-ppt, Agent bi-ppt, Generator bippt und die Vorlagen ziehen aus dem Repo portolasas/bi-design (2.13.0) hierher und tragen die Version von ppp; ppp setzt es nicht voraus; ppp guide --kind deck findet bippt auch im Ordner neben ppp
- bi-deneb trägt die Farben des Markendesigns selbst (dieselbe tokens.json wie bi-design, ein Test hält sie gleich)

## 0.26.1 (2026-11-16)
- Korrekturen nach der unabhängigen Prüfung von 0.26.0 – ppp runs: der Server filtert nach den Flows des Projekts, jede Kennung in Klein- und Großschreibung (eine leere Antwort wird ohne diesen Filter für höchstens 24 Stunden wiederholt), jede abgefragte Spalte ist als gefüllt verlangt, ein Fehlertext ohne JSON über mehrere Zeilen wird zusammengefügt oder als nicht lesbar benannt, statt den Aufruf für alle Flows scheitern zu lassen; eine Partition, die mit einem Buchstaben beginnt, gilt nicht als Fehlercode
- Gehaltene Datei: gewartet wird nur bei einer Sperre (Windows: Sharing Violation), ein fehlendes Recht wird sofort gemeldet; ein gehaltenes Paket wird nicht zugunsten eines älteren übersprungen; die Meldung nennt ppp unpack nur für einen Export, nicht für ein Paket; pacs Entpacken wird nur wiederholt, wenn pac diese ZIP als gehalten nennt
- ppp connect: die Standardumgebung wird auch unter einem Alias ohne Datei nicht still genommen; bei einer benannten Umgebung wird die Rolle verlangt, bevor ppp den Tenant nach den Solutions fragt
- ppp import: die Warnung heißt no longer on after the import, weil sie auch einen Flow nennt, den der Tenant nicht mehr zeigt
- wdl_sim: parseDateTime weist Monats- und Tagesnamen als nicht nachgebildet ab und liest ein zweistelliges Jahr wie .NET bis 2049
- Skill-Texte: structure.md sagt, dass Terminate die letzte Aktion nach dem Schreiben des Protokolls ist und seine Meldung aus einem Filter über result('Try') kommt; ppp-diagnose, expressions.md und ppp-sessions gekürzt; ppp tidy --leftovers nennt in der Hilfe die leeren Ordner in changes/

## 0.26.0 (2026-11-16)
- ppp runs [<Flow>] [--hours N] [--failed] liest die Läufe der Flows des Projekts aus dem Tenant: Start (UTC), Status, Fehlercode und Fehlertext; nur lesend über pac env fetch (VERBUNDEN VB-21). Die Tabelle kennt den Lauf, nicht seine Aktionen; ppp-diagnose und ppp-package lesen die Läufe, bevor eine Karte danach fragt
- ppp-power-automate structure.md: ein Catch, der den Flow beenden darf, endet mit Terminate (Failed) samt Name und Fehler der gescheiterten Aktion aus result('Try'); ppp runs liest diesen Text
- ppp import: ein Flow, der nach dem Import an ist, ist keine Warnung mehr (Zeile On since this import); gewarnt wird nur, wenn der Import einen Flow ausgeschaltet hat
- ppp connect ohne Namen schreibt nichts, wenn in der Standardumgebung keine Solution des Projekts liegt, und verlangt den Namen der Umgebung auf einer Karte
- ppp check warnt bei einem Ordner in changes/ ohne Dateien, statt zu scheitern; ppp tidy --leftovers entfernt ihn
- Eine ZIP, die ein anderer Prozess hält, wird 20 Sekunden lang erneut gelesen (unpack, Paketprüfung, SHA-256); danach nennt die Meldung den Schritt (SOL-20261115-WIN-01)
- ppp setupflow schreibt Daten der Definition, die mit @ beginnen, als @@ in den Flow; expressions.md nennt die Regel (PA-20261115-WIN-01)
- wdl_sim: Switch, convertTimeZone, startOfMonth, dayOfMonth, isInt, parseDateTime, mod und SharePoint-Schreibzugriffe mit nometadata-Body; result() nennt zu einer gescheiterten Aktion die Antwort des Connectors oder den Fehler des Ausdrucks; ein unmögliches Datum ist ein Fehler des Flows (PA-20261115-WIN-02)
- ppp-power-automate teams-outlook.md: ListToDosByFolderV2 von Microsoft To Do liefert ein blankes Array, Seitenumbruch darauf scheitert, Vorgabe 10 Einträge (PA-20261115-WIN-03)
- ppp-sessions: ppp sessions ist der erste Aufruf, ohne Trockenlauf davor

## 0.25.0 (2026-11-14)
- Ebene über den Projekten (entwurf/HOME.md): ppp projects führt das Register der Projekte dieses Rechners, ppp catalog den Katalog bewährter Bausteine (proven in project.json), ppp settings --team --person, ppp team share und ppp projects --team den Team-Ordner; ppp-clarify fragt den Katalog ab
- ppp new package nimmt die Nummer der geplanten ROADMAP-Zeile mit dem Namen des Pakets, sonst die nächste freie (GEN-20261110-MAC-01)
- exchange in project.json (git, local): ppp storage --exchange git und ppp init --exchange git führen exchange/ und exchange/archive/ in Git, damit ZIPs den Rechner mit dem Tenant erreichen; ppp check nimmt ZIPs dann unter exchange/ an (PROJEKTSTRUKTUR S-3 geändert)
- components/power-automate/connectors/<name>/ für die Dateien eines Custom Connectors; ppp-power-automate: references/custom-connectors.md mit DLP-Gruppe und Code-Kapazität (GEN-20261110-MAC-02, PA-20261110-MAC-02)
- ppp verify C7 meldet pattern und patternProperties im Schema von Parse JSON in einem Flow mit Connector: der Import scheitert daran mit ActionSchemaNotSupported (PA-20261111-WIN-01)
- ppp pbi check M5 warnt vor Fehlerabfragen, die Fehler anzeigen in Desktop ins PBIP speichert; pbip.md nennt Ursache und Schutz (PBI-20261110-MAC-01)
- wdl_sim: Until, HTTP-Aktion über Lauf.http, weitere Connectoren über Lauf.connectoren, Mails in Lauf.mails, convertFromUtc, convertToUtc, formatDateTime, addToTime, addHours, addDays, dayOfWeek, isFloat, sort; SharePoint-REST mit $orderby, datetime im $filter, recycle() und ListItemEntityTypeFullName (PA-20261110-MAC-01)
- ppp-sessions: die Protokolle gehen immer ganz hoch; ppp-intake und ppp-clarify führen inputs/README.md als Übersicht mit Stand new und evaluated; ppp-package: ein Export vom anderen Rechner kommt mit git pull

## 0.24.0 (2026-11-14)
- Karte mit Code: jede Zeile CONFIRM FIRST endet mit --confirmed <code>; ppp import geht nur mit dem Code des jetzigen Stands weiter, sonst CHANGED und die neue Karte (Import, Rückspielen, Anlage, Umzug, Version heben)
- Im Modus large hebt ppp import --environment <ziel> --raise-version die Version der Hauptlösung nach einer Karte (pac solution online-version, Runde 3 O1), mit Eintrag in imports.jsonl
- Was nie beim Server ankam, verbraucht nichts: FAILED nur nach der Übergabe; ohne Übergabe, ohne Job nach 30 Minuten und bei DENIED bleibt die ZIP nutzbar. Eine Sperre je Projekt lässt nur einen Aufruf gegen den Tenant zugleich zu
- Drift: CRMServerServiceabilityVersion in Other/ zählt nicht; die Vorschau zählt Zeilen und zeigt geänderte vor verschobenen; Import record nennt die Zeile definition replaced als üblich; mehrzeilige Werte werden gelesen
- Umzugsziel mit Typ der Umgebung auf der Karte; ppp pack ändert bei bestehender ZIP nichts; ppp inventory findet im Modus large die Hauptlösung; ppp members nennt die Art; connected.py aufgeteilt (importlog.py, compare.py, cards.py, projectlock.py); Texte von ppp-package, ppp-intake und README nachgezogen

## 0.23.0 (2026-11-13)
- ppp import --create [--solution <Name> [--transfer]] legt eine leere Solution samt Publisher der Einstellungen an (Vorlage im Plugin), immer nach Karte; in Citizen Developments nur mit vorhandenem Publisher. ppp connect gleicht den Publisher mit den Einstellungen ab
- ppp members listet die Transferlösung und nimmt Flows, Umgebungsvariablen und Verbindungsreferenzen der Hauptlösung auf; ein Flow bringt seine Referenzen und Variablen mit
- Umzug nach Test: ppp connect --role test --target, ppp import --environment <ziel> mit Bindungen und Werten aus environments/<ziel>.json, immer nach Karte; ppp tenant --environment (--connections, --values), ppp export --compare --environment. Im Modus large nennen die Meldungen die Karte Version heben
- Hinweis nach RUNNING nennt den Befehl, der weiter wartet (Anlage, Rückspielen, Umzug); Umgebungsvariable PPP_HOME für einen eigenen persönlichen Ordner statt ~/.ppp (Erprobungen und Tests), auch für das Edge-Profil von ppp walk
- ppp-package: references/connected-create.md und connected-move.md

## 0.22.2 (2026-11-13)
- ppp verify (C9) meldet eine Funktion, die die Ausdruckssprache nicht kennt, als Fehler: Der Server nimmt einen solchen Flow an und schaltet ihn ein, erst der Lauf scheitert (Erprobung 13.11.)
- DRIFT und ppp export --compare zeigen je abweichender Datei die abweichenden Zeilen; nach einem gelungenen Import weisen ppp pack und ppp import ab, bis ppp export lief (ein ppp unpack derselben Version zählt)
- Karte beim ersten Import von ppp aus einem Projekt in eine Umgebung, auch wenn die Solution dort schon existiert; in eine Umgebung der Rolle test importiert ppp nur nach Karte
- ppp connect empfiehlt keine Entwicklungsumgebung mehr (Messungen der Runde 2 belegen keinen Zeitvorteil); Citizen Developments bleibt die Vorgabe, die Wahl liegt beim Nutzer. Usual here nennt für den Import die Dauer eines ganzen Aufrufs bis IMPORTED
- imports.jsonl trennt die Warnungen von ppp (ppp_warnings) vom Protokoll des Servers (record); Apps erscheinen je App statt je Datei; SessionStart erneuert den Werkzeugaufruf auch außerhalb eines ppp-Projekts
- ppp-package: references/connected.md geteilt, Drift, Fehler, Sperren und Rückspielen stehen in references/connected-trouble.md; ppp-intake und ppp-power-automate errors.md angeglichen

## 0.22.1 (2026-11-13)
- ppp import meldet IMPORTED erst, wenn die Version online und der Job dieses Imports beendet ist; bis dahin RUNNING mit Fortschritt (Nachtest V3: die Version stand online, während der Job noch lief)
- ppp connect verlangt die Rolle beim ersten Verbinden ausdrücklich (--role development|test|production, auch bei ppp init --environment); pac nennt sie nicht, die Regel über den Umgebungstyp entfällt; ohne Rolle importiert ppp import nicht
- ppp misst die Dauer seiner Exporte und Importe je Umgebung und zeigt sie in ppp connect, ppp tenant und bei RUNNING (Usual here: …); ppp connect empfiehlt bei Citizen Developments eine eigene Entwicklungsumgebung mit ungefähren Vergleichswerten aus den Versuchen
- Fehlermeldung eines gescheiterten Imports nennt den Grund von pac (The reason given was: …); ein von pac übersprungener Import (Version online nicht niedriger) verbraucht die ZIP nicht; ppp tenant --values behält Werte, die selbst eine Kennung sind; ppp check wartet auf den ersten pac-Aufruf 120 Sekunden
- ppp-package references/connected.md und ppp-intake an Rolle, Empfehlung, Zeitangaben und die Antworten des Imports angeglichen

## 0.22.0 (2026-11-13)
- Verbundener Modus (entwurf/VERBUNDEN.md): Ein Projekt mit environment in project.json exportiert und importiert selbst über pac; offline bleibt der Standard. ppp connect findet die Umgebung am Namen und schreibt Adresse, Rolle und Nutzung nach environments/<alias>.json; ppp init --environment und --confirm-import
- ppp export holt die Paket-Solution, entpackt und committet sie; --compare zeigt nur die Unterschiede; weist uncommittete Änderungen im Solution-Ordner immer ab, committete Arbeit, die der Tenant nicht hat, nur mit --force
- ppp import prüft Paket (SHA im Bericht), Version, committeten Solution-Ordner, Alter gegen den letzten Export, laufende Importe und Drift, legt eine Sicherung ab und liest das Ergebnis vom Server (Version, Protokoll, Flow-Status, Bindungen); Antworten IMPORTED, CONFIRM FIRST, DRIFT, RUNNING, FAILED; eine gescheiterte Version bleibt verbraucht; nie in eine Umgebung der Rolle production; --restore spielt die Sicherung zurück
- ppp tenant zeigt Versionen, ausgeschaltete Flows und Verbindungsreferenzen ohne oder mit gebrochener Verbindung; --log, --values, --write
- Hook vor dem Werkzeugaufruf: weist in einem verbundenen Projekt einen direkten pac-Aufruf ab
- Ein Export-Commit gleicher Version wird Prüfbasis; flüchtige Werte der meta.xml einer App zählen nicht als Änderung (C4, ppp unpack); ppp tidy lässt exchange/tenant/ aus; ppp check meldet eine abweichende Version im Tenant
- ppp-package: references/connected.md; ppp-intake fragt Anbindung und Karte vor dem Import ab; ppp-diagnose beginnt verbunden mit ppp tenant; Kernregeln: zwei Halbsätze
- Geschärft nach unabhängiger Prüfung: ppp connect verbindet nur am exakten Anzeigenamen, Typ Production ergibt die Rolle production; ein Import gilt nur mit dem Job dieses Imports als gescheitert oder 30 Minuten ohne Job; Fehlschläge im Importprotokoll sind eine WARNING-Zeile; AUTH, SYNTAX und BUSY verbrauchen die ZIP nicht
- Hook vor dem Werkzeugaufruf erkennt mehr Umwege (do, then, else, !, bash -lc, cmd /k, xargs, iex, dotnet pac) und gilt nur in Ordnern, deren project.json structureVersion und prefix hat
- Publisher: ppp settings --publisher-name, --publisher-display, --publisher-prefix, --publisher-option-prefix und --publisher-from; ppp init --publisher; project.json hält den Namen; ppp check und ppp unpack melden einen abweichenden Publisher; der SessionStart-Hook nennt ihn
- ppp-power-bi: references/visuals.md für Gantt und Zeitleisten (Wahl des Visuals, Segmenttabelle, Deneb, lokale Vorschau); pbip.md und reports.md ergänzt (GEN-20261111-WIN-01, GEN-20261111-WIN-02, PBI-20261111-WIN-01, PBI-20261111-WIN-02)

## 0.21.0 (2026-11-09)
- Ablage je Projekt (entwurf/ABLAGE.md): project.json hat storage (github, bitbucket, local), Strukturversion 2; bestehende Projekte einmal mit ppp migrate nachziehen, es trägt die Ablage aus dem Remote ein
- Ordner-Weg ohne Server: lokales Git ohne Remote, Commit nach jedem Schritt ohne Pull und Push; ppp init --storage local; ppp check meldet ein Remote als Fehler und warnt bei einem Ordner-Projekt in OneDrive, iCloud Drive, Dropbox oder Google Drive
- ppp backup sichert auf Zuruf den ganzen Verlauf als geprüftes Git-Bundle in den Sicherungsordner (ppp settings --backup), die letzten 10 bleiben, ppp backup --list zeigt sie; ppp check erinnert nach 7 Tagen; ppp restore stellt in einen neuen Ordner wieder her
- ppp storage zeigt und wechselt die Ablage, setzt oder entfernt das Remote und pusht nie; Bitbucket vorbereitet: neue Projekte beginnen bis zur Anbindung im Ordner-Weg
- ppp sessions lädt nur Chats aus GitHub-Projekten und nennt die übrigen als übersprungen
- Kernregeln: kein git pull und kein Push bei storage local; ppp-intake fragt die Ablage ab (references/storage.md); SessionStart nennt die lokale Ablage

## 0.20.1 (2026-11-07)
- ppp-docs: Schritt 6 verlangt references/guide.md vor dem ersten Bau aus dem Handbuch (Verhaltenstest 07.11.: der Agent las sie sonst nicht)
- ppp-docs references/deck.md nennt --bippt

## 0.20.0 (2026-11-07)
- SessionStart: Passt STATE.md nicht in den Kontext, kommen aktives Paket, nächster Schritt und manuelle Änderungen im Tenant zuerst; bisher fielen die manuellen Änderungen am Ende als Erstes weg
- ppp check warnt bei einer STATE.md über 6.000 Zeichen und nennt die Abschnitte, die die Vorlage nicht kennt
- ppp check: Fehlt das Original einer Konfliktkopie, nennt die Meldung git checkout -- <Datei>
- README: Unter Windows muss python im PATH stehen; nur mit dem Starter py landen Hooks und Werkzeugaufruf beim Platzhalter des Microsoft Store

## 0.19.0 (2026-11-07)
- ppp-app-walk aufgeteilt: der Ablauf bleibt im Skill (10,4 statt 21,5 KB), Felder und Aktionen, Befunde, Rollen und Belege stehen in references/ (PL-23)
- ppp-docs: ppp guide in references/guide.md, das Schulungsdeck in references/deck.md (9,6 statt 11,4 KB)
- Kernregeln 6.315 statt 6.492 Zeichen: design.md-Hinweis in ppp-package, Modell-ID in der Regel für Subagenten, Prüfung auf Widersprüche nur noch in ppp-clarify
- Größenbudgets als Test: SKILL.md 12.000, Referenz 8.000, Zeile 1.000 Zeichen (PL-23)
- ppp guide findet bippt im Klon von bi-design auch mit dem Plugin im Wurzelverzeichnis (bi-design 2.13.0)

## 0.18.2 (2026-11-07)
- Claude Code unter Windows: Hook-Befehl fällt von python3 (oft nur der Platzhalter des Microsoft Store) auf python zurück, sonst kamen die Kernregeln nie an; Claude Code kennt kein Feld windows
- ppp check meldet Konfliktkopien von OneDrive und iCloud (name(1).ext, name 2.ext, name-RECHNER.ext) neben einer versionierten Datei, als Fehler wenn das Original fehlt
- README: 15 Skills

## 0.18.1 (2026-11-06)
- ppp pbi check: eine R7-Meldung je fehlender Tabelle, Spalte oder Measure mit Zahl der Verweise, gleiche Meldungen nur einmal, Seitenfilter mit Datei
- ppp pbi folgt den Verweisen der .pbip auf den Berichtsordner und nennt fehlende Ordner; Warnung P2 bei PBIP in OneDrive (Erprobung in einem Projekt, 06.11.)

## 0.18.0 (2026-11-06)
- ppp pbi list und check: Power BI als PBIP (TMDL, PBIR), Feldreferenzen gegen das Modell, Namen, BOM, $schema, Zeitfunktionen, .pbi-Dateien in Git (PLUGIN PL-22)
- ppp-power-bi mit references/pbip.md; .gitignore-Vorlage und ppp check mit .pbi/cache.abf und .pbi/localSettings.json

## 0.17.0 (2026-11-06)
- Haltepunkt: Starttext steht im Chat über der Karte, nie im Kartentext – eine beantwortete Karte zeigt ihren Text nicht mehr (Nutzer 06.11.)
- ppp guide --word unter Windows: Pfad über PPP_WORD_FILE, powershell -Command gab keine $args weiter und Word bekam keine Datei
- ppp walk: expect mit "stop": true beendet den Walk; --check verlangt vor einem schreibenden Klick mit nth einen solchen expect mit derselben nth (PAPPS-20261105-WIN-03)
- ppp walk scrollt nach einem markierten Bild die verschobenen Container zurück; markiert abweichend, unmarkiert nachstellen (GEN-20261105-WIN-04)
- ppp walk: Nummer einer Markierung bleibt im App-Rahmen, Position in report.json (GEN-20261105-WIN-03)
- ppp walk legt einen nicht löschbaren previous-Ordner als previous-<Zeit> beiseite (GEN-20261105-WIN-02)
- ppp walk vergleicht Bilder mit bis zu 2 px Größenunterschied auf der gemeinsamen Fläche
- ppp-docs: verdeckter Folientext steht noch im PDF-Text, nur das gerenderte Bild zählt (GEN-20261105-WIN-05)

## 0.16.2 (2026-11-05)
- ppp guide --kind deck: Aufgabenfolien mit Nummernmarken und Ergebnis-Kasten, Kartenfolien und Übungen als Zeilen über die ganze Folie, Prognose-Erklärung in Spalten; vorsichtige Höhenschätzung, kein Text mehr außerhalb seiner Fläche

## 0.16.1 (2026-11-05)
- ppp canvas meldet einzeilige Werte mit ': ' oder ' #' (YAML lehnt sie ab oder schneidet sie ab; Block |-) und warnt vor Filter(<Liste>, … in …) und Search(<Liste>, …) als nicht delegierbar (gefunden beim Bau von ppp-bench S6)

## 0.16.0 (2026-11-05)
- ppp walk nennt jeden Befund einmal beim ersten Bild mit der Zahl weiterer Bilder; report.json behält alle
- ppp walk --check warnt vor key Home/End; Dropdown mit gezählten Pfeiltasten, Scroll-Ziel sichtbar (PAPPS-20261105-WIN-01)
- ppp-app-walk: Werte und leere Zustände gehören zum Review
- ppp canvas warnt vor Sum(/Average( mit & ohne Coalesce; ppp-power-apps: Sum einer leeren Tabelle ist Blank (PAPPS-20261105-MAC-01)
- ppp-app-walk §6 verweist auf GEN-20261104-MAC-01

## 0.15.1 (2026-11-05)
- Modellempfehlung nennt bei GPT-Modellen die kleine Kontextgröße (272k): der große Kontext kostet ab 272k das Doppelte; Claude-Modelle kosten in beiden gleich (ARBEITSWEISE A-9)

## 0.15.0 (2026-11-05)
- ppp guide --kind deck: Schulungsdeck je Rolle in PowerPoint im Corporate Design (bippt aus bi-design) aus demselben Handbuch-Markdown und denselben Bildern wie Word; eine Folie je Aufgabe mit Walk-Bild, Kurzanleitung als Kapitel, Übungen mit ausgeblendeten Lösungen, Schritttexte und Hilfelisten in den Sprechernotizen; Zeilen <!-- deck: skip|title|heads|icons|steps|tiles|ampel|shot --> steuern Abschnitte, Word ignoriert sie; --bippt, ohne bi-design nur die Spec
- project.json: optional trainingFormat word|powerpoint|both; ppp-docs fragt es vor den Dokumenten für Nutzer ab (Nutzer 05.11.2026: bei powerpoint bleibt das Handbuch Word, Kurzanleitung und Übungen kommen ins Deck)
- ppp-docs: ein Deck lehrt, was das Werkzeug braucht, nicht Fachwissen der Nutzer (z. B. Schichtzeiten mit deck: skip); was Nutzer im Werkzeug beurteilen müssen, etwa wie sicher eine Prognose ist, bekommt einen eigenen Abschnitt

## 0.14.0 (2026-11-04)
- ppp guide --word: Word aktualisiert Inhaltsverzeichnis und Felder und speichert (macOS über Launch Services, Windows über COM, dort noch nicht erprobt); --orientation portrait|landscape
- ppp guide: Absatz zwischen zwei Tabellen (Word verschmolz sie), kurze Tabellen auf einer Seite, Spaltenbreiten nach Inhalt, Legende in einer Zeile, Bilder höchstens halbe Seitenhöhe, Einleitungszeilen wie 'Wenn etwas nicht klappt:' bei ihrer Liste, jede Übung auf einer Seite, Kapitelüberschrift von Kurzanleitung und Übungsblatt entfällt

## 0.13.1 (2026-11-04)
- ppp guide: wiederholte Klicks auf dasselbe Steuerelement zählen als eine Handlung; Tabellen zählen für die Prüfung auf Entwicklersprache und die Länge der Kurzanleitung

## 0.13.0 (2026-11-04)
- ppp guide: ein Handbuch in Markdown ergibt Handbuch je Rolle (--role, <!-- for: … -->), Kurzanleitung und Übungsblatt je Rolle (--kind quick|exercises, <!-- kind: … -->, Lösungen am Ende nach <!-- solution -->); Überschriften ohne Inhalt für die Rolle entfallen
- ppp guide: Schritt, Bild, Beschriftung und Legende auf einer Seite, Bilder höchstens 60 % der Seitenhöhe, hängender Einzug der Schritte, Legende abgesetzt, Kasten für '> …', Ankreuzfeld für '- [ ] …', <!-- pagebreak -->, Tabellenkopf wiederholt
- ppp guide warnt bei mehr als drei Klicks ohne Text in einem Walk, bei Wörtern aus <!-- avoid: … --> und bei einer Kurzanleitung über etwa einer Seite; Hinweis bei einem Walk einer anderen Rolle
- ppp-docs: Raster je Aufgabe (Wozu, Schritte, Ergebnis, Wenn etwas nicht klappt), Schreibregeln ohne Entwicklersprache, technische Notizen in docs/handbook/README.md, Kurzanleitung und Übungsblatt je Rolle, Durchsicht je Rolle (aus einer Recherche zu DITA-Profiling, Job Aids und dem Microsoft Writing Style Guide)

## 0.12.0 (2026-11-04)
- ppp walk startet sofort und wartet nur auf einer Anmeldeseite bis zu zehn Minuten (--signin), jeder Schritt höchstens --timeout; Live-Zeilen für Fenster, App bereit und jeden Schritt; Fenster vorn
- ppp walk: type stoppt sofort an einem schreibgeschützten Feld, --check meldet type auf einen DatePicker; Datum über click, key und expect (PAPPS-20261103-WIN-07)
- ppp walk: der Mauszeiger verlässt die App vor jedem Bild, außer nach hover (PAPPS-20261104-WIN-01)
- ppp guide: Dokumenttitel als Eigenschaft und TITLE-Feld statt STYLEREF "Title" in Kopf- und Fußzeile (GEN-20261104-WIN-02)
- ppp new lesson: überspringt auch IDs, die Commit-Nachrichten zu lessons/ als archiviert nennen
- ppp-app-walk: Testbeispiele für Handbücher mit echten Stammdaten, Anlage und Bereinigung per schreibendem Walk
- ppp-docs: Fehlverhalten aus einem Handbuch-Walk auf eine Entscheidungskarte vor dem Kapiteltext
- Agent: Startprompt eines neuen Chats im Chat über der Haltepunkt-Karte; Fehlgriff-Zeile für git diff --check mit CRLF (GEN-20261104-WIN-01)

## 0.11.1 (2026-11-03)
- ppp-app-walk: a project copies the Word template bi-designer names (bi-design 2.12.0) instead of building its own

## 0.11.0 (2026-11-03)
- ppp-docs: the clicks of a chapter come from its walk alone, the text holds purpose, prerequisites, result and help; ppp guide warns about numbered steps beside a walk line
- ppp walk records the screens its pictures show; ppp check names handbook walks whose screens changed since; ppp-package and tasks.md close a package with a current handbook
- ppp-docs: the handbook names its version, date and solution version and has a section "New in this version"
- ppp-clarify: an accepted decision stays as written, a new one supersedes it

## 0.10.0 (2026-11-03)
- ppp walk: pictures show the app's frame only, without the player's name and photo (PAPPS-20261103-WIN-05)
- ppp walk: frames on the visible part of each marked control, minimal scrolling in the app's containers; less than 97 % visible stops the walk in the first viewport, a hint in further ones; text selections cleared before each picture; type fills the control's input and checks its value (PAPPS-20261103-WIN-06)
- ppp walk: overviews of up to six pictures per viewport in exchange/walks/<name>/sheets/; ppp-app-walk looks at them instead of every single picture, a guide's walk has one viewport
- ppp guide: builds the Word handbook from docs/handbook/<name>.md; <!-- walk: <name> --> inserts a walk's steps and pictures, <!-- toc --> a table of contents; ppp-docs keeps the whole handbook text in that Markdown
- ppp-app-walk: every run goes through ppp walk, a missing feature becomes a lesson proposal before a project script; one chat per role of a guide; Word template once from bi-designer's recipe, markColor from its tokens
- ppp new lesson: skips IDs still in the git history of lessons/, so an ID a learning session removed is not given out again
- ppp usage: tokens of a Copilot session without a shutdown event come from its usage records

## 0.9.0 (2026-11-03)
- ppp-app-walk: after a fix round only the walks of the changed screens run again; findings left go on a decision card before another round

## 0.8.0 (2026-11-03)
- ppp walk: L3 measures text rectangles against clipping boxes inside the control (dropdown chevron, combo box frame); new finding L8, a word broken over two lines (PAPPS-20261103-WIN-02, PAPPS-20261103-WIN-03)
- ppp-app-walk: after a publication the user confirms the update or connection bar first; the first step expects a control of the new build (PAPPS-20261103-WIN-04)
- layout.md: a classic dropdown's chevron and padding take about 54 px (PAPPS-20261103-WIN-02)
- ppp-package: a package of screens only skips ppp tidy, whose message says so (GEN-20261103-WIN-01); the transfer solution may keep members the user wants, unchanged from its latest export
- expressions.md: reading the answer of Edit app role assignment (PA-20261103-WIN-01)
- Agent: misfire line for the optional design.md of a package

## 0.7.0 (2026-11-03)
- ppp walk --check: Patch, Remove, RemoveIf, Update and UpdateIf on a collection filled by Collect or ClearCollect are no write (PAPPS-20261102-WIN-02)
- ppp walk: findings L6 (button label on more than one line) and L7 (painted border cut by a parent); a layout review opens every dropdown, combo box and date picker (PAPPS-20261103-WIN-01)
- ppp-app-walk: scroll targets a control outside nested galleries (PAPPS-20261102-WIN-01); keys leave a classic dropdown unchanged, expect the shown value (PAPPS-20261102-WIN-02); a review with unfixed findings ends with a decision card
- ppp-power-apps layout: classic button borders lie 0.5 px outside the button, leave 2 px; size labels with the real font (PAPPS-20261103-WIN-01)
- ppp-package: one card for all screens of a package; ppp new package skips numbers already in ROADMAP.md (GEN-20261102-WIN-01)
- ppp-sessions: the user's call is the permission to upload; GPT-6.1 Sol instead of GPT-6 Luna

## 0.6.0 (2026-11-02)
- Version 0.6.0 gathers the walk tools since 0.5.1: --diagnose, comparison with the last run, load times, usability findings, roles with per-role guides, --video and mock-ups by project path (PLUGIN PL-21).

## 0.5.7 (2026-11-02)
- ppp walk --video records a walk with captions, click ring and masks in every frame to exchange/walks/<name>/video/; ppp walk reports a browser that does not start in one line (user, 2026-11-02).

## 0.5.6 (2026-11-02)
- Roles: a walk with role {name, identity} runs in its own browser profile and stops without a picture unless the app shows that identity; a click on a disabled control stops the run; ppp guide --role builds one guide per role and refuses pictures not proven as that role; failure pictures stay in exchange/ (user, 2026-11-02).

## 0.5.5 (2026-11-02)
- ppp walk: usability findings A1 clickable without label, A2 click area under 24 px, A3 text contrast under 4.5:1; fix: a first run without pictures broke the next run (user, 2026-11-02).

## 0.5.4 (2026-11-02)
- ppp walk measures start and action times with their requests and warns when a step is clearly slower than in the last complete run (user, 2026-11-02).

## 0.5.3 (2026-11-02)
- ppp walk compares every picture with the last complete run and names changed pictures with area and a diff in exchange/walks/<name>/diff/ (user, 2026-11-02).

## 0.5.2 (2026-11-02)
- ppp walk --diagnose records every error of the app per step, with the bodies of failed responses, in exchange/walks/<name>/diagnosis.json; ppp-diagnose reproduces with it before asking (user, 2026-11-02).

## 0.5.1 (2026-11-02)
- ppp walk: step expect checks what a control shows (equals, contains, count, absent, within); a deviation is reported with a picture and the walk goes on. ppp-package: the user tests the critical scenarios no walk covers (ARBEITSWEISE A-5, user, 2026-11-02).

## 0.5.0 (2026-11-02)
- Skill ppp-app-walk with ppp walk and ppp guide (PLUGIN PL-21, user, 2026-11-02): the agent walks through a running canvas app in Edge with Playwright (clicks, typing, wait for content), takes pictures with numbered frames and masks as a browser overlay, reports measured layout findings and console and HTTP errors, and builds an illustrated Word guide with python-docx. Writing steps need identifiable, removable test data and a card, in any environment. Clicks in the tenant are still to be proven.

## 0.4.2 (2026-10-29)
- README and ppp setup: install in VS Code by adding the marketplace portolasas/ppp-plugin in the Settings (chat.plugins.marketplaces › Add Item) or under Customizations › Configure Marketplaces, no JSON editing (user, 2026-10-29).

## 0.4.1 (2026-10-28)
- Presentations: ppp-clarify reads a deck through its slide description <name>.md (bi-design 2.3.0) instead of the PPTX; ppp-docs prepares every deck as a slide description, the template bi-ppt takes as "dokument"; ppp-intake keeps a presentation together with its slide description (T6, user, 2026-10-28).

## 0.4.0 (2026-10-27)
- wdl_sim fails like the tenant on property names with . [ or ] in setProperty and addProperty (PA-20261026-WIN-01) and on startsWith/endsWith with an object or array (PA-20261026-WIN-02); ppp verify C9 reports literal names. Two runs that passed locally had failed in the tenant (pilot package 003).
- Knowledge: hyperlink columns read through REST are objects {Url, Description}, Get items returns text (SP-20261026-WIN-01; corrects lists.md and sharepoint-connector.md).
- ppp-diagnose: without a platform error text in the report the first card asks for the error message of the first failed action; a lesson proposal for an unknown platform cause belongs to the done criterion of step 4.
- Core rules: cards ask in text fields for no times, counts or other evidence; every progress line in the user's language; the stopping point recommends GPT-6.1 Sol also for building a prototype or document; known misfire: Outlook COM hangs on .msg files.
- ppp check names local leftovers without files; ppp tidy --leftovers removes them bottom-up, read-only folders too, links never followed (GEN-20261025-WIN-01).
- ppp mail reads an Outlook .msg without Outlook: subject, sender, recipients, date, body (text, else HTML), attachments numbered on equal names (GEN-20261026-WIN-01).
- ppp-prototype: screenshots in desktop width with Edge headless (GEN-20261026-WIN-02, GEN-20261027-WIN-01).
- ppp verify --allowed accepts a file name that matches exactly one changed file (SOL-20261025-WIN-01).

## 0.3.0 (2026-10-27)
- Skill ppp-sessions and command ppp sessions (PLUGIN PL-20, user, 2026-10-27): on request, the Copilot session logs of ppp projects that changed since the last upload of this computer go to the clone of the user's private sessions repository (copy, commit, push); ppp settings --sessions <clone> keeps its folder, ~/.ppp/sessions.json the time of the last upload.

## 0.2.2 (2026-10-25)
- README with a quick guide: what ppp is, requirements, installation in VS Code and Claude Code, first project, package cycle, updates, project layout (user, 2026-10-25).

## 0.2.1 (2026-10-25)
- ppp-package step 1: after the confirmed proposal a one-line hint that GPT-6.1 Sol is enough for building (proposal and design often run on Claude Opus 5.5; no stopping point prompts the switch otherwise, A-9; pilot package 003).

## 0.2.0 (2026-10-25)
- Structure A (PLUGIN PL-4, PL-5, PL-17, PL-18, changed 2026-10-25): the agent ppp comes with the plugin (com.github.copilot/agents/ppp.agent.md), a second manifest plugin.json after Agent Plugins 1.0 for VS Code, hooks for VS Code in com.github.copilot/hooks/hooks.json.
- Hooks: each hook file names its tool (copilot, claude); SessionStart gives VS Code additionalContext at the top level (the agent host dropped hookSpecificOutput, installation retest 4) and keeps the tool call in ~/.ppp/tool-call.txt.
- Core rules: the tool call comes from the session context, without hooks from ~/.ppp/tool-call.txt or the newest tools/ppp.py under VS Code's agentPlugins; no placeholder.
- ppp setup removes the agent copy of earlier versions (~/.copilot/agents/ppp.agent.md), which would hide the plugin agent, and shows the installation entries; ppp check reports such a copy; the version stands in four places.
- Author Pascal Naumann in both manifests; icon .claude-plugin/icon.png from the Boehringer Ingelheim icon set.

## 0.1.2 (2026-10-25)
- Core rules and model recommendation: never GPT-6 Luna for ppp, it does not follow the agent text reliably (installation retest 4, 2026-10-25); on GPT-6 Luna the agent recommends GPT-6.1 Sol. Known misfire on patch edits no longer names Luna.

## 0.1.1 (2026-10-25)
- ppp check updates the ppp clone at the start of a session (git pull --ff-only when it is behind its upstream and has no local changes or commits) and renews the agent copy; otherwise it warns as before (AKTUALISIEREN.md).

## 0.1.0 (2026-10-24)
- Transfer solution in mode large (user, 2026-10-24): role transfer in project.json, ppp unpack registers <prefix>Transfer, inventory, verify, pack and setupflow default to it; ppp-package step 2 sets its members, ppp-golive packs the main solution.
- ppp tidy at package close: the imported package with its report goes to exchange/archive/, intermediate packages and older exports are deleted, other files are listed for a card (user, 2026-10-24).
- Core rules: clear what ppp check reports first, deleting only after a card. ppp check names folders outside git as local leftovers, asks to keep the STATE.md headings and warns when the ppp clone is behind its upstream.
- ppp archive moves the package folder itself when git mv is denied (SOL-20261024-WIN-01).
- Checks: C9 property names with a leading @ (PA-20261024-WIN-01); C7 and wdl_sim reject createArray() without arguments (PA-20261024-WIN-02); ppp canvas reports .Value <> in filters, SearchItems on combo boxes and filters that read no list of the source pattern (PAPPS-20261024-WIN-01).
- Knowledge: Until loops (PA-20261023-WIN-01), SharePoint Accept format and both ETag spellings (PA-20261021-WIN-01, PA-20261022-WIN-01), chips in rows of labels (PAPPS-20261021-MAC-01); archived as incorporated in 0.0.2: GEN-20261021-WIN-01, SOL-20261021-WIN-01.

## 0.0.2 (2026-10-23)
- Hooks run in VS Code where the agent host runs them; the IT allows it (PLUGIN PL-16 changed). SessionStart leaves out the core rules there, the agent ppp brings them.
- Core rules: "All as expected" or the user's own report confirms a step with its checks (GEN-20261021-WIN-01); commit and push after each step that changed files; STATE.md only at stopping points, on a package change and for a temporary tenant state; a card ends every turn that hands over to the user; a stopping-point card after a break; ppp check at the start of a session; known misfire: group policy blocks virtual environments.
- ppp-package: the checks after the import stand on the import card; a version not raised yet is only a hint in step 4. ppp-diagnose starts with the error message and the local definition and asks for exports only for an open question.
- Tools: pac is also found in the VS Code extension Power Platform Tools and in ~/.dotnet/tools; ppp unpack unpacks into a temporary folder first and removes read-only folders (SOL-20261021-WIN-01); file errors as one ERROR line; ppp check creates a missing exchange/; ppp run names a missing package with the pip command; ppp verify reports C5 only as a hint; ppp --help shows every command with its options; ppp new names the lesson areas.
- Templates: STATE.md and AGENTS.md hold no running status.

## 0.0.1 (2026-10-20)
- First build: command line `ppp` (solution, canvas, setup-flow, project-structure and usage tools with the central building blocks), core rules `core/ppp.agent.md`, hooks for Claude Code, eight phase skills and five module skills with the consolidated platform knowledge.
