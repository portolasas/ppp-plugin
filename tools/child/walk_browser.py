"""Child process of ppp walk: runs a walk file in the installed Edge with Playwright. Argument: options as JSON."""
from __future__ import annotations

import base64
import json
import os
import shutil
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from ppplib import walk as W
from ppplib.report import Report

# seconds without a change before a state counts as settled; the tests set less for their static stand-in page
QUIET = float(os.environ.get("PPP_WALK_QUIET") or 2.5)
# seconds without a change that are enough between two actions: the next click waits for its control and an expect waits
# itself, only a picture needs the app at rest. Twelve runs at the real app spent 60 % of their time in the full quiet
# time after every step, and a key press had changed the app for the last time after 0.1 s (2026-12-01)
BETWEEN = min(QUIET, float(os.environ.get("PPP_WALK_BETWEEN") or 0.6))
# seconds an expect still looks once an expectation before it has failed in this viewport: one run waited five times
# 30 s for a campaign that was no longer there (2026-12-01)
AFTER_MISS = 5.0
SIGN_IN =("login.microsoftonline.com", "login.microsoft.com", "login.live.com", "login.windows.net")
# single sign-on passes through the sign-in host within seconds; only a page that stays this long is one the user has to
# act on. Six of nine runs printed the line for a start nobody signed in for, and one of them cost a card (2026-12-01)
SIGN_IN_STAYS = 8.0
# seconds the refresh control is visible beside an empty ready control before the walk presses it. Every start had waited
# the whole timeout for that press: 93 s at the default where the app itself took 8 s (2026-12-01)
REFRESH_AFTER = 5.0
# actions after which the app can change; an expect or a shot only looks at it
ACTING = ("click", "type", "hover", "key", "scroll")
PHASES = ("launch", "start", "app", "quiet", "pictures", "close")


class Spent:
    """Where the seconds of a run went: one phase runs at a time, and the wait for quiet at the end of a settle counts
    as quiet whatever the phase."""

    def __init__(self):
        self.seconds = dict.fromkeys(PHASES, 0.0)
        self.phase, self.since = "launch", time.monotonic()
        self.starts: list[dict] = []

    def enter(self, phase: str) -> None:
        now = time.monotonic()
        self.seconds[self.phase] += now - self.since
        self.phase, self.since = phase, now

    def quiet(self, seconds: float) -> None:
        self.seconds["quiet"] += seconds
        self.seconds[self.phase] -= seconds

    def record(self) -> dict:
        """For report.json: the phases in seconds, their sum, and each start with its presses of refresh."""
        self.enter(self.phase)
        seconds = {phase: round(max(self.seconds[phase], 0), 1) for phase in PHASES}
        return {"total": round(sum(seconds.values()), 1), **seconds, "starts": self.starts}

    @staticmethod
    def line(record: dict) -> str:
        notes = []
        for start in record["starts"]:
            if start.get("signIn"):
                notes.append(f"{start['viewport']} sign-in page {start['signIn']:.0f} s")
            if start.get("refreshAt"):
                notes.append(f"{start['viewport']} refresh pressed at {' and '.join(f'{s:.0f}' for s in start['refreshAt'])} s")
        parts = [f"{phase} {record[phase]:.0f}" + (f" ({'; '.join(notes)})" if phase == "start" and notes else "")
                 for phase in PHASES]
        return f"time {record['total']:.0f} s: {', '.join(parts)}"


SPENT = Spent()

SCAN = """() => {
  const ids = new Map();
  const id = el => { if (!ids.has(el)) ids.set(el, ids.size); return ids.get(el); };
  const rgb = c => { const m = /rgba?\\(([^)]+)\\)/.exec(c || ''); return m ? m[1].split(',').map(Number) : null; };
  const clear = c => !c || c === 'transparent' || /rgba\\(.*,\\s*0\\)$/.test(c);
  const out = [];
  for (const el of document.querySelectorAll('[data-control-name]')) {
    const s = getComputedStyle(el), r = el.getBoundingClientRect();
    if (s.visibility === 'hidden' || s.display === 'none' || r.width <= 0 || r.height <= 0) continue;
    const parent = el.parentElement ? el.parentElement.closest('[data-control-name]') : null;
    const p = parent ? parent.getBoundingClientRect() : null;
    let scroller = false;
    for (let a = el.parentElement; a; a = a.parentElement) {
      const o = getComputedStyle(a);
      if (/auto|scroll/.test(o.overflowY + o.overflowX) && (a.scrollHeight > a.clientHeight + 1 || a.scrollWidth > a.clientWidth + 1)) { scroller = true; break; }
    }
    const own = [el, ...el.querySelectorAll('*')].filter(n => n === el || n.closest('[data-control-name]') === el);
    let truncated = false, split = '', text = '', broken = false, painted = false, interactive = false, labelled = false, fg = null, bg = null;
    for (const n of own) {
      const o = getComputedStyle(n);
      const words = [...n.childNodes].filter(c => c.nodeType === 3).map(c => c.textContent).join('').trim();
      if (words) {
        text = text || words;
        painted = true;
        if (!fg) {
          fg = rgb(o.color);
          for (let a = n; a && !bg; a = a.parentElement) {
            const c = rgb(getComputedStyle(a).backgroundColor);
            if (getComputedStyle(a).backgroundImage !== 'none') break;  // on a picture no colour can be judged
            if (c && (c.length < 4 || c[3] === 1)) bg = c;
          }
        }
        if (!/auto|scroll/.test(o.overflowY + o.overflowX) && (n.scrollWidth > n.clientWidth + 1 || n.scrollHeight > n.clientHeight + 1)) truncated = true;
        for (const t of [...n.childNodes].filter(c => c.nodeType === 3 && c.textContent.trim())) {
          const range = document.createRange(); range.selectNodeContents(t);
          const parts = [...range.getClientRects()].filter(q => q.width > 0);
          // text cut by a clipping box inside the control, e.g. beside the chevron of a dropdown; the rectangles hold
          // ascent and descent, so a small overhang is font metrics (PAPPS-20261103-WIN-02, PAPPS-20261103-WIN-03)
          for (let a = n; a && !truncated; a = a === el ? null : a.parentElement) {
            const ao = getComputedStyle(a), q = a.getBoundingClientRect();
            if (/auto|scroll/.test(ao.overflowY + ao.overflowX) && (a.scrollHeight > a.clientHeight + 1 || a.scrollWidth > a.clientWidth + 1)) continue;
            const x = /hidden|clip|auto|scroll/.test(ao.overflowX), y = /hidden|clip|auto|scroll/.test(ao.overflowY);
            truncated = parts.some(r => (x && (r.left < q.left - 1 || r.right > q.right + 1)) || (y && (r.top < q.top - 2 || r.bottom > q.bottom + 2)));
          }
          for (const m of t.textContent.matchAll(/\\S{2,}/g)) {
            range.setStart(t, m.index); range.setEnd(t, m.index + m[0].length);
            const tops = [...range.getClientRects()].filter(q => q.width > 0).map(q => q.top).sort((a, b) => a - b);
            if (!split && tops.some((top, i) => i > 0 && top - tops[i - 1] > 2)) split = m[0];
          }
        }
      }
      if (n.tagName === 'BUTTON' || n.tagName === 'A' || n.getAttribute('role') === 'button') interactive = true;
      if (n.getAttribute('aria-label') || n.getAttribute('title') || n.getAttribute('alt')) labelled = true;
      if (n.tagName === 'IMG') { painted = true; if (n.complete && !n.naturalWidth) broken = true; }
      if (n.tagName === 'svg' || n.tagName === 'INPUT' || n.tagName === 'TEXTAREA' || n.tagName === 'SELECT') painted = true;
      if (!clear(o.backgroundColor) || o.backgroundImage !== 'none' || parseFloat(o.borderTopWidth) > 0) painted = true;
    }
    let lines = 0, cut = '';
    const label = interactive && own.find(n => [...n.childNodes].some(c => c.nodeType === 3 && c.textContent.trim()));
    if (label) {
      const range = document.createRange(); range.selectNodeContents(label);
      const tops = [...range.getClientRects()].filter(q => q.width > 0).map(q => q.top).sort((a, b) => a - b);
      lines = tops.filter((t, i) => i === 0 || t - tops[i - 1] > 2).length;
    }
    // a classic button paints its border on a layer with margin -0.5px, outside its own box (PAPPS-20261103-WIN-01)
    const layer = own.find(n => n.classList && n.classList.contains('appmagic-borderfill-container')) || el;
    const ls = getComputedStyle(layer), b = layer.getBoundingClientRect();
    if (['Top', 'Right', 'Bottom', 'Left'].some(k => parseFloat(ls['border' + k + 'Width']) > 0)) {
      for (let a = layer.parentElement; a && !cut; a = a.parentElement) {
        const o = getComputedStyle(a), q = a.getBoundingClientRect();
        if (/auto|scroll/.test(o.overflowY + o.overflowX) && (a.scrollHeight > a.clientHeight + 1 || a.scrollWidth > a.clientWidth + 1)) continue;
        if (q.right <= b.left || q.left >= b.right || q.bottom <= b.top || q.top >= b.bottom) continue;
        const x = /hidden|clip|auto|scroll/.test(o.overflowX), y = /hidden|clip|auto|scroll/.test(o.overflowY);
        const lost = [y ? q.top - b.top : 0, x ? b.right - q.right : 0, y ? b.bottom - q.bottom : 0, x ? q.left - b.left : 0];
        const sides = ['top', 'right', 'bottom', 'left'].filter((_, i) => lost[i] > 0.1);
        const owner = a.closest('[data-control-name]');
        if (sides.length) cut = `${owner ? owner.getAttribute('data-control-name') : a.tagName.toLowerCase()} (${sides.join(', ')})`;
      }
    }
    out.push({name: el.getAttribute('data-control-name'), x: r.x, y: r.y, w: r.width, h: r.height, id: id(el),
      parent: parent ? id(parent) : null, parentName: parent ? parent.getAttribute('data-control-name') : '',
      px: p ? p.x : 0, py: p ? p.y : 0, pw: p ? p.width : 0, ph: p ? p.height : 0,
      scroller, transparent: !painted, truncated, broken, text: text.slice(0, 60), interactive, labelled: labelled || !!text, fg, bg,
      lines, cut, split});
  }
  return out;
}"""

OVERLAY = """([items, color, inside]) => {
  const root = document.createElement('div');
  root.id = 'ppp-overlay';
  root.style.cssText = 'position:fixed;left:0;top:0;right:0;bottom:0;pointer-events:none;z-index:2147483647';
  for (const i of items) {
    const box = document.createElement('div');
    box.style.cssText = `position:absolute;box-sizing:border-box;left:${i.x}px;top:${i.y}px;width:${i.w}px;height:${i.h}px;`;
    if (i.n) {
      box.style.border = `3px solid ${color}`;
      const tag = document.createElement('div');
      tag.textContent = i.n;
      tag.className = 'ppp-tag';
      tag.style.cssText = `position:absolute;left:-3px;top:-3px;transform:translate(-75%,-75%);min-width:22px;height:22px;line-height:22px;border-radius:11px;text-align:center;font:bold 13px Segoe UI,Arial,sans-serif;color:#fff;background:${color}`;
      box.appendChild(tag);
    } else {
      box.style.background = '#8a8a8a';
    }
    root.appendChild(box);
  }
  document.documentElement.appendChild(root);
  // a number at the edge of the picture was cut off (GEN-20261105-WIN-03): move it inside
  return [...root.querySelectorAll('.ppp-tag')].map(tag => {
    let r = tag.getBoundingClientRect();
    if (inside) {
      const dx = Math.max(0, inside.x - r.left) - Math.max(0, r.right - inside.x - inside.width);
      const dy = Math.max(0, inside.y - r.top) - Math.max(0, r.bottom - inside.y - inside.height);
      if (dx || dy) { tag.style.translate = `${dx}px ${dy}px`; r = tag.getBoundingClientRect(); }
    }
    return {x: r.x, y: r.y, width: r.width, height: r.height};
  });
}"""

# the part of a control its clipping parents leave visible, in its frame; a frame around the whole box landed on other
# content (PAPPS-20261103-WIN-06)
EXPOSED = """el => {
  const r = el.getBoundingClientRect();
  let left = Math.max(0, r.left), top = Math.max(0, r.top), right = Math.min(innerWidth, r.right), bottom = Math.min(innerHeight, r.bottom);
  for (let a = el.parentElement; a; a = a.parentElement) {
    const s = getComputedStyle(a), b = a.getBoundingClientRect(), x = b.left + a.clientLeft, y = b.top + a.clientTop;
    if (s.display === 'none' || s.visibility === 'hidden') return {x: r.x, y: r.y, width: 0, height: 0, ratio: 0, fullX: r.x, fullY: r.y};
    if (/hidden|clip|auto|scroll/.test(s.overflowX)) { left = Math.max(left, x); right = Math.min(right, x + a.clientWidth); }
    if (/hidden|clip|auto|scroll/.test(s.overflowY)) { top = Math.max(top, y); bottom = Math.min(bottom, y + a.clientHeight); }
  }
  const width = Math.max(0, right - left), height = Math.max(0, bottom - top);
  return {x: left, y: top, width, height, ratio: width * height / Math.max(1, r.width * r.height), fullX: r.x, fullY: r.y};
}"""

# a marked control into view inside the app's scrolling containers, as little as needed; the page itself stays. What it
# moves is scrolled back after the picture: a marked picture left a preview outside the window and the next click without
# effect (GEN-20261105-WIN-04)
SCROLL_INTO_VIEW = """el => {
  const moved = window.__pppScrolled = window.__pppScrolled || [];
  let scrolled = 0;
  for (let a = el.parentElement; a && a !== document.body && a !== document.documentElement; a = a.parentElement) {
    const s = getComputedStyle(a), b = a.getBoundingClientRect();
    for (const [over, start, end, pos, size, edge] of [['overflowY', 'top', 'bottom', 'scrollTop', 'clientHeight', 'clientTop'],
                                                        ['overflowX', 'left', 'right', 'scrollLeft', 'clientWidth', 'clientLeft']]) {
      if (!/auto|scroll/.test(s[over])) continue;
      const r = el.getBoundingClientRect(), low = b[start] + a[edge], high = low + a[size];
      if (r[start] < low || r[end] > high) { moved.push([a, pos, a[pos]]); scrolled++; }
      if (r[start] < low) a[pos] -= low - r[start];
      else if (r[end] > high) a[pos] += Math.min(r[end] - high, r[start] - low);
    }
  }
  return scrolled;
}"""

SCROLL_BACK = """() => {
  const moved = window.__pppScrolled || [];
  for (const [a, pos, value] of moved.reverse()) a[pos] = value;
  window.__pppScrolled = [];
  return moved.length;
}"""

# a selection painted blue over the page in a guide picture (PAPPS-20261103-WIN-06)
CLEAR_SELECTION = """() => {
  getSelection()?.removeAllRanges();
  const f = document.activeElement;
  if (f && /^(INPUT|TEXTAREA)$/.test(f.tagName)) {
    try { f.setSelectionRange(f.value.length, f.value.length); } catch (e) {}
    f.blur();
  }
}"""


COMPARE = """async ([before, after]) => {
  const load = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = 'data:image/png;base64,' + src; });
  const [a, b] = [await load(before), await load(after)];
  // the app frame came out one pixel larger in another run (1365x751 -> 1366x752): compare what both pictures cover
  const size = a.width !== b.width || a.height !== b.height ? `${a.width}x${a.height} -> ${b.width}x${b.height}` : '';
  if (Math.abs(a.width - b.width) > 2 || Math.abs(a.height - b.height) > 2) return {size};
  const W = Math.min(a.width, b.width), H = Math.min(a.height, b.height);
  const canvas = n => { const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d'); g.drawImage(n, 0, 0); return [c, g]; };
  const [, ga] = canvas(a), [cb, gb] = canvas(b);
  const da = ga.getImageData(0, 0, W, H), db = gb.getImageData(0, 0, W, H);
  let changed = 0, left = W, top = H, right = -1, bottom = -1;
  for (let y = 0, i = 0; y < H; y++) for (let x = 0; x < W; x++, i += 4) {
    const differs = Math.max(Math.abs(da.data[i] - db.data[i]), Math.abs(da.data[i+1] - db.data[i+1]), Math.abs(da.data[i+2] - db.data[i+2])) > 16;
    if (differs) {
      changed++; left = Math.min(left, x); top = Math.min(top, y); right = Math.max(right, x); bottom = Math.max(bottom, y);
      db.data[i] = 255; db.data[i+1] = 0; db.data[i+2] = 0;
    } else for (let k = 0; k < 3; k++) db.data[i+k] = 255 - (255 - db.data[i+k]) / 3;
  }
  if (!changed) return {percent: 0, size};
  gb.putImageData(db, 0, 0);
  return {size, percent: 100 * changed / (W * H), box: [left, top, right - left + 1, bottom - top + 1], diff: cb.toDataURL('image/png').split(',')[1]};
}"""

# up to six pictures side by side with their names: one image to look at instead of six, so a guide's pictures do not
# fill the chat
SHEET = """async ([pictures, names]) => {
  const load = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = 'data:image/png;base64,' + src; });
  const images = await Promise.all(pictures.map(load));
  const COLS = 2, WIDTH = 760, GAP = 16, LABEL = 26;
  const sizes = images.map(i => { const w = Math.min(WIDTH, i.width); return [w, Math.round(i.height * w / i.width)]; });
  const rows = [];
  for (let r = 0; r * COLS < images.length; r++) rows.push(Math.max(...sizes.slice(r * COLS, r * COLS + COLS).map(s => s[1])) + LABEL + GAP);
  const c = document.createElement('canvas');
  c.width = COLS * WIDTH + (COLS + 1) * GAP; c.height = rows.reduce((a, b) => a + b, GAP);
  const g = c.getContext('2d');
  g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
  g.font = 'bold 16px Segoe UI, Arial, sans-serif'; g.strokeStyle = '#888';
  let y = GAP;
  rows.forEach((height, r) => {
    for (let k = 0; k < COLS && r * COLS + k < images.length; k++) {
      const n = r * COLS + k, x = GAP + k * (WIDTH + GAP), [w, h] = sizes[n];
      g.fillStyle = '#000'; g.fillText(names[n], x, y + 18);
      g.drawImage(images[n], x, y + LABEL, w, h); g.strokeRect(x, y + LABEL, w, h);
    }
    y += height;
  });
  return c.toDataURL('image/png').split(',')[1];
}"""


POINTER = """([x, y, color]) => {
  const dot = document.createElement('div');
  dot.className = 'ppp-pointer';
  dot.style.cssText = `position:fixed;left:${x - 18}px;top:${y - 18}px;width:36px;height:36px;border-radius:18px;border:4px solid ${color};box-sizing:border-box;pointer-events:none;z-index:2147483647`;
  document.documentElement.appendChild(dot);
  setTimeout(() => dot.remove(), 900);
}"""

CAPTION = """text => {
  let bar = document.getElementById('ppp-caption');
  if (!bar) {
    bar = document.createElement('div');
    bar.id = 'ppp-caption';
    bar.style.cssText = 'position:fixed;left:0;right:0;bottom:0;padding:12px 24px;font:18px Segoe UI,Arial,sans-serif;color:#fff;background:rgba(0,0,0,.78);pointer-events:none;z-index:2147483647';
    document.documentElement.appendChild(bar);
  }
  bar.textContent = text;
}"""


def mask_script(names: list[str]) -> str:
    """For a video: masks as a style in every frame from its first moment, so no frame of the recording shows them."""
    rules = "".join(f'[data-control-name={json.dumps(n)}]{{background:#8a8a8a!important;color:transparent!important}}'
                    f'[data-control-name={json.dumps(n)}] *,img[data-control-name={json.dumps(n)}]{{visibility:hidden!important}}'
                    for n in names)
    return f"""(() => {{
      const add = () => {{ const s = document.createElement('style'); s.textContent = {json.dumps(rules)}; document.documentElement.appendChild(s); }};
      if (document.documentElement) add();
      else new MutationObserver((_, o) => {{ if (document.documentElement) {{ o.disconnect(); add(); }} }}).observe(document, {{childList: true}});
    }})();"""


class WalkFailed(Exception):
    pass


class Diagnosis:
    """With --diagnose: every error of the app in order, with the step it happened in and the body of failed responses."""

    def __init__(self):
        self.events: list[dict] = []
        self.step = "start"
        self.pending: list[tuple] = []

    def enter(self, number: int, action: str, step: dict) -> None:
        self.drain()
        self.step = f"step {number} {action} {step.get(action, '')}".rstrip()

    def add(self, kind: str, detail: str) -> None:
        self.events.append({"step": self.step, "kind": kind, "detail": detail})

    def response(self, response) -> None:
        if response.status >= 400:
            self.pending.append((self.step, response))

    def failed(self, request) -> None:
        self.add("failed", f"{request.method} {address(request.url)}: {request.failure}")

    def drain(self) -> None:
        """Bodies are read outside the event handlers; a body the browser has dropped stays empty."""
        pending, self.pending = self.pending, []
        for step, response in pending:
            try:
                body = response.text()[:2000]
            except (PlaywrightError, UnicodeDecodeError):
                body = ""
            request = response.request
            # the connector call behind the runtime's gateway, when the runtime names it; never other headers: they hold tokens
            inner = request.headers.get("x-ms-request-url", "")
            inner = f" for {request.headers.get('x-ms-request-method', '')} {address(inner)}" if inner else ""
            self.events.append({"step": step, "kind": "http", "detail": f"{response.status} {request.method} {address(response.url)}{inner}", "body": body})


def address(url: str) -> str:
    """Host and path without the query: it may hold tokens."""
    parts = urlsplit(url)
    return f"{parts.netloc}{parts.path}"


def found(page, name: str) -> list[tuple]:
    """Visible instances of a control across all frames with their boxes relative to the window; the runtime may
    render in a frame."""
    out = []
    for frame in page.frames:
        try:
            loc = frame.locator(f'[data-control-name={json.dumps(name)}]')
            for i in range(loc.count()):
                box = loc.nth(i).bounding_box()
                if box and box["width"] > 0 and box["height"] > 0:
                    out.append((loc.nth(i), box))
        except PlaywrightError:
            continue  # frame replaced during navigation
    return out


def boxes(page, name: str) -> list[dict]:
    return [box for _, box in found(page, name)]


def element(page, name: str, nth: int, timeout: float):
    locate(page, name, nth, timeout)
    return found(page, name)[nth][0]


def visible_part(control) -> dict:
    """The visible rectangle of a control relative to the window, and which share of the control it is."""
    whole = control.bounding_box()
    part = control.evaluate(EXPOSED)
    return {"x": part["x"] + whole["x"] - part["fullX"], "y": part["y"] + whole["y"] - part["fullY"],
            "width": part["width"], "height": part["height"], "ratio": part["ratio"]}


def app_area(page) -> dict | None:
    """The frame the app renders in. The player around it shows the signed-in user's name and photo, where no mask
    reaches (PAPPS-20261103-WIN-05); a mock-up without a frame has no player."""
    for frame in page.frames:
        if frame == page.main_frame:
            continue
        try:
            if frame.locator("[data-control-name]").count():
                box = frame.frame_element().bounding_box()
                if box:
                    return box
        except PlaywrightError:
            continue
    return None


def cut_to(box: dict, area: dict | None, size: dict) -> dict:
    """The box cut to the app area and the window."""
    left, top = max(box["x"], area["x"] if area else 0, 0), max(box["y"], area["y"] if area else 0, 0)
    right = min(box["x"] + box["width"], area["x"] + area["width"] if area else size["width"], size["width"])
    bottom = min(box["y"] + box["height"], area["y"] + area["height"] if area else size["height"], size["height"])
    return {"x": left, "y": top, "width": max(right - left, 1), "height": max(bottom - top, 1)}


def control_names(page) -> list[str]:
    return sorted({c["name"] for c in scan(page)})


def scan(page) -> list[dict]:
    out = []
    for number, frame in enumerate(page.frames):
        try:
            controls = frame.evaluate(SCAN)
            dx = dy = 0
            if frame != page.main_frame:
                box = frame.frame_element().bounding_box()
                dx, dy = (box["x"], box["y"]) if box else (0, 0)
        except PlaywrightError:
            continue
        for c in controls:
            c["x"] += dx
            c["y"] += dy
            c["px"] += dx
            c["py"] += dy
            c["id"] = f"{number}.{c['id']}"
            c["parent"] = None if c["parent"] is None else f"{number}.{c['parent']}"
        out += controls
    return out


def settle(page, timeout: float, quiet: float = 0, seen: dict | None = None) -> float:
    """Wait until the visible controls and their text have not changed for `quiet` seconds (default: QUIET); returns the
    moment of the last change. seen: what the last look found and since when, while nothing touched the app; the wait
    goes on from there, so a picture after a short wait costs the rest of the quiet time, not all of it again."""
    quiet = quiet or QUIET
    began = time.monotonic()
    deadline = began + timeout
    last, since = (seen["state"], seen["since"]) if seen else (None, began)
    while time.monotonic() < deadline:
        state = [(c["name"], round(c["x"]), round(c["y"]), round(c["w"]), round(c["h"]), c["text"]) for c in scan(page)]
        if state != last:
            last, since = state, time.monotonic()
        elif time.monotonic() - since >= quiet:
            break
        page.wait_for_timeout(250)
    if seen is not None:
        seen.update(state=last, since=since)
    SPENT.quiet(time.monotonic() - max(since, began))
    return since


def has_content(page, name: str) -> bool:
    script = """el => el.querySelector('[data-control-name]') !== null || (el.innerText || '').trim() !== ''
                      || el.querySelector('img,svg,input') !== null"""
    for frame in page.frames:
        try:
            loc = frame.locator(f'[data-control-name={json.dumps(name)}]')
            for i in range(loc.count()):
                if loc.nth(i).bounding_box() and loc.nth(i).evaluate(script):
                    return True
        except PlaywrightError:
            continue
    return False


def shown_texts(page, name: str) -> list[str]:
    """What the visible instances of a control show: the value of a field, else the text."""
    script = """el => { const f = el.matches('input,textarea,select') ? el : el.querySelector('input,textarea,select');
                        return f ? f.value : (el.innerText || ''); }"""
    out = []
    for frame in page.frames:
        try:
            loc = frame.locator(f'[data-control-name={json.dumps(name)}]')
            for i in range(loc.count()):
                box = loc.nth(i).bounding_box()
                if box and box["width"] > 0 and box["height"] > 0:
                    out.append(loc.nth(i).evaluate(script))
        except PlaywrightError:
            continue
    return out


def verify(page, walk: dict, step: dict, number: int, label: str, folder: Path, rep: Report, record: dict,
           mask_seen: set, timeout: float) -> bool:
    """A value may arrive late, for example from a flow, so look again until `within`. A miss is recorded with a picture
    and the walk goes on, so one run shows all deviations; with `stop` it ends the walk. Returns whether it had to
    wait: then the app changed after it was last seen quiet."""
    within = float(step.get("within", 30))
    # after a miss the walk is off its way and what follows mostly fails for the same reason: look, but not for long
    short = within > AFTER_MISS and any(not e["met"] and e["viewport"] == label for e in record["expects"])
    deadline = time.monotonic() + (AFTER_MISS if short else within)
    waited = False
    while True:
        met, found = W.expectation(step, shown_texts(page, step["expect"]))
        if met or time.monotonic() >= deadline:
            break
        waited = True
        page.wait_for_timeout(500)
    kind = next(k for k in W.EXPECTATIONS if k in step)
    title = f"{label} step {number}" + (f" ({step['scenario']})" if step.get("scenario") else "")
    what = f"{step['expect']} {kind} {step[kind]!r}"
    entry = {"viewport": label, "step": number, "scenario": step.get("scenario", ""), "expect": what, "met": met, "found": found}
    if met:
        rep.ok(f"{title}: {what}")
    else:
        entry["file"] = str(folder / take(page, walk, {"shot": f"deviation-{number}"}, folder, mask_seen, timeout)["file"])
        looked = f"; looked for {AFTER_MISS:.0f} s instead of {within:.0f} s, an expectation before it had failed" if short else ""
        rep.error(f"{title}: {what}, {found}{looked}; picture {entry['file']}")
    record["expects"].append(entry)
    if not met and step.get("stop"):  # a guard before a write: no further step on the wrong row (PAPPS-20261105-WIN-03)
        raise WalkFailed(f"stopped, {what} not met")
    return waited


def progress(text: str) -> None:
    """A line while the walk runs, so the agent sees where it stands; the report follows at the end."""
    print(f"[RUN]   {text}", flush=True)


def on_sign_in(page) -> bool:
    return (urlsplit(page.url).hostname or "").lower() in SIGN_IN


def signed_in(page, signin: float) -> float:
    """Most starts need no sign-in, so only an open sign-in page earns the long wait (user, 2026-11-04), and only one
    that stays earns a line: the agent reads that line as work for the user. Returns the seconds the page was open."""
    began, told = time.monotonic(), False
    while on_sign_in(page):
        open_for = time.monotonic() - began
        if open_for >= signin:
            raise WalkFailed("the sign-in page is still open; the user signs in in the walk window, then run again")
        if not told and open_for >= SIGN_IN_STAYS:
            progress(f"sign-in page open in the walk window for {open_for:.0f} s: waiting up to {signin:.0f} s for the user to sign in")
            told = True
        page.wait_for_timeout(500)
    if told:
        progress(f"sign-in page closed after {time.monotonic() - began:.0f} s: the walk goes on")
    return time.monotonic() - began


def wait_for(page, name: str, timeout: float, refresh: str = "", signin: float = 0, start: dict | None = None) -> float:
    """Wait for content up to the timeout. Refresh is pressed once it has stood beside the empty control for
    REFRESH_AFTER seconds, and once more a third of the timeout later. A failed wait stops the walk, so no empty picture.
    signin: how long an open sign-in page may hold the wait. start: takes the moments of the presses (refreshAt, seconds
    into the wait) and the seconds on a sign-in page (signIn)."""
    began = time.monotonic()
    deadline = began + timeout
    first, again = min(REFRESH_AFTER, timeout / 3), timeout / 3
    pressed, beside = [], None  # beside: since when refresh stands beside the empty control, or the last press
    while time.monotonic() < deadline:
        if signin and on_sign_in(page):
            spent = signed_in(page, signin)
            if start is not None:
                start["signIn"] = round(start.get("signIn", 0) + spent, 1)
            began, beside = began + spent, None
            deadline = time.monotonic() + timeout
            continue
        if has_content(page, name):
            if start is not None and pressed:
                start["refreshAt"] = [round(moment - began, 1) for moment in pressed]
            return settle(page, timeout)
        if refresh and len(pressed) < 2:
            if not boxes(page, refresh):
                beside = None
            elif beside is None:
                beside = time.monotonic()
            elif time.monotonic() - beside >= (again if pressed else first):
                click(page, refresh, 0, timeout)
                beside = time.monotonic()
                pressed.append(beside)
        page.wait_for_timeout(500)
    tried = f" after {len(pressed)} press(es) of {refresh}" if pressed else ""
    raise WalkFailed(f"{name} shows no content within {timeout:.0f} s{tried}. Controls now: {', '.join(control_names(page)) or 'none'}")


def locate(page, name: str, nth: int, timeout: float) -> dict:
    deadline = time.monotonic() + timeout
    while True:
        found = boxes(page, name)
        if len(found) > nth:
            return found[nth]
        if time.monotonic() >= deadline:
            raise WalkFailed(f"control {name} (nth {nth}) not found; visible: {', '.join(control_names(page)) or 'none'}")
        page.wait_for_timeout(250)


def centre(box: dict) -> tuple[float, float]:
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def click(page, name: str, nth: int, timeout: float) -> None:
    box = locate(page, name, nth, timeout)
    if disabled_at(page, name, box):
        raise WalkFailed(f"control {name} is disabled here, so this session may not do this step")
    page.mouse.click(*centre(box))


def type_into(page, name: str, nth: int, value: str, timeout: float) -> None:
    """Fill the control's own input and check it: Ctrl+A after a click beside the input selected the whole page
    (PAPPS-20261103-WIN-06)."""
    box = locate(page, name, nth, timeout)
    if disabled_at(page, name, box):
        raise WalkFailed(f"control {name} is disabled here, so this session may not do this step")
    control = found(page, name)[nth][0]
    field = control if control.evaluate("el => el.matches('input,textarea')") else \
        control.locator("input:not([type=hidden]),textarea").first
    if not field.count():
        raise WalkFailed(f"control {name} has no input field to type into")
    if not field.is_editable():  # fill would wait for the whole timeout (PAPPS-20261103-WIN-07)
        raise WalkFailed(f"control {name} takes no typed value, its input is read-only as in a date picker: click it, "
                         "choose with key ArrowLeft/ArrowRight and Enter, then expect the value it shows")
    field.fill(value)
    if field.input_value() != value:
        raise WalkFailed(f"control {name} shows {field.input_value()!r} after typing {value!r}")
    field.press("Tab")  # OnChange fires when the field loses the focus


def disabled_at(page, name: str, box: dict) -> bool:
    script = """el => el.matches('[disabled],[aria-disabled="true"]')
                      || el.querySelector('button[disabled],input[disabled],[aria-disabled="true"]') !== null"""
    for frame in page.frames:
        try:
            loc = frame.locator(f'[data-control-name={json.dumps(name)}]')
            for i in range(loc.count()):
                found = loc.nth(i).bounding_box()
                if found and (found["x"], found["y"]) == (box["x"], box["y"]) and loc.nth(i).evaluate(script):
                    return True
        except PlaywrightError:
            continue
    return False


def prove_role(page, walk: dict, record: dict, timeout: float) -> None:
    """No picture from the wrong session: single sign-on may quietly log in the user's own account."""
    role = walk.get("role")
    if not role:
        return
    identity = role["identity"]
    deadline = time.monotonic() + timeout
    while True:
        met, found = W.expectation(identity, shown_texts(page, identity["control"]))
        if met:
            record["role"] = role["name"]
            return
        if time.monotonic() >= deadline:
            raise WalkFailed(f"this session is not role {role['name']}: {identity['control']} {found}. "
                             "The user signs in with the role's account in the window of this profile")
        page.wait_for_timeout(500)


def take(page, walk: dict, step: dict, folder: Path, mask_seen: set, timeout: float, strict: bool = True) -> dict:
    """A picture of the app area only, without text selection, frames on the visible part of each marked control.
    Strict, in the viewport of the guide's pictures, a mark less than 97 % visible stops the walk; else it is a hint."""
    marked = [(W.mark_parts(mark)[:2]) for mark in step.get("marks", [])]
    if sum([element(page, name, nth, timeout).evaluate(SCROLL_INTO_VIEW) for name, nth in marked]):
        settle(page, timeout)
    items, marks, cut = [], [], []
    for name in walk.get("mask", []):
        for box in boxes(page, name):
            mask_seen.add(name)
            items.append({"x": box["x"], "y": box["y"], "w": box["width"], "h": box["height"]})
    for number, (name, nth) in enumerate(marked, 1):
        part = visible_part(element(page, name, nth, timeout))
        if part["ratio"] < 0.97:
            hint = f"mark {name}: only {part['ratio']:.0%} of it is visible"
            if strict:
                raise WalkFailed(f"{hint}; scroll first or split the shot")
            cut.append(hint)
        items.append({"x": part["x"], "y": part["y"], "w": part["width"], "h": part["height"], "n": number})
        marks.append({"control": name, "nth": nth, **{k: round(part[k], 1) for k in ("x", "y", "width", "height")}})
    for frame in page.frames:
        try:
            frame.evaluate(CLEAR_SELECTION)
        except PlaywrightError:
            continue
    target = folder / f"{step['shot']}.png"
    area, size = app_area(page), page.viewport_size
    clip = dict(area) if area else {"x": 0, "y": 0, **size}
    if step.get("crop"):
        box = locate(page, step["crop"], 0, timeout)
        clip = {"x": box["x"] - 12, "y": box["y"] - 12, "width": box["width"] + 24, "height": box["height"] + 24}
    clip = cut_to(clip, area, size)
    badges = page.evaluate(OVERLAY, [items, walk.get("markColor", "#c00000"), clip])
    for mark, badge in zip(marks, badges):
        mark["badge"] = {k: round(badge[k], 1) for k in ("x", "y", "width", "height")}
    page.screenshot(path=str(target), clip=clip)
    page.evaluate("() => document.getElementById('ppp-overlay').remove()")
    if marked and scroll_back(page):
        settle(page, timeout)
    return {"file": target.name, "marks": marks, "cut": cut}


def scroll_back(page) -> int:
    """The containers the marks scrolled return to where they were, so the next step finds the app as before."""
    moved = 0
    for frame in page.frames:
        try:
            moved += frame.evaluate(SCROLL_BACK)
        except PlaywrightError:
            continue
    return moved


def present(page, walk: dict, step: dict, action: str, timeout: float) -> None:
    """For a video: the step's text as a caption with time to read it, and a ring where the click lands."""
    if step.get("text"):
        text = step["text"].replace("**", "")
        page.evaluate(CAPTION, text)
        page.wait_for_timeout(int(max(2.0, len(text) / 15) * 1000))
    if action in ("click", "type", "hover"):
        box = locate(page, step[action], step.get("nth", 0), timeout)
        page.evaluate(POINTER, [*centre(box), walk.get("markColor", "#c00000")])
        page.wait_for_timeout(700)


def pause_on_marks(page, walk: dict, step: dict, timeout: float) -> None:
    items = []
    for number, mark in enumerate(step.get("marks", []), 1):
        name, nth, _ = W.mark_parts(mark)
        box = locate(page, name, nth, timeout)
        items.append({"x": box["x"], "y": box["y"], "w": box["width"], "h": box["height"], "n": number})
    page.evaluate(OVERLAY, [items, walk.get("markColor", "#c00000")])
    page.wait_for_timeout(2500)
    page.evaluate("() => document.getElementById('ppp-overlay').remove()")


def timed(record: dict, viewport: str, what: str, seconds: float, requests: dict, asked: int = 0) -> None:
    record["timings"].append({"viewport": viewport, "what": what, "seconds": round(max(seconds, 0), 1),
                              "requests": requests["count"] - asked})


def run_steps(page, walk: dict, size: list[int], folder: Path, rep: Report, record: dict, mask_seen: set, timeout: float,
              diagnosis: Diagnosis | None, requests: dict, started: float, work: Path, video: bool, signin: float = 0) -> None:
    ready = walk["ready"]
    label = f"{size[0]}x{size[1]}"
    start = {"viewport": label}
    SPENT.starts.append(start)
    done = wait_for(page, ready["control"], timeout, ready.get("refresh", ""), signin, start)
    start["seconds"] = round(done - started, 1)
    timed(record, label, "start", done - started, requests)
    progress(f"{label}: app ready after {done - started:.0f} s")
    if start.get("refreshAt") and not any(s.get("refreshAt") for s in SPENT.starts[:-1]):
        # a note, not a warning: a role label in a closed menu needs the press (roles.md), and 47 walks of one project
        # would have warned at every run
        rep.info(f"{label} start: {ready['control']} had content only after {ready['refresh']} was pressed, "
                 f"{start['refreshAt'][0]:.0f} s into the start; a ready control the start screen shows by itself "
                 "starts without that wait (walk-file.md, ready)")
    prove_role(page, walk, record, timeout)
    SPENT.enter("app")
    previous = ""
    steps = walk["steps"]
    rested = True  # the app was seen at rest for the full quiet time and nothing touched it since: a shot can look at once
    seen: dict = {}  # what the last look found and since when; every action empties it
    for number, step in enumerate(steps, 1):
        action = W.action_of(step)
        # the end counts like a picture: a save that the last click started gets its time before the window closes
        ahead = W.action_of(steps[number]) if number < len(steps) else "shot"
        progress(f"{label} step {number} {action} {step.get(action, '')}".rstrip())
        begun, asked = time.monotonic(), requests["count"]
        if diagnosis:
            diagnosis.enter(number, action, step)
        try:
            if video:
                present(page, walk, step, action, timeout)
            if action == "wait":
                done = wait_for(page, step["wait"], timeout)
            elif action == "click":
                click(page, step["click"], step.get("nth", 0), timeout)
            elif action == "hover":
                page.mouse.move(*centre(locate(page, step["hover"], step.get("nth", 0), timeout)))
            elif action == "type":
                type_into(page, step["type"], step.get("nth", 0), str(step["value"]), timeout)
            elif action == "key":
                page.keyboard.press(step["key"])
            elif action == "scroll":
                page.mouse.move(*centre(locate(page, step["scroll"], step.get("nth", 0), timeout)))
                page.mouse.wheel(0, step.get("by", 400))
            if action in ACTING:
                seen.clear()
                rested = ahead == "shot"
                done = settle(page, timeout, QUIET if rested else BETWEEN, seen)
            elif action == "wait":
                seen.clear()
                rested = True  # wait_for ended with the full quiet time
            elif action == "shot" and not rested:
                done = settle(page, timeout, QUIET, seen)
                rested = True
            mask_seen.update(n for n in walk.get("mask", []) if boxes(page, n))
            if action in ("click", "type", "key", "wait"):
                timed(record, label, f"step {number} {action} {step.get(action, '')}".rstrip(), done - begun, requests, asked)
            if action == "expect":
                if verify(page, walk, step, number, label, work, rep, record, mask_seen, timeout):
                    seen.clear()  # a value that arrived late changed the app after it was last seen
                    rested = False
            elif action == "shot" and video:
                pause_on_marks(page, walk, step, timeout)
            elif action == "shot":
                SPENT.enter("pictures")
                if previous != "hover":  # a button under the pointer showed its fill without text (PAPPS-20261104-WIN-01)
                    page.mouse.move(0, 0)
                shot = take(page, walk, step, folder, mask_seen, timeout, strict=size == W.viewports(walk)[0])
                for hint in shot["cut"]:
                    rep.warn(f"{label} {step['shot']}: {hint}")
                controls = scan(page)
                findings = W.layout_findings(controls, size, walk.get("ignore", [])) if step.get("check", True) else []
                record["shots"].append({"viewport": label, "id": step["shot"], "file": str(folder / shot["file"]),
                                        "marks": shot["marks"], "findings": findings,
                                        "controls": sorted({c["name"] for c in controls})})
                SPENT.enter("app")
        except WalkFailed as ex:
            raise WalkFailed(f"step {number} ({action}): {ex}")
        previous = action


def report_timings(record: dict, work: Path, rep: Report) -> None:
    for t in record["timings"]:
        if t["what"] == "start" or t["seconds"] >= 1:
            rep.info(f"{t['viewport']} {t['what']}: {t['seconds']:.1f} s, {t['requests']} requests")
    try:
        before = json.loads((work / "previous" / "report.json").read_text(encoding="utf-8")).get("timings", [])
    except (OSError, ValueError):
        return
    for line in W.slower(record["timings"], before):
        rep.warn(f"slower: {line}")


def keep_last_run(folder: Path, work: Path) -> None:
    """The pictures of the last complete run become the baseline; an aborted run leaves the baseline as it is. For a
    viewport the last run skipped, the baseline keeps the pictures and timings it had."""
    report = folder / "report.json"
    try:
        last = json.loads(report.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if not last.get("complete"):
        return
    previous, carried = work / "previous", work / "carried"
    kept, timings = [], []
    try:
        before = json.loads((previous / "report.json").read_text(encoding="utf-8")).get("timings", [])
    except (OSError, ValueError):
        before = []
    shutil.rmtree(carried, ignore_errors=True)
    for label in last.get("skipped", []):
        try:
            if (previous / label).is_dir():
                carried.mkdir(parents=True, exist_ok=True)
                (previous / label).rename(carried / label)
                kept.append(label)
                timings += [t for t in before if t.get("viewport") == label]
        except OSError:
            continue  # held by a sync client: this viewport starts a new baseline
    shutil.rmtree(previous, ignore_errors=True)
    if previous.exists():  # a sync client may hold it; keep it as evidence instead of failing (GEN-20261105-WIN-02)
        aside = work / f"previous-{time.strftime('%Y%m%d-%H%M%S')}"
        try:
            previous.rename(aside)
        except OSError as ex:
            raise SystemExit(f"ERROR: {previous} can be neither removed nor renamed ({ex}); close what holds it, then run again")
        progress(f"{previous} could not be removed; set aside as {aside}")
    previous.mkdir(parents=True)
    for shot in last["shots"]:
        target = previous / shot["viewport"] / f"{shot['id']}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        if Path(shot["file"]).is_file():
            shutil.copyfile(shot["file"], target)
    for label in kept:
        (carried / label).rename(previous / label)
    shutil.rmtree(carried, ignore_errors=True)
    last["timings"] = last.get("timings", []) + timings
    (previous / "report.json").write_text(json.dumps(last, ensure_ascii=False, indent=1), encoding="utf-8")


def compare(context, work: Path, record: dict, rep: Report) -> None:
    """Compare each picture with the last complete run, in the browser, so that no image package is needed. The grey-out
    diff shows changed pixels in red. Changes are expected in a package: they say where to look, not that something is wrong."""
    if not (work / "previous").is_dir():
        return
    page = context.new_page()
    same = 0
    shutil.rmtree(work / "diff", ignore_errors=True)
    for shot in record["shots"]:
        before = work / "previous" / shot["viewport"] / f"{shot['id']}.png"
        title = f"{shot['viewport']} {shot['id']}"
        if not before.is_file():
            rep.info(f"{title}: new picture")
            continue
        encoded = [base64.b64encode(p.read_bytes()).decode() for p in (before, Path(shot["file"]))]
        result = page.evaluate(COMPARE, encoded)
        common = f"; size changed, {result['size']}, compared on the common area" if result.get("size") else ""
        if "percent" not in result:
            rep.info(f"{title}: size changed, {result['size']}")
        elif result["percent"]:
            diff = work / "diff" / shot["viewport"] / f"{shot['id']}.png"
            diff.parent.mkdir(parents=True, exist_ok=True)
            diff.write_bytes(base64.b64decode(result["diff"]))
            x, y, w, h = result["box"]
            shot["changed"] = {"percent": round(result["percent"], 2), "box": result["box"], "diff": str(diff)}
            rep.info(f"{title}: {result['percent']:.2f} % changed, area {w}x{h} at {x},{y}; {diff}{common}")
        elif common:
            rep.info(f"{title}: unchanged{common}")
            same += 1
        else:
            same += 1
    page.close()
    rep.info(f"compared with the last complete run: {same} pictures unchanged")


def sheets(context, work: Path, record: dict, rep: Report) -> None:
    """Overviews of the run, up to six pictures each per viewport, outside git."""
    shutil.rmtree(work / "sheets", ignore_errors=True)
    by_viewport: dict = {}
    for shot in record["shots"]:
        by_viewport.setdefault(shot["viewport"], []).append(shot)
    page = context.new_page()
    for viewport, shots in by_viewport.items():
        for start in range(0, len(shots), 6):
            part = shots[start:start + 6]
            encoded = [base64.b64encode(Path(s["file"]).read_bytes()).decode() for s in part]
            file = work / "sheets" / f"{viewport}-{start // 6 + 1}.png"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(base64.b64decode(page.evaluate(SHEET, [encoded, [s["id"] for s in part]])))
            rep.info(f"overview {file}: {', '.join(s['id'] for s in part)}")
    page.close()


def skip_reason(number: int, walk: dict, first_only: bool, errors: int) -> str:
    """Why a viewport does not run; empty when it runs. A further viewport is for the layout: writes and expected values
    belong to the first, and a run with errors is run again anyway, so repeating them in a second size only doubled the
    time (2026-12-01)."""
    if not number:
        return ""
    if W.writes(walk):
        return "this walk writes data, it runs once"
    if first_only:
        return "--first-viewport"
    if errors:
        size = W.viewports(walk)[0]
        return f"{errors} error(s) in {size[0]}x{size[1]}; fix them, then run again"
    return ""


def main(options: dict) -> int:
    # launch counts from the start of ppp walk: the start of this process and the import of Playwright belong to it
    SPENT.seconds["launch"] += max(0.0, time.time() - float(options.get("began") or time.time()) - (time.monotonic() - SPENT.since))
    path = Path(options["walk"])
    walk = W.load(path)
    folder = Path(options["out"])
    folder.mkdir(parents=True, exist_ok=True)
    timeout = float(options["timeout"])
    work = Path(options["work"])
    work.mkdir(parents=True, exist_ok=True)
    keep_last_run(folder, work)
    rep = Report(f"ppp walk: {W.name_of(path)}")
    record = {"walk": W.name_of(path), "shots": [], "expects": [], "timings": [], "console": [], "http": [], "skipped": [],
              "screens": options.get("screens", {})}  # what the pictures show; ppp check names the walk when one changes
    mask_seen: set = set()
    aborted = False
    diagnosis = Diagnosis() if options.get("diagnosis") else None
    video = bool(options.get("video"))
    first = {"width": W.viewports(walk)[0][0], "height": W.viewports(walk)[0][1]}
    raw_video = folder / "raw"

    with sync_playwright() as p:
        try:
            context = p.chromium.launch_persistent_context(
                options["profile"], channel=options["channel"], headless=options["headless"], viewport=first,
                **({"record_video_dir": str(raw_video), "record_video_size": first} if video else {}))
        except PlaywrightError as ex:
            hint = ' Recording needs the ffmpeg of Playwright: ppp setup --install (skill ppp-setup), after the user agreed.' if "ffmpeg" in str(ex) else ""
            print(f"ERROR: the browser did not start: {str(ex).splitlines()[0]}{hint} Is a window of this profile still open?", file=sys.stderr)
            return 2
        if video and walk.get("mask"):
            context.add_init_script(mask_script(walk["mask"]))
        page = context.pages[0] if context.pages else context.new_page()
        page.bring_to_front()
        progress(f"window open, profile {options['profile']}; waiting for {walk['ready']['control']}")
        page.on("console", lambda m: record["console"].append(m.text[:300]) if m.type == "error" else None)
        page.on("pageerror", lambda e: record["console"].append(str(e)[:300]))

        def note(response):
            if response.status >= 400:
                record["http"].append(f"{response.status} {address(response.url)}"[:300])
        page.on("response", note)
        requests = {"count": 0}

        def count(_request):
            requests["count"] += 1
        page.on("request", count)
        page.on("requestfailed", lambda r: record["http"].append(f"failed {address(r.url)}"[:300]))
        if diagnosis:
            page.on("console", lambda m: diagnosis.add("console", m.text[:2000]) if m.type == "error" else None)
            page.on("pageerror", lambda e: diagnosis.add("pageerror", str(e)[:2000]))
            page.on("response", diagnosis.response)
            page.on("requestfailed", diagnosis.failed)
        try:
            for number, size in enumerate(W.viewports(walk)):
                if number and video:
                    break  # one recording, in the first viewport
                why = skip_reason(number, walk, bool(options.get("first")), rep.errors)
                if why:
                    rep.info(f"{size[0]}x{size[1]} skipped: {why}")
                    record["skipped"].append(f"{size[0]}x{size[1]}")
                    continue
                target = folder if not number else folder / f"{size[0]}x{size[1]}"
                target.mkdir(parents=True, exist_ok=True)
                SPENT.enter("start")
                page.set_viewport_size({"width": size[0], "height": size[1]})
                started = time.monotonic()
                requests["count"] = 0
                page.goto(options["url"], wait_until="domcontentloaded", timeout=timeout * 1000)
                run_steps(page, walk, size, target, rep, record, mask_seen, timeout, diagnosis, requests, started, work, video,
                          float(options.get("signin", 0)))
            if not video:
                SPENT.enter("pictures")
                compare(context, work, record, rep)
                sheets(context, work, record, rep)
        except (WalkFailed, PlaywrightError) as ex:
            work.mkdir(parents=True, exist_ok=True)
            failed = work / "failed.png"  # without masks, so outside git whatever the walk's "out" says
            try:
                page.screenshot(path=str(failed))
                rep.info(f"state at the failure: {failed}")
            except PlaywrightError:
                pass
            rep.error(str(ex).splitlines()[0])
            aborted = True
        finally:
            SPENT.enter("close")
            if diagnosis:
                diagnosis.drain()
            context.close()
            recorded = Path(page.video.path()) if video else None

    if video:
        target = folder / f"{W.name_of(path)}.webm"
        shutil.move(str(recorded), target)
        shutil.rmtree(raw_video, ignore_errors=True)
        rep.info(f"recording: {target}")
    record["complete"] = not aborted
    for line in W.summarize_findings(record["shots"]):
        rep.warn(line)
    report_timings(record, work, rep)
    record["time"] = SPENT.record()
    rep.info(Spent.line(record["time"]))
    if not aborted:
        for name in sorted(set(walk.get("mask", [])) - mask_seen):
            rep.error(f"mask {name} was never found; the pictures may show what it should cover")
    for kind, title in (("console", "console errors"), ("http", "failed requests")):
        if record[kind]:
            rep.warn(f"{len(record[kind])} {title}, first: {record[kind][0]}")
    if W.role_name(walk) and not aborted:
        rep.ok(f"session proven as role {W.role_name(walk)}")
    if W.writes(walk) and walk.get("testData"):
        rep.info(f"test data carries the mark {walk['testData'].get('mark')}; remove it: {walk['testData'].get('cleanup')}")
    if diagnosis:
        file = Path(options["diagnosis"])
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(diagnosis.events, ensure_ascii=False, indent=1), encoding="utf-8")
        for event in diagnosis.events[:10]:
            rep.info(f"{event['step']}: {event['kind']} {event['detail'][:200]} {event.get('body', '')[:200]}".rstrip())
        rep.info(f"{len(diagnosis.events)} errors of the app in {file}")
    (folder / "report.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    rep.info(f"{len(record['shots'])} pictures and report.json in {folder}")
    print(rep.text())
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main(json.loads(sys.argv[1])))
