/* Ablauf der Hülle (bippt html): Folgen, Klickschritte, Zoom, Clips, Kopf- und Fußzeile, Übersicht, Notizen, Tasten.
   Szenen tragen data-schritte; Elemente mit data-s="n" erscheinen ab Klick n; .zm[data-zs=n] zieht ab Klick n weich auf
   Vollbild (FLIP). Videos laden bei jedem Start frisch (load + play): Ein Clip, der vorher schon gelaufen war, blieb
   sonst beim erneuten Betreten stehen (Vortrag mit Bildschirmfreigabe). Der Anhang ist nur über die Übersicht (O)
   erreichbar, nicht im Vortragsfluss. */
(function () {
  'use strict';
  var META = JSON.parse(document.getElementById('meta').textContent);
  var KAPITEL = JSON.parse(document.getElementById('kapitel').textContent || '[]');
  var buehne = document.getElementById('buehne');
  var RUHIG = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var byNr = {};
  Array.prototype.forEach.call(document.querySelectorAll('.sz'), function (el) { byNr[el.dataset.nr] = el; });
  var folge = [], anhang = [], kapitel = [], pos = 0, schritt = 0, start = null, notiz = null;

  function meta(nr) { for (var i = 0; i < META.length; i++) if (String(META[i].nr) === String(nr)) return META[i]; return {}; }
  function aufbauen() {
    kapitel = KAPITEL.slice();
    META.forEach(function (m) {
      if (m.rolle === 'haupt') {
        folge.push(m.nr);
        if (m.kapitel && kapitel.indexOf(m.kapitel) < 0) kapitel.push(m.kapitel);
      } else anhang.push(m.nr);
    });
    document.querySelector('.ch-kapitel').innerHTML = kapitel.map(function (n) { return '<i title="' + esc(n) + '"></i>'; }).join('');
  }
  function liste() { return folge.concat(anhang); }
  function skalieren() {
    var s = Math.min(window.innerWidth / 1600, window.innerHeight / 900);
    buehne.style.transform = 'translate(-50%,-50%) scale(' + s + ')';
  }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  // ---------------------------------------------------------------- Zähler
  function fmt(v, dez, tsd) {
    var s = v.toFixed(dez).replace('.', ',');
    return tsd ? s.replace(/\B(?=(\d{3})+(?!\d))/g, '.') : s;
  }
  function zaehlen(el) {
    var ziel = +el.dataset.ziel, dez = +el.dataset.dez, tsd = el.dataset.tsd === '1', t0 = null;
    el.dataset.lief = '1';
    if (RUHIG) { el.textContent = fmt(ziel, dez, tsd); return; }
    el.textContent = fmt(0, dez, tsd);
    function f(ts) {
      if (!el.dataset.lief) return;
      if (t0 === null) t0 = ts + 450;
      var p = Math.max(0, Math.min(1, (ts - t0) / 1400));
      el.textContent = fmt(ziel * (1 - Math.pow(1 - p, 3)), dez, tsd);
      if (p < 1) requestAnimationFrame(f);
    }
    requestAnimationFrame(f);
  }
  function sichtbar(el) { var s = el.closest('[data-s]'); return !s || s.classList.contains('an'); }
  function zaehlerPruefen(sz) { sz.querySelectorAll('.zaehler').forEach(function (z) { if (!z.dataset.lief && sichtbar(z)) zaehlen(z); }); }
  function zaehlerZurueck(sz) {
    sz.querySelectorAll('.zaehler').forEach(function (z) { delete z.dataset.lief; z.textContent = fmt(+z.dataset.ziel, +z.dataset.dez, z.dataset.tsd === '1'); });
  }

  // ---------------------------------------------------------------- Video
  function videoStarten(v) {
    if (!v) return;
    try { v.pause(); v.load(); var p = v.play(); if (p && p.catch) p.catch(function () {}); } catch (e) { /* ohne Video weiter */ }
  }
  function videosAnhalten(sz) { sz.querySelectorAll('video').forEach(function (v) { try { v.pause(); } catch (e) { /* egal */ } v.classList.remove('laeuft'); }); }

  // ---------------------------------------------------------------- Zoom (FLIP): Vollbild startet genau über dem kleinen Bild
  document.querySelectorAll('.zm-voll').forEach(function (v) {
    var klein = v.parentNode.querySelector('.zm-flaeche img'), img = v.querySelector('img');
    if (klein && img) img.src = klein.src;
    var vid = v.querySelector('video');
    if (vid) vid.addEventListener('playing', function () { vid.classList.add('laeuft'); });
  });
  function zoomStart(sz) {
    var f = sz.querySelector('.zm-flaeche'), p = sz.querySelector('.sz-innen');
    var r = f.getBoundingClientRect(), b = p.getBoundingClientRect();
    var x = (r.left - b.left) / b.width * 1600, y = (r.top - b.top) / b.height * 900, s = r.width / b.width;
    return 'translate(' + x.toFixed(2) + 'px,' + y.toFixed(2) + 'px) scale(' + s.toFixed(5) + ')';
  }
  function zoomSetzen(sz, animiert) {
    var zm = sz.querySelector('.zm'), voll = sz.querySelector('.zm-voll');
    if (!zm || !voll) return;
    animiert = animiert && !RUHIG;
    var an = schritt >= +zm.dataset.zs;
    if (an === sz.classList.contains('gezoomt')) return;
    var vid = voll.querySelector('video'), anfang = zoomStart(sz);
    clearTimeout(voll._t);
    sz.classList.toggle('gezoomt', an);
    buehne.classList.toggle('zoom', an);
    voll.style.transition = 'none';
    if (an) {
      voll.style.transform = animiert ? anfang : 'none';
      voll.classList.add('sichtbar');
      void voll.offsetWidth;
      voll.style.transition = '';
      voll.style.transform = 'none';
      voll._t = setTimeout(function () { videoStarten(vid); }, animiert ? 980 : 30);
    } else {
      if (vid) { vid.pause(); vid.classList.remove('laeuft'); }
      if (!animiert) { voll.classList.remove('sichtbar'); voll.style.transform = ''; return; }
      voll.style.transform = 'none';
      void voll.offsetWidth;
      voll.style.transition = '';
      voll.style.transform = anfang;
      voll._t = setTimeout(function () { voll.classList.remove('sichtbar'); voll.style.transform = ''; }, 980);
    }
  }
  function zoomZurueck(sz) {
    var voll = sz.querySelector('.zm-voll');
    sz.classList.remove('gezoomt');
    if (!voll) return;
    clearTimeout(voll._t);
    voll.classList.remove('sichtbar'); voll.style.transition = 'none'; voll.style.transform = '';
  }

  // ---------------------------------------------------------------- Anzeige
  function schritteSetzen(sz, animiert) {
    sz.querySelectorAll('[data-s]').forEach(function (x) { x.classList.toggle('an', (+x.dataset.s) <= schritt); });
    zaehlerPruefen(sz);
    zoomSetzen(sz, animiert);
  }
  function kopfFuss(el, m, i) {
    var imAnhang = i >= folge.length, ki = kapitel.indexOf(m.kapitel);
    document.querySelector('.ch-kap').textContent = imAnhang ? 'Anhang' : (m.kapitel || '');
    document.querySelector('.ch-nr').textContent = imAnhang ? ('A' + (i - folge.length + 1) + ' / ' + anhang.length) : ((i + 1) + ' / ' + folge.length);
    document.querySelectorAll('.ch-kapitel i').forEach(function (q, j) {
      q.className = imAnhang ? 'fertig' : (j < ki ? 'fertig' : (j === ki ? 'jetzt' : ''));
    });
    var anteil = imAnhang ? 1 : (folge.length > 1 ? i / (folge.length - 1) : 1);
    document.querySelector('.ch-fortschritt i').style.width = (anteil * 100).toFixed(2) + '%';
    buehne.dataset.ton = el.dataset.ton;
    buehne.dataset.szene = (el.className.match(/sz-([\w-]+)/) || [])[1] || '';
    buehne.classList.toggle('im-anhang', imAnhang);
  }
  function zeigen(neu, s) {
    var l = liste();
    if (!l.length) return;
    neu = Math.max(0, Math.min(l.length - 1, neu));
    var el = byNr[l[neu]], alt = document.querySelector('.sz.aktiv');
    if (alt && alt !== el) {
      alt.classList.remove('aktiv');
      videosAnhalten(alt);
      zaehlerZurueck(alt);
      zoomZurueck(alt);
      buehne.classList.remove('zoom');
    }
    l.forEach(function (nr, i) { byNr[nr].classList.toggle('vorbei', i < neu); });
    if (alt !== el) { void el.offsetWidth; el.classList.add('aktiv'); }
    pos = neu;
    var n = +el.dataset.schritte || 0;
    schritt = s === 'ende' ? n : (s || 0);
    schritteSetzen(el, false);
    kopfFuss(el, meta(l[neu]), neu);
    el.querySelectorAll('video[data-auto]').forEach(videoStarten);
    if (history.replaceState) history.replaceState(null, '', '#' + (neu + 1));
    notizenAktualisieren();
  }
  function weiter() {
    var el = byNr[liste()[pos]], n = +el.dataset.schritte || 0;
    if (schritt < n) { schritt++; schritteSetzen(el, true); notizenAktualisieren(); return; }
    if (pos === folge.length - 1) { toast('Ende des Vortrags · Anhang über O'); return; }
    if (pos === liste().length - 1) { toast('Ende des Anhangs'); return; }
    zeigen(pos + 1);
  }
  function zurueck() {
    var el = byNr[liste()[pos]];
    if (schritt > 0) { schritt--; schritteSetzen(el, true); notizenAktualisieren(); return; }
    if (pos === folge.length) { toast('Anfang des Anhangs · Vortrag über O'); return; }
    if (pos > 0) zeigen(pos - 1, 'ende');
  }

  // ---------------------------------------------------------------- Übersicht, Notizen, Hilfe
  var tt;
  function toast(text) {
    var t = document.getElementById('toast'); t.textContent = text; t.classList.add('zeigen');
    clearTimeout(tt); tt = setTimeout(function () { t.classList.remove('zeigen'); }, 1900);
  }
  function uebersicht(auf) {
    var u = document.getElementById('uebersicht');
    if (auf === undefined) auf = !u.classList.contains('offen');
    if (!auf) { u.classList.remove('offen'); return; }
    document.getElementById('hilfe').classList.remove('offen');
    var l = liste(), h = '<h3>Vortrag</h3><div class="ue-grid">';
    l.forEach(function (nr, i) {
      if (i === folge.length) h += '</div><h3>Anhang</h3><div class="ue-grid">';
      var m = meta(nr), lab = i < folge.length ? ((i + 1) + (m.kapitel ? ' · ' + m.kapitel : '')) : ('A' + (i - folge.length + 1));
      h += '<div class="ue-k' + (i === pos ? ' jetzt' : '') + '" data-i="' + i + '"><b>' + esc(lab) + '</b>' + esc(m.titel) + '</div>';
    });
    u.innerHTML = h + '</div>'; u.classList.add('offen');
  }
  function uhr() {
    var s = start ? Math.floor((Date.now() - start) / 1000) : 0;
    return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2);
  }
  function notizenOeffnen() {
    notiz = window.open('', 'bippt_notizen', 'width=820,height=600');
    if (!notiz) { toast('Fenster für Notizen blockiert'); return; }
    if (!start) start = Date.now();
    notiz.document.title = 'Sprechernotizen';
    notiz.document.body.style.cssText = 'margin:0;font-family:"Segoe UI",sans-serif;background:#fff;color:#000';
    notiz.document.onkeydown = function (e) { taste({ key: e.key, preventDefault: function () { e.preventDefault(); } }); };
    notizenAktualisieren();
  }
  function notizenAktualisieren() {
    if (!notiz || notiz.closed) return;
    var l = liste(), m = meta(l[pos]), n = l[pos + 1] && pos + 1 !== folge.length ? meta(l[pos + 1]) : null;
    var el = byNr[l[pos]], sn = +el.dataset.schritte || 0;
    var lab = pos < folge.length ? ('Folie ' + (pos + 1) + ' / ' + folge.length) : ('Anhang ' + (pos - folge.length + 1));
    var cs = getComputedStyle(document.documentElement), dg = cs.getPropertyValue('--dg'), ag = cs.getPropertyValue('--ag');
    notiz.document.body.innerHTML =
      '<div style="display:flex;justify-content:space-between;padding:14px 22px;background:' + dg + ';color:#fff;font-weight:700;font-size:18px">' +
      '<span>' + lab + (sn ? ' · Schritt ' + schritt + '/' + sn : '') + (m.kapitel ? ' · ' + esc(m.kapitel) : '') + '</span>' +
      '<span id="uhr" style="color:' + ag + '">' + uhr() + '</span></div><div style="padding:18px 24px">' +
      '<div style="font-size:22px;font-weight:700;margin-bottom:14px">' + esc(m.titel) + '</div>' +
      '<div style="font-size:21px;line-height:1.55;white-space:pre-wrap">' + esc(m.notizen || '–') + '</div>' +
      '<div style="margin-top:24px;font-size:15px">Als Nächstes: ' + (n ? esc(n.titel) : '–') + '</div></div>';
  }
  setInterval(function () {
    if (notiz && !notiz.closed && start) { var u = notiz.document.getElementById('uhr'); if (u) u.textContent = uhr(); }
  }, 1000);
  function vollbild() {
    if (!document.fullscreenElement) { var r = document.documentElement.requestFullscreen && document.documentElement.requestFullscreen(); if (r && r.catch) r.catch(function () {}); }
    else if (document.exitFullscreen) document.exitFullscreen();
  }

  // ---------------------------------------------------------------- Clips: Tempo, Zeitleiste, Einblendungen
  var TEMPI = [0.75, 1, 1.25, 1.5];
  function clipAktiv() {
    var sz = document.querySelector('.sz.aktiv'); if (!sz) return null;
    return (sz.classList.contains('gezoomt') ? sz.querySelector('.zm-video') : null) || sz.querySelector('video[data-auto]');
  }
  function tempo(richtung) {
    var v = clipAktiv(); if (!v) return;
    var i = TEMPI.indexOf(v.playbackRate); if (i < 0) i = 1;
    i = Math.max(0, Math.min(TEMPI.length - 1, i + richtung));
    v.playbackRate = TEMPI[i];
    toast('Tempo ' + String(TEMPI[i]).replace('.', ',') + '×');
  }
  setInterval(function () {
    var v = clipAktiv(); if (!v) return;
    var sz = v.closest('.sz'), f = sz.querySelector('.cl-fort'), t = v.currentTime;
    if (f && v.duration) f.style.width = (t / v.duration * 100).toFixed(2) + '%';
    sz.querySelectorAll('.cl-e').forEach(function (e) { e.classList.toggle('an', t >= +e.dataset.t0 && t < +e.dataset.t1); });
  }, 80);

  // ---------------------------------------------------------------- Tasten (Liste im Hilfe-Overlay: bauen.py TASTEN)
  function taste(e) {
    var offen = document.getElementById('uebersicht').classList.contains('offen');
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    var aktiv = byNr[liste()[pos]];
    switch (e.key) {
      case 'ArrowRight': case 'ArrowDown': case ' ': case 'PageDown': case 'Enter':
        if (offen) return; if (e.preventDefault) e.preventDefault(); weiter(); break;
      case 'ArrowLeft': case 'ArrowUp': case 'PageUp': case 'Backspace':
        if (offen) return; if (e.preventDefault) e.preventDefault(); zurueck(); break;
      case 'Home': zeigen(0); break;
      case 'End': zeigen(folge.length - 1, 'ende'); break;
      case 'f': case 'F': vollbild(); break;
      case 'o': case 'O': uebersicht(); break;
      case 'Escape': uebersicht(false); document.getElementById('hilfe').classList.remove('offen'); break;
      case 'n': case 'N': notizenOeffnen(); break;
      case 't': case 'T': start = Date.now(); toast('Uhr auf 0:00'); notizenAktualisieren(); break;
      case 'p': case 'P':
        var v = clipAktiv() || (aktiv && aktiv.querySelector('video'));
        if (v) { if (v.ended) videoStarten(v); else if (v.paused) { var pp = v.play(); if (pp && pp.catch) pp.catch(function () {}); } else v.pause(); }
        break;
      case 'r': case 'R':
        var vr = clipAktiv();
        if (vr) { videoStarten(vr); toast('Clip neu geladen, von vorn'); }
        break;
      case '-': case '_': case '−': tempo(-1); break;
      case '+': case '=': tempo(1); break;
      case 'h': case 'H': case '?': document.getElementById('hilfe').classList.toggle('offen'); break;
    }
  }
  document.addEventListener('keydown', taste);
  buehne.addEventListener('click', function (e) {
    if (e.clientX < window.innerWidth * 0.22) zurueck(); else weiter();
  });
  document.getElementById('uebersicht').addEventListener('click', function (e) {
    var k = e.target.closest('.ue-k'); if (k) { uebersicht(false); zeigen(+k.dataset.i); }
  });
  document.getElementById('hilfe').addEventListener('click', function () { this.classList.remove('offen'); });
  window.addEventListener('resize', skalieren);
  window.addEventListener('hashchange', function () {
    var m = /#(\d+)/.exec(location.hash);
    if (m && (+m[1] - 1) !== pos) zeigen(+m[1] - 1);
  });
  aufbauen(); skalieren();
  var h = /#(\d+)/.exec(location.hash);
  zeigen(h ? (+h[1] - 1) : 0);
  // Für Sichtprüfung, statische PowerPoint und Tests: Stand lesen, an eine Stelle springen (i = Position in Vortrag
  // und Anhang ab 0, s = Klickschritt oder 'ende'), ohne Animation
  window.huelle = {
    version: buehne.dataset.huelle,
    stand: function () { return { pos: pos, schritt: schritt, folge: folge.length, anhang: anhang.length, nr: liste()[pos] }; },
    zeigen: function (i, s) { zeigen(i, s); return this.stand(); }
  };
})();
