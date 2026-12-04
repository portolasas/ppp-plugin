"""Bausteine der Hülle: Registrierung von Szenen und Helfer, die jede Szene nutzt.

Eine Szene ist eine Funktion `(f, ctx) -> (ton, html[, schritte])`:
  f         die Folie aus der Spec (Felder des Blocks `html` sind schon hineingezogen)
  ctx       der Kontext des Baus (Ordner des Decks, Kapitel, Nummer, Warnungen)
  ton       "hell" (Light Gray, Text Dark Green) oder "dunkel" (Dark Green, Text White)
  html      Inhalt der Szene; Klickschritte tragen `data-s="n"` (Helfer S), Zoom `.zm[data-zs=n]` mit `.zm-voll`
  schritte  Zahl der Klickschritte (0 = alles beim Betreten)

Eigene Szenen eines Decks liegen in `<deck>/szenen/*.py` und registrieren sich so:

    from bippt.html.bausteine import *

    @szene("vorher_nachher", felder={"vorher": "Liste", "nachher": "Liste"})
    def sz_vorher_nachher(f, ctx):
        ...
        return "hell", titel(f) + inhalt, 1

CSS dazu in `<deck>/szenen/*.css`; Klassen mit eigenem Präfix, Farben nur über die Variablen der Hülle (--dg, --ag …).
Texte in der Spec: **fett**, ==hervorgehoben== (Akzentgrün als Fläche), `Code`.
"""
import base64
import html as _html
import os
import re
from pathlib import Path

__all__ = ["szene", "SZENEN", "t", "klar", "esc", "S", "ul", "fazit", "titel", "lead", "eyebrow", "quelle", "icon",
           "logo", "bild", "bild_pfad", "data_uri", "clip_pfad", "clip_info", "rel", "warn", "zahl", "medien", "zoom",
           "platzhalter", "liste"]

SZENEN = {}


def szene(name, felder=None):
    """Dekorator: registriert eine Szene bei der Hülle; felder = {Feld: Beschreibung} für `bippt html szenen`."""
    def reg(fn):
        fn.szene_name = name
        fn.felder = dict(felder or {})
        SZENEN[name] = fn
        return fn
    return reg


# ---------------------------------------------------------------- Kontext des laufenden Baus (setzt bauen.py)
class _Leer:
    ordner = Path(".")
    ausgabe_ordner = Path(".")
    asset_root = None
    marke = None
    warnungen = []
    nr = 0


_CTX = [_Leer()]
_CACHE = {}


def _ctx():
    return _CTX[0]


def warn(text):
    w = _ctx().warnungen
    nr = getattr(_ctx(), "nr", 0)
    text = f"Folie {nr}: {text}" if nr else text
    if text not in w:
        w.append(text)


# ---------------------------------------------------------------- Text
def esc(s):
    return _html.escape(str(s if s is not None else ""))


def t(s):
    """Text der Spec nach HTML: **fett**, ==hervorgehoben==, `Code`; Zeilenumbruch mit \\n."""
    if s is None:
        return ""
    if isinstance(s, dict):
        s = s.get("text", s.get("t", ""))
    s = _html.escape(str(s))
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"==(.+?)==", r"<mark>\1</mark>", s)
    s = re.sub(r"`(.+?)`", r'<code class="cd">\1</code>', s)
    return s.replace("\n", "<br>")


def klar(s):
    """Text ohne Auszeichnung (für Titel in Übersicht, Notizen und PPTX)."""
    if isinstance(s, dict):
        s = s.get("text", s.get("t", ""))
    return re.sub(r"\*\*|==|`", "", str(s or ""))


def liste(x):
    if not x:
        return []
    return [x] if isinstance(x, (str, dict)) else list(x)


def S(n):
    """Attribut für Klickschritt n (0 oder None = beim Betreten)."""
    return f' data-s="{int(n)}"' if n else ""


def ul(punkte, cls="pk", schritt=None, einzeln_ab=None, stagger=True):
    """Aufzählung; einzeln_ab = n: Punkt i erscheint mit Klick n + i (sonst alle zusammen, gestaffelt)."""
    punkte = liste(punkte)
    if not punkte:
        return ""
    lis = "".join(f'<li style="--i:{i}"{S(einzeln_ab + i) if einzeln_ab else ""}>{t(p)}</li>' for i, p in enumerate(punkte))
    return f'<ul class="{cls}{" gest" if stagger and not einzeln_ab else ""}"{S(schritt)}>{lis}</ul>'


def fazit(band, schritt=0):
    """Band mit der Kernaussage; band = Text oder {"label": …, "text": …}."""
    if not band:
        return ""
    if isinstance(band, str):
        band = {"text": band}
    lab = f'<b>{t(band.get("label"))}</b> ' if band.get("label") else ""
    return f'<div class="fazit rein" style="--i:6"{S(schritt)}>{lab}<span>{t(band.get("text"))}</span></div>'


def titel(f, cls="h1"):
    return f'<h2 class="{cls} rein">{t(f.get("titel"))}</h2>' if f.get("titel") else ""


def lead(text, i=1):
    return f'<p class="lead rein" style="--i:{i}">{t(text)}</p>' if text else ""


def eyebrow(text, i=0):
    return f'<div class="eyebrow rein" style="--i:{i}">{t(text)}</div>' if text else ""


def quelle(text):
    return f'<div class="quelle rein" style="--i:7">Quelle: {t(text)}</div>' if text else ""


def zahl(wert, cls="zahl"):
    """„≈ 120 h“ → zählt beim Erscheinen von 0 hoch; nicht-numerische Werte bleiben stehen."""
    w = str(wert)
    m = re.search(r"(\d+(?:[.,]\d+)?)", w)
    if not m:
        return f'<span class="{cls}">{t(w)}</span>'
    ziffern = m.group(1)
    dez = len(ziffern.split(",")[1]) if "," in ziffern else 0
    tausend = "." in ziffern and dez == 0
    ziel = float(ziffern.replace(".", "")) if tausend else float(ziffern.replace(",", "."))
    vor, nach = esc(w[:m.start()]), esc(w[m.end():])
    return (f'<span class="{cls}">{vor}<span class="zaehler" data-ziel="{ziel}" data-dez="{dez}" data-tsd="{int(tausend)}">'
            f'{esc(ziffern)}</span>{nach}</span>')


# ---------------------------------------------------------------- Dateien, Bilder, Icons, Logo
MIME = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "svg": "image/svg+xml", "gif": "image/gif",
        "webp": "image/webp", "woff2": "font/woff2", "woff": "font/woff", "ttf": "font/ttf"}


def data_uri(p):
    p = Path(p)
    key = ("datei", str(p))
    if key not in _CACHE:
        mime = MIME.get(p.suffix[1:].lower(), "application/octet-stream")
        _CACHE[key] = f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()
    return _CACHE[key]


def bild_pfad(name):
    """Bild des Decks: Pfad relativ zum Deck-Ordner, sonst in bilder/ (mit oder ohne Endung)."""
    if not name:
        return None
    d = _ctx().ordner
    kandidaten = [d / name, d / "bilder" / name]
    if not Path(name).suffix:
        kandidaten += [d / "bilder" / f"{name}.{e}" for e in ("png", "jpg", "svg", "webp")]
    return next((p for p in kandidaten if p.is_file()), None)


def bild(name, alt=""):
    """<img> mit eingebettetem Bild; fehlt es, ein Platzhalter mit dem Namen und eine Warnung."""
    p = bild_pfad(name)
    if not p:
        warn(f"Bild fehlt: {name} (Platzhalter)")
        return f'<div class="bild-fehlt"><span>Bild folgt</span><small>{esc(name)}</small></div>'
    return f'<img src="{data_uri(p)}" alt="{esc(alt)}">'


def icon(name, variante="darkgreen", cls="ic"):
    """Brand-Icon aus asset_root (oder dem Icon-Paket); variante darkgreen | white | accentgreen | black."""
    if not name:
        return ""
    key = ("icon", name, variante)
    if key not in _CACHE:
        p = None
        m = _ctx().marke
        if m is not None:
            try:
                p = m.icon_pfad(name, variante)
            except Exception:  # noqa: BLE001 – ein Icon darf den Bau nicht anhalten
                p = None
        _CACHE[key] = data_uri(p) if p else ""
        if not p:
            warn(f"Icon fehlt: {name} ({variante}); asset_root prüfen (bippt umgebung)")
    return f'<img class="{cls}" src="{_CACHE[key]}" alt="">' if _CACHE[key] else ""


def logo(variante="Dark_Green"):
    """Logo der Marke als Data-URI (SVG aus asset_root); variante Dark_Green | White | Accent_Green | Black."""
    key = ("logo", variante)
    if key not in _CACHE:
        c = _ctx()
        muster = ((c.marke.assets if c.marke is not None else {}) or {}).get(
            "logo", "Boehringer Ingelheim Logo/Digital_RGB/Boehringer_Logo_RGB_<Dark_Green|Accent_Green|White|Black>.<svg|png>")
        p = None
        if c.asset_root:
            for endung in ("svg", "png"):
                rel = re.sub(r"<[^>]*>\.<[^>]*>$", f"{variante}.{endung}", muster)
                q = Path(c.asset_root) / rel
                if q.is_file():
                    p = q
                    break
        _CACHE[key] = data_uri(p) if p else ""
    return _CACHE[key]


def clip_pfad(name):
    """Clip des Decks: clips/fertig/<id>.mp4 (geschnitten), dann clips/<id>.mp4, dann der Pfad selbst."""
    if not name:
        return None
    d = _ctx().ordner
    datei = name if str(name).lower().endswith((".mp4", ".webm")) else f"{name}.mp4"
    for p in (d / "clips" / "fertig" / Path(datei).name, d / "clips" / Path(datei).name, d / datei):
        if p.is_file():
            return p
    return None


def clip_info(pfad):
    """Angaben von bippt html clips zum Clip (<id>.json neben dem Clip): dauer, kuerzungen, platzhalter."""
    if not pfad:
        return {}
    j = Path(pfad).with_suffix(".json")
    if j.is_file():
        import json
        try:
            return json.loads(j.read_text(encoding="utf-8"))
        except ValueError:
            warn(f"{j.name} nicht lesbar")
    return {}


def rel(pfad):
    """Pfad relativ zur index.html (Videos bleiben Dateien daneben)."""
    return Path(os.path.relpath(Path(pfad).resolve(), Path(_ctx().ausgabe_ordner).resolve())).as_posix()


def platzhalter(titel_, zeile="", hinweis="", art="bild"):
    """Fläche „folgt“ in Dark Green, z. B. für einen fehlenden Clip."""
    ic = icon("camera" if art == "clip" else "pictures", "white")
    return (f'<div class="pz"><div>{ic}<b>{t(titel_)}</b>' + (f'<span>{t(zeile)}</span>' if zeile else "")
            + (f'<em>{t(hinweis)}</em>' if hinweis else "") + "</div></div>")


def medien(f, zoom_schritt=0, cls=""):
    """Bild (f.bild) oder Video (f.video) im schmalen Rahmen, darüber klein f.adresse.

    zoom_schritt = n: ab Klick n zieht das Bild auf Vollbild auf (FLIP in ablauf.js); dort läuft f.video, sonst bleibt
    das Bild. Rückgabe (rahmen, vollbild); vollbild gehört ans Ende der Szene (eigene Ebene über allem)."""
    cap = f'<figcaption class="md-adr">{t(f.get("adresse"))}</figcaption>' if f.get("adresse") else ""
    vid = clip_pfad(f.get("video")) if f.get("video") else None
    if f.get("video") and not vid:
        warn(f"Video fehlt: {f.get('video')} (Vollbild zeigt das Bild)")
    innen = bild(f.get("bild")) if f.get("bild") else ""
    if not innen and vid:
        still = Path(vid).with_suffix(".jpg")
        innen = f'<img src="{data_uri(still)}" alt="">' if still.is_file() else ""
    if not innen:
        innen = platzhalter("Bild folgt")
    if not zoom_schritt:
        if vid:
            innen = f'<video src="{esc(rel(vid))}" muted loop playsinline preload="auto" data-auto="1"></video>'
        return f'<figure class="md {cls}">{cap}<div class="md-rahmen">{innen}</div></figure>', ""
    klein = (f'<figure class="md zm {cls}" data-zs="{zoom_schritt}">{cap}<div class="md-rahmen"><div class="zm-flaeche">'
             f'{innen}</div></div></figure>')
    video = (f'<video class="zm-video" src="{esc(rel(vid))}" muted playsinline preload="none"'
             f'{" loop" if f.get("schleife", True) else ""}></video>' if vid else "")
    return klein, f'<div class="zm-voll"><img alt="">{video}</div>'


def zoom(f, zoom_schritt, cls=""):
    """Kurzform von medien() mit Zoom."""
    return medien(f, zoom_schritt, cls)
