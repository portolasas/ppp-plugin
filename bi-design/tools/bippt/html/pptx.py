"""Statische PowerPoint aus der gerenderten Präsentation: je Szene ein Bild, darüber unsichtbarer, markierbarer Text.

bippt html pptx <Ordner> [-o ziel.pptx] [--mit-notizen] [--mit-anhang] [--ohne-videos] [--faktor 1.5]
  Ausgabe: spec.pptx (Standard <Name>_statisch.pptx) im Deck-Ordner. Baut vorher neu.

- Jede Szene wird im Browser (Edge oder Chrome, Playwright) bis zum letzten Klickschritt gezeigt und nach dem Ablauf
  aufgenommen, in 1920 × 1080 (--faktor 1.5 = 2880 × 1620, schärfer). Das Bild füllt die Folie (16:9).
- Darüber liegt jede sichtbare Textzeile als Textfeld an derselben Stelle, Schrift zu 100 % transparent: Texte lassen
  sich markieren, kopieren und durchsuchen; das Bild bleibt unverändert. Alternativtext = Folientitel.
- Zoom-Szenen (Szene zoom, station): eine Folie mit dem Stand vor dem Zoom, danach eine Folie mit dem Vollbild. Hat die
  Szene einen Clip, liegt er dort eingebettet und startet beim Betreten; das Standbild liegt für Druck und PDF obenauf und
  verschwindet in der Bildschirmpräsentation. --ohne-videos: nur das Standbild, die Datei bleibt klein.
- Andere Zustände je Folie über das Feld `pptx` der Spec: [1, "ende"] nimmt Klickschritt 1 und den Endzustand als zwei
  Folien auf; false lässt die Szene in der PowerPoint weg.
- Ohne Sprechernotizen (die Datei geht an die Teilnehmenden); --mit-notizen übernimmt sie aus der Spec. Der Anhang
  kommt nur mit --mit-anhang mit.
"""
import io
from pathlib import Path

from . import werkzeuge
from .pruefen import Seite

B, H = 1920, 1080
EMU_PX = 12192000 // B  # 6350 EMU je Pixel bei 13,333 × 7,5 Zoll

# Sichtbare Textzeilen: Wörter je Textknoten über Range, gleiche Zeile = gleiche Oberkante; verdeckte Wörter fallen weg.
ZEILEN_JS = r"""
() => {
  const W = innerWidth, Hh = innerHeight, aus = [];
  const raus = n => n.closest('script,style,#hilfe,#uebersicht,#toast,#meta,#kapitel,video');
  function deckkraft(el) {
    let o = 1;
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility === 'hidden') return 0;
      o *= parseFloat(cs.opacity);
      if (o < 0.05) return 0;
    }
    return o;
  }
  const deckend = t => {
    if (/^(IMG|VIDEO|CANVAS)$/.test(t.tagName)) return true;
    const m = /rgba?\(([^)]+)\)/.exec(getComputedStyle(t).backgroundColor);
    const a = m ? m[1].split(',').map(parseFloat) : [0, 0, 0, 0];
    return (a.length < 4 || a[3] > 0.5) && deckkraft(t) > 0.5;
  };
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = tw.nextNode());) {
    const el = n.parentElement;
    if (!el || !n.nodeValue.trim() || raus(el)) continue;
    const sz = el.closest('.sz');
    if (sz && !sz.classList.contains('aktiv')) continue;
    if (deckkraft(el) < 0.05) continue;
    const verdeckt = q => {
      for (const t of document.elementsFromPoint(q.left + q.width / 2, q.top + q.height / 2)) {
        if (el.contains(t) || t.contains(el)) return false;
        if (deckend(t)) return true;
      }
      return false;
    };
    const cs = getComputedStyle(el), re = /\S+\s*/g, r = document.createRange();
    let zeile = null, m;
    while ((m = re.exec(n.nodeValue))) {
      r.setStart(n, m.index); r.setEnd(n, m.index + m[0].trimEnd().length);
      const q = r.getClientRects()[0];
      if (!q || q.width < 0.5 || q.right < 0 || q.bottom < 0 || q.left > W || q.top > Hh || verdeckt(q)) { zeile = null; continue; }
      if (zeile && Math.abs(q.top - zeile.y) < q.height * 0.5) {
        zeile.t += m[0]; zeile.r = Math.max(zeile.r, q.right); zeile.b = Math.max(zeile.b, q.bottom);
      } else {
        zeile = {t: m[0], x: q.left, y: q.top, r: q.right, b: q.bottom,
                 fett: parseInt(cs.fontWeight) >= 600, kursiv: cs.fontStyle === 'italic'};
        aus.push(zeile);
      }
    }
  }
  return aus.map(z => ({t: z.t.replace(/\s+/g, ' ').trim(), x: z.x, y: z.y, w: z.r - z.x, h: z.b - z.y,
                        fett: z.fett, kursiv: z.kursiv})).filter(z => z.t);
}
"""

VIDEO_JS = r"""
async (src) => {
  document.body.innerHTML = ''; document.body.style.margin = 0;
  const v = document.createElement('video');
  v.muted = true; v.style.cssText = 'position:fixed;left:0;top:0;width:100vw;height:100vh;background:#000;z-index:99999';
  document.body.appendChild(v);
  await new Promise((ok, f) => { v.onloadeddata = ok; v.onerror = () => f('Video nicht lesbar: ' + src); v.src = src; });
  v.currentTime = 0.05; await new Promise(ok => v.onseeked = ok);
  return Math.round(v.duration * 1000);
}
"""


def _zustaende(m):
    """Liste (Schritt, ist_zoom) für die Szene; None = Szene weglassen."""
    eigen = m.get("pptx")
    if eigen is False:
        return None
    if isinstance(eigen, dict):
        eigen = eigen.get("zustaende")
    if isinstance(eigen, (list, tuple)) and eigen:
        zs = m.get("zoom")
        return [(s, bool(zs) and (s == "ende" or (isinstance(s, int) and s >= zs))) for s in eigen]
    if m.get("zoom"):
        return [(m["zoom"] - 1, False), ("ende", True)]
    return [("ende", False)]


def aufnehmen(html, anhang=False, faktor=1.0, videos=True, still=False):
    """Je Folie {m, png, zeilen, zoom, clip} und je Clip {Pfad: (Länge in ms, erstes Bild)}."""
    from playwright.sync_api import sync_playwright
    html = Path(html).resolve()
    folien, clips = [], {}
    with sync_playwright() as p:
        s = Seite(p, html, faktor)
        reihe = list(enumerate(s.haupt)) + ([(len(s.haupt) + j, m) for j, m in enumerate(s.anhang)] if anhang else [])
        for i, m in reihe:
            zst = _zustaende(m)
            if zst is None:
                continue
            for j, (schritt, ist_zoom) in enumerate(zst):
                s.zeigen(i, schritt)
                if ist_zoom:
                    s.warten(900)
                mm = dict(m)
                if j:
                    mm["notizen"] = ""
                clip = m.get("clip") if ist_zoom else None
                folien.append({"m": mm, "png": s.pg.screenshot(), "zeilen": s.pg.evaluate(ZEILEN_JS), "clip": clip})
                if not still:
                    print(f"  {('A' + str(i - len(s.haupt) + 1)) if i >= len(s.haupt) else i + 1:>4}  {m['szene']:9} "
                          f"{'Zoom' if ist_zoom else ('Ende' if schritt == 'ende' else f'Schritt {schritt}'):9} "
                          f"{len(folien[-1]['zeilen']):3d} Textzeilen  {m['titel'][:50]}")
        fehler = s.fehler[:]
        if videos:
            pg2 = s.browser.new_page(viewport={"width": B, "height": H})
            pg2.goto(html.as_uri() + "#1")
            for rel in dict.fromkeys(f["clip"] for f in folien if f["clip"]):
                pfad = (html.parent / rel).resolve()
                if not pfad.is_file():
                    fehler.append(f"Clip fehlt: {rel}")
                    continue
                dauer = pg2.evaluate(VIDEO_JS, pfad.as_uri())
                pg2.wait_for_timeout(300)
                clips[str(pfad)] = (dauer, pg2.screenshot())
                if not still:
                    print(f"  Clip {pfad.name}: {dauer / 1000:.1f} s, {pfad.stat().st_size // 1024} KB")
        s.schliessen()
    return folien, clips, fehler


# ---------------------------------------------------------------- PowerPoint
def _unsichtbar(run):
    """Schrift zu 100 % transparent (a:alpha 0): markierbar und kopierbar, aber nicht zu sehen."""
    from lxml import etree
    from pptx.dml.color import RGBColor
    from pptx.oxml.ns import qn
    run.font.color.rgb = RGBColor(0, 0, 0)
    clr = run._r.find(qn("a:rPr")).find(qn("a:solidFill")).find(qn("a:srgbClr"))
    etree.SubElement(clr, qn("a:alpha")).set("val", "0")


P = "http://schemas.openxmlformats.org/presentationml/2006/main"


def _ablauf(folie, bild_id, video_id, dauer):
    """Beim Betreten: Standbild ausblenden und Video von vorn abspielen (ersetzt das Timing von python-pptx)."""
    from lxml import etree
    from pptx.oxml.ns import qn
    n = iter(range(3, 100))
    weg = (f'<p:par><p:cTn id="{next(n)}" presetID="1" presetClass="exit" presetSubtype="0" fill="hold" nodeType="withEffect">'
           f'<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst><p:set><p:cBhvr>'
           f'<p:cTn id="{next(n)}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
           f'<p:tgtEl><p:spTgt spid="{bild_id}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName>'
           f'</p:attrNameLst></p:cBhvr><p:to><p:strVal val="hidden"/></p:to></p:set></p:childTnLst></p:cTn></p:par>')
    spielen = (f'<p:par><p:cTn id="{next(n)}" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" '
               f'nodeType="withEffect"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
               f'<p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="{next(n)}" dur="{dauer}" fill="hold"/>'
               f'<p:tgtEl><p:spTgt spid="{video_id}"/></p:tgtEl></p:cBhvr></p:cmd></p:childTnLst></p:cTn></p:par>')
    a, i = next(n), next(n)
    gruppe = (f'<p:par><p:cTn id="{a}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0">'
              f'<p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst><p:par><p:cTn id="{i}" fill="hold"><p:stCondLst>'
              f'<p:cond delay="0"/></p:stCondLst><p:childTnLst>{weg}{spielen}</p:childTnLst></p:cTn></p:par>'
              f'</p:childTnLst></p:cTn></p:par>')
    knoten = (f'<p:video><p:cMediaNode vol="80000" mute="1"><p:cTn id="{next(n)}" fill="hold"><p:stCondLst>'
              f'<p:cond delay="indefinite"/></p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="{video_id}"/></p:tgtEl>'
              f'</p:cMediaNode></p:video>')
    xml = (f'<p:timing xmlns:p="{P}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot">'
           f'<p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq">'
           f'<p:childTnLst>{gruppe}</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/>'
           f'</p:tgtEl></p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl>'
           f'</p:cond></p:nextCondLst></p:seq>{knoten}</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>')
    sld = folie._element
    for alt in sld.findall(qn("p:timing")):
        sld.remove(alt)
    neu = etree.fromstring(xml)
    for tag in ("p:transition", "p:clrMapOvr", "p:cSld"):  # Reihenfolge im Schema: cSld, clrMapOvr, transition, timing
        vorher = sld.find(qn(tag))
        if vorher is not None:
            vorher.addnext(neu)
            return


def _bild(folie, prs, png, titel, name):
    b = folie.shapes.add_picture(io.BytesIO(png), 0, 0, prs.slide_width, prs.slide_height)
    b.name = name
    b._element.nvPicPr.cNvPr.set("descr", titel or "")
    return b


def _text(folie, zeilen, schrift):
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE
    from pptx.util import Emu, Pt
    for z in zeilen:
        tb = folie.shapes.add_textbox(Emu(int(z["x"] * EMU_PX)), Emu(int(z["y"] * EMU_PX)),
                                      Emu(max(1, int(z["w"] * EMU_PX))), Emu(max(1, int(z["h"] * EMU_PX))))
        tf = tb.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.word_wrap = False
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        run = tf.paragraphs[0].add_run()
        run.text = z["t"]
        run.font.size = Pt(max(1, round(z["h"] / 1.2 * 0.5 * 2) / 2))  # Wortbox ≈ 1,2 × Schriftgrad; 1 px = 0,5 pt
        run.font.name = schrift
        run.font.bold, run.font.italic = z["fett"], z["kursiv"]
        _unsichtbar(run)


def schreiben(folien, clips, ziel, html, notizen=False):
    from pptx import Presentation
    from pptx.util import Emu
    from ..marke import Marke
    schrift = Marke().schrift_text
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(B * EMU_PX), Emu(H * EMU_PX)
    for e in folien:
        m = e["m"]
        f = prs.slides.add_slide(prs.slide_layouts[6])
        pfad = str((Path(html).parent / e["clip"]).resolve()) if e["clip"] else None
        if pfad and pfad in clips:
            dauer, poster = clips[pfad]
            v = f.shapes.add_movie(pfad, 0, 0, prs.slide_width, prs.slide_height, poster_frame_image=io.BytesIO(poster),
                                   mime_type="video/mp4")
            v.name = "Clip"
            oben = _bild(f, prs, e["png"], m.get("titel"), "Standbild für Druck")
            _ablauf(f, oben.shape_id, v.shape_id, dauer)
        else:
            _bild(f, prs, e["png"], m.get("titel"), f"Szene {m['nr']}")
        _text(f, e["zeilen"], schrift)
        if notizen and m.get("notizen"):
            f.notes_slide.notes_text_frame.text = m["notizen"]
    Path(ziel).parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(ziel))
    return len(prs.slides._sldIdLst)


def pptx(html, ziel, notizen=False, anhang=False, videos=True, faktor=1.0, still=False):
    kanal, _ = werkzeuge.browser()
    if not still:
        print(f"Aufnahme mit {kanal}, {int(B * faktor)} × {int(H * faktor)}:")
    folien, clips, fehler = aufnehmen(html, anhang=anhang, faktor=faktor, videos=videos, still=still)
    n = schreiben(folien, clips, ziel, html, notizen)
    if not still:
        print(f"GEBAUT: {Path(ziel).name} – {n} Folien{', ' + str(len(clips)) + ' Clips' if clips else ''}"
              f"{', mit Notizen' if notizen else ', ohne Notizen'} · {Path(ziel).stat().st_size // 1024} KB")
        print("Skriptfehler: " + ("; ".join(fehler) if fehler else "keine"))
    return {"ziel": Path(ziel), "folien": n, "clips": len(clips), "fehler": fehler}
