# Stand: Besprechungsräume in drei Schritten buchen

Erfundenes Beispiel-Deck des gerenderten Wegs von bi-design. Es zeigt alle Teile eines Deck-Ordners: Spec, Drehbuch,
ein Bild für die Zoom-Szene, eine Station mit Clip und eine eigene Szene.

## Ausprobieren

Nicht hier im Plugin bauen, sondern eine Kopie anlegen (`bippt` steht für den Aufruf, den `bippt umgebung` nennt):

```
bippt html neu ~/.bi-design/render/beispiel_gerendert --beispiel
bippt html clips ~/.bi-design/render/beispiel_gerendert --platzhalter
bippt html bauen ~/.bi-design/render/beispiel_gerendert
bippt html pruefen ~/.bi-design/render/beispiel_gerendert
bippt html pptx ~/.bi-design/render/beispiel_gerendert
```

## Was es gibt

| Datei | Inhalt |
|---|---|
| `Raeume_buchen.spec.json` | Spec: 7 Szenen im Vortrag, 1 im Anhang |
| `DREHBUCH.md` | Folienbeschreibung mit Auftrag, Kernsatz, Gliederung, Zahlen, Folie für Folie |
| `bilder/raumplan.svg` | erfundener Raumplan für die Zoom-Szene |
| `szenen/vorher_nachher.py`, `.css` | eigene Szene: registriert sich bei der Hülle, Präfix `vn-` |
| `clips/` | `bippt html clips --platzhalter` legt hier `fertig/S01.mp4` an, bis eine Aufnahme da ist |
| `aufnahmen/` | Rohaufnahmen, hier leer |
