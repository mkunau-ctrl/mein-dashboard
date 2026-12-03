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

/* ---------- 3D-Bühne ---------- */
const stage = document.getElementById('top');
const canvas = document.getElementById('netz');
const heroCopy = document.getElementById('heroCopy');
const hudBar = document.getElementById('hudBar');
const aurora = document.getElementById('aurora');
let maxShift = 0;
function misse() { maxShift = Math.max(0, heroCopy.offsetHeight - innerHeight + 40); }
const stations = [...document.querySelectorAll('.station')].map((el) => ({
  el, from: +el.dataset.from, to: +el.dataset.to, v: -1,
}));

let netz = null;
let lenis = null;

function ruhig() {
  root.classList.add('ruhig');
  stations.forEach((s) => { s.el.style.opacity = ''; s.el.style.transform = ''; });
  heroCopy.style.opacity = ''; heroCopy.style.transform = ''; heroCopy.style.visibility = '';
  aurora.style.opacity = '';
}

async function start3D() {
  if (reduce) return ruhig();
  try {
    const { erzeugeNetz } = await import('./netz.js');
    netz = erzeugeNetz(canvas, { touch });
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

    // Hero-Text und Dashboard-Fenster scrollen wie normale Seite (1:1), dann blendet alles aus
    const vh = innerHeight;
    const sy = Math.max(0, -rect.top);
    const ty = -Math.min(sy, maxShift);
    const f = smooth(clamp((sy - maxShift - vh * 0.12) / (vh * 0.4), 0, 1));
    heroCopy.style.transform = `translate3d(0,${ty.toFixed(1)}px,0)`;
    heroCopy.style.opacity = (1 - f).toFixed(3);
    heroCopy.style.pointerEvents = f > 0.5 ? 'none' : '';
    heroCopy.style.visibility = f >= 1 ? 'hidden' : '';
    aurora.style.opacity = (1 - smooth(clamp(p / 0.3, 0, 1)) * 0.88).toFixed(3);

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
