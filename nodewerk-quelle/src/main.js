import './style.css';
import Lenis from 'lenis';

const root = document.documentElement;
const touch = matchMedia('(pointer: coarse)').matches || navigator.maxTouchPoints > 0;
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- Navigation ---------- */
const nav = document.getElementById('nav');
const burger = document.getElementById('burger');
addEventListener('scroll', () => nav.classList.toggle('solid', scrollY > 40), { passive: true });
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
}

/* Vorteile: ein gemeinsames Bild über alle vier Kästen */
{
  const bento = document.getElementById('bento');
  if (bento) {
    const bild = new Image(); bild.src = new URL('./assets/hero.webp', import.meta.url).href;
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

/* ---------- Einblenden beim Scrollen ---------- */
const reveals = document.querySelectorAll('.reveal');
if ('IntersectionObserver' in window && !reduce) {
  const io = new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
  }), { threshold: 0.12, rootMargin: '0px 0px -6% 0px' });
  reveals.forEach((r) => io.observe(r));
} else reveals.forEach((r) => r.classList.add('in'));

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
let lenis = null;

function ruhig() {
  root.classList.add('ruhig');
  stations.forEach((s) => { s.el.style.opacity = ''; s.el.style.transform = ''; });
  heroCopy.style.transform = ''; heroCopy.style.visibility = '';
  fly.forEach((q) => { q.el.style.transform = ''; q.el.style.opacity = ''; });
  aurora.style.opacity = '';
}

async function start3D() {
  if (reduce) return ruhig();
  try {
    const { erzeugeNetz } = await import('./netz.js');
    netz = erzeugeNetz(canvas, { touch, tags: [...document.querySelectorAll('#tags .tag')] });
    netz.onLost(() => { netz = null; ruhig(); });
  } catch (e) {
    console.warn('3D nicht verfügbar, ruhige Ansicht:', e);
    return ruhig();
  }

  if (!touch) {
    lenis = new Lenis({ lerp: 0.1, smoothWheel: true });
  }

  let visible = true;
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; }, { rootMargin: '100px' }).observe(stage);

  let lastW = innerWidth;
  addEventListener('resize', () => {
    if (innerWidth !== lastW) { lastW = innerWidth; }
    netz && netz.resize(false);
    misse();
  }, { passive: true });
  misse();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(misse);
  addEventListener('load', misse);

  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const smooth = (x) => x * x * (3 - 2 * x);

  function frame(ms) {
    requestAnimationFrame(frame);
    if (lenis) lenis.raf(ms);
    if (!netz || !visible) return;

    const rect = stage.getBoundingClientRect();
    const span = rect.height - innerHeight;
    const p = clamp(-rect.top / span, 0, 1);

    // Hero: beim Scrollen schiessen alle Teile in verschiedene Richtungen aus dem Bild
    const sy = Math.max(0, -rect.top);
    const f = clamp(sy / (innerHeight * 0.5), 0, 1);
    const e = Math.pow(f, 1.45);
    const weg = f >= 1;
    heroCopy.style.visibility = weg ? 'hidden' : '';
    if (!weg) {
      const o = (1 - clamp(f * 1.15, 0, 1)).toFixed(3);
      for (const q of fly) {
        q.el.style.transform = `translate3d(${(q.dx * e * q.s * innerWidth * 1.15).toFixed(1)}px,${(q.dy * e * q.s * innerHeight * 1.25).toFixed(1)}px,0) rotate(${(q.dx * e * 22).toFixed(1)}deg) scale(${(1 + 0.9 * e * q.s).toFixed(3)})`;
        q.el.style.opacity = o;
      }
      aurora.style.opacity = (1 - f).toFixed(3);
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
    hudBar.style.transform = `scaleY(${p.toFixed(3)})`;

    netz.render(ms, p);
  }
  requestAnimationFrame(frame);
}

if (stage && canvas && heroCopy) start3D();

/* Bot, der als Beispiel-Agent durchs Bild läuft und tippt */
import('./bot.js').then((b) => b.starteBot());

/* ---------- Dienstleistungen: Prisma dreht beim Scrollen (sticky), Pfeile und Punkte springen ---------- */
{
  const sec = document.getElementById('leistungen');
  const ring = document.getElementById('karRing');
  const faces = ring ? [...ring.querySelectorAll('.kk')] : [];
  const N = faces.length;
  if (N) {
    const daten = JSON.parse(document.getElementById('karDaten').textContent);
    const dots = [...document.querySelectorAll('#karDots i')];
    const titel = document.getElementById('karTitel'), text = document.getElementById('karText');
    const no = document.getElementById('karNo'), von = document.getElementById('karVon');
    const winkel = 360 / N;
    const VERSATZ = 40; /* Dreieck von der Kante aus sehen: naechste Karte schaut hervor */
    faces.forEach((f, i) => f.style.setProperty('--a', `${i * winkel}deg`));
    let ist = 0, soll = 0, aktiv = -1, sichtbar = false, laeuft = false;
    const messen = () => {
      const W = Math.round(Math.max(210, Math.min(innerWidth < 820 ? innerWidth * 0.52 : innerWidth * 0.2, 320)));
      const r = (W / (2 * Math.tan(Math.PI / N))) * 1.0;
      sec.style.setProperty('--w', W + 'px');
      sec.style.setProperty('--r', r.toFixed(1) + 'px');
      sec.style.setProperty('--persp', Math.round(W * 3.2 + r) + 'px');
      if (!root.classList.contains('ruhig')) sec.style.height = innerHeight * (1 + (N - 1) * 0.6) + 'px';
    };
    const setzeAktiv = (i) => {
      if (i === aktiv) return;
      aktiv = i;
      const z2 = String(i + 1).padStart(2, '0');
      titel.textContent = daten[i].t; text.textContent = daten[i].p;
      no.textContent = z2; von.textContent = `Beispiel ${z2} von ${String(N).padStart(2, '0')}`;
      dots.forEach((d, k) => d.classList.toggle('on', k === i));
      faces.forEach((f, k) => f.classList.toggle('vorn', k === i));
    };
    const zeichne = () => {
      ist += (soll - ist) * 0.12;
      if (Math.abs(soll - ist) < 0.0008) ist = soll;
      ring.style.transform = `translateZ(calc(var(--r) * -1)) rotateX(-26deg) rotateY(${(-ist * winkel + VERSATZ).toFixed(3)}deg)`;
      setzeAktiv(((Math.round(ist) % N) + N) % N);
      if (ist !== soll && sichtbar) requestAnimationFrame(zeichne); else laeuft = false;
    };
    const antreiben = () => { if (!laeuft) { laeuft = true; requestAnimationFrame(zeichne); } };
    const vomScroll = () => {
      if (root.classList.contains('ruhig')) return;
      const r = sec.getBoundingClientRect();
      const weg = sec.offsetHeight - innerHeight;
      soll = Math.min(N - 1, Math.max(0, (-r.top / weg) * (N - 1)));
      antreiben();
    };
    const geheZu = (i) => {
      i = Math.min(N - 1, Math.max(0, i));
      const weg = sec.offsetHeight - innerHeight;
      const oben = sec.getBoundingClientRect().top + scrollY;
      scrollTo({ top: oben + (i / (N - 1)) * weg + 2, behavior: 'smooth' });
    };
    document.getElementById('karZu').addEventListener('click', () => geheZu(Math.round(soll) - 1));
    document.getElementById('karVor').addEventListener('click', () => geheZu(Math.round(soll) + 1));
    dots.forEach((d, k) => d.addEventListener('click', () => geheZu(k)));
    new IntersectionObserver(([en]) => { sichtbar = en.isIntersecting; if (sichtbar) antreiben(); }, { rootMargin: '10% 0px' }).observe(sec);
    addEventListener('scroll', vomScroll, { passive: true });
    addEventListener('resize', () => { messen(); vomScroll(); }, { passive: true });
    messen(); setzeAktiv(0);
    ring.style.transform = 'translateZ(calc(var(--r) * -1)) rotateX(-26deg) rotateY(' + VERSATZ + 'deg)';
    vomScroll();
  }
}

/* ---------- Erklaerung beim Daraufzeigen (Prisma-Karten) ---------- */
{
  const ring = document.getElementById('karRing');
  if (ring) {
    const tip = document.createElement('div');
    tip.className = 'tipp'; tip.setAttribute('role', 'tooltip'); document.body.appendChild(tip);
    const zeige = (e) => {
      const i = e.target.closest && e.target.closest('.kk-art i[data-tip]');
      if (!i) { tip.classList.remove('an'); return; }
      tip.textContent = i.dataset.tip; tip.classList.add('an');
      const x = Math.min(innerWidth - 300, Math.max(12, e.clientX + 16));
      tip.style.left = x + 'px'; tip.style.top = Math.min(innerHeight - 120, e.clientY + 16) + 'px';
    };
    ring.addEventListener('pointermove', zeige);
    ring.addEventListener('pointerleave', () => tip.classList.remove('an'));
  }
}
