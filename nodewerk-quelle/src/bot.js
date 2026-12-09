// Beispiel-Agent: steht als Bild im Hero, tippt Statusmeldungen und öffnet einen kleinen Chat.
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

// Runde 9: kein laufender Roboter mehr. Der Agent steht als Bild im Hero (unter dem Knopf), tippt dort
// Statusmeldungen und öffnet beim Antippen den Chat. Animiert nur, solange der Hero sichtbar ist.
export function starteBot() {
  const host = document.querySelector('.hero-top');
  if (!host || document.getElementById('heldBot')) return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const el = document.createElement('div');
  el.id = 'heldBot'; el.className = 'held-bot';
  el.innerHTML = `<div class="hb-blase" aria-hidden="true"><span></span></div>
    <span class="hb-chip hb-c1" aria-hidden="true">E-Mail</span><span class="hb-chip hb-c2" aria-hidden="true">Termin</span><span class="hb-chip hb-c3" aria-hidden="true">Beleg</span>
    <button type="button" class="hb-figur" aria-label="Fragen an den Beispiel-Agenten stellen" aria-expanded="false">${SVG}</button>
    <i class="hb-boden" aria-hidden="true"></i>
    <small class="hb-hinweis">Tipp mich an</small>`;
  host.appendChild(el);
  const figur = el.querySelector('.hb-figur'), txt = el.querySelector('.hb-blase span');
  let chatOffen = false;
  const chat = baueChat(el);
  figur.addEventListener('click', () => { chatOffen = !chatOffen; chat.toggle(chatOffen); figur.setAttribute('aria-expanded', String(chatOffen)); });
  chat.onClose(() => { chatOffen = false; figur.setAttribute('aria-expanded', 'false'); });
  if (reduce) { txt.textContent = ZEILEN[5]; return; }
  let zeile = -1, timer = 0, sichtbar = false;
  const naechste = () => {
    if (!sichtbar) return;
    zeile = (zeile + 1) % ZEILEN.length;
    const t = ZEILEN[zeile]; let n = 0;
    el.classList.add('tippt');
    const schreib = () => {
      if (!sichtbar) return;
      txt.textContent = t.slice(0, ++n);
      if (n < t.length) timer = setTimeout(schreib, 38);
      else { el.classList.remove('tippt'); timer = setTimeout(naechste, 1700); }
    };
    schreib();
  };
  new IntersectionObserver(([e]) => {
    sichtbar = e.isIntersecting; el.classList.toggle('laeuft', sichtbar);
    clearTimeout(timer); if (sichtbar) naechste();
  }).observe(el);
}

/* ---------- Ersatzantworten, falls die Serverfunktion nicht erreichbar ist ---------- */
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
const VORSCHLAEGE = ['Was ist ein KI-Agent?', 'Was kann er in meinem Betrieb tun?', 'Wie läuft ein Projekt ab?', 'Wie sicher sind meine Daten?'];

// Runde 10: Chat fährt von rechts herein (bedeckt nicht den ganzen Bildschirm). Antworten kommen von der
// Serverfunktion /api/nodework-chat (OpenRouter, DeepSeek). Fällt sie aus, antwortet die lokale Wissensliste oben.
const API = '/api/nodework-chat';
function baueChat(host) {
  const box = document.createElement('aside');
  box.className = 'bot-chat'; box.setAttribute('aria-hidden', 'true'); box.inert = true;
  box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', 'Chat mit dem Nodework Agent');
  box.innerHTML = `<header class="bc-kopf"><span class="bc-avatar" aria-hidden="true">${SVG}</span><div><b>Nodework Agent</b><span><i></i>Frag mich alles rund um KI-Agenten</span></div><button type="button" class="bc-zu" aria-label="Chat schließen">×</button></header>
    <div class="bc-log" aria-live="polite"></div>
    <div class="bc-tipps"></div>
    <form class="bc-form"><input type="text" name="frage" autocomplete="off" maxlength="600" placeholder="Deine Frage …" aria-label="Deine Frage"><button type="submit" aria-label="Senden">↑</button></form>
    <p class="bc-fuss">Bitte keine persönlichen Daten eingeben. Antworten können Fehler enthalten.</p>`;
  document.body.appendChild(box);
  const log = box.querySelector('.bc-log'), tipps = box.querySelector('.bc-tipps'), form = box.querySelector('form'), eingabe = form.frage, senden = form.querySelector('button');
  let schliessen = () => {}, offen = false, busy = false;
  const verlauf = [];
  const zeile = (txt, wer) => { const d = document.createElement('div'); d.className = 'bc-' + wer; d.textContent = txt; log.appendChild(d); log.scrollTop = log.scrollHeight; return d; };
  const lokal = (frage) => {
    const q = frage.toLowerCase();
    const t = WISSEN.find(([re]) => re.test(q));
    return t ? t[1] : 'Das beantworte ich dir lieber persönlich. Schreib uns über die Seite „Kontakt“, dann melden wir uns.';
  };
  const frageStellen = async (f) => {
    f = f.trim(); if (!f || busy) return;
    busy = true; senden.disabled = true; tipps.hidden = true;
    zeile(f, 'ich'); eingabe.value = '';
    verlauf.push({ rolle: 'nutzer', text: f });
    const d = zeile('', 'bot'); d.classList.add('denkt');
    let text;
    try {
      const r = await fetch(API, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ verlauf: verlauf.slice(-8) }) });
      const j = await r.json().catch(() => ({}));
      text = r.ok && j.antwort ? j.antwort : (r.status === 429 && j.fehler) || lokal(f);
    } catch { text = lokal(f); }
    d.classList.remove('denkt'); d.textContent = text; log.scrollTop = log.scrollHeight;
    verlauf.push({ rolle: 'agent', text });
    busy = false; senden.disabled = false;
  };
  VORSCHLAEGE.forEach((v) => { const k = document.createElement('button'); k.type = 'button'; k.textContent = v; k.addEventListener('click', () => frageStellen(v)); tipps.appendChild(k); });
  form.addEventListener('submit', (e) => { e.preventDefault(); frageStellen(eingabe.value); });
  const setze = (an) => { offen = an; box.classList.toggle('offen', an); box.setAttribute('aria-hidden', String(!an)); box.inert = !an; };
  const zu = () => { setze(false); schliessen(); };
  box.querySelector('.bc-zu').addEventListener('click', zu);
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && offen) zu(); });
  return {
    toggle(an) { setze(an); if (an) { if (!log.children.length) zeile('Hallo! Ich bin der Nodework Agent. Frag mich, was ein KI-Agent für deinen Betrieb tun kann, wie ein Projekt abläuft oder wie es mit dem Datenschutz aussieht.', 'bot'); if (matchMedia('(pointer:fine)').matches) eingabe.focus({ preventScroll: true }); } },
    onClose(fn) { schliessen = fn; },
  };
}
