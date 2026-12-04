"""Eigene Szene des Beispiel-Decks: bisheriger und neuer Ablauf nebeneinander.

Muster für eigene Szenen: importieren aus bippt.html.bausteine, registrieren mit @szene, Rückgabe (ton, html, schritte).
CSS dazu in vorher_nachher.css (Präfix vn-, Farben nur über die Variablen der Hülle). Taugt die Szene für mehrere Decks,
wandert sie als Baustein in die Hülle (skills/bi-ppt/reference/gerendert.md › Erweitern).
"""
from bippt.html.bausteine import S, fazit, liste, szene, t, titel


@szene("vorher_nachher", felder={"titel": "Aktionstitel", "vorher": "Liste: bisheriger Ablauf",
                                 "nachher": "Liste: neuer Ablauf (erscheint mit Klick 1)",
                                 "label_vorher": "Standard „Bisher“", "label_nachher": "Standard „Neu“",
                                 "band": "Kernaussage (erscheint mit Klick 2)"})
def sz_vorher_nachher(f, ctx):
    """Links der bisherige Ablauf (hell), rechts der neue (Dark Green); Klick 1 zeigt den neuen, Klick 2 das Band."""
    def spalte(punkte, label, cls, schritt):
        lis = "".join(f'<li><b>{i + 1}</b><span>{t(p)}</span></li>' for i, p in enumerate(liste(punkte)))
        return f'<div class="vn-sp {cls}"{S(schritt)}><h3>{t(label)}</h3><ol>{lis}</ol></div>'
    band = f.get("band")
    return ("hell", titel(f) + '<div class="vn">'
            + spalte(f.get("vorher"), f.get("label_vorher", "Bisher"), "vn-vorher rein", 0)
            + '<i class="vn-pfeil"></i>'
            + spalte(f.get("nachher"), f.get("label_nachher", "Neu"), "vn-nachher", 1)
            + "</div>" + fazit(band, 2), 2 if band else 1)
