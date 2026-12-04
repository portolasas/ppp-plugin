"""Clips für Stationen: Aufnahmen schneiden (ffmpeg) oder Platzhalter-Clips anlegen. Pfade relativ zum Deck-Ordner.

bippt html clips <Ordner> [IDs …] [--neu]       alle Clips aus clips/schnitt.json, deren Aufnahme da ist (oder nur IDs)
bippt html clips <Ordner> --analyse ID …        Ruhephasen und Kontaktbogen (clips/analyse/<ID>.png), ohne zu schneiden
bippt html clips <Ordner> --platzhalter [IDs]   Platzhalter-Clip (6 s, „Aufnahme folgt“) für jede Station ohne Clip;
                                                die Szene station markiert ihn als Platzhalter-Clip

clips/schnitt.json, je Clip-ID ein Eintrag (Zeiten in Sekunden der Quelle, außer standbild):
  quelle      Datei oder Liste von Dateien (werden aneinandergehängt; gleiche Auflösung), relativ zum Deck-Ordner
  ausschnitt  [x, y, b, h] in Pixeln der Quelle; ohne Angabe das ganze Bild
  von, bis    nur dieser Teil der Quelle
  schneiden   [[von, bis], …] fällt ganz weg
  abschnitte  [[von, bis, tempo], …] feste Tempi (ersetzen die Ruheerkennung in diesen Bereichen)
  tempo       Grundtempo außerhalb der Ruhephasen (Standard 1)
  ruhe        {"min": 6, "ziel": 2, "ende": 4, "db": -45}: Ruhephasen ab min Sekunden ohne Bewegung schrumpfen auf ziel
              Sekunden, die letzte (Endbild) auf ende Sekunden; false schaltet das aus. Kürzere Pausen bleiben, damit
              Text lesbar ist (Aufnahme-Drehbuch: vor jedem wichtigen Bild 2 bis 3 Sekunden ruhig halten).
  standbild   Zeit im fertigen Clip für das Standbild (Standard 2)

Ergebnis in clips/fertig/: <ID>.mp4 (H.264, yuv420p, 30 fps, ohne Ton, +faststart), <ID>.jpg (Standbild) und <ID>.json
(dauer, quelle_s, kuerzungen: gekürzte Wartezeiten ab 30 s; die Szene station blendet dort „Wartezeit gekürzt“ ein).
ffmpeg: bippt umgebung --gerendert zeigt, welches gefunden wird; ffprobe ist nicht nötig.
"""
import json
import re
import subprocess
from pathlib import Path

from . import werkzeuge

BREITE, HOEHE, FPS = 1920, 1080, 30
RAND = "0x111111"


def _ff():
    ff = werkzeuge.ffmpeg()
    if not ff:
        raise SystemExit("FEHLER: ffmpeg fehlt (bippt umgebung --gerendert; bippt einrichten --gerendert nach Zustimmung)")
    return ff


def probe(pfad, ff=None):
    """(Dauer in s, Breite, Höhe) aus der Ausgabe von ffmpeg -i (ohne ffprobe)."""
    r = subprocess.run([ff or _ff(), "-hide_banner", "-i", str(pfad)], capture_output=True, text=True, errors="replace")
    d = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
    g = re.search(r"Video: .*?(\d{2,5})x(\d{2,5})", r.stderr)
    if not d or not g:
        raise SystemExit(f"FEHLER: {pfad} ist kein lesbares Video")
    return int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]), int(g[1]), int(g[2])


def _deck(pfad):
    from .bauen import spec_laden
    sp, spec = spec_laden(pfad)
    return sp.parent, spec


def _schnitt(ordner):
    p = ordner / "clips" / "schnitt.json"
    if not p.is_file():
        raise SystemExit(f"FEHLER: {p} fehlt (bippt html aufnahmen legt es an)")
    return json.loads(p.read_text(encoding="utf-8"))


def _quellen(ordner, cfg):
    q = cfg["quelle"]
    return [ordner / x for x in (q if isinstance(q, list) else [q])]


def _eingang(ordner, cfg, ff):
    """ffmpeg-Eingänge und Filteranfang [roh]: Quellen aneinandergehängt, Ausschnitt, auf Full HD eingepasst."""
    qs = _quellen(ordner, cfg)
    args = []
    for q in qs:
        args += ["-i", str(q)]
    teile = "".join(f"[{i}:v]" for i in range(len(qs)))
    f = f"{teile}concat=n={len(qs)}:v=1:a=0[q0];" if len(qs) > 1 else "[0:v]null[q0];"
    a = cfg.get("ausschnitt")
    crop = f"crop={a[2]}:{a[3]}:{a[0]}:{a[1]}," if a else ""
    f += (f"[q0]{crop}scale={BREITE}:{HOEHE}:force_original_aspect_ratio=decrease:flags=lanczos,"
          f"pad={BREITE}:{HOEHE}:(ow-iw)/2:(oh-ih)/2:color={RAND},setsar=1,fps={FPS}[roh]")
    return args, f, sum(probe(q, ff)[0] for q in qs)


def ruhephasen(ff, args, f, von, bis, db, mindauer):
    """Zeiträume ohne sichtbare Bewegung (freezedetect auf verkleinertem Bild)."""
    g = f + f";[roh]trim=start={von}:end={bis},setpts=PTS-STARTPTS,scale=640:-2,freezedetect=n={db}dB:d={mindauer}[a]"
    r = subprocess.run([ff, "-hide_banner", "-nostats", *args, "-filter_complex", g, "-map", "[a]", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace")
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", r.stderr)]
    if len(ends) < len(starts):
        ends.append(bis - von)
    return [(von + a, von + b) for a, b in zip(starts, ends) if b - a >= mindauer]


def abschnitte(cfg, dauer, ruhe):
    """Liste (von, bis, tempo, gekürzt) über die verwendete Quelle; tempo None = fällt weg."""
    von, bis = cfg.get("von", 0), cfg.get("bis") or dauer
    tempo = cfg.get("tempo", 1)
    raus = sorted(cfg.get("schneiden", []))
    fest = sorted(cfg.get("abschnitte", []))
    r = cfg.get("ruhe") or {}
    ziel = r.get("ziel", 2) if cfg.get("ruhe", True) is not False else None
    ziel_ende = r.get("ende", 4)
    marken = {von, bis}
    for a, b in [tuple(x[:2]) for x in raus] + [(x[0], x[1]) for x in fest] + list(ruhe):
        marken |= {max(von, min(bis, a)), max(von, min(bis, b))}
    punkte = sorted(marken)
    out = []
    for a, b in zip(punkte, punkte[1:]):
        if b - a < 0.05:
            continue
        mitte = (a + b) / 2
        if any(x <= mitte < y for x, y in raus):
            out.append((a, b, None, True))
            continue
        f_ = next((x[2] for x in fest if x[0] <= mitte < x[1]), None)
        if f_ is not None:
            out.append((a, b, f_, False))
        elif ziel and any(x <= mitte < y for x, y in ruhe):
            am_ende = any(x <= mitte < y and y >= bis - 0.05 for x, y in ruhe)
            out.append((a, b, max(tempo, (b - a) / (ziel_ende if am_ende else ziel)), True))
        else:
            out.append((a, b, tempo, False))
    zus = []
    for s in out:
        if zus and zus[-1][2] == s[2] and zus[-1][3] == s[3] and abs(zus[-1][1] - s[0]) < 0.01 and not s[3]:
            zus[-1] = (zus[-1][0], s[1], s[2], s[3])
        else:
            zus.append(s)
    return zus


def _info(video):
    j = Path(video).with_suffix(".json")
    try:
        return json.loads(j.read_text(encoding="utf-8")) if j.is_file() else {}
    except ValueError:
        return {}


def _standbild(ff, video, zeit):
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{zeit:.2f}", "-i", str(video), "-frames:v", "1",
                    "-q:v", "3", str(Path(video).with_suffix(".jpg"))], check=True)


def clip_schneiden(ordner, cid, cfg, ff):
    args, f, dauer = _eingang(ordner, cfg, ff)
    von, bis = cfg.get("von", 0), cfg.get("bis") or dauer
    r = cfg.get("ruhe", {})
    ruhe = [] if r is False else ruhephasen(ff, args, f, von, bis, (r or {}).get("db", -45), (r or {}).get("min", 6))
    nutz = [s for s in abschnitte(cfg, dauer, ruhe) if s[2] is not None]
    n = len(nutz)
    g = f + f";[roh]split={n}" + "".join(f"[s{i}]" for i in range(n)) + ";"
    t_aus, karte, kuerz = 0.0, [], []
    for i, (a, b, k, gek) in enumerate(nutz):
        g += f"[s{i}]trim=start={a:.3f}:end={b:.3f},setpts=(PTS-STARTPTS)/{k:.4f},fps={FPS}[v{i}];"
        laenge = (b - a) / k
        karte.append({"quelle": [round(a, 2), round(b, 2)], "aus": [round(t_aus, 2), round(t_aus + laenge, 2)], "tempo": round(k, 2)})
        if gek and kuerz and t_aus - kuerz[-1]["bis"] < 2.5 and t_aus + laenge - kuerz[-1]["t"] <= 8:
            kuerz[-1]["bis"] = round(t_aus + max(laenge, 1.5), 2)  # dicht dahinter: zur vorigen zählen
            kuerz[-1]["original_s"] += round(b - a)
        elif gek and b - a >= 8:
            kuerz.append({"t": round(t_aus, 2), "bis": round(t_aus + max(laenge, 1.5), 2), "original_s": round(b - a)})
        t_aus += laenge
    g += "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[out]"
    ziel = ordner / "clips" / "fertig" / f"{cid}.mp4"
    ziel.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", *args, "-filter_complex", g, "-map", "[out]",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high",
                    "-movflags", "+faststart", "-an", str(ziel)], check=True)
    d_aus = probe(ziel, ff)[0]
    _standbild(ff, ziel, min(cfg.get("standbild", 2), max(0, d_aus - 0.2)))
    kuerz = [k for k in kuerz if k["original_s"] >= 30]
    info = {"dauer": round(d_aus, 2), "quelle_s": round(bis - von, 1), "kuerzungen": kuerz, "abschnitte": karte}
    ziel.with_suffix(".json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{cid}: {bis - von:.0f} s Aufnahme → {d_aus:.0f} s Clip, {len(kuerz)} Wartezeiten gekürzt")
    return info


def schneiden(pfad, ids=None, neu=False):
    ordner, _ = _deck(pfad)
    ff = _ff()
    alle = _schnitt(ordner)
    ids = ids or [k for k in alle if not k.startswith("_")]
    fehlt_ = 0
    for cid in ids:
        cfg = alle.get(cid)
        if not cfg:
            print(f"{cid}: kein Eintrag in clips/schnitt.json")
            fehlt_ += 1
            continue
        fehlt = [q for q in _quellen(ordner, cfg) if not q.is_file()]
        if fehlt:
            print(f"{cid}: Aufnahme fehlt ({', '.join(q.name for q in fehlt)})")
            continue
        ziel = ordner / "clips" / "fertig" / f"{cid}.mp4"
        neuer = ziel.is_file() and ziel.stat().st_mtime > max(q.stat().st_mtime for q in _quellen(ordner, cfg))
        if neuer and not neu and not _info(ziel).get("platzhalter"):
            print(f"{cid}: aktuell (--neu schneidet neu)")
            continue
        clip_schneiden(ordner, cid, cfg, ff)
    return 1 if fehlt_ else 0


def analyse(pfad, ids):
    ordner, _ = _deck(pfad)
    ff = _ff()
    alle = _schnitt(ordner)
    for cid in ids:
        cfg = alle[cid]
        print(cid)
        args, f, dauer = _eingang(ordner, cfg, ff)
        von, bis = cfg.get("von", 0), cfg.get("bis") or dauer
        r = cfg.get("ruhe") or {}
        for a, b in ruhephasen(ff, args, f, von, bis, r.get("db", -45), r.get("min", 6)):
            print(f"  Ruhe {a:7.1f} – {b:7.1f}  ({b - a:5.1f} s)")
        schritt = max(2, int((bis - von) / 48))
        aus = ordner / "clips" / "analyse" / f"{cid}.png"
        aus.parent.mkdir(parents=True, exist_ok=True)
        g = f + f";[roh]trim=start={von}:end={bis},setpts=PTS-STARTPTS,fps=1/{schritt},scale=480:-2,tile=6x8[k]"
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", *args, "-filter_complex", g, "-map", "[k]",
                        "-frames:v", "1", str(aus)], check=True)
        print(f"  Kontaktbogen: {aus.relative_to(ordner)} (ein Bild alle {schritt} s ab {von} s)")
    return 0


# ---------------------------------------------------------------- Platzhalter-Clips
def _platzhalter_bild(ziel, sid, titel, zeile):
    """Standbild 1920 × 1080 in Dark Green: „Platzhalter-Clip“ in Akzentgrün, ID und Titel weiß."""
    from PIL import Image, ImageDraw
    from ..marke import Marke
    f = Marke().farben
    dg, ag = f"#{f.get('darkGreen', '08312A')}", f"#{f.get('accentGreen', '00E47C')}"
    bild = Image.new("RGB", (BREITE, HOEHE), dg)
    d = ImageDraw.Draw(bild)
    d.rounded_rectangle((160, 380, 220, 388), radius=4, fill=ag)
    d.text((240, 366), "PLATZHALTER-CLIP", fill=ag, font=werkzeuge.schrift(34, True))
    d.text((160, 430), f"{sid} · {titel}"[:60], fill="white", font=werkzeuge.schrift(72, True))
    d.text((160, 540), zeile, fill="white", font=werkzeuge.schrift(40))
    bild.save(ziel, quality=90)


def platzhalter(pfad, ids=None, neu=False, dauer=6):
    """Für Stationen ohne Clip: clips/fertig/<ID>.mp4 (Standbild mit Fortschrittsbalken), .jpg und .json."""
    from .bauen import folien
    ordner, spec = _deck(pfad)
    ff = _ff()
    stationen = [(nr, f) for nr, f in enumerate(folien(spec), 1) if f["szene"] == "station"]
    if not stationen:
        print("Keine Station in der Spec.")
        return 0
    fertig = ordner / "clips" / "fertig"
    fertig.mkdir(parents=True, exist_ok=True)
    from ..marke import Marke
    ag = Marke(spec.get("marke")).farben.get("accentGreen", "00E47C")
    n = 0
    for nr, f in stationen:
        sid = f.get("id") or f"S{nr:02d}"
        if ids and sid not in ids:
            continue
        ziel = fertig / f"{sid}.mp4"
        info_alt = _info(ziel)
        if ziel.is_file() and not (neu and info_alt.get("platzhalter")):
            print(f"{sid}: Clip vorhanden{' (Platzhalter; --neu legt ihn neu an)' if info_alt.get('platzhalter') else ''}")
            continue
        zeile = "Aufnahme folgt" + (f" · geplant {f['ziel']}" if f.get("ziel") else "")
        jpg = ziel.with_suffix(".jpg")
        _platzhalter_bild(jpg, sid, f.get("titel", ""), zeile)
        g = (f"[0:v]scale={BREITE}:{HOEHE},setsar=1,fps={FPS}[b];color=c=0x{ag}:s={BREITE}x10:r={FPS}[l];"
             f"[b][l]overlay=x='-w+W*t/{dauer}':y=H-10:shortest=1,format=yuv420p[out]")
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-t", str(dauer), "-i", str(jpg),
                        "-filter_complex", g, "-map", "[out]", "-t", str(dauer), "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "28", "-profile:v", "high", "-movflags", "+faststart", "-an", str(ziel)], check=True)
        info = {"dauer": dauer, "platzhalter": True, "kuerzungen": []}
        ziel.with_suffix(".json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"{sid}: Platzhalter-Clip {ziel.relative_to(ordner).as_posix()} ({dauer} s)")
        n += 1
    print(f"ERGEBNIS: {n} Platzhalter-Clip(s)")
    return 0
