"""Befehle `bippt html …` (gerenderter Weg). Die Module laden erst beim Aufruf: Playwright und PIL braucht nur, wer
prüft oder die statische PowerPoint baut; ffmpeg nur, wer Clips schneidet.

  neu <Ordner> [--titel T] [--name N] [--beispiel]   neues Deck aus der Hülle (sofort baubar)
  bauen <Ordner|Spec> [-o index.html] [--schrift einbetten|daneben|lokal]
  szenen [<Ordner>]                                  Bausteine der Hülle (und eigene Szenen des Decks) mit Feldern
  pruefen <Ordner> [--szenen 3,7] [--anhang] [--alle-schritte 2,4] [--faktor 1]
  pptx <Ordner> [-o ziel.pptx] [--mit-notizen] [--mit-anhang] [--ohne-videos] [--faktor 1]
  clips <Ordner> [IDs …] [--analyse] [--platzhalter] [--neu]
  aufnahmen <Ordner>                                 AUFNAHMEN.md und clips/schnitt.json aus den Stationen
  drehbuch <datei.md> [-o datei.pdf]                 Markdown als PDF (Aufnahme-Drehbuch, Drehbuch)
"""
import sys
from pathlib import Path


def _browser_noetig():
    from . import werkzeuge
    if not werkzeuge.playwright_da():
        raise SystemExit("FEHLER: Paket playwright fehlt (bippt umgebung --gerendert; nach Zustimmung "
                         "bippt einrichten --gerendert)")
    if not werkzeuge.browser()[0]:
        raise SystemExit("FEHLER: weder Edge noch Chrome gefunden (bippt umgebung --gerendert)")


def _zahlen(text):
    return [int(x) for x in str(text).split(",") if x.strip()] if text else []


def _neu(a):
    from .neu import neu
    neu(a.ordner, titel=a.titel, name=a.name, beispiel=a.beispiel)
    return 0


def _bauen(a):
    from .bauen import bauen
    bauen(a.pfad, a.o, schrift=a.schrift)
    return 0


def _szenen(a):
    from .bauen import SZENEN, _STANDARD_NAMEN, eigene_szenen
    alt = dict(SZENEN)
    css_warn = []
    try:
        if a.ordner:
            from .bauen import spec_finden
            eigene_szenen(spec_finden(a.ordner).parent, css_warn)
        for name, fn in SZENEN.items():
            art = "Baustein" if name in _STANDARD_NAMEN and fn is alt.get(name) else "Deck"
            doc = (fn.__doc__ or "").strip().splitlines()
            print(f"{name}  [{art}]  {doc[0] if doc else ''}")
            for k, v in (getattr(fn, "felder", {}) or {}).items():
                print(f"    {k:14} {v}")
    finally:
        SZENEN.clear()
        SZENEN.update(alt)
    for w in css_warn:
        print(f"  WARNUNG {w}")
    print("Gemeinsam für jede Folie: titel, notizen, kapitel, anhang, pptx, id, quelle")
    return 0


def _vorher_bauen(a):
    """pruefen und pptx bauen vorher neu (schnell), damit Bild und Spec zusammenpassen."""
    from .bauen import bauen
    if getattr(a, "ohne_bauen", False):
        from .bauen import spec_laden
        sp, spec = spec_laden(a.pfad)
        ziel = sp.parent / spec.get("ausgabe", "index.html")
        if not ziel.is_file():
            raise SystemExit(f"FEHLER: {ziel} fehlt (ohne --ohne-bauen aufrufen)")
        return ziel, spec, sp
    erg = bauen(a.pfad, still=True)
    print(f"GEBAUT: {erg['ausgabe']} ({erg['haupt']} + {erg['anhang']} Szenen, {len(erg['warnungen'])} Warnung(en))")
    from .bauen import spec_laden
    sp, spec = spec_laden(erg["spec"])
    return erg["ausgabe"], spec, sp


def _pruefen(a):
    _browser_noetig()
    from .pruefen import pruefen
    html, _, _ = _vorher_bauen(a)
    erg = pruefen(html, szenen=_zahlen(a.szenen), anhang=a.anhang, alle_schritte=_zahlen(a.alle_schritte),
                  faktor=a.faktor)
    return 1 if erg["befunde"] else 0


def _pptx(a):
    _browser_noetig()
    from .pptx import pptx
    html, spec, sp = _vorher_bauen(a)
    ziel = Path(a.o).resolve() if a.o else sp.parent / (spec.get("pptx") or sp.name.replace(".spec.json", "_statisch.pptx"))
    erg = pptx(html, ziel, notizen=a.mit_notizen, anhang=a.mit_anhang, videos=not a.ohne_videos, faktor=a.faktor)
    return 1 if erg.get("fehler") else 0


def _clips(a):
    from . import clips
    if a.platzhalter:
        return clips.platzhalter(a.pfad, a.ids, neu=a.neu)
    if a.analyse:
        return clips.analyse(a.pfad, a.ids)
    return clips.schneiden(a.pfad, a.ids, neu=a.neu)


def _aufnahmen(a):
    from .neu import aufnahmen
    aufnahmen(a.pfad)
    return 0


def _drehbuch(a):
    _browser_noetig()
    from .drehbuch import pdf
    pdf(a.datei, a.o)
    return 0


def einhaengen(sub):
    """Befehl `html` mit Unterbefehlen in den Parser von bippt hängen."""
    h = sub.add_parser("html", help="gerenderte Präsentation (Hülle, Szenen, Clips)", description=__doc__,
                       formatter_class=__import__("argparse").RawDescriptionHelpFormatter)
    hs = h.add_subparsers(dest="html_cmd", required=True)
    p = hs.add_parser("neu"); p.add_argument("ordner"); p.add_argument("--titel"); p.add_argument("--name")
    p.add_argument("--beispiel", action="store_true", help="das erfundene Beispiel-Deck statt des Gerüsts")
    p.set_defaults(fn=_neu)
    p = hs.add_parser("bauen"); p.add_argument("pfad"); p.add_argument("-o")
    p.add_argument("--schrift", choices=["einbetten", "daneben", "lokal"]); p.set_defaults(fn=_bauen)
    p = hs.add_parser("szenen"); p.add_argument("ordner", nargs="?"); p.set_defaults(fn=_szenen)
    p = hs.add_parser("pruefen"); p.add_argument("pfad"); p.add_argument("--szenen", help="nur diese Szenen, z. B. 3,7")
    p.add_argument("--anhang", action="store_true", help="auch die Szenen im Anhang")
    p.add_argument("--alle-schritte", help="jeden Klickschritt dieser Szenen aufnehmen, z. B. 2,4")
    p.add_argument("--faktor", type=float, default=1.0); p.add_argument("--ohne-bauen", action="store_true")
    p.set_defaults(fn=_pruefen)
    p = hs.add_parser("pptx"); p.add_argument("pfad"); p.add_argument("-o")
    p.add_argument("--mit-notizen", action="store_true"); p.add_argument("--mit-anhang", action="store_true")
    p.add_argument("--ohne-videos", action="store_true"); p.add_argument("--faktor", type=float, default=1.0)
    p.add_argument("--ohne-bauen", action="store_true"); p.set_defaults(fn=_pptx)
    p = hs.add_parser("clips"); p.add_argument("pfad"); p.add_argument("ids", nargs="*")
    p.add_argument("--analyse", action="store_true", help="nur Ruhephasen und Länge zeigen, nichts schreiben")
    p.add_argument("--platzhalter", action="store_true", help="Platzhalter-Clips für Stationen ohne Clip")
    p.add_argument("--neu", action="store_true", help="vorhandene Clips überschreiben")
    p.set_defaults(fn=_clips)
    p = hs.add_parser("aufnahmen"); p.add_argument("pfad"); p.set_defaults(fn=_aufnahmen)
    p = hs.add_parser("drehbuch"); p.add_argument("datei"); p.add_argument("-o"); p.set_defaults(fn=_drehbuch)
    return h


if __name__ == "__main__":  # pragma: no cover – Aufruf über bippt.py
    sys.exit("Aufruf: bippt html …")
