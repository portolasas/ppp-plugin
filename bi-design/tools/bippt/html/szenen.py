"""Standardszenen der Hülle. Jede Szene registriert sich mit `@szene`; Felder und Beispiele: `bippt html szenen`
und skills/bi-ppt/reference/gerendert.md › Bausteine. Gemeinsame Felder jeder Folie: titel, notizen, kapitel, anhang,
pptx (Zustände für die statische PowerPoint)."""
from .bausteine import (S, bild, clip_info, clip_pfad, data_uri, esc, eyebrow, fazit, icon, lead, liste, logo, medien,
                        platzhalter, quelle, rel, szene, t, titel, ul, warn, zahl)

KLICK = "klick: true = ein Klickschritt je Eintrag (sonst alles beim Betreten, gestaffelt)"
BAND = "band: Kernaussage als Band unten (Text oder {label, text})"


def _punkte_klick(f, start=1):
    """Punkte einzeln per Klick (f.klick) ab Schritt start; Rückgabe (html, letzter Schritt)."""
    punkte = liste(f.get("punkte"))
    if f.get("klick") and punkte:
        return ul(punkte, "pk gross", einzeln_ab=start), start + len(punkte) - 1
    return ul(punkte, "pk gross rein"), start - 1


def _min(wert):
    """Minuten deutsch: 1.5 → „1,5 Min.“; leer bleibt leer."""
    if wert in (None, ""):
        return ""
    return f"{wert:g}".replace(".", ",") + " Min." if isinstance(wert, (int, float)) else f"{wert} Min."


def _band(f, schritt):
    return fazit(f.get("band"), schritt if f.get("klick") else 0)


@szene("titel", felder={"titel": "Titel des Vortrags", "untertitel": "Zeile oder Liste von Zeilen",
                        "anlass": "kleine Zeile über dem Titel (Standard: Spec anlass)",
                        "vortragender": "Name und Rolle (Standard: Spec vortragender)", "datum": "Standard: Spec datum",
                        "icon": "Brand-Icon rechts, Akzentgrün auf Dark Green", "bild": "statt Icon ein Bild rechts"})
def sz_titel(f, ctx):
    """Titelfolie auf Dark Green: Logo, Anlass, Titel, Untertitel, Vortragender; rechts optional Icon oder Bild."""
    sp = ctx.spec
    anlass = f.get("anlass", sp.get("anlass", ""))
    unter = liste(f.get("untertitel", sp.get("untertitel")))
    autor = " · ".join(x for x in (f.get("vortragender", sp.get("vortragender")), f.get("datum", sp.get("datum"))) if x)
    lg = logo("White")
    rechts = ""
    if f.get("bild"):
        rechts = f'<div class="ti-bild rein" style="--i:4">{bild(f["bild"])}</div>'
    elif f.get("icon"):
        rechts = f'<div class="ti-icon rein" style="--i:4">{icon(f["icon"], "accentgreen", "ic gross")}</div>'
    return ("dunkel",
            (f'<img class="ti-logo rein" src="{lg}" alt="Logo">' if lg else "")
            + f'<div class="ti-text">{eyebrow(anlass, 1)}<h1 class="ti-h rein" style="--i:2">{t(f.get("titel"))}</h1>'
            + "".join(f'<p class="ti-sub rein" style="--i:{3 + i}">{t(z)}</p>' for i, z in enumerate(unter))
            + (f'<p class="ti-autor rein" style="--i:6">{t(autor)}</p>' if autor else "")
            + f'</div>{rechts}<i class="ti-linie"></i>')


@szene("agenda", felder={"titel": "Standard „Agenda“", "punkte": "eigene Einträge statt der Kapitel der Spec",
                         "jetzt": "Name des Kapitels, das hervorgehoben wird (Agenda erneut zeigen)",
                         "minuten": "true = Minuten je Kapitel aus der Spec (kapitel[].minuten) zeigen", "klick": KLICK})
def sz_agenda(f, ctx):
    """Ablauf des Vortrags: die Kapitel der Spec nummeriert, optional mit Minuten; ein Kapitel hervorgehoben."""
    eintraege = [{"name": p} if isinstance(p, str) else p for p in liste(f.get("punkte"))] or \
                [k for k in ctx.kapitel if not k.get("anhang")]
    mit_min = f.get("minuten", True) and any(e.get("minuten") for e in eintraege)
    jetzt, zeilen = f.get("jetzt"), []
    for i, e in enumerate(eintraege):
        art = " jetzt" if jetzt and e.get("name") == jetzt else ""
        mins = f'<span class="ag-min">{esc(_min(e.get("minuten")))}</span>' if mit_min else ""
        unter = f'<small>{t(e.get("untertitel"))}</small>' if e.get("untertitel") else ""
        attr = S(i + 1) if f.get("klick") else f' style="--i:{i + 1}"'
        zeilen.append(f'<li class="ag-z{art}{"" if f.get("klick") else " rein"}"{attr}><b>{i + 1:02d}</b>'
                      f'<span>{t(e.get("titel") or e.get("name"))}{unter}</span>{mins}</li>')
    summe = ""
    if mit_min:
        try:
            gesamt = sum(float(str(e.get("minuten") or 0).replace(",", ".")) for e in eintraege)
            summe = f'<div class="ag-summe rein" style="--i:9">zusammen {f"{gesamt:g}".replace(".", ",")} Min.</div>'
        except ValueError:
            warn("agenda: minuten sind keine Zahlen")
    titel_ = dict(f, titel=f.get("titel") or "Agenda")
    block = f'<div class="ag-block" style="--n:{len(eintraege)}"><ol class="ag">{"".join(zeilen)}</ol>{summe}</div>'
    return ("hell", titel(titel_) + block,
            len(eintraege) if f.get("klick") else 0)


@szene("kapitel", felder={"titel": "Titel des Kapitels", "untertitel": "eine Zeile",
                          "kapitel": "Name aus spec.kapitel (Standard: titel)"})
def sz_kapitel(f, ctx):
    """Kapiteltrenner auf Dark Green: links Nummer, Titel, Untertitel; rechts der Fahrplan, das aktuelle Kapitel
    in Akzentgrün, erledigte voll, kommende gedämpft."""
    kap = [k for k in ctx.kapitel if not k.get("anhang")]
    name = f.get("kapitel") or f.get("titel")
    ji = next((i for i, k in enumerate(kap) if k["name"] == name), -1)
    plan = "".join(f'<li class="kp-k{" jetzt" if i == ji else (" fertig" if i < ji else "")} rein" style="--i:{2 + i}">'
                   f'<i></i><span>{t(k.get("titel") or k["name"])}</span></li>' for i, k in enumerate(kap))
    nummer = f"Kapitel {ji + 1}" if ji >= 0 else ""
    return ("dunkel", f'<div class="kp"><div class="kp-l">{eyebrow(nummer)}'
            f'<h2 class="kp-h rein" style="--i:1">{t(f.get("titel"))}</h2>'
            + (f'<p class="kp-sub rein" style="--i:2">{t(f.get("untertitel"))}</p>' if f.get("untertitel") else "")
            + f'</div><ol class="kp-plan">{plan}</ol></div>')


@szene("karten", felder={"titel": "Aktionstitel", "lead": "Satz unter dem Titel",
                         "karten": "[{icon, titel, text, punkte, hervor}] – 2 bis 6 Karten", "klick": KLICK, "band": BAND,
                         "quelle": "Quelle der Aussagen"})
def sz_karten(f, ctx):
    """Karten nebeneinander (bis 4, darüber in Reihen zu 3): Icon, Titel, Text oder Punkte; optional eine je Klick."""
    karten = liste(f.get("karten"))
    if not karten:
        warn("karten: keine Karten")
    spalten = len(karten) if len(karten) <= 4 else 3
    out = []
    for i, k in enumerate(karten):
        hv = bool(k.get("hervor"))
        attr = S(i + 1) if f.get("klick") else f' style="--i:{i + 2}"'
        ic = icon(k.get("icon"), "white" if hv else "darkgreen") if k.get("icon") else ""
        inhalt = (f'<p>{t(k.get("text"))}</p>' if k.get("text") else "") + ul(k.get("punkte"), stagger=False)
        out.append(f'<div class="ka{" hv" if hv else ""}{"" if f.get("klick") else " rein"}"{attr}>{ic}'
                   f'<h3>{t(k.get("titel"))}</h3>{inhalt}</div>')
    n = len(karten) if f.get("klick") else 0
    return ("hell", titel(f) + lead(f.get("lead")) + f'<div class="ka-reihe" style="--sp:{spalten}">{"".join(out)}</div>'
            + quelle(f.get("quelle")) + _band(f, n + 1), n + (1 if f.get("klick") and f.get("band") else 0))


@szene("text_bild", felder={"titel": "Aktionstitel", "lead": "Satz unter dem Titel", "punkte": "Liste", "klick": KLICK,
                            "bild": "Datei in bilder/ (png, jpg, svg)", "video": "Clip statt Bild (läuft in Schleife)",
                            "adresse": "kleine Zeile über dem Bild", "seite": "links = Bild links (Standard rechts)",
                            "band": BAND, "quelle": "Quelle"})
def sz_text_bild(f, ctx):
    """Text links, Bild oder Video im schmalen Rahmen rechts (oder umgekehrt)."""
    pk, letzter = _punkte_klick(f)
    rahmen, _ = medien(f)
    seite = " links" if f.get("seite") == "links" else ""
    schritte = letzter + (1 if f.get("klick") and f.get("band") else 0)
    return ("hell", titel(f) + f'<div class="tb{seite}"><div class="tb-t">{lead(f.get("lead"))}{pk}</div>'
            f'<div class="tb-m rein" style="--i:3">{rahmen}</div></div>' + quelle(f.get("quelle"))
            + _band(f, letzter + 1), schritte)


@szene("zoom", felder={"titel": "Aktionstitel", "lead": "Satz unter dem Titel", "punkte": "Liste", "klick": KLICK,
                       "bild": "Standbild (Datei in bilder/)", "video": "Clip, der im Vollbild läuft (clips/…)",
                       "schleife": "Video in Schleife (Standard true)", "adresse": "kleine Zeile über dem Bild",
                       "seite": "links = Bild links"})
def sz_zoom(f, ctx):
    """Wie text_bild; der letzte Klick zieht das Bild weich auf Vollbild auf (FLIP), dort läuft das Video.
    ← zurück zieht es wieder in den Rahmen."""
    pk, letzter = _punkte_klick(f)
    zs = letzter + 1
    rahmen, voll = medien(f, zs)
    seite = " links" if f.get("seite") == "links" else ""
    hinweis = '<span class="zm-tipp rein" style="--i:5"><i></i>Klick: Vollbild</span>'
    return ("hell", titel(f) + f'<div class="tb{seite}"><div class="tb-t">{lead(f.get("lead"))}{pk}</div>'
            f'<div class="tb-m rein" style="--i:3">{rahmen}{hinweis}</div></div>' + voll, zs)


@szene("zahlen", felder={"titel": "Aktionstitel", "lead": "Satz unter dem Titel",
                         "zahlen": "[{wert, label, text, icon}] – 2 bis 4; Zahlen zählen beim Erscheinen hoch",
                         "klick": KLICK, "band": BAND, "quelle": "Pflicht: Datei, Datum"})
def sz_zahlen(f, ctx):
    """Kennzahlen groß, je mit Bezeichnung und einem Satz; Zahlen zählen hoch. Jede Zahl braucht eine Quelle."""
    zahlen = liste(f.get("zahlen"))
    if zahlen and not f.get("quelle"):
        warn("zahlen ohne quelle")
    out = []
    for i, z in enumerate(zahlen):
        attr = S(i + 1) if f.get("klick") else f' style="--i:{i + 2}"'
        out.append(f'<div class="za{"" if f.get("klick") else " rein"}"{attr}>{icon(z.get("icon")) if z.get("icon") else ""}'
                   f'<div class="za-w">{zahl(z.get("wert", ""))}</div><b>{t(z.get("label"))}</b>'
                   + (f'<span>{t(z.get("text"))}</span>' if z.get("text") else "") + "</div>")
    n = len(zahlen) if f.get("klick") else 0
    return ("hell", titel(f) + lead(f.get("lead")) + f'<div class="za-reihe" style="--sp:{max(1, len(zahlen))}">{"".join(out)}</div>'
            + quelle(f.get("quelle")) + _band(f, n + 1), n + (1 if f.get("klick") and f.get("band") else 0))


def _dauer(sek):
    m, s = divmod(int(round(float(sek))), 60)
    return f"{m}:{s:02d}"


def _original(sek):
    return f"{int(round(sek))} s" if sek < 90 else f"{max(2, round(sek / 60))} Min."


@szene("station", felder={"id": "Clip-ID aus dem Aufnahme-Drehbuch (clips/fertig/<id>.mp4, .jpg, .json)",
                          "titel": "Titel der Station", "ort": "Zusatz in der Kopfzeile (z. B. Programm)",
                          "sehen": "Liste: was der Clip zeigt, in Reihenfolge (3 bis 5 Punkte)",
                          "wer": "[[Rolle, Text], …] oder [{rolle, text, icon}]: wer im Clip handelt",
                          "achten": "Satz für das Band „Achten Sie auf“", "achten_label": "Standard „Achten Sie auf“",
                          "ziel": "geplante Länge („2:00“), steht im Platzhalter",
                          "einblendungen": "[{t, bis, text}] Untertitel im Clip, Sekunden des fertigen Clips",
                          "ersatz": "ID eines vorläufigen Clips, solange <id> fehlt"})
def sz_station(f, ctx):
    """Station: links was der Clip zeigt und wer handelt, rechts das Standbild. Ein Klick zieht es auf Vollbild, dort
    läuft der Clip (bei jedem Betreten frisch geladen) mit Einblendungen, Hinweis „Wartezeit gekürzt“ und Zeitleiste.
    Ohne Clip: Platzhalter „Aufnahme folgt“, kein Klick. Platzhalter-Clips (bippt html clips --platzhalter) sind
    markiert."""
    sid = f.get("id", "")
    pfad, vorlaeufig = clip_pfad(sid), False
    if not pfad and f.get("ersatz"):
        pfad = clip_pfad(f["ersatz"])
        vorlaeufig = bool(pfad)
    info = clip_info(pfad)
    links = []
    if f.get("sehen"):
        lis = "".join(f"<li>{t(x)}</li>" for x in liste(f["sehen"]))
        links.append(f'<div class="rein" style="--i:2"><p class="st-lab">Im Clip</p><ol class="st-sehen">{lis}</ol></div>')
    if f.get("wer"):
        zeilen = []
        for w in liste(f["wer"]):
            rolle, text, ic = (w.get("rolle"), w.get("text"), w.get("icon")) if isinstance(w, dict) else (list(w) + [None])[:3]
            zeilen.append(f'<div class="st-w">{icon(ic) if ic else "<i></i>"}<span><b>{t(rolle)}:</b> {t(text)}</span></div>')
        links.append(f'<div class="st-wer rein" style="--i:3">{"".join(zeilen)}</div>')
    voll, schritte = "", 0
    if pfad:
        still = pfad.with_suffix(".jpg")
        img = data_uri(still) if still.is_file() else ""
        if not img:
            warn(f"Standbild fehlt für Clip {sid}: {still.name} (bippt html clips)")
        marke_ = ""
        if vorlaeufig:
            marke_ = '<span class="st-marke">Vorläufiger Clip</span>'
        elif info.get("platzhalter"):
            marke_ = '<span class="st-marke">Platzhalter-Clip</span>'
        klein = (f'<figure class="md zm" data-zs="1">{marke_}<div class="md-rahmen"><div class="zm-flaeche">'
                 f'<img src="{img}" alt=""></div></div></figure>')
        ein = "".join(f'<span class="cl-e" data-t0="{e.get("t", 0)}" data-t1="{e.get("bis", 9999)}">{t(e.get("text"))}</span>'
                      for e in liste(f.get("einblendungen")))
        warte = "".join(f'<span class="cl-e" data-t0="{k["t"]}" data-t1="{max(k["bis"], k["t"] + 2.8)}"><i class="uhr"></i>'
                        f'Wartezeit gekürzt <small>· im Original {_original(k["original_s"])}</small></span>'
                        for k in info.get("kuerzungen", []))
        voll = (f'<div class="zm-voll"><img alt=""><video class="zm-video st-video" src="{esc(rel(pfad))}" muted playsinline '
                f'preload="none"></video><div class="cl-ein">{ein}</div><div class="st-warte">{warte}</div>'
                f'<div class="st-leiste"><i class="cl-fort"></i></div></div>')
        schritte = 1
        teile = [f'Clip <b>{_dauer(info["dauer"])}</b>'] if info.get("dauer") else []
        if info.get("kuerzungen") and info.get("quelle_s"):
            teile.append(f"aus {_original(info['quelle_s'])} Aufnahme")
        rechts = klein + (f'<div class="st-meta"><span>{" · ".join(teile)}</span>'
                          f'<span class="st-play"><i></i>Klick: Vollbild</span></div>')
    else:
        warn(f"Clip fehlt, Platzhalter: {sid}")
        ziel = f" · geplant {f['ziel']}" if f.get("ziel") else ""
        rechts = (f'<div class="md-rahmen">{platzhalter(f"Clip {sid}", "Aufnahme folgt" + ziel, art="clip")}</div>'
                  f'<div class="st-meta">Aufnahme-Drehbuch, Station {esc(sid)}</div>')
    kopf = f"Station {sid}" + (f" · {f['ort']}" if f.get("ort") else "")
    band = fazit({"label": f.get("achten_label", "Achten Sie auf"), "text": f["achten"]}) if f.get("achten") else ""
    return ("hell", eyebrow(kopf) + titel(f)
            + f'<div class="st"><div class="st-l">{"".join(links)}</div><div class="st-r rein" style="--i:2">{rechts}</div></div>'
            + band + voll, schritte)


@szene("schluss", felder={"titel": "Kernsatz oder Bitte, groß", "eyebrow": "kleine Zeile darüber (z. B. „Unsere Bitte“)",
                          "punkte": "nummerierte Liste: Anliegen, nächste Schritte", "klick": KLICK,
                          "kontakt": "Zeile unten (Rolle, Kanal; keine privaten Angaben)"})
def sz_schluss(f, ctx):
    """Schluss auf Dark Green: Kernsatz groß links, rechts nummerierte Anliegen oder nächste Schritte, unten Kontakt."""
    punkte = liste(f.get("punkte"))
    lis = ""
    for i, p in enumerate(punkte):
        attr = S(i + 1) if f.get("klick") else f' class="rein" style="--i:{i + 3}"'
        lis += f"<li{attr}><b>{i + 1}</b><span>{t(p)}</span></li>"
    kontakt = f'<div class="sl-kontakt rein" style="--i:8">{t(f.get("kontakt"))}</div>' if f.get("kontakt") else ""
    return ("dunkel", f'<div class="sl"><div class="sl-l">{eyebrow(f.get("eyebrow"))}'
            f'<h2 class="sl-h rein" style="--i:1">{t(f.get("titel"))}</h2></div>'
            + (f'<ol class="sl-p">{lis}</ol>' if punkte else "") + f"</div>{kontakt}",
            len(punkte) if f.get("klick") else 0)


@szene("folie", felder={"titel": "Titel", "lead": "Satz", "punkte": "Liste", "karten": "wie Szene karten",
                        "tabelle": "{kopf: [...], zeilen: [[...], …]}", "band": BAND, "quelle": "Quelle"})
def sz_folie(f, ctx):
    """Schlichte Folie (Anhang, Backup): Titel, Text, Punkte, Karten oder Tabelle, ohne Klickschritte."""
    teile = [lead(f.get("lead"))]
    if f.get("tabelle"):
        tb = f["tabelle"]
        kopf = "".join(f"<th>{t(k)}</th>" for k in tb.get("kopf", []))
        zeilen = "".join("<tr>" + "".join(f"<td>{t(c)}</td>" for c in z) + "</tr>" for z in tb.get("zeilen", []))
        teile.append(f'<table class="tab rein" style="--i:2"><thead><tr>{kopf}</tr></thead><tbody>{zeilen}</tbody></table>')
    if f.get("karten"):
        n = len(liste(f["karten"]))
        teile.append(f'<div class="ka-reihe" style="--sp:{n if n <= 4 else 3}">' + "".join(
            f'<div class="ka rein" style="--i:{i + 2}">{icon(k.get("icon")) if k.get("icon") else ""}<h3>{t(k.get("titel"))}</h3>'
            + (f'<p>{t(k.get("text"))}</p>' if k.get("text") else "") + ul(k.get("punkte"), stagger=False) + "</div>"
            for i, k in enumerate(liste(f["karten"]))) + "</div>")
    if f.get("punkte"):
        teile.append(ul(f["punkte"], "pk gross rein"))
    if not any(teile[1:]) and not f.get("lead"):
        warn(f"Folie ohne Inhalt: {f.get('titel', '')}")
    return ("hell", titel(f) + f'<div class="fo">{"".join(teile)}</div>' + quelle(f.get("quelle")) + fazit(f.get("band")))
