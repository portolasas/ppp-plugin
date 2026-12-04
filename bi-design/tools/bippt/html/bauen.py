"""Spec → eine index.html: Bühne 16:9 mit Szenen, Kopf- und Fußzeile, Bedienung; CSS, JS, Bilder, Logo und Schrift
eingebettet, läuft über file:// ohne Netz. Videos bleiben Dateien daneben (clips/…). Nur Standardbibliothek.

Aufruf: bippt html bauen <Ordner|Spec> [-o index.html] [--schrift einbetten|daneben|lokal]

Spec (gerendert): {"format": "gerendert", "titel", "untertitel", "anlass", "vortragender", "datum", "vermerk",
"kopf" (Text oben links, Standard titel), "kapitel": [{"name", "titel"?, "minuten"?}], "dokument" (Folienbeschreibung,
Standard DREHBUCH.md), "ausgabe", "pptx", "schrift", "folien": [{"szene", "titel", "notizen", "kapitel", "anhang", …}]}.
Ältere Specs mit dem Block "html" je Folie ({"html": {"szene": …}}) gehen auch: seine Felder zählen wie Felder der Folie.
"""
import html
import importlib.util
import json
import re
import shutil
from pathlib import Path

from .. import __version__ as PLUGIN_VERSION
from .. import konfig
from . import HUELLE_VERSION, bausteine
from . import szenen as _standard  # noqa: F401 – registriert die Standardszenen
from .bausteine import SZENEN, data_uri, klar, logo

HUELLE = Path(__file__).resolve().parent / "huelle"
START = "<!-- bippt:folienbeschreibung"
ENDE = "<!-- /bippt:folienbeschreibung -->"

# Bedienung: eine Liste für Hilfe-Overlay und Test (ablauf.js behandelt genau diese Tasten)
TASTEN = [
    ("→ · Leertaste · Klick", "weiter: nächster Klickschritt, dann nächste Folie"),
    ("← · Klick links", "zurück"),
    ("Pos1 · Ende", "erste · letzte Folie des Vortrags"),
    ("F", "Vollbild ein/aus"),
    ("O", "Übersicht mit Anhang; Klick auf eine Folie springt hin"),
    ("N", "Sprechernotizen mit Uhr in eigenem Fenster"),
    ("T", "Uhr auf null"),
    ("P", "Video anhalten / weiter"),
    ("R", "Clip neu laden, von vorn (auch wenn das Bild hängt)"),
    ("− · +", "Tempo des Clips (0,75× · 1× · 1,25× · 1,5×)"),
    ("H · ?", "diese Hilfe ein/aus"),
    ("Esc", "Übersicht und Hilfe schließen"),
    ("#7", "Direktlink: index.html#7 öffnet Folie 7"),
]

# Schriftschnitte: (Ordner, Endung, Gewicht, Stil, Namen der installierten Schrift)
SCHNITTE = [("Head", "-Bd", 700, "normal", ("Boehringer Forward Head Bold", "BoehringerForwardHead-Bd")),
            ("Head", "-Md", 500, "normal", ("Boehringer Forward Head Medium", "BoehringerForwardHead-Md")),
            ("Text", "", 400, "normal", ("Boehringer Forward Text", "BoehringerForwardText")),
            ("Text", "-Bd", 700, "normal", ("Boehringer Forward Text Bold", "BoehringerForwardText-Bd")),
            ("Text", "-It", 400, "italic", ("Boehringer Forward Text Italic", "BoehringerForwardText-It"))]
SCHRIFT_MODI = ("einbetten", "daneben", "lokal")
GEMEINSAM = {"szene", "titel", "notizen", "kapitel", "anhang", "pptx", "typ", "html", "ausblenden", "ab_hier_anhang",
             "ab_hier_ausblenden", "beschreibung", "minuten", "quelle", "id"}


class Kontext:
    def __init__(self, spec, ordner, ausgabe_ordner, kapitel):
        from ..marke import Marke
        self.spec, self.ordner, self.ausgabe_ordner, self.kapitel = spec, ordner, ausgabe_ordner, kapitel
        self.marke = Marke(spec.get("marke"))
        self.asset_root = self.marke.asset_root
        self.warnungen, self.nr = [], 0


# ---------------------------------------------------------------- Spec lesen
def spec_finden(pfad):
    """Spec zu einem Ordner (genau eine *.spec.json mit Folien) oder die Datei selbst."""
    p = Path(pfad).resolve()
    if p.is_file():
        return p
    if not p.is_dir():
        raise SystemExit(f"FEHLER: {p} gibt es nicht")
    specs = []
    for k in sorted(p.glob("*.spec.json")):
        try:
            if "folien" in json.loads(k.read_text(encoding="utf-8")):
                specs.append(k)
        except ValueError as e:
            raise SystemExit(f"FEHLER: {k.name} ist kein gültiges JSON ({e})")
    if len(specs) != 1:
        raise SystemExit(f"FEHLER: {p} enthält {len(specs)} Specs ({', '.join(s.name for s in specs) or 'keine'}); "
                         "die Spec angeben")
    return specs[0]


def spec_laden(pfad):
    p = spec_finden(pfad)
    try:
        spec = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise SystemExit(f"FEHLER: {p.name} ist kein gültiges JSON ({e})")
    for z in spec.get("zusatz", []):  # weitere Teile (z. B. Anhang) in eigenen Specs, in dieser Reihenfolge angehängt
        zp = p.parent / z
        if zp.is_file() and zp != p:
            spec["folien"] = spec["folien"] + json.loads(zp.read_text(encoding="utf-8")).get("folien", [])
    return p, spec


def kapitel_liste(spec):
    out = []
    for k in spec.get("kapitel", []):
        out.append({"name": k} if isinstance(k, str) else dict(k))
    return out


def folien(spec):
    """Folien vereinheitlicht: Felder aus "html" hineingezogen, Szene bestimmt, Anhang und Kapitel gesetzt."""
    out, anhang, kap = [], False, ""
    for s in spec.get("folien", []):
        f = {k: v for k, v in s.items() if k != "html"}
        f.update(s.get("html") or {})
        if f.get("ab_hier_anhang") or f.get("ab_hier_ausblenden"):
            anhang = True
        f["_anhang"] = bool(anhang or f.get("anhang") or f.get("ausblenden"))
        f["szene"] = f.get("szene") or ("kapitel" if f.get("typ") == "kapitel" else "folie")
        if f["szene"] == "kapitel" and not f.get("kapitel"):
            f["kapitel"] = f.get("titel", "")
        kap = f.get("kapitel") or kap
        f["_kapitel"] = "" if f["szene"] == "titel" and not f.get("kapitel") else kap
        out.append(f)
    return out


def eigene_szenen(ordner, warnungen):
    """Szenen des Decks aus szenen/*.py registrieren; CSS aus szenen/*.css. Rückgabe CSS."""
    css = []
    d = Path(ordner) / "szenen"
    if not d.is_dir():
        return ""
    for py in sorted(d.glob("*.py")):
        vorher = dict(SZENEN)
        name = "bippt_deck_" + re.sub(r"\W", "_", f"{abs(hash(str(py)))}_{py.stem}")
        spec = importlib.util.spec_from_file_location(name, py)
        modul = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(modul)
        except Exception as e:  # noqa: BLE001 – Fehler einer eigenen Szene klar benennen
            raise SystemExit(f"FEHLER in eigener Szene {py.relative_to(ordner)}: {type(e).__name__}: {e}")
        for n, fn in SZENEN.items():
            if n in _STANDARD_NAMEN and fn is not vorher.get(n):
                warnungen.append(f"szenen/{py.name}: überschreibt den Baustein {n}")
    for c in sorted(d.glob("*.css")):
        css.append(f"/* {c.name} (Deck) */\n" + c.read_text(encoding="utf-8"))
    return "\n".join(css)


_STANDARD_NAMEN = set(SZENEN)


# ---------------------------------------------------------------- Gestaltung
def farben_css(marke):
    """CSS-Variablen aus tokens.json (bi-designer): nur Markenfarben, keine Abstufungen."""
    f = marke.farben
    werte = {"dg": "darkGreen", "ag": "accentGreen", "lg": "lightGray", "wg": "warmGray", "wh": "white", "sw": "black",
             "g1": "gray1", "g3": "gray3", "g5": "gray5", "g6": "gray6", "g7": "gray7", "g8": "gray8",
             "db": "darkBlue", "lb": "lightBlue", "my": "mediumYellow", "dy": "darkYellow", "dr": "darkRed", "lr": "lightRed",
             "sgr": "signalGreen", "sge": "signalYellow", "sro": "signalRed"}
    kopf, text, ersatz = marke.schrift_kopf, marke.schrift_text, marke.schrift_ersatz
    return (":root{" + "".join(f"--{k}:#{f[v]};" for k, v in werte.items() if v in f)
            + f'--head:"BI Head","{kopf}","{ersatz}",sans-serif;--text:"BI Text","{text}","{ersatz}",sans-serif;'
            + '--code:"Cascadia Mono","Cascadia Code",Consolas,"SF Mono",Menlo,monospace}')


def schrift_css(ctx, modus):
    """@font-face für Kopf- und Textschrift: installiert (local), sonst aus asset_root eingebettet oder daneben kopiert."""
    if modus not in SCHRIFT_MODI:
        raise SystemExit(f"FEHLER: schrift {modus!r}; erlaubt: {', '.join(SCHRIFT_MODI)}")
    muster = (ctx.marke.assets or {}).get("fonts", "Boehringer_Forward_Latin_Cycrillic_Greek/<Head|Text>/x")
    basis = Path(ctx.asset_root) / muster.split("<")[0] if ctx.asset_root else None
    regeln, fehlt = [], []
    for unter, endung, gewicht, stil, namen in SCHNITTE:
        fam = "BI Head" if unter == "Head" else "BI Text"
        quellen = [f'local("{n}")' for n in namen]
        datei = basis / unter / f"BoehringerForward{unter}{endung}.woff2" if basis else None
        if modus != "lokal":
            if datei and datei.is_file():
                if modus == "einbetten":
                    quellen.append(f'url({data_uri(datei)}) format("woff2")')
                else:
                    ziel = Path(ctx.ausgabe_ordner) / "fonts" / datei.name
                    ziel.parent.mkdir(exist_ok=True)
                    if not ziel.is_file():
                        shutil.copy2(datei, ziel)
                    quellen.append(f'url("fonts/{datei.name}") format("woff2")')
            else:
                fehlt.append(f"BoehringerForward{unter}{endung}.woff2")
        regeln.append(f'@font-face{{font-family:"{fam}";src:{",".join(quellen)};font-weight:{gewicht};'
                      f"font-style:{stil};font-display:block}}")
    if fehlt:
        ctx.warnungen.append(f"Schrift nicht in asset_root ({', '.join(fehlt[:2])}…): installierte Schrift oder "
                             f"{ctx.marke.schrift_ersatz} (bippt umgebung --gerendert)")
    return "\n".join(regeln)


def favicon(ctx):
    muster = (ctx.marke.assets or {}).get("symbol", "")
    if ctx.asset_root and muster:
        p = Path(ctx.asset_root) / re.sub(r"<[^>]*>\.<[^>]*>$", "Dark_Green.svg", muster)
        if p.is_file():
            return data_uri(p)
    return "data:,"


def hilfe_html():
    zeilen = "".join(f"<tr><td>{''.join(f'<kbd>{html.escape(k)}</kbd>' for k in taste.split(' · '))}</td>"
                     f"<td>{html.escape(text)}</td></tr>" for taste, text in TASTEN)
    return f"<h3>Bedienung</h3><table>{zeilen}</table>"


# ---------------------------------------------------------------- Bau
def szene_html(f, ctx):
    name = f["szene"]
    fn = SZENEN.get(name)
    if not fn:
        ctx.warnungen.append(f"Folie {ctx.nr}: Szene {name!r} unbekannt (bippt html szenen) – schlichte Folie")
        fn = SZENEN["folie"]
    if getattr(fn, "felder", None):
        fremd = sorted(k for k in f if not k.startswith("_") and k not in GEMEINSAM and k not in fn.felder)
        if fremd:
            ctx.warnungen.append(f"Folie {ctx.nr} ({name}): unbekannte Felder {', '.join(fremd)}")
    erg = fn(f, ctx)
    ton, inner = erg[0], erg[1]
    schritte = int(erg[2]) if len(erg) > 2 and erg[2] else 0
    if schritte > 6:
        ctx.warnungen.append(f"Folie {ctx.nr}: {schritte} Klickschritte (Regel: 1 bis 3, höchstens 6)")
    return ton, inner, schritte


def bauen(pfad, ausgabe=None, schrift=None, still=False):
    """Baut die index.html; Rückgabe dict(ausgabe, warnungen, meta, haupt, anhang, dokument)."""
    spec_pfad, spec = spec_laden(pfad)
    ordner = spec_pfad.parent
    ziel = Path(ausgabe or ordner / spec.get("ausgabe", "index.html")).resolve()
    ziel.parent.mkdir(parents=True, exist_ok=True)
    kap = kapitel_liste(spec)
    ctx = Kontext(spec, ordner, ziel.parent, kap)
    alt_szenen = dict(SZENEN)
    bausteine._CTX[0] = ctx
    bausteine._CACHE.clear()
    try:
        deck_css = eigene_szenen(ordner, ctx.warnungen)
        teile, meta = [], []
        fs = folien(spec)
        if not fs:
            raise SystemExit(f"FEHLER: {spec_pfad.name} hat keine Folien")
        namen = {k["name"] for k in kap}
        for nr, f in enumerate(fs, 1):
            ctx.nr = nr
            if f["_kapitel"] and namen and f["_kapitel"] not in namen:
                ctx.warnungen.append(f"Folie {nr}: Kapitel {f['_kapitel']!r} fehlt in spec.kapitel")
            ton, inner, schritte = szene_html(f, ctx)
            teile.append(f'<section class="sz sz-{html.escape(f["szene"])}" data-nr="{nr}" data-ton="{ton}" '
                         f'data-schritte="{schritte}"><div class="sz-innen">{inner}</div></section>')
            zs = re.search(r'class="md zm[^"]*" data-zs="(\d+)"', inner)
            vid = re.search(r'<video class="zm-video[^"]*" src="([^"]+)"', inner)
            m = {"nr": nr, "titel": klar(f.get("titel")), "rolle": "anhang" if f["_anhang"] else "haupt",
                 "kapitel": f["_kapitel"], "notizen": klar(f.get("notizen")), "szene": f["szene"], "schritte": schritte}
            if zs:
                m["zoom"] = int(zs.group(1))
            if vid:
                m["clip"] = html.unescape(vid.group(1))
            if f.get("pptx"):
                m["pptx"] = f["pptx"]
            if f["szene"] == "station":
                m["station"] = f.get("id", "")
            meta.append(m)
            if not f["_anhang"] and not f.get("notizen") and f["szene"] not in ("titel",):
                ctx.warnungen.append(f"Folie {nr}: keine Notizen (Tonspur)")
        ctx.nr = 0
        css = (schrift_css(ctx, schrift or spec.get("schrift") or "einbetten") + "\n" + farben_css(ctx.marke) + "\n"
               + (HUELLE / "stil.css").read_text(encoding="utf-8") + ("\n" + deck_css if deck_css else ""))
        js = (HUELLE / "ablauf.js").read_text(encoding="utf-8")
        vermerk = spec.get("vermerk") or konfig.laden().get("vertraulichkeit") or "ONLY FOR INTERNAL USE"
        werte = {
            "TITEL": html.escape(klar(spec.get("titel") or fs[0].get("titel") or "Präsentation")),
            "HUELLE": HUELLE_VERSION, "PLUGIN": PLUGIN_VERSION, "FAVICON": favicon(ctx), "CSS": css, "JS": js,
            "KOPF": html.escape(klar(spec.get("kopf") or spec.get("titel") or "")),
            "LOGO_D": logo("Dark_Green"), "LOGO_W": logo("White"), "VERMERK": html.escape(vermerk),
            "SZENEN": "\n".join(teile), "HILFE": hilfe_html(),
            "META": json.dumps(meta, ensure_ascii=False).replace("</", "<\\/"),
            "KAPITEL": json.dumps([k["name"] for k in kap if not k.get("anhang")], ensure_ascii=False).replace("</", "<\\/"),
        }
        if not werte["LOGO_D"]:
            ctx.warnungen.append("Logo fehlt in asset_root (bippt umgebung --gerendert)")
        vorlage = (HUELLE / "seite.html").read_text(encoding="utf-8")
        seite = re.sub(r"\{\{(\w+)\}\}", lambda mm: werte[mm.group(1)], vorlage)
        ziel.write_text(seite, encoding="utf-8", newline="\n")
        dokument = beschreiben(spec_pfad, spec, meta, ctx)
    finally:
        SZENEN.clear()
        SZENEN.update(alt_szenen)
        bausteine._CTX[0] = bausteine._Leer()
    haupt = sum(m["rolle"] == "haupt" for m in meta)
    erg = {"ausgabe": ziel, "warnungen": ctx.warnungen, "meta": meta, "haupt": haupt, "anhang": len(meta) - haupt,
           "dokument": dokument, "spec": spec_pfad}
    if not still:
        modus = schrift or spec.get("schrift") or "einbetten"
        print(f"GEBAUT: {ziel} – {haupt} Szenen im Vortrag, {len(meta) - haupt} im Anhang · "
              f"{ziel.stat().st_size // 1024} KB · Hülle {HUELLE_VERSION} · Schrift {modus}")
        if dokument:
            print(f"BESCHRIEBEN: {dokument.name}")
        for w in ctx.warnungen:
            print(f"  WARNUNG {w}")
        print(f"ERGEBNIS: {'OK' if not ctx.warnungen else str(len(ctx.warnungen)) + ' Warnung(en)'}")
    return erg


# ---------------------------------------------------------------- Folienbeschreibung (Baustand)
def beschreiben(spec_pfad, spec, meta, ctx):
    """Abschnitt „Baustand“ in der Folienbeschreibung (spec.dokument, sonst DREHBUCH.md, sonst <Name>.md) pflegen;
    Text außerhalb der Marken bleibt."""
    name = spec.get("dokument")
    if not name:
        name = "DREHBUCH.md" if (spec_pfad.parent / "DREHBUCH.md").is_file() else spec_pfad.name.replace(".spec.json", ".md")
    ziel = spec_pfad.parent / name
    z = [f"{START} html huelle={HUELLE_VERSION} – von bippt html bauen gepflegt bis zur Endmarke; Text außerhalb bleibt -->",
         "## Baustand", "",
         "| # | Szene | Kapitel | Titel | Klicks | Clip | Notizen |", "|---|---|---|---|---|---|---|"]
    for i, m in enumerate([m for m in meta if m["rolle"] == "haupt"], 1):
        clip = m.get("station") or (Path(m["clip"]).name if m.get("clip") else "")
        z.append(f"| {i} | {m['szene']} | {m['kapitel'] or '–'} | {m['titel'].replace('|', '/')} | {m['schritte']} | "
                 f"{clip or '–'} | {'ja' if m['notizen'] else '**fehlt**'} |")
    anhang = [m for m in meta if m["rolle"] == "anhang"]
    if anhang:
        z += ["", "Anhang (über O): " + " · ".join(f"A{i} {m['titel']}" for i, m in enumerate(anhang, 1))]
    if ctx.warnungen:
        z += ["", "Warnungen beim Bau:"] + [f"- {w}" for w in ctx.warnungen]
    abschnitt = "\n".join(z) + "\n" + ENDE + "\n"
    alt = ziel.read_text(encoding="utf-8") if ziel.is_file() else f"# {klar(spec.get('titel'))}\n"
    a, e = alt.find(START), alt.find(ENDE)
    if a >= 0 and e > a:
        neu = alt[:a] + abschnitt + alt[e + len(ENDE):].lstrip("\n")
    else:
        neu = alt.rstrip() + "\n\n" + abschnitt
    if neu != alt:
        ziel.write_text(neu, encoding="utf-8", newline="\n")
    return ziel
