import './style.css';
import './prisma.css'
import './dv.css'
import './dv.js';
import Lenis from 'lenis';

const root = document.documentElement;
const touch = matchMedia('(pointer: coarse)').matches || navigator.maxTouchPoints > 0;
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- Navigation ---------- */
const nav = document.getElementById('nav');
const burger = document.getElementById('burger');
{ let solid = null; addEventListener('scroll', () => { const s2 = scrollY > 40; if (s2 !== solid) { solid = s2; nav.classList.toggle('solid', s2); } }, { passive: true }); }
const menue = (an) => {
  const open = nav.classList.toggle('open', an);
  document.documentElement.classList.toggle('menue-offen', open);
  burger.setAttribute('aria-expanded', open);
  burger.setAttribute('aria-label', open ? 'Menü schließen' : 'Menü öffnen');
};
burger.addEventListener('click', () => menue());
addEventListener('keydown', (e) => { if (e.key === 'Escape' && nav.classList.contains('open')) menue(false); });
document.addEventListener('click', (e) => { if (nav.classList.contains('open') && !nav.contains(e.target)) menue(false); });
addEventListener('resize', () => { if (innerWidth > 760 && nav.classList.contains('open')) menue(false); }, { passive: true });
nav.querySelectorAll('.nav-links a, .nav-cta').forEach((a) =>
  a.addEventListener('click', () => menue(false)));

/* aktuelle Seite in der Navigation markieren */
{
  const seite = location.pathname.split('/').pop() || 'index.html';
  nav.querySelectorAll('.nav-links a').forEach((a) => { if ((a.getAttribute('href') === seite || (a.getAttribute('href') === './' && (seite === 'index.html' || !seite.includes('.'))))) a.setAttribute('aria-current', 'page'); });
}

/* Interaktive Demo nur auf der Beispielseite laden */
{
  const d = document.getElementById('dash');
  const b = document.getElementById('baender');
  if (b) import('./baender.js').then((m) => m.starteBaender(b));
  if (d) import('./alltag.js').then((m) => m.starteDashboard(d));
  const tk = document.getElementById('terminKalender'), ck = document.getElementById('check');
  const ab = document.getElementById('agentenBand'), zs = document.getElementById('spiel'), az = document.getElementById('ablaufZeit');
  const st = document.querySelector('.stapel'), we = document.querySelector('.wende-raster');
  if (tk || ck || ab || zs || az || st || we) import('./extras.js').then((m) => { if (tk) m.starteTermin(tk); if (ck) m.starteCheckliste(ck); if (ab) m.starteAgenten(ab); if (zs) m.starteSpiel(zs); if (az) m.starteLinie(az); if (st) m.starteStapel(st); if (we) m.starteWende(we); });
}

/* Vorteile: ein gemeinsames Bild über alle vier Kästen */
{
  const bento = document.getElementById('bento');
  if (bento) {
    const bild = new Image();
    // Bild erst laden, wenn die Kacheln in die Nähe kommen (vorher konkurrierte es beim Start mit den Schriften)
    const ladeBild = new IntersectionObserver(([e]) => { if (e.isIntersecting) { bild.src = new URL('./assets/hero.webp', import.meta.url).href; ladeBild.disconnect(); } }, { rootMargin: '600px 0px' });
    ladeBild.observe(bento);
    const setze = () => {
      if (!bild.naturalWidth) return;
      const bw = bento.offsetWidth, bh = bento.offsetHeight, k = Math.max(bw / bild.naturalWidth, bh / bild.naturalHeight);
      const w = bild.naturalWidth * k, h = bild.naturalHeight * k, ox = (bw - w) / 2, oy = bh - h; // unten verankert: Horizont bleibt sichtbar
      const br = bento.getBoundingClientRect();
      bento.querySelectorAll('.card').forEach((c) => {
        const cr = c.getBoundingClientRect();
        c.style.setProperty('--bs', `${w}px ${h}px`);
        c.style.setProperty('--bp', `${ox - (cr.left - br.left)}px ${oy - (cr.top - br.top)}px`);
      });
    };
    bild.onload = () => { bento.style.setProperty('--bimg', `url(${bild.src})`); setze(); };
    addEventListener('resize', setze, { passive: true });
  }
}

/* ---------- Tabs ---------- */
document.querySelectorAll('[data-tabs]').forEach((box) => {
  const tabs = [...box.querySelectorAll('[role="tab"]')];
  const show = (tab) => {
    tabs.forEach((t) => {
      const on = t === tab;
      t.setAttribute('aria-selected', on);
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute('aria-controls')).hidden = !on;
    });
  };
  tabs.forEach((t, i) => {
    t.addEventListener('click', () => show(t));
    t.addEventListener('keydown', (e) => {
      const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
      if (!d) return;
      const n = tabs[(i + d + tabs.length) % tabs.length];
      show(n); n.focus();
    });
  });
});

/* ---------- Einblenden beim Scrollen: wirklich alles, jedes auf eigene Art ---------- */
{
  // Bausteine blenden als Ganzes ein, alles andere einzeln (Überschriften, Absätze, Listenpunkte, Knöpfe, Bilder)
  const BAUSTEIN = '.step, .wende, .faq details, .karte, .mini, .mock-card, .alltag-fall, .ueber-karte, .ueber-bild, .termin-kalender, .check-punkt, .agent-box, .stapel, .spiel, .dv, .ag-leiste, .band, figure, table, iframe, .cta-box .btn, .pilot-box .btn';
  const EINZELN = 'h1, h2, h3, h4, p, li, img, .btn, .eyebrow, .ab-weiter, .badge-frei, blockquote, .logo';
  const AUS = '.stage, .kar, .spiel, .stapel, .ag-leiste, .dv, nav, .nav, header.site-nav, .lesebalken, .footer, details, [aria-hidden="true"]';
  const bereich = [...document.querySelectorAll('main, .footer')];
  const bau = bereich.flatMap((b) => [...b.querySelectorAll(BAUSTEIN)]).filter((el) => !el.parentElement.closest(BAUSTEIN) && !el.closest('.stage, .kar'));
  // Bühne, Kartenspiel, Stapel, Leisten und Dashboard haben eigene Bewegung: dort nur der Rahmen sanft
  const einz = bereich.flatMap((b) => [...b.querySelectorAll(EINZELN)]).filter((el) => !el.closest(BAUSTEIN) && !el.closest(AUS) && !el.parentElement.closest(EINZELN));
  const els = [...new Set([...bau, ...einz])].filter((el) => !el.matches('.spiel, .stapel, .dv, .ag-leiste'));
  document.querySelectorAll('.reveal').forEach((c) => { if (els.some((e) => c !== e && c.contains(e))) c.classList.remove('reveal'); });
  // Runde 29: nur noch EINE ruhige Art (sanft von unten), Geschwister leicht gestaffelt.
  // Vorher wechselten sechs Arten (links, rechts, Zoom, Kippen, Drehen, Wischen) ohne Bezug zum Inhalt.
  els.forEach((el) => {
    const geschw = el.parentElement ? [...el.parentElement.children].indexOf(el) : 0;
    el.classList.add('reveal');
    el.dataset.art = 'hoch';
    el.style.setProperty('--rd', Math.min(geschw, 5) * 90 + 'ms');  // eigene Variable: --d nutzt das Prisma für die Abschattung
  });
}
const reveals = document.querySelectorAll('.reveal');
if ('IntersectionObserver' in window && !reduce) {
  // Weggeschnittene Elemente (Wischen) melden keine Sichtbarkeit: dort den umgebenden Block beobachten
  const zuordnung = new Map();
  /* Einblenden, danach alle Einblend-Regeln wieder entfernen: so gelten wieder die eigenen
     Hover-Bewegungen und Übergänge des Elements, und die Ebene der Grafikkarte wird freigegeben */
  const zeige = (el) => {
    el.style.willChange = 'transform, opacity';
    el.classList.add('in');
    const warte = (parseFloat(el.style.getPropertyValue('--rd')) || 0) + 1300;
    setTimeout(() => {
      el.classList.remove('reveal', 'in');
      delete el.dataset.art;
      el.style.removeProperty('--rd');
      el.style.willChange = '';
    }, warte);
  };
  const io = new IntersectionObserver((es) => es.forEach((e) => {
    if (!e.isIntersecting) return;
    (zuordnung.get(e.target) || []).forEach(zeige);
    io.unobserve(e.target);
  }), { threshold: 0, rootMargin: '0px 0px -10% 0px' });
  reveals.forEach((r) => {
    const ziel = r;
    if (!zuordnung.has(ziel)) { zuordnung.set(ziel, []); io.observe(ziel); }
    zuordnung.get(ziel).push(r);
  });
} else reveals.forEach((r) => r.classList.add('in'));

/* ---------- Dashboard spielt seinen Ablauf EINMAL, wenn es ins Bild kommt, und bleibt beim Ergebnis stehen ---------- */
{
  const dv = document.getElementById('dv');
  if (dv && 'IntersectionObserver' in window && !reduce) {
    const io3 = new IntersectionObserver((es) => { if (es[0].isIntersecting) { dv.classList.add('spielt'); io3.disconnect(); } }, { threshold: 0.35 });
    io3.observe(dv);
  } else if (dv) dv.classList.add('spielt');
}

/* ---------- Dauer-Animationen nur im Bild laufen lassen (spart Rechenzeit beim Scrollen) ---------- */
if ('IntersectionObserver' in window) {
  const io2 = new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting) e.target.removeAttribute('data-ruhe'); else e.target.setAttribute('data-ruhe', '');
  }), { rootMargin: '150px 0px' });
  document.querySelectorAll('main > *, .footer').forEach((b) => io2.observe(b));
}

/* ---------- 3D-Bühne ---------- */
const stage = document.getElementById('top');
const canvas = document.getElementById('netz');
const heroCopy = document.getElementById('heroCopy');
const hudBar = document.getElementById('hudBar');
let heroH = 0;
const aurora = document.querySelector('.aurora');
/* Überschrift in Wörter teilen: jedes Wort schießt in eine eigene Richtung heraus */
{
  const h1 = document.querySelector('.hero-top h1');
  if (h1) {
    h1.setAttribute('aria-label', h1.textContent.replace(/\s+/g, ' ').trim());
    const richt = [[-1.1, -.9], [.4, -1.3], [1.2, -.7], [-.7, -1.2], [1.1, -.3], [-1.2, .2], [.6, -1.1], [1, -1]];
    let n = 0;
    const wort = (inhalt) => { const s = document.createElement('span'); s.className = 'wort'; s.setAttribute('aria-hidden', 'true'); const r = richt[n++ % richt.length]; s.dataset.fly = r.join(','); s.append(inhalt); return s; };
    const neu = [];
    [...h1.childNodes].forEach((k) => {
      if (k.nodeType === 3) k.textContent.split(/(\s+)/).forEach((t) => { if (!t) return; neu.push(/^\s+$/.test(t) ? document.createTextNode(' ') : wort(t)); });
      else neu.push(wort(k));
    });
    h1.replaceChildren(...neu);
    h1.removeAttribute('data-fly');
  }
}
const fly = [...document.querySelectorAll('[data-fly]')].map((el) => { const [dx, dy] = el.dataset.fly.split(',').map(Number); return { el, dx, dy, s: 0.85 + Math.random() * 0.5 }; });
function misse() { heroH = heroCopy ? heroCopy.offsetHeight : 0; }
const stations = [...document.querySelectorAll('.station')].map((el) => ({
  el, from: +el.dataset.from, to: +el.dataset.to, v: -1,
}));

let netz = null;
let vorhangV = -1, wegV = null, aus3D = false, hudV = '', heroV = '';
let lenis = null;

function ruhig() {
  aus3D = true;
  root.classList.add('ruhig');
  stations.forEach((s) => { s.el.style.opacity = ''; s.el.style.transform = ''; });
  heroCopy.style.transform = ''; heroCopy.style.visibility = ''; canvas.style.opacity = '';
  fly.forEach((q) => { q.el.style.transform = ''; q.el.style.opacity = ''; });
  aurora.style.opacity = '';
}

async function start3D() {
  if (reduce) return ruhig();
  /* Erde (three.js, gut 550 KB) erst laden, wenn der Seitenstart durch ist: beim ersten Scrollen, Tippen
     oder in einer Leerlaufphase. Oben liegt sie ohnehin unter dem deckenden Hero, man sieht keinen Unterschied. */
  let geladen = false;
  const ladeNetz = async () => {
    if (geladen) return; geladen = true;
    try {
      const { erzeugeNetz } = await import('./netz.js');
      if (aus3D) return;
      netz = erzeugeNetz(canvas, { touch, tags: [...document.querySelectorAll('#tags .tag')] });
      netz.onLost(() => { netz = null; ruhig(); });
      letzP = -1; // nächstes Bild sofort zeichnen
    } catch (e) {
      console.warn('3D nicht verfügbar, ruhige Ansicht:', e);
      ruhig();
    }
  };
  addEventListener('scroll', ladeNetz, { once: true, passive: true });
  addEventListener('pointerdown', ladeNetz, { once: true, passive: true });
  if ('requestIdleCallback' in window) requestIdleCallback(ladeNetz, { timeout: 1500 }); else setTimeout(ladeNetz, 700);

  if (!touch) {
    lenis = new Lenis({ lerp: 0.1, smoothWheel: true });
  }

  let visible = true;
  let schleife = true; // Schleife ruht auf dem Handy (ohne Lenis), solange die Bühne nicht im Bild ist
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible && !schleife) { schleife = true; requestAnimationFrame(frame); } }, { rootMargin: '100px' }).observe(stage);

  let lastW = innerWidth;
  addEventListener('resize', () => {
    if (innerWidth !== lastW) { lastW = innerWidth; }
    netz && netz.resize(false);
    misse();
  }, { passive: true });
  misse();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(misse);
  addEventListener('load', misse);

  const nebelA = document.createElement('i'), nebelB = document.createElement('i');
  nebelA.className = 'nebel-a'; nebelB.className = 'nebel-b';
  nebelA.setAttribute('aria-hidden', 'true'); nebelB.setAttribute('aria-hidden', 'true');
  heroCopy.append(nebelA, nebelB);
  let letzP = -1, ruheSeit = 0, zeigerZeit = 0, halb = 0;
  addEventListener('pointermove', (e) => { zeigerZeit = e.timeStamp; }, { passive: true });
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const smooth = (x) => x * x * (3 - 2 * x);

  function frame(ms) {
    if (lenis) lenis.raf(ms);
    if (aus3D || !visible) { if (lenis) requestAnimationFrame(frame); else schleife = false; return; }
    requestAnimationFrame(frame);

    const rect = stage.getBoundingClientRect();
    const span = rect.height - innerHeight;
    const p = clamp(-rect.top / span, 0, 1);

    // Stillstand (kein Scrollen, keine Maus): nur jedes zweite Bild zeichnen. Die Erde bewegt sich dann
    // nur langsam, 30 Bilder reichen, und Grafikkarte und Akku haben die halbe Arbeit.
    if (p !== letzP) { letzP = p; ruheSeit = ms; }
    if (ms - ruheSeit > 1500 && ms - zeigerZeit > 1500 && (++halb & 1)) return;

    // Hero als Vorhang: fährt 1:1 mit dem Scrollen hoch, darunter kommt die Erde aus dem Nebel
    const sy = Math.max(0, -rect.top);
    const zu = heroH + innerHeight * 0.45;            // bis der Nebelrand ganz durch ist
    const f = clamp(sy / zu, 0, 1);
    const weg = f >= 1;
    if (weg !== wegV) { wegV = weg; heroCopy.style.visibility = weg ? 'hidden' : ''; heroCopy.toggleAttribute('data-ruhe', weg); } // weggescrollt: Bot-Animationen anhalten
    if (!weg) { const ht = (-sy).toFixed(1); if (ht !== heroV) { heroV = ht; heroCopy.style.transform = `translate3d(0,${ht}px,0)`; } }
    const fv = Math.round(f * 200);
    if (fv !== vorhangV) {
      vorhangV = fv;
      // direkt an leeren Elementen setzen: keine geerbte Variable, die alle Bühnen-Elemente neu rechnen lässt
      nebelA.style.opacity = (1 - f).toFixed(3);
      nebelB.style.opacity = Math.min(1, f * 6).toFixed(3);
      canvas.style.opacity = (0.3 + f * 0.7).toFixed(3);
    }

    // Stationstexte: weich ein- und ausblenden
    for (const s of stations) {
      const len = s.to - s.from;
      const fi = clamp((p - s.from) / (len * 0.22), 0, 1);
      const fo = clamp((s.to - p) / (len * 0.22), 0, 1);
      const o = smooth(Math.min(fi, fo));
      const v = Math.round(o * 100);
      if (v !== s.v) {
        s.v = v;
        s.el.style.opacity = o.toFixed(3);
        s.el.style.transform = `translateY(${((1 - o) * 24).toFixed(1)}px)`;
      }
    }
    const hb = p.toFixed(3); if (hb !== hudV) { hudV = hb; hudBar.style.transform = `scaleY(${hb})`; }

    if (netz) netz.render(ms, p);
  }
  requestAnimationFrame(frame);
}

if (stage && canvas && heroCopy) start3D();

/* Bot, der als Beispiel-Agent durchs Bild läuft und tippt */
import('./bot.js').then((b) => b.starteBot());

/* ---------- Dienstleistungen: Prisma dreht beim Scrollen (sticky), Pfeile und Punkte springen ---------- */
/* Ruhezustand: vordere Karte genau frontal auf z=0 (scharf). Den Raum zeigt der Blickpunkt links oben
   (perspective-origin), dadurch schaut die naechste Karte links hervor und oben sieht man das Dreieck. */
{
  const sec = document.getElementById('leistungen');
  const kar = document.getElementById('kar');
  const ring = document.getElementById('karRing');
  const faces = ring ? [...ring.querySelectorAll('.kk')] : [];
  const N = faces.length;
  if (N && sec && kar) {
    const daten = JSON.parse(document.getElementById('karDaten').textContent);
    const dots = [...document.querySelectorAll('#karDots i')];
    const titel = document.getElementById('karTitel'), text = document.getElementById('karText');
    const no = document.getElementById('karNo'), von = document.getElementById('karVon');
    const zu = document.getElementById('karZu'), vor = document.getElementById('karVor');
    const winkel = 360 / N;
    const RUHE = 16; /* leichte Drehung, damit die naechste Seite sichtbar wird */
    const ruhigAn = () => root.classList.contains('ruhig');
    faces.forEach((f, i) => {
      f.style.setProperty('--a', `${-i * winkel}deg`);
      const p = document.createElement('p'); p.className = 'kk-text'; p.textContent = daten[i].p; f.appendChild(p);
      const dk = document.createElement('i'); dk.className = 'kk-dunkel'; dk.setAttribute('aria-hidden', 'true'); f.appendChild(dk); f._dk = dk;
    });
    let ist = 0, soll = 0, aktiv = -1, sichtbar = false, laeuft = false;
    const messen = () => {
      if (ruhigAn()) { sec.style.height = ''; return; }
      const kw = kar.clientWidth, kh = kar.clientHeight, gross = innerWidth >= 960;
      const W = Math.round(gross ? Math.min(kh * 0.8 * 0.74, kw * 0.64, 470) : Math.min(kh * 0.86 * 0.8, kw * 0.76, 330));
      const H = Math.round(W / (gross ? 0.74 : 0.8));
      const r = W / (2 * Math.tan(Math.PI / N));
      sec.style.setProperty('--w', W + 'px');
      sec.style.setProperty('--hk', H + 'px');
      sec.style.setProperty('--r', r.toFixed(1) + 'px');
      sec.style.setProperty('--th', (W * Math.sqrt(3) / 2).toFixed(1) + 'px');
      sec.style.setProperty('--persp', Math.round(W * 2.6) + 'px');
      sec.style.setProperty('--pox', Math.round(W * 1.45) + 'px');
      sec.style.setProperty('--poy', Math.round(H * 0.95) + 'px');
      sec.style.setProperty('--dx', (gross ? Math.round(W * 0.12) : 0) + 'px'); // Handy: fest mittig
      sec.style.height = innerHeight * (1 + (N - 1) * 0.85) + 'px';
    };
    const setzeAktiv = (i) => {
      if (i === aktiv) return;
      aktiv = i;
      const z2 = String(i + 1).padStart(2, '0');
      titel.textContent = daten[i].t; text.textContent = daten[i].p;
      no.textContent = z2; von.textContent = `Agent ${z2} von ${String(N).padStart(2, '0')}`;
      dots.forEach((d, k) => d.classList.toggle('on', k === i));
      faces.forEach((f, k) => {
        f.classList.toggle('vorn', k === i);
        f.querySelectorAll('[data-tip]').forEach((c) => { c.tabIndex = (k === i || ruhigAn()) ? 0 : -1; });
      });
      zu.disabled = i === 0; vor.disabled = i === N - 1;
    };
    const zeichne = () => {
      ist += (soll - ist) * 0.09;
      if (Math.abs(soll - ist) < 0.0006) ist = soll;
      no.style.setProperty('--pr', ((ist + 1) / N).toFixed(4));
      const dreh = RUHE + ist * winkel;
      ring.style.transform = `translateX(var(--dx)) translateZ(calc(var(--r) * -1)) rotateX(-17deg) rotateY(${dreh.toFixed(3)}deg)`;
      faces.forEach((f, i) => {
        const c = Math.cos(((-i * winkel + dreh) * Math.PI) / 180);
        const dv2 = (0.62 * (1 - c) / 2).toFixed(3);
        if (dv2 !== f._dv) { f._dv = dv2; f._dk.style.opacity = dv2; }
      });
      setzeAktiv(Math.min(N - 1, Math.max(0, Math.round(ist))));
      if (ist !== soll && sichtbar) requestAnimationFrame(zeichne); else laeuft = false;
    };
    const antreiben = () => { if (!laeuft) { laeuft = true; requestAnimationFrame(zeichne); } };
    /* Scrollweg -> Karte mit Haltezonen: jede Karte bleibt eine Weile stehen und frontal */
    const glatt = (x) => x * x * (3 - 2 * x);
    const vomScroll = () => {
      if (ruhigAn()) { sec.style.height = ''; return; }
      const weg = sec.offsetHeight - innerHeight;
      const p = Math.min(1, Math.max(0, -sec.getBoundingClientRect().top / weg));
      /* fliessend: Scrollweg wird 1:1 zur Drehung (kleine Weiche am Anfang/Ende der Karte, kein Sprung) */
      const u = p * (N - 1);
      const k = Math.min(N - 2, Math.floor(u)), f = u - k;
      soll = k + f + 0.12 * Math.sin(f * 2 * Math.PI) * -1 * 0.5;
      antreiben();
    };
    const geheZu = (i) => {
      i = Math.min(N - 1, Math.max(0, i));
      const weg = sec.offsetHeight - innerHeight;
      const y = sec.getBoundingClientRect().top + scrollY + ((i + 0.5) / N) * weg;
      if (lenis) lenis.scrollTo(y, { duration: 1.1 }); else scrollTo({ top: y, behavior: 'smooth' });
    };
    zu.addEventListener('click', () => geheZu(aktiv - 1));
    vor.addEventListener('click', () => geheZu(aktiv + 1));
    dots.forEach((d, k) => d.addEventListener('click', () => geheZu(k)));
    new IntersectionObserver(([en]) => { sichtbar = en.isIntersecting; if (sichtbar) antreiben(); }, { rootMargin: '10% 0px' }).observe(sec);
    let kw2 = false; // Prisma: Scroll nur auswerten, solange es im Bild ist, einmal pro Bild
    addEventListener('scroll', () => { if (sichtbar && !kw2) { kw2 = true; requestAnimationFrame(() => { kw2 = false; vomScroll(); }); } }, { passive: true });
    let lastW = innerWidth, lastH = innerHeight;
    addEventListener('resize', () => {
      /* iOS: Adressleiste aendert die Hoehe beim Scrollen; nur bei echter Groessenaenderung neu messen */
      if (innerWidth === lastW && Math.abs(innerHeight - lastH) < 120) return;
      lastW = innerWidth; lastH = innerHeight; messen(); vomScroll();
    }, { passive: true });
    messen(); setzeAktiv(0); vomScroll();
    if (document.fonts) document.fonts.ready.then(() => { messen(); vomScroll(); });
  }
}

/* ---------- Erklaerung beim Daraufzeigen (Prisma-Karten) ---------- */
/* Maus: folgt dem Zeiger. Tastatur/Touch: Fokus oder Tippen auf einen Schritt zeigt die Erklaerung darunter. */
{
  const ring = document.getElementById('karRing');
  if (ring) {
    const tip = document.createElement('div');
    tip.className = 'tipp'; tip.id = 'karTipp'; tip.setAttribute('role', 'tooltip'); tip.setAttribute('aria-label', 'Erklärung'); document.body.appendChild(tip);
    let offen = null;
    const chip = (t) => t && t.closest && t.closest('.kk-art i[data-tip]');
    const setze = (x, y) => {
      const w = tip.offsetWidth, h = tip.offsetHeight;
      tip.style.left = Math.max(10, Math.min(innerWidth - w - 10, x)) + 'px';
      tip.style.top = Math.max(10, Math.min(innerHeight - h - 10, y)) + 'px';
    };
    const zeigeAn = (c) => {
      if (offen && offen !== c) { offen.classList.remove('offen'); offen.removeAttribute('aria-describedby'); }
      offen = c; c.classList.add('offen'); c.setAttribute('aria-describedby', 'karTipp');
      tip.textContent = c.dataset.tip; tip.classList.add('an');
    };
    const zu = () => {
      tip.classList.remove('an');
      if (offen) { offen.classList.remove('offen'); offen.removeAttribute('aria-describedby'); offen = null; }
    };
    const unterChip = (c) => {
      zeigeAn(c);
      const r = c.getBoundingClientRect();
      const unten = r.bottom + 10 + tip.offsetHeight < innerHeight;
      setze(r.left, unten ? r.bottom + 10 : r.top - tip.offsetHeight - 10);
    };
    ring.addEventListener('pointermove', (e) => {
      if (e.pointerType !== 'mouse') return;
      const c = chip(e.target);
      if (!c) { if (offen && document.activeElement !== offen) zu(); return; }
      zeigeAn(c); setze(e.clientX + 16, e.clientY + 18);
    });
    ring.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse' && (!offen || document.activeElement !== offen)) zu(); });
    ring.addEventListener('focusin', (e) => { const c = chip(e.target); if (c) unterChip(c); });
    ring.addEventListener('focusout', zu);
    ring.addEventListener('click', (e) => { const c = chip(e.target); if (c && e.pointerType !== 'mouse') unterChip(c); });
    addEventListener('keydown', (e) => { if (e.key === 'Escape') zu(); });
    addEventListener('scroll', () => { if (offen && document.activeElement !== offen) zu(); }, { passive: true });
  }
}

/* ---------- Vier Karten zeigen je einen Ausschnitt desselben Dashboard-Bildes und ruecken beim Scrollen zusammen ---------- */
{
  const bento = document.getElementById('bento');
  if (bento) {
    const karten = [...bento.querySelectorAll('.card')];
    const reg = karten.map((k) => k.dataset.region.split(',').map(Number));
    const zeichne = () => {
      karten.forEach((k, i) => {
        const [fx, fy, fw, fh] = reg[i];
        const w = k.clientWidth, h = k.clientHeight;
        if (!w || !h) return;
        const bw = w / fw, bh = h / fh;
        const b = k.querySelector('.bild');
        b.style.backgroundSize = bw.toFixed(1) + 'px ' + bh.toFixed(1) + 'px';
        b.style.backgroundPosition = (-fx * bw).toFixed(1) + 'px ' + (-fy * bh).toFixed(1) + 'px';
      });
    };
    const lueckePerScroll = () => {
      const r = bento.getBoundingClientRect();
      const mitte = r.top + r.height / 2;
      const t = Math.min(1, Math.max(0, (mitte - innerHeight * 0.45) / (innerHeight * 0.45)));
      bento.style.setProperty('--bgap', (innerWidth < 820 ? 10 : 8 + 40 * t).toFixed(1) + 'px');
      zeichne();
    };
    /* nur rechnen, solange die Kacheln im Bild sind, und höchstens einmal pro Bild (vorher bei jedem Scroll-Ereignis) */
    let bentoSicht = false, bentoW = false;
    const bentoPlan = () => { if (bentoSicht && !bentoW) { bentoW = true; requestAnimationFrame(() => { bentoW = false; lueckePerScroll(); }); } };
    new IntersectionObserver(([e]) => { bentoSicht = e.isIntersecting; bentoPlan(); }, { rootMargin: '120px 0px' }).observe(bento);
    addEventListener('scroll', bentoPlan, { passive: true });
    addEventListener('resize', lueckePerScroll, { passive: true });
    lueckePerScroll();
    /* Antippen (Handy): Erklaerung auf/zu */
    karten.forEach((k) => k.addEventListener('click', () => { const an = k.classList.contains('offen'); karten.forEach((x) => x.classList.remove('offen')); if (!an) k.classList.add('offen'); }));
    addEventListener('keydown', (e) => { if (e.key === 'Escape') karten.forEach((x) => x.classList.remove('offen')); });
  }
}

// FAQ: Antwort gleitet sauber auf und zu, immer nur eine offen
document.querySelectorAll('.faq details').forEach((d, _, alle) => {
  const s = d.querySelector('summary'), p = s.nextElementSibling;
  if (!p) return;
  const zu = (x) => { const q = x.querySelector('summary').nextElementSibling; const h = q.offsetHeight;
    q.animate([{ height: h + 'px', opacity: 1 }, { height: '0px', opacity: 0 }], { duration: 320, easing: 'cubic-bezier(.65,0,.35,1)' });
    setTimeout(() => { x.open = false; delete x.dataset.l; }, 330); };
  s.addEventListener('click', (ev) => {
    if (reduce) return;
    ev.preventDefault();
    if (d.dataset.l) return; d.dataset.l = '1';
    if (d.open) return zu(d);
    alle.forEach((x) => { if (x !== d && x.open && !x.dataset.l) { x.dataset.l = '1'; zu(x); } });
    d.open = true; const h = p.offsetHeight;
    p.animate([{ height: '0px', opacity: 0, transform: 'translateY(-10px)' }, { height: h + 'px', opacity: 1, transform: 'none' }], { duration: 480, easing: 'cubic-bezier(.22,.8,.2,1)' });
    setTimeout(() => delete d.dataset.l, 490);
  });
});

// Lesebalken: zeigt, wie weit man auf der Seite ist
{
  const b = document.createElement('div'); b.className = 'lesebalken'; b.setAttribute('aria-hidden', 'true'); b.innerHTML = '<i></i>';
  document.body.append(b); const i = b.firstChild; let w = false;
  // Seitenhöhe nur bei Größenänderung messen, nicht bei jedem Scrollbild (scrollHeight erzwingt sonst ein Layout)
  let max = 0;
  const miss = () => { max = document.documentElement.scrollHeight - innerHeight; };
  const r = () => { w = false; i.style.transform = 'scaleX(' + (max > 0 ? Math.min(1, scrollY / max) : 0).toFixed(4) + ')'; };
  addEventListener('scroll', () => { if (!w) { w = true; requestAnimationFrame(r); } }, { passive: true });
  if ('ResizeObserver' in window) new ResizeObserver(() => { miss(); r(); }).observe(document.body);
  addEventListener('resize', () => { miss(); r(); }); miss(); r();
}
