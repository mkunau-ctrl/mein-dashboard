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

/* ---------- Dienstleistungen: Rahmen dreht sich schräg, Folien wischen durch ---------- */
{
  const sec = document.getElementById('leistungen');
  const rahmen = document.getElementById('rahmen');
  const spur = document.getElementById('spur');
  const zahl = document.getElementById('dienstZahl');
  const balken = document.getElementById('dienstBalken');
  const n = spur ? spur.children.length : 0;
  const cl = (v, a, b) => Math.min(b, Math.max(a, v));
  const sm = (x) => x * x * (3 - 2 * x);
  let wartet = false, zuletzt = '';
  const rechne = () => {
    wartet = false;
    if (root.classList.contains('ruhig') || !n) return;
    const r = sec.getBoundingClientRect();
    if (r.bottom < -200 || r.top > innerHeight + 200) return;
    const q = cl(-r.top / Math.max(1, r.height - innerHeight), 0, 1);
    const pos = q * (n - 1), i = Math.min(n - 2, Math.floor(pos)), f = pos - i;
    const e = i + sm(cl((f - 0.22) / 0.56, 0, 1));          // bleibt kurz auf jeder Folie stehen
    const s = e / (n - 1);
    const ry = (0.5 - s) * 46, rx = (0.5 - s) * 14 + Math.sin(s * Math.PI * 2) * 5, rz = (s - 0.5) * 7;
    const sc = 1 - 0.05 * Math.abs(2 * s - 1);
    const t = `rotateY(${ry.toFixed(2)}deg) rotateX(${rx.toFixed(2)}deg) rotateZ(${rz.toFixed(2)}deg) scale(${sc.toFixed(3)})`;
    if (t === zuletzt) return;
    zuletzt = t;
    rahmen.style.transform = t;
    spur.style.transform = `translate3d(${(-e * (100 / n)).toFixed(3)}%,0,0)`;
    zahl.textContent = String(Math.round(e) + 1).padStart(2, '0');
    balken.style.transform = `scaleX(${s.toFixed(3)})`;
  };
  const plane = () => { if (!wartet) { wartet = true; requestAnimationFrame(rechne); } };
  addEventListener('scroll', plane, { passive: true });
  addEventListener('resize', plane, { passive: true });
  plane();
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
