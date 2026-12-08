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
  el.setAttribute('role', 'group'); el.setAttribute('aria-label', 'Beispiel-Agent');
  el.innerHTML = `<div class="bot-blase" aria-hidden="true"><span></span><i></i></div><button type="button" class="bot-figur" aria-label="Fragen an den Beispiel-Agenten stellen" aria-expanded="false">${SVG}</button>`;
  document.body.appendChild(el);
  let chatOffen = false;
  const blase = el.querySelector('.bot-blase'), txt = blase.querySelector('span'), figur = el.querySelector('.bot-figur');

  const chat = baueChat(el);
  figur.addEventListener('click', () => { chatOffen = !chatOffen; chat.toggle(chatOffen); figur.setAttribute('aria-expanded', String(chatOffen)); if (chatOffen) { el.classList.remove('geht', 'tippt'); blase.classList.remove('an'); } });
  chat.onClose(() => { chatOffen = false; figur.setAttribute('aria-expanded', 'false'); modus = 'gehen'; warte = 2; });
  const breite = () => (innerWidth < 700 ? 44 : 58);
  let x = 14, dir = 1, modus = 'gehen', warte = 1.2, zeile = 0, zeichen = 0, pause = 0;
  const setze = () => {
    el.style.setProperty('--x', x.toFixed(1) + 'px');
    figur.style.transform = `scaleX(${dir})`;
    blase.classList.toggle('rechts', x > innerWidth - 290);
  };
  setze();
  if (reduce) { el.classList.add('still'); return; }
  el.dataset.lauf = '1';

  let last = 0, an = true;
  document.addEventListener('visibilitychange', () => { an = !document.hidden; if (an) { last = 0; requestAnimationFrame(tick); } });
  function tick(ms) {
    if (!an) return;
    requestAnimationFrame(tick);
    if (chatOffen) { last = 0; return; }
    const dt = last ? Math.min((ms - last) / 1000, 0.08) : 0.016; last = ms;
    if (modus === 'gehen') {
      x += dir * 120 * dt;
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
      if (zeichen < text.length) { zeichen += dt * 30; txt.textContent = text.slice(0, Math.min(text.length, Math.floor(zeichen))); }
      else {
        pause += dt;
        if (pause > 0.8) { modus = 'gehen'; warte = 1.5 + Math.random() * 2.5; el.classList.remove('tippt'); blase.classList.remove('an'); dir = dir || 1; }
      }
    }
    setze();
  }
  requestAnimationFrame(tick);
}

/* ---------- Chat mit dem Beispiel-Agenten: antwortet aus den Inhalten dieser Website (keine KI im Hintergrund) ---------- */
const WISSEN = [
  [/kost|preis|teuer|angebot|bezahl|euro|\u20ac/, 'Der Preis hängt von Umfang und Systemen ab. Nach dem ersten Gespräch bekommst du ein klares Angebot, bevor irgendetwas gebaut wird.'],
  [/dauer|lange|wann|schnell|zeit/, 'Das hängt vom Ablauf ab. Kleine, klar umrissene Automatisierungen sind oft nach wenigen Tagen einsatzbereit. Nach dem ersten Gespräch nennen wir dir eine realistische Einschätzung.'],
  [/erstgespr|kostenlos|gratis|unverbindlich|ablauf|wie l\u00e4uft|zweit/, 'Das erste Gespräch ist kostenlos. Danach gibt es ein zweites, ebenfalls kostenloses Gespräch mit einem Entwurf. Erst wenn dir der gefällt, setzen wir um. Mehr dazu auf der Seite „Ablauf“.'],
  [/datenschutz|dsgvo|sicher|daten|server/, 'Datenschutz hat Priorität. Welche Daten verarbeitet werden und wo sie liegen, klären wir vorab im Gespräch. Die Grundsätze findest du auf der Seite „Sicherheit“.'],
  [/software|wechseln|tool|programm|system|anbind|outlook|excel|crm/, 'Du musst nichts wechseln. Wir binden den Agenten in die Werkzeuge ein, die du schon nutzt. Was angebunden werden kann, klären wir im ersten Gespräch.'],
  [/mitarbeit|ersetz|jobs|personal/, 'Das ist nicht das Ziel. Agenten nehmen Routine ab, damit dein Team Zeit für Aufgaben hat, die Urteilsvermögen und persönlichen Kontakt brauchen.'],
  [/agent|ki\b|k\u00fcnstlich|was ist|was macht|was kann/, 'Ein KI-Agent ist ein Programm, das Aufgaben selbstständig erledigt: Es versteht Texte und Daten, entscheidet nach deinen Regeln und stößt Aktionen an, etwa eine Antwort vorbereiten oder einen Eintrag anlegen. Bei Unklarheit fragt er dich.'],
  [/e-?mail|mail|post|anfrage/, 'E-Mails kann der Agent lesen, das Anliegen erkennen, fehlende Angaben markieren und einen Antwortentwurf vorbereiten. Du prüfst und gibst frei.'],
  [/telefon|anruf|r\u00fcckruf|termin/, 'Bei Anrufen kann der Agent Standardfragen beantworten, Rückrufwünsche notieren und Termine vorschlagen. Was genau geht, hängt von deinen Programmen ab.'],
  [/beleg|rechnung|dokument/, 'Der Agent kann Beträge, Datum und Absender aus Belegen auslesen, dem passenden Vorgang zuordnen und Abweichungen markieren.'],
  [/kontakt|erreich|sprechen|anrufen|melden|gespr/, 'Am einfachsten über die Seite „Kontakt“. Dort kannst du ein Gespräch anfragen.'],
  [/hallo|hi\b|guten|moin|servus/, 'Hallo! Ich bin ein kleiner Beispiel-Agent. Frag mich zum Beispiel, wie ein Gespräch abläuft, was ein Agent kann oder wie es mit dem Datenschutz aussieht.'],
];
const VORSCHLAEGE = ['Wie läuft ein Gespräch ab?', 'Was kann ein Agent?', 'Was kostet das?', 'Datenschutz?'];

function baueChat(host) {
  const box = document.createElement('div');
  box.className = 'bot-chat'; box.hidden = true;
  box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', 'Chat mit dem Beispiel-Agenten');
  box.innerHTML = `<div class="bc-kopf"><b>Beispiel-Agent</b><span>antwortet aus den Inhalten dieser Seite</span><button type="button" class="bc-zu" aria-label="Chat schließen">×</button></div>
    <div class="bc-log" aria-live="polite"></div>
    <div class="bc-tipps"></div>
    <form class="bc-form"><input type="text" name="frage" autocomplete="off" maxlength="200" placeholder="Deine Frage …" aria-label="Deine Frage"><button type="submit">Senden</button></form>`;
  document.body.appendChild(box);
  const log = box.querySelector('.bc-log'), tipps = box.querySelector('.bc-tipps'), form = box.querySelector('form'), eingabe = form.frage;
  let schliessen = () => {};
  const zeile = (txt, wer) => { const d = document.createElement('div'); d.className = 'bc-' + wer; d.textContent = txt; log.appendChild(d); log.scrollTop = log.scrollHeight; return d; };
  const antwort = (frage) => {
    const q = frage.toLowerCase();
    const t = WISSEN.find(([re]) => re.test(q));
    return t ? t[1] : 'Das beantworte ich dir lieber persönlich. Schreib uns über die Seite „Kontakt“, dann melden wir uns.';
  };
  const frageStellen = (f) => {
    f = f.trim(); if (!f) return;
    zeile(f, 'ich'); eingabe.value = '';
    const d = zeile('…', 'bot');
    setTimeout(() => { d.textContent = antwort(f); log.scrollTop = log.scrollHeight; }, 450);
  };
  VORSCHLAEGE.forEach((v) => { const k = document.createElement('button'); k.type = 'button'; k.textContent = v; k.addEventListener('click', () => frageStellen(v)); tipps.appendChild(k); });
  form.addEventListener('submit', (e) => { e.preventDefault(); frageStellen(eingabe.value); });
  const zu = () => { box.hidden = true; schliessen(); };
  box.querySelector('.bc-zu').addEventListener('click', zu);
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && !box.hidden) zu(); });
  return {
    toggle(an) { box.hidden = !an; if (an) { if (!log.children.length) zeile('Hallo! Ich bin ein kleiner Beispiel-Agent. Was möchtest du wissen?', 'bot'); eingabe.focus({ preventScroll: true }); } },
    onClose(fn) { schliessen = fn; },
  };
}
