// Kleiner Beispiel-Agent: läuft unten von links nach rechts durchs Bild, bleibt stehen, tippt und zeigt, was ein Agent tut.
const ZEILEN = [
  'Neue Anfrage erkannt …',
  'Antwort wird verfasst …',
  'Termin im Kalender gebucht ✓',
  'Rechnung gelesen und abgelegt ✓',
  'Kontakt im CRM angelegt ✓',
  'Zur Freigabe vorgelegt ✓',
];

const SVG = `<svg viewBox="0 0 64 84" width="100%" height="100%" aria-hidden="true">
  <g class="b-ant"><line x1="32" y1="6" x2="32" y2="15" stroke="#9ab0ff" stroke-width="2.4" stroke-linecap="round"/><circle class="b-licht" cx="32" cy="5" r="3.4" fill="#ffb070"/></g>
  <rect x="13" y="14" width="38" height="28" rx="11" fill="#141826" stroke="#9ab0ff" stroke-width="2"/>
  <rect x="19" y="21" width="26" height="14" rx="7" fill="#0a0d16"/>
  <circle class="b-auge" cx="26.5" cy="28" r="3.6" fill="#7fb0ff"/><circle class="b-auge" cx="37.5" cy="28" r="3.6" fill="#7fb0ff"/>
  <rect x="18" y="45" width="28" height="21" rx="9" fill="#141826" stroke="#ffb070" stroke-width="2"/>
  <circle cx="32" cy="55.5" r="3.2" fill="#ffb070" class="b-licht"/>
  <g class="b-arm b-arm-l"><rect x="9" y="46" width="7" height="17" rx="3.5" fill="#9ab0ff"/></g>
  <g class="b-arm b-arm-r"><rect x="48" y="46" width="7" height="17" rx="3.5" fill="#9ab0ff"/></g>
  <rect class="b-bein b-bein-l" x="21" y="66" width="8" height="15" rx="4" fill="#ffb070"/>
  <rect class="b-bein b-bein-r" x="35" y="66" width="8" height="15" rx="4" fill="#ffb070"/>
</svg>`;

export function starteBot() {
  if (document.getElementById('bot')) return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const el = document.createElement('div');
  el.id = 'bot';
  el.setAttribute('aria-hidden', 'true');
  el.innerHTML = `<div class="bot-blase"><span></span><i></i></div><div class="bot-figur">${SVG}</div>`;
  document.body.appendChild(el);
  const blase = el.querySelector('.bot-blase'), txt = blase.querySelector('span'), figur = el.querySelector('.bot-figur');

  const breite = () => (innerWidth < 700 ? 44 : 58);
  let x = 14, dir = 1, modus = 'gehen', warte = 2.2, zeile = 0, zeichen = 0, pause = 0;
  const setze = () => {
    el.style.setProperty('--x', x.toFixed(1) + 'px');
    figur.style.transform = `scaleX(${dir})`;
    blase.classList.toggle('rechts', x > innerWidth - 290);
  };
  setze();
  if (reduce) { el.classList.add('still'); return; }

  let last = 0, an = true;
  document.addEventListener('visibilitychange', () => { an = !document.hidden; if (an) { last = 0; requestAnimationFrame(tick); } });
  function tick(ms) {
    if (!an) return;
    requestAnimationFrame(tick);
    const dt = last ? Math.min((ms - last) / 1000, 0.08) : 0.016; last = ms;
    if (modus === 'gehen') {
      x += dir * 62 * dt;
      const max = innerWidth - breite() - 14;
      if (x >= max) { x = max; dir = -1; }
      if (x <= 14) { x = 14; dir = 1; }
      warte -= dt;
      if (warte <= 0) {
        modus = 'tippen'; zeichen = 0; pause = 0; zeile = (zeile + 1) % ZEILEN.length;
        el.classList.remove('geht'); el.classList.add('tippt'); blase.classList.add('an'); txt.textContent = '';
        dir = x > innerWidth / 2 ? -1 : 1; // schaut zur Seitenmitte
      } else el.classList.add('geht');
    } else {
      const text = ZEILEN[zeile];
      if (zeichen < text.length) { zeichen += dt * 15; txt.textContent = text.slice(0, Math.min(text.length, Math.floor(zeichen))); }
      else {
        pause += dt;
        if (pause > 1.6) { modus = 'gehen'; warte = 4 + Math.random() * 4; el.classList.remove('tippt'); blase.classList.remove('an'); dir = dir || 1; }
      }
    }
    setze();
  }
  requestAnimationFrame(tick);
}
