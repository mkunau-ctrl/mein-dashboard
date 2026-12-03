import './style.css';
import Lenis from 'lenis';

const root = document.documentElement;
const touch = matchMedia('(pointer: coarse)').matches || navigator.maxTouchPoints > 0;
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- Navigation ---------- */
const nav = document.getElementById('nav');
const burger = document.getElementById('burger');
burger.addEventListener('click', () => {
  const open = nav.classList.toggle('open');
  burger.setAttribute('aria-expanded', open);
  burger.setAttribute('aria-label', open ? 'Menü schließen' : 'Menü öffnen');
});
nav.querySelectorAll('.nav-links a, .nav-cta').forEach((a) =>
  a.addEventListener('click', () => { nav.classList.remove('open'); burger.setAttribute('aria-expanded', false); }));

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

/* ---------- Dienstleistungen: 3D-Karussell mit Wischen, Pfeilen, Punkten ---------- */
{
  const kar = document.getElementById('kar');
  const karten = kar ? [...kar.querySelectorAll('.kk')] : [];
  const n = karten.length;
  if (n) {
    const daten = JSON.parse(document.getElementById('karDaten').textContent);
    const dots = [...document.querySelectorAll('#karDots i')];
    const titel = document.getElementById('karTitel'), text = document.getElementById('karText');
    const no = document.getElementById('karNo'), von = document.getElementById('karVon');
    let akt = 0;
    const setze = (i) => {
      akt = ((i % n) + n) % n;
      const schmal = kar.clientWidth < 700;
      const dx = schmal ? 0.62 : 0.92;                      // Abstand der Nachbarn in Kartenbreiten
      const w = karten[0].offsetWidth;
      karten.forEach((k, j) => {
        let d = j - akt; if (d > n / 2) d -= n; if (d < -n / 2) d += n;
        const a = Math.abs(d), sg = Math.sign(d);
        const x = sg * (a ? (dx + (a - 1) * 0.42) * w : 0);
        const ry = -sg * Math.min(a, 2) * (a ? 38 : 0);
        const z = -a * 140, sc = a ? 0.9 : 1;
        k.style.transform = `translate3d(${x.toFixed(0)}px,0,${z}px) rotateY(${ry}deg) scale(${sc})`;
        k.style.opacity = a > 2 ? 0 : a === 2 ? 0.45 : 1;
        k.style.filter = a ? 'brightness(.55)' : 'none';
        k.style.zIndex = 10 - a;
        k.style.pointerEvents = a > 2 ? 'none' : 'auto';
        k.setAttribute('aria-hidden', a ? 'true' : 'false');
      });
      dots.forEach((d, j) => d.classList.toggle('on', j === akt));
      const z2 = String(akt + 1).padStart(2, '0');
      titel.textContent = daten[akt].t; text.textContent = daten[akt].p;
      no.textContent = z2; von.textContent = `Leistung ${z2} von ${String(n).padStart(2, '0')}`;
    };
    document.getElementById('karVor').addEventListener('click', () => setze(akt + 1));
    document.getElementById('karZu').addEventListener('click', () => setze(akt - 1));
    dots.forEach((d, j) => d.addEventListener('click', () => setze(j)));
    karten.forEach((k, j) => k.addEventListener('click', () => { if (!moved && j !== akt) setze(j); }));
    kar.addEventListener('keydown', (ev) => { if (ev.key === 'ArrowRight') setze(akt + 1); if (ev.key === 'ArrowLeft') setze(akt - 1); });
    let sx = null, moved = false;
    kar.addEventListener('pointerdown', (ev) => { sx = ev.clientX; moved = false; });
    addEventListener('pointerup', (ev) => {
      if (sx === null) return;
      const dxm = ev.clientX - sx; sx = null;
      if (Math.abs(dxm) > 40) { moved = true; setze(akt + (dxm < 0 ? 1 : -1)); setTimeout(() => (moved = false), 60); }
    });
    addEventListener('resize', () => setze(akt), { passive: true });
    setze(0);
  }
}

/* ---------- 3D-Bühne ---------- */
const stage = document.getElementById('top');
const canvas = document.getElementById('netz');
const heroCopy = document.getElementById('heroCopy');
const hudBar = document.getElementById('hudBar');
let heroH = 0;
function misse() { heroH = heroCopy.offsetHeight; }
const stations = [...document.querySelectorAll('.station')].map((el) => ({
  el, from: +el.dataset.from, to: +el.dataset.to, v: -1,
}));

let netz = null;
let lenis = null;

function ruhig() {
  root.classList.add('ruhig');
  stations.forEach((s) => { s.el.style.opacity = ''; s.el.style.transform = ''; });
  heroCopy.style.transform = ''; heroCopy.style.visibility = '';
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

    // Hero (mit Polarlicht und Dashboard-Fenster) scrollt 1:1 wie eine normale Seite nach oben weg
    const sy = Math.max(0, -rect.top);
    const weg = sy > heroH + 40;
    heroCopy.style.transform = weg ? '' : `translate3d(0,${(-sy).toFixed(1)}px,0)`;
    heroCopy.style.visibility = weg ? 'hidden' : '';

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

start3D();
