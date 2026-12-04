"""Markdown (Aufnahme-Drehbuch, Drehbuch, Stand) als PDF in A4, gestaltet in den Markenfarben.

bippt html drehbuch <datei.md> [-o datei.pdf]
  Ergebnis neben der Markdown-Datei (Standard gleicher Name, .pdf). Maßgeblich bleibt die Markdown-Datei.
Versteht, was Drehbücher brauchen: Überschriften, Absätze, verschachtelte Listen, Aufgaben (- [ ]), Tabellen,
Code-Blöcke, Trennlinien, **fett**, *kursiv*, `Code`, Links (als Text). Kommentare (<!-- … -->) fallen weg.
Absätze, die mit **<ID> · …** beginnen (z. B. **S03 · Bericht öffnen**), werden als Station hervorgehoben; **[prüfen]**
und [offen] als Marke. Kopf: der erste Titel und die Zeile darunter. Schrift aus asset_root (eingebettet), sonst Segoe UI.
Braucht Playwright und Edge oder Chrome (bippt umgebung --gerendert).
"""
import html
import re
from pathlib import Path

from . import werkzeuge


def _stil(schrift_css, f):
    dg, ag, lg, wg, g7 = (f"#{f.get(k, d)}" for k, d in (("darkGreen", "08312A"), ("accentGreen", "00E47C"),
                                                          ("lightGray", "F5F5F2"), ("warmGray", "E6E3DE"), ("gray7", "6E6E6E")))
    return schrift_css + f"""
@page {{ size: A4; margin: 15mm 14mm 16mm 14mm; }}
* {{ box-sizing: border-box; }}
body {{ font-family: "BI Text", "Segoe UI", Arial, sans-serif; color: #000; font-size: 9.6pt; line-height: 1.42; margin: 0; }}
.kopf {{ background: {dg}; color: #fff; padding: 8mm 9mm 7mm; margin: 0 0 6mm; }}
.kopf .marke {{ color: {ag}; font-size: 8pt; letter-spacing: .12em; font-weight: 700; text-transform: uppercase; }}
.kopf h1 {{ font-family: "BI Head", "BI Text", "Segoe UI", sans-serif; font-size: 21pt; margin: 3mm 0 2mm; line-height: 1.15; }}
.kopf p {{ margin: 0; }}
h1, h2, h3, h4 {{ font-family: "BI Head", "BI Text", "Segoe UI", sans-serif; color: {dg}; break-after: avoid; }}
h1 {{ font-size: 17pt; margin: 8mm 0 3mm; }}
h2 {{ font-size: 13.5pt; margin: 8mm 0 3mm; padding-top: 2mm; border-top: 2px solid {dg}; }}
h3 {{ font-size: 11pt; margin: 5mm 0 1.5mm; }}
h4 {{ font-size: 10pt; margin: 4mm 0 1mm; }}
p {{ margin: 0 0 2mm; }}
.kopf h1 {{ color: #fff; }}
.kopf code {{ background: #fff; color: {dg}; }}
p.station {{ margin: 4.5mm 0 1mm; padding: 1.6mm 3mm; background: {lg}; border-left: 4px solid {dg}; color: {dg}; break-after: avoid; }}
ul, ol {{ padding-left: 5.5mm; margin: 1mm 0 2.5mm; }}
li {{ margin: 0 0 1.1mm; }}
li > ul, li > ol {{ margin: 1mm 0; }}
li.aufgabe {{ list-style: none; margin-left: -4.5mm; }}
li.aufgabe::before {{ content: "☐ "; color: {dg}; }}
table {{ width: 100%; border-collapse: collapse; margin: 2mm 0 4mm; font-size: 8.6pt; }}
th {{ background: {dg}; color: #fff; text-align: left; padding: 1.5mm 2mm; font-weight: 700; }}
td {{ border-bottom: 1px solid {wg}; padding: 1.4mm 2mm; vertical-align: top; }}
tr {{ break-inside: avoid; }}
code {{ font-family: Consolas, "Cascadia Mono", monospace; font-size: 8.6pt; background: {lg}; padding: 0 1mm; }}
pre {{ background: {lg}; padding: 2.5mm 3mm; font-size: 8.4pt; white-space: pre-wrap; break-inside: avoid; }}
pre code {{ background: none; padding: 0; }}
hr {{ border: 0; border-top: 1px solid {wg}; margin: 5mm 0; }}
.marke-offen {{ background: {ag}; color: {dg}; font-weight: 700; padding: 0 1mm; }}
.fuss {{ margin-top: 8mm; color: {g7}; font-size: 8pt; border-top: 1px solid {wg}; padding-top: 2mm; }}
"""


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*\[(prüfen|offen)\]\*\*|\[(prüfen|offen)(:[^\]]*)?\]",
               lambda m: f'<span class="marke-offen">{m.group(1) or m.group(2)}{m.group(3) or ""}</span>', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    return t


MARKE = re.compile(r"^(\d+\.|[-*]) +")
STATION = re.compile(r"^\*\*[A-Z]{1,3}\d{1,3} · ")


def _einzug(z):
    return len(z) - len(z.lstrip(" "))


def _tabelle(zeilen):
    def zellen(z):
        return [c.strip() for c in z.strip().strip("|").split("|")]
    kopf, rumpf = zellen(zeilen[0]), [zellen(z) for z in zeilen[2:]]
    h = "<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in kopf) + "</tr></thead><tbody>"
    for r in rumpf:
        h += "<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>"
    return h + "</tbody></table>"


def bloecke(zeilen):
    out, i = [], 0
    while i < len(zeilen):
        z = zeilen[i]
        if not z.strip():
            i += 1
            continue
        if z.lstrip().startswith("```"):
            j = i + 1
            while j < len(zeilen) and not zeilen[j].lstrip().startswith("```"):
                j += 1
            out.append(("raw", "<pre><code>" + html.escape("\n".join(zeilen[i + 1:j]), quote=False) + "</code></pre>"))
            i = j + 1
            continue
        if z.startswith("#"):
            n = len(z) - len(z.lstrip("#"))
            out.append(("h", min(n, 4), z[n:].strip()))
            i += 1
            continue
        if z.strip() in ("---", "***"):
            out.append(("hr",))
            i += 1
            continue
        if z.startswith("|"):
            t = []
            while i < len(zeilen) and zeilen[i].startswith("|"):
                t.append(zeilen[i])
                i += 1
            out.append(("raw", _tabelle(t)))
            continue
        m = MARKE.match(z)
        if m:
            nummer = m.group(1)[0].isdigit()
            punkte = []
            while i < len(zeilen):
                m = MARKE.match(zeilen[i])
                if not m or m.group(1)[0].isdigit() != nummer:
                    break
                w = m.end()
                inhalt = [zeilen[i][w:]]
                i += 1
                while i < len(zeilen):
                    z2 = zeilen[i]
                    if not z2.strip():
                        k = i
                        while k < len(zeilen) and not zeilen[k].strip():
                            k += 1
                        if k < len(zeilen) and _einzug(zeilen[k]) >= w:
                            inhalt.append("")
                            i += 1
                            continue
                        break
                    if _einzug(z2) >= min(w, 2):
                        inhalt.append(z2[min(w, _einzug(z2)):])
                        i += 1
                        continue
                    break
                punkte.append(inhalt)
                k = i
                while k < len(zeilen) and not zeilen[k].strip():
                    k += 1
                if k < len(zeilen) and MARKE.match(zeilen[k]) and MARKE.match(zeilen[k]).group(1)[0].isdigit() == nummer:
                    i = k
            tag = "ol" if nummer else "ul"
            h = f"<{tag}>"
            for p in punkte:
                aufgabe = bool(re.match(r"^\[[ xX]\] ", p[0]))
                if aufgabe:
                    p = [p[0][4:]] + p[1:]
                innen = rendern(bloecke(p))
                if innen.startswith("<p>"):  # erster Absatz ohne <p>, damit Marke und Text auf einer Zeile stehen
                    e = innen.index("</p>")
                    innen = innen[3:e] + innen[e + 4:]
                h += f'<li{" class=aufgabe" if aufgabe else ""}>{innen}</li>'
            out.append(("raw", h + f"</{tag}>"))
            continue
        absatz = []
        while i < len(zeilen) and zeilen[i].strip() and not zeilen[i].startswith(("#", "|")) \
                and not MARKE.match(zeilen[i]) and zeilen[i].strip() not in ("---", "***") \
                and not zeilen[i].lstrip().startswith("```"):
            absatz.append(zeilen[i].strip())
            i += 1
        out.append(("p", " ".join(absatz)))
    return out


def rendern(bl):
    h = ""
    for b in bl:
        if b[0] == "h":
            h += f"<h{b[1]}>{inline(b[2])}</h{b[1]}>"
        elif b[0] == "hr":
            h += "<hr>"
        elif b[0] == "raw":
            h += b[1]
        else:
            h += f'<p class="station">{inline(b[1])}</p>' if STATION.match(b[1]) else f"<p>{inline(b[1])}</p>"
    return h


def _schrift_css():
    """@font-face aus asset_root (woff2 eingebettet); ohne asset_root leer (dann Segoe UI)."""
    from ..marke import Marke
    from .bausteine import data_uri
    from .bauen import SCHNITTE
    m = Marke()
    muster = (m.assets or {}).get("fonts", "Boehringer_Forward_Latin_Cycrillic_Greek/<Head|Text>/x")
    basis = Path(m.asset_root) / muster.split("<")[0] if m.asset_root else None
    regeln = []
    for unter, endung, gewicht, stil, namen in SCHNITTE:
        q = [f'local("{n}")' for n in namen]
        d = basis / unter / f"BoehringerForward{unter}{endung}.woff2" if basis else None
        if d and d.is_file():
            q.append(f'url({data_uri(d)}) format("woff2")')
        regeln.append(f'@font-face{{font-family:"{"BI Head" if unter == "Head" else "BI Text"}";src:{",".join(q)};'
                      f"font-weight:{gewicht};font-style:{stil}}}")
    return "\n".join(regeln), m.farben


def _eyebrow(md):
    try:
        from .bauen import spec_laden
        _, spec = spec_laden(md.parent)
        return spec.get("titel") or md.parent.name
    except SystemExit:
        return md.parent.name


def als_html(md):
    md = Path(md).resolve()
    text = re.sub(r"<!--.*?-->", "", md.read_text(encoding="utf-8"), flags=re.S)
    bl = bloecke(text.splitlines())
    titel, stand = md.stem, ""
    if bl and bl[0][0] == "h" and bl[0][1] == 1:
        titel = bl.pop(0)[2]
        if bl and bl[0][0] == "p":
            stand = bl.pop(0)[1]
    css, farben = _schrift_css()
    return (f'<!DOCTYPE html>\n<html lang="de"><head><meta charset="utf-8"><title>{inline(titel)}</title>'
            f"<style>{_stil(css, farben)}</style></head><body>"
            f'<div class="kopf"><div class="marke">{inline(_eyebrow(md))}</div><h1>{inline(titel)}</h1>'
            + (f"<p>{inline(stand)}</p>" if stand else "") + f"</div>\n{rendern(bl)}\n"
            f'<div class="fuss">Erzeugt aus {html.escape(md.name)} mit bippt html drehbuch. Maßgeblich ist die Markdown-Datei.'
            f"</div></body></html>\n")


def pdf(md, ziel=None):
    from playwright.sync_api import sync_playwright
    md = Path(md).resolve()
    if not md.is_file():
        raise SystemExit(f"FEHLER: {md} gibt es nicht")
    ziel = Path(ziel).resolve() if ziel else md.with_suffix(".pdf")
    doc = als_html(md)
    with sync_playwright() as p:
        b = werkzeuge.starten(p)
        pg = b.new_page()
        pg.set_content(doc, wait_until="load")
        pg.evaluate("document.fonts.ready.then(() => true)")
        pg.pdf(path=str(ziel), format="A4", print_background=True, prefer_css_page_size=True)
        b.close()
    print(f"DREHBUCH: {ziel} · {ziel.stat().st_size // 1024} KB")
    return ziel
