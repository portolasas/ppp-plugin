"""Sichtprüfung der gerenderten Präsentation mit Playwright und Edge (oder Chrome), in 1920 × 1080 wie am Beamer.

bippt html pruefen <Ordner> [--szenen 3,7] [--anhang] [--alle-schritte 2,4] [--faktor 1]
  baut vorher neu; Ergebnis in _render_html/ neben index.html (über _render*/ ignoriert):
  szene_NN.png        Endzustand je Szene des Vortrags (NN = Position wie im Direktlink #NN)
  szene_NN_zoom.png   Zoom-Szenen: Bild vor dem Zoom als szene_NN.png, das aufgezogene Vollbild hier
  anhang_NN.png       mit --anhang
  schritt_NN_K.png    jeder Klickschritt K der Szenen aus --alle-schritte (über die Tasten, mit Animation)
  kontaktbogen.png    je 12 Szenen ein Bogen (kontaktbogen_2.png …), mit Nummer und Szene
  befunde.json        alles Gemessene
Gemessen werden je Szene: Skript- und Konsolenfehler, Inhalt außerhalb der Bühne, abgeschnittener Text (Box zu klein),
Inhalt in der Fußzeile, Titel mit mehr als zwei Zeilen, Bilder, die nicht laden, fehlende Clips. Platzhalter („Bild
folgt“, „Aufnahme folgt“, Platzhalter-Clip) sind Hinweise, keine Befunde. ERGEBNIS: OK oder BEFUNDE (Rückgabe 1).
"""
import json
from pathlib import Path

from . import werkzeuge

B, H = 1920, 1080

# Endliche Animationen bis zu ihrem Ende abwarten, auch Szenen, die sich nach Zeit abspielen (etwa 20 s); die Grenze
# sichert nur gegen Hänger. Endlose Animationen (iterations Infinity) und angehaltene zählen nicht.
WARTEN_GRENZE_MS = 60000

WARTEN_JS = r"""
async (grenze) => {
  await document.fonts.ready;
  const ende = Date.now() + grenze;
  for (;;) {
    const laufend = document.getAnimations().filter(a => {
      const t = a.effect && a.effect.getComputedTiming();
      return a.playState === 'running' && t && t.iterations !== Infinity;
    });
    if (!laufend.length || Date.now() > ende) break;
    await Promise.race([Promise.all(laufend.map(a => a.finished.catch(() => null))), new Promise(r => setTimeout(r, 1200))]);
  }
  const z = document.querySelector('.sz.aktiv .zaehler[data-lief]');
  if (z) await new Promise(r => setTimeout(r, 2000));
  return true;
}
"""

MESSEN_JS = r"""
() => {
  const sz = document.querySelector('.sz.aktiv'), B = document.getElementById('buehne');
  const br = B.getBoundingClientRect(), s = br.width / 1600;
  const fussEl = document.querySelector('.ch-fuss'), fuss = fussEl.getBoundingClientRect();
  const fussDa = !B.classList.contains('zoom') && parseFloat(getComputedStyle(fussEl).opacity) > 0.1;
  const befunde = [], gesehen = new Set();
  const sichtbar = el => {
    for (let e = el; e && e !== document.body; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.05) return false;
    }
    return true;
  };
  const name = el => el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className.trim()
    ? '.' + el.className.trim().split(/\s+/).filter(c => !/^(rein|an|aktiv)$/.test(c)).join('.') : '');
  const text = el => (el.innerText || el.getAttribute('alt') || '').replace(/\s+/g, ' ').trim().slice(0, 70);
  const blatt = el => /^(IMG|VIDEO|svg|CANVAS)$/.test(el.tagName) ||
    [...el.childNodes].some(n => n.nodeType === 3 && n.nodeValue.trim());
  const melden = (art, el, mehr) => {
    const k = art + '|' + name(el) + '|' + text(el);
    if (gesehen.has(k)) return;
    gesehen.add(k); befunde.push(Object.assign({art, element: name(el), text: text(el)}, mehr || {}));
  };
  const voll = sz.classList.contains('gezoomt');
  for (const el of sz.querySelectorAll('.sz-innen *')) {
    if (!voll && el.closest('.zm-voll')) continue;
    if (voll && !el.closest('.zm-voll')) continue;
    if (!sichtbar(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if (blatt(el) && (r.left < br.left - 2 || r.right > br.right + 2 || r.top < br.top - 2 || r.bottom > br.bottom + 2))
      melden('außerhalb der Bühne', el);
    const cs = getComputedStyle(el);
    if (text(el) && (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') && el.tagName !== 'IMG' &&
        (el.scrollHeight > el.clientHeight + 2 || el.scrollWidth > el.clientWidth + 2))
      melden('Text abgeschnitten', el, {fehlt_px: Math.round(Math.max(el.scrollHeight - el.clientHeight, el.scrollWidth - el.clientWidth))});
    if (fussDa && !voll && blatt(el) && r.bottom > fuss.top - 6 * s && r.top < fuss.bottom && r.right > fuss.left && r.left < fuss.right)
      melden('in der Fußzeile', el);
  }
  for (const h of sz.querySelectorAll('.h1, .ti-h, .kp-h, .sl-h')) {
    if (!sichtbar(h)) continue;
    const lh = parseFloat(getComputedStyle(h).lineHeight) * s;
    const zeilen = Math.round(h.getBoundingClientRect().height / lh);
    if (zeilen > 2 && h.classList.contains('h1')) melden('Titel mit ' + zeilen + ' Zeilen', h);
    if (zeilen > 3) melden('Titel mit ' + zeilen + ' Zeilen', h);
  }
  for (const img of sz.querySelectorAll('img')) {
    if (img.closest('.zm-voll') && !voll) continue;
    if (img.getAttribute('src') && img.complete && img.naturalWidth === 0) melden('Bild lädt nicht', img);
  }
  for (const v of sz.querySelectorAll('video')) if (v.error) melden('Video lädt nicht', v, {src: v.getAttribute('src')});
  const hinweise = [...sz.querySelectorAll('.bild-fehlt, .pz, .st-marke')].map(e => text(e)).filter(Boolean);
  return {befunde, hinweise};
}
"""


def _bogen(bilder, aus, faktor):
    """Kontaktbögen zu je 12 Bildern (3 × 4), mit Nummer und Szene über jedem Bild."""
    from PIL import Image, ImageDraw
    font = werkzeuge.schrift(22)
    w, h, kopf = 800, 450, 34
    boegen = []
    for teil in range(0, len(bilder), 12):
        sub = bilder[teil:teil + 12]
        zeilen = (len(sub) + 2) // 3
        bogen = Image.new("RGB", (3 * w + 40, zeilen * (h + kopf) + (zeilen + 1) * 10), "white")
        d = ImageDraw.Draw(bogen)
        for i, (pfad, label) in enumerate(sub):
            x, y = 10 + (i % 3) * (w + 10), 10 + (i // 3) * (h + kopf + 10)
            d.text((x + 2, y + 4), label, fill=(8, 49, 42), font=font)
            bogen.paste(Image.open(pfad).convert("RGB").resize((w, h), Image.LANCZOS), (x, y + kopf))
        name = "kontaktbogen.png" if len(bilder) <= 12 else f"kontaktbogen_{teil // 12 + 1}.png"
        bogen.save(aus / name)
        boegen.append(aus / name)
    return boegen


class Seite:
    """Geöffnete Präsentation im Browser; sammelt Skript- und Konsolenfehler."""

    def __init__(self, p, html, faktor=1.0):
        self.html, self.fehler = Path(html), []
        self.browser = werkzeuge.starten(p)
        self.pg = self.browser.new_page(viewport={"width": B, "height": H}, device_scale_factor=faktor)
        self.pg.on("pageerror", lambda e: self.fehler.append(f"Skriptfehler: {e}"))
        self.pg.on("console", lambda m: self.fehler.append(f"Konsole: {m.text}") if m.type == "error" else None)
        self.pg.goto(self.html.as_uri() + "#1")
        self.pg.wait_for_function("window.huelle && window.huelle.stand")
        self.meta = self.pg.evaluate("JSON.parse(document.getElementById('meta').textContent)")
        self.haupt = [m for m in self.meta if m["rolle"] == "haupt"]
        self.anhang = [m for m in self.meta if m["rolle"] == "anhang"]

    def warten(self, extra=0):
        self.pg.evaluate(WARTEN_JS, WARTEN_GRENZE_MS)
        if extra:
            self.pg.wait_for_timeout(extra)

    def zeigen(self, i, s="ende"):
        """i = Position in Vortrag und Anhang ab 0; s = Klickschritt oder 'ende'."""
        self.pg.evaluate("([i, s]) => window.huelle.zeigen(i, s)", [i, s])
        self.warten(120)
        return self.pg.evaluate("+document.querySelector('.sz.aktiv').dataset.schritte || 0")

    def bild(self, pfad):
        self.pg.screenshot(path=str(pfad))
        return pfad

    def messen(self):
        return self.pg.evaluate(MESSEN_JS)

    def schliessen(self):
        self.browser.close()


def pruefen(html, szenen=None, anhang=False, alle_schritte=None, faktor=1.0, still=False):
    from playwright.sync_api import sync_playwright
    html = Path(html).resolve()
    aus = html.parent / "_render_html"
    aus.mkdir(exist_ok=True)
    if not szenen:  # voller Lauf: alte Bilder weg; mit --szenen bleiben die übrigen stehen
        for alt in aus.glob("*.png"):
            alt.unlink()
    kanal, _ = werkzeuge.browser()
    bilder, befunde, hinweise, je_szene = [], [], [], []
    with sync_playwright() as p:
        s = Seite(p, html, faktor)
        ziele = [(i, m, f"szene_{i + 1:02d}", f"{i + 1}") for i, m in enumerate(s.haupt) if not szenen or i + 1 in szenen]
        if anhang:
            n = len(s.haupt)
            ziele += [(n + j, m, f"anhang_{j + 1:02d}", f"A{j + 1}") for j, m in enumerate(s.anhang)]
        for i, m, name, label in ziele:
            vorher = len(s.fehler)
            zs = m.get("zoom")
            s.zeigen(i, zs - 1 if zs else "ende")
            erg = s.messen()
            bilder.append((s.bild(aus / f"{name}.png"), f"{label} · {m['szene']} · {m['titel'][:60]}"))
            if zs:
                s.zeigen(i, "ende")
                s.warten(900)
                z = s.messen()
                erg["befunde"] += [dict(b, zoom=True) for b in z["befunde"]]
                erg["hinweise"] += z["hinweise"]
                bilder.append((s.bild(aus / f"{name}_zoom.png"), f"{label} · Zoom"))
            if m.get("clip") and not (html.parent / m["clip"]).is_file():
                erg["befunde"].append({"art": "Clip fehlt", "element": "video", "text": m["clip"]})
            for f in s.fehler[vorher:]:
                erg["befunde"].append({"art": "Fehler der Seite", "element": "", "text": f})
            for b_ in erg["befunde"]:
                befunde.append(dict(b_, szene=label, titel=m["titel"]))
            hinweise += [f"{label}: {h}" for h in dict.fromkeys(erg["hinweise"])]
            je_szene.append({"nr": label, "szene": m["szene"], "titel": m["titel"], "befunde": erg["befunde"],
                             "hinweise": list(dict.fromkeys(erg["hinweise"]))})
            if not still:
                zeile = "ok" if not erg["befunde"] else "; ".join(f"{b_['art']}: {b_['element']} „{b_['text'][:40]}“"
                                                                    for b_ in erg["befunde"][:3])
                print(f"  {label:>4} {m['szene']:10} {zeile}")
        for nr in alle_schritte or []:
            if not 1 <= nr <= len(s.haupt):
                continue
            n = s.zeigen(nr - 1, 0)
            s.warten(300)
            s.bild(aus / f"schritt_{nr:02d}_0.png")
            for k in range(1, n + 1):
                s.pg.keyboard.press("ArrowRight")
                s.pg.wait_for_timeout(250)
                s.warten(700 if k == s.haupt[nr - 1].get("zoom") else 0)
                s.bild(aus / f"schritt_{nr:02d}_{k}.png")
            if not still:
                print(f"  Schritte Szene {nr}: {n + 1} Bilder (schritt_{nr:02d}_0 … _{n})")
        rest = s.fehler[:]
        s.schliessen()
    boegen = _bogen(bilder, aus, faktor) if bilder else []
    erg = {"html": str(html), "browser": kanal, "bilder": [str(b_[0]) for b_ in bilder], "boegen": [str(b_) for b_ in boegen],
           "befunde": befunde, "hinweise": hinweise, "fehler": rest, "szenen": je_szene}
    (aus / "befunde.json").write_text(json.dumps(erg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if not still:
        for h in hinweise:
            print(f"  HINWEIS {h}")
        print(f"KONTAKTBOGEN: {', '.join(str(b_) for b_ in boegen) or '–'}")
        print(f"Bilder: {len(bilder)} in {aus} · Browser {kanal} · {int(B * faktor)} × {int(H * faktor)}")
        print("Skriptfehler: " + ("; ".join(rest) if rest else "keine"))
        print("ERGEBNIS: " + ("OK" if not befunde else f"{len(befunde)} BEFUNDE"))
    return erg
