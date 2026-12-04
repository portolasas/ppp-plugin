"""Werkzeuge des gerenderten Wegs finden: Playwright (Python), Edge oder Chrome, ffmpeg.

- Playwright nutzt den installierten Browser (channel msedge oder chrome); kein Download von Chromium, das H.264 nicht
  abspielt. Reihenfolge: $BIPPT_BROWSER, Edge, Chrome.
- ffmpeg (Clips schneiden, Platzhalter-Clips): $BIPPT_FFMPEG, PATH, WinGet (Gyan.FFmpeg), das Paket imageio-ffmpeg
  (pip --user, kommt mit `bippt einrichten --gerendert`). Das ffmpeg von Playwright taugt nicht: es kann kein H.264.
"""
import importlib.util
import os
import shutil
import sys
from pathlib import Path

REQUIREMENTS = Path(__file__).resolve().parents[2] / "requirements-gerendert.txt"


def playwright_da():
    return importlib.util.find_spec("playwright") is not None


def _edge():
    if sys.platform == "win32":
        bases = [os.environ.get(v) for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        kand = [Path(b) / "Microsoft" / "Edge" / "Application" / "msedge.exe" for b in bases if b]
    elif sys.platform == "darwin":
        kand = [Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")]
    else:
        w = shutil.which("microsoft-edge") or shutil.which("microsoft-edge-stable")
        kand = [Path(w)] if w else []
    return next((p for p in kand if p.is_file()), None)


def _chrome():
    if sys.platform == "win32":
        bases = [os.environ.get(v) for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
        kand = [Path(b) / "Google" / "Chrome" / "Application" / "chrome.exe" for b in bases if b]
    elif sys.platform == "darwin":
        kand = [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")]
    else:
        w = shutil.which("google-chrome") or shutil.which("google-chrome-stable")
        kand = [Path(w)] if w else []
    return next((p for p in kand if p.is_file()), None)


def browser():
    """(channel für Playwright, Pfad) oder (None, None)."""
    wahl = os.environ.get("BIPPT_BROWSER")
    if wahl in ("msedge", "chrome"):
        return wahl, (_edge() if wahl == "msedge" else _chrome())
    e = _edge()
    if e:
        return "msedge", e
    c = _chrome()
    if c:
        return "chrome", c
    return None, None


def starten(p, **kw):
    """Browser für die Sichtprüfung starten (Playwright sync_api `p`)."""
    kanal, _ = browser()
    if not kanal:
        raise SystemExit("FEHLER: weder Edge noch Chrome gefunden (bippt umgebung --gerendert)")
    return p.chromium.launch(channel=kanal, **kw)


def ffmpeg():
    """Pfad zu einem ffmpeg mit H.264 oder None."""
    env = os.environ.get("BIPPT_FFMPEG")
    if env and Path(env).is_file():
        return env
    w = shutil.which("ffmpeg")
    if w:
        return w
    winget = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Microsoft" / "WinGet" / "Packages"
    if winget.is_dir():
        for p in sorted(winget.glob("Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe")):
            return str(p)
    if importlib.util.find_spec("imageio_ffmpeg"):
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:  # noqa: BLE001 – Paket da, Programm fehlt
            return None
    return None


def schrift(groesse, fett=False):
    """Systemschrift mit Umlauten für Bilder aus PIL (Kontaktbogen, Platzhalter-Clip): Segoe UI, Arial, DejaVu."""
    from PIL import ImageFont
    kand = (["C:/Windows/Fonts/segoeuib.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if fett else
            ["C:/Windows/Fonts/segoeui.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    for k in kand:
        if Path(k).is_file():
            return ImageFont.truetype(k, groesse)
    try:
        return ImageFont.load_default(size=groesse)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def bericht():
    """Zeilen für `bippt umgebung --gerendert` und ob der Weg geht (ffmpeg ist optional: nur für Clips)."""
    zeilen, ok = [], True
    pw = playwright_da()
    zeilen.append(f"  {'ok' if pw else 'FEHLT':7} Paket playwright (Sichtprüfung, statische PowerPoint)")
    ok = ok and pw
    try:
        import PIL  # noqa: F401
        zeilen.append("  ok      Paket PIL (Kontaktbögen)")
    except ImportError:
        zeilen.append("  FEHLT   Paket PIL (Kontaktbögen)")
        ok = False
    kanal, pfad = browser()
    zeilen.append(f"  {'ok' if kanal else 'FEHLT':7} Browser {f'{kanal} ({pfad})' if kanal else 'Edge oder Chrome installieren'}")
    ok = ok and bool(kanal)
    ff = ffmpeg()
    zeilen.append(f"  {'ok' if ff else 'optional':7} ffmpeg {ff or '(nur für Clips: bippt einrichten --gerendert installiert imageio-ffmpeg)'}")
    if not (pw and ok):
        zeilen.append("          Pakete installieren (nach Zustimmung des Nutzers): bippt einrichten --gerendert")
    return zeilen, ok
