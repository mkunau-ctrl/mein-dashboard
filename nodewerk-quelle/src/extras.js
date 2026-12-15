// Kleine Helfer für Unterseiten: Google-Terminkalender erst nach Klick laden, Checkliste auswerten.
export function starteTermin(box) {
  const knopf = box.querySelector('#terminLaden');
  if (!knopf) return;
  knopf.addEventListener('click', () => {
    const f = document.createElement('iframe');
    f.src = box.dataset.src;
    f.title = 'Freie Termine für das Erstgespräch (Google Kalender)';
    f.loading = 'lazy';
    box.replaceChildren(f);
    box.classList.add('geladen');
  });
}

const TEXTE = {
  0: 'Haken Sie oben ab, was auf Ihre Kanzlei zutrifft.',
  wenig: 'Ihre Kanzlei ist gut aufgestellt. Ein Agent lohnt sich vor allem dort, wo Sie einen Haken gesetzt haben.',
  mittel: 'Hier steckt spürbar Routine. Am meisten Entlastung verspricht der ',
  viel: 'Viel Routine bindet Ihr Team. Ein Agent könnte hier deutlich entlasten, am meisten der ',
};
const NAMEN = { Mandanten: 'E-Mail- und Mandanten-Agent', Dokumente: 'Beleg- und Dokumenten-Agent', Workflow: 'Workflow-Agent' };

export function starteCheckliste(form) {
  const zahl = document.getElementById('checkZahl'), text = document.getElementById('checkText');
  const auswerten = () => {
    const an = [...form.querySelectorAll('input:checked')];
    zahl.textContent = an.length;
    if (!an.length) { text.textContent = TEXTE[0]; return; }
    if (an.length <= 2) { text.textContent = TEXTE.wenig; return; }
    const z = {}; an.forEach((i) => { z[i.dataset.agent] = (z[i.dataset.agent] || 0) + 1; });
    const top = Object.keys(z).sort((a, b) => z[b] - z[a])[0];
    text.textContent = (an.length <= 4 ? TEXTE.mittel : TEXTE.viel) + NAMEN[top] + '.';
  };
  form.addEventListener('change', auswerten);
}

// ---------- Runde 13 ----------
const ruhig = matchMedia('(prefers-reduced-motion: reduce)').matches;
const breit = () => matchMedia('(min-width: 901px) and (hover: hover)').matches;

// Agenten untereinander: Maus mit Absichtsverzögerung, Sperre während der Bewegung (kein Flackern), Tippen, Tastatur, Sprunglinks.
export function starteAgenten(band) {
  const str = [...band.querySelectorAll('.ag-str')];
  const maus = () => matchMedia('(hover: hover) and (pointer: fine)').matches;
  let t = 0, sperre = 0, nachher = 0;
  const setze = (el) => {
    str.forEach((s) => { const an = s === el; s.classList.toggle('offen', an); s.querySelector('.ag-leiste').setAttribute('aria-expanded', an); });
    sperre = Date.now() + 720;
    clearTimeout(nachher);
    nachher = setTimeout(() => { const h = str.find((s) => s.matches(':hover')); if (maus() && h && !h.classList.contains('offen')) oeffne(h); }, 740);
  };
  const oeffne = (el, sofort) => {
    if (!el || el.classList.contains('offen')) return;
    if (!sofort && Date.now() < sperre) return; // wird nach der Bewegung geprüft
    setze(el);
  };
  str.forEach((s) => {
    s.addEventListener('mouseenter', () => { if (!maus()) return; clearTimeout(t); t = setTimeout(() => oeffne(s), 140); });
    s.addEventListener('mouseleave', () => clearTimeout(t));
    s.querySelector('.ag-leiste').addEventListener('click', () => {
      const war = s.classList.contains('offen');
      if (!maus() && war) { s.classList.remove('offen'); s.querySelector('.ag-leiste').setAttribute('aria-expanded', false); return; }
      oeffne(s, true);
      if (!maus()) {
        // Endlage berechnen: alle Leisten darüber sind danach zugeklappt
        const i = str.indexOf(s), leiste = str[0].querySelector('.ag-leiste').offsetHeight || 76, gap = 12;
        const y = band.getBoundingClientRect().top + scrollY + i * (leiste + gap) - 84;
        scrollTo({ top: y, behavior: ruhig ? 'auto' : 'smooth' });
      }
    });
    s.addEventListener('focusin', () => { if (maus()) oeffne(s, true); });
  });
  const ausHash = () => { const z = str.find((s) => '#' + s.id === location.hash); if (z) oeffne(z, true); };
  addEventListener('hashchange', ausHash); ausHash();
  // Handy: alles zugeklappt starten (kurze, klare Liste), außer ein Agent ist verlinkt
  if (!maus() && !location.hash) str.forEach((s) => { s.classList.remove('offen'); s.querySelector('.ag-leiste').setAttribute('aria-expanded', false); });
}

// Zusammenspiel als Kartenspiel: Scrollen legt die oberste Karte ab. Weich nachgeführt, Schleife läuft nur bis zum Ziel.
export function starteSpiel(buehne) {
  const karten = [...buehne.querySelectorAll('.karte')], N = karten.length, tisch = buehne.querySelector('.spiel-tisch');
  if (ruhig) return;
  buehne.classList.add('an');
  let L = null, ziel = 0, ist = 0, laeuft = false;
  const ease = (u) => u * u * (3 - 2 * u);
  const mass = () => {
    const w = tisch.clientWidth, h = tisch.clientHeight, gross = w >= 900;
    const W = Math.min(gross ? 360 : 290, w * (gross ? 0.3 : 0.76), (h * (gross ? 0.66 : 0.56)) / 1.4);
    const H = W * 1.4;
    const deck = gross ? { x: w * 0.72, y: h * 0.5 } : { x: w / 2, y: h * 0.44 };
    const s = Math.min(0.34, (Math.min(w * (gross ? 0.52 : 0.92), 720) - 4 * 10) / 4 / W);
    const reiheY = h - (H * s) / 2 - (gross ? 28 : 18), start = gross ? 24 + (W * s) / 2 : (w - (4 * W * s + 30)) / 2 + (W * s) / 2;
    const sm = 0.3, ablage = { x: w / 2, y: h - (H * sm) / 2 - 14 };
    if (!gross) { deck.y = Math.min(h * 0.4, (h - H * sm - 30) - H / 2); }
    L = { W, H, deck, s: gross ? s : sm, reiheY, start, gross, ablage };
    karten.forEach((k) => { k.style.width = W + 'px'; k.style.height = H + 'px'; k.style.marginLeft = -W / 2 + 'px'; k.style.marginTop = -H / 2 + 'px'; });
  };
  const zeichne = () => {
    karten.forEach((k, i) => {
      const t = ease(Math.min(1, Math.max(0, ist - i)));
      const d = Math.max(0, i - ist);
      const dx = L.deck.x + d * 3, dy = L.deck.y + d * 9, dr = (i % 2 ? 1.6 : -1.6) * Math.min(1, d), ds = 1 - Math.min(d, 4) * 0.035;
      const lx = L.gross ? L.start + i * (L.W * L.s + 10) : L.ablage.x + (i - 1.5) * 16, ly = L.gross ? L.reiheY : L.ablage.y - i * 3;
      const lr = L.gross ? (i % 2 ? 3 : -3) : [-6, 4, -2, 6, -4][i % 5], lsz = L.s;
      const x = dx + (lx - dx) * t, y = dy + (ly - dy) * t - Math.sin(Math.PI * t) * (L.gross ? 70 : 40);
      const r = dr + (lr - dr) * t + Math.sin(Math.PI * t) * -8, sc = ds + (lsz - ds) * t;
      k.style.transform = `translate3d(${x}px,${y}px,0) rotate(${r}deg) scale(${sc})`;
      k.style.zIndex = t > 0 && t < 1 ? 300 : t >= 1 ? 10 + i : 200 - i;
      k.classList.toggle('oben', t === 0 && d < 1);
      k.style.opacity = d > 4 ? 0 : 1;
    });
  };
  const schritt = () => {
    ist += (ziel - ist) * 0.14;
    if (Math.abs(ziel - ist) < 0.002) { ist = ziel; laeuft = false; zeichne(); return; }
    zeichne(); requestAnimationFrame(schritt);
  };
  const lies = () => {
    const r = buehne.getBoundingClientRect(), weg = r.height - innerHeight;
    ziel = Math.min(1, Math.max(0, -r.top / weg)) * (N - 1);
    if (!laeuft) { laeuft = true; requestAnimationFrame(schritt); }
  };
  mass(); ist = ziel; lies();
  addEventListener('scroll', lies, { passive: true });
  addEventListener('resize', () => { mass(); zeichne(); });
}

// Ablauf: Linie füllt sich beim Scrollen, Schritte werden aktiv. Rechnet nur, solange sichtbar.
export function starteLinie(ol) {
  const fuell = ol.querySelector('.az-linie i'), steps = [...ol.querySelectorAll('.step')];
  if (ruhig) { fuell.style.transform = 'scaleY(1)'; steps.forEach((s) => s.classList.add('dran')); return; }
  let sichtbar = false, wartet = false;
  const rechne = () => {
    wartet = false;
    const r = ol.getBoundingClientRect(), mitte = innerHeight * 0.6;
    const p = Math.min(1, Math.max(0, (mitte - r.top) / r.height));
    fuell.style.transform = `scaleY(${p})`;
    steps.forEach((s) => s.classList.toggle('dran', s.getBoundingClientRect().top < mitte));
  };
  const plane = () => { if (sichtbar && !wartet) { wartet = true; requestAnimationFrame(rechne); } };
  new IntersectionObserver((e) => { sichtbar = e[0].isIntersecting; plane(); }).observe(ol);
  addEventListener('scroll', plane, { passive: true }); addEventListener('resize', plane);
}

// Kartenstapel: Wörter blenden ein, wenn eine Karte ankommt; verdeckte Karten treten leicht zurück.
// Alle Karten eines Stapels gleich hoch, damit die nächste die vorige ganz verdeckt
function gleichHoch(karten) {
  const mach = () => { karten.forEach((k) => (k.style.minHeight = '')); const h = Math.max(...karten.map((k) => k.offsetHeight)); karten.forEach((k) => (k.style.minHeight = h + 'px')); };
  mach(); let w = innerWidth; addEventListener('resize', () => { if (innerWidth !== w) { w = innerWidth; mach(); } });
  if (document.fonts) document.fonts.ready.then(mach);
}

export function starteStapel(ol) {
  const karten = [...ol.children];
  karten.forEach((k) => {
    const p = k.querySelector('p'); if (!p) return;
    const w = p.textContent.split(/\s+/).filter(Boolean);
    p.textContent = ''; p.setAttribute('aria-label', w.join(' '));
    w.forEach((x, i) => { const s = document.createElement('span'); s.textContent = x + ' '; s.style.transitionDelay = `${Math.min(i * 22, 700)}ms`; s.setAttribute('aria-hidden', 'true'); p.append(s); });
  });
  if (ruhig || !('IntersectionObserver' in window)) { karten.forEach((k) => k.classList.add('da')); return; }
  gleichHoch(karten);
  const io = new IntersectionObserver((e) => e.forEach((x) => { if (x.isIntersecting) { x.target.classList.add('da'); io.unobserve(x.target); } }), { threshold: 0.35 });
  karten.forEach((k) => io.observe(k));
  let wartet = false;
  const rechne = () => {
    wartet = false;
    karten.forEach((k, i) => {
      const n = karten[i + 1]; if (!n) return;
      const ueber = Math.min(1, Math.max(0, 1 - (n.getBoundingClientRect().top - k.getBoundingClientRect().top) / k.offsetHeight));
      k.style.setProperty('--zurueck', ueber.toFixed(3));
    });
  };
  addEventListener('scroll', () => { if (!wartet) { wartet = true; requestAnimationFrame(rechne); } }, { passive: true });
}

// Wendekarten: Maus dreht (per CSS), Tippen/Enter schaltet um.
export function starteWende(raster) {
  const alle = [...raster.querySelectorAll('.wende')];
  // Höhe nach dem längeren Text (Vorder- oder Rückseite), damit nichts übersteht
  const hoch = () => alle.forEach((b) => {
    b.style.height = '';
    const h = Math.max(b.offsetHeight, ...[...b.querySelectorAll('.wende-vorn,.wende-hinten')].map((s) => s.scrollHeight));
    b.style.height = h + 'px';
  });
  hoch(); let bw = innerWidth; addEventListener('resize', () => { if (innerWidth !== bw) { bw = innerWidth; hoch(); } });
  if (document.fonts) document.fonts.ready.then(hoch);
  alle.forEach((b) => b.addEventListener('click', () => {
    const an = b.getAttribute('aria-pressed') !== 'true';
    alle.forEach((x) => x.setAttribute('aria-pressed', x === b ? an : false)); // immer nur eine Karte umgedreht
  }));
}
