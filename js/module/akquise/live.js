// Live-Spalte im Gesprächsmodus: zeigt oben angepinnt den aktuellen KI-Vorschlag, darunter mitlaufend die Abschrift.
// Holt alles von automatisierung/gespraechs-assistent/assistent.py auf Marks PC (nur 127.0.0.1, nur mit dem Rekorder-Kürzel).
// Gesprächstext wird hier nur angezeigt, nicht gespeichert. Der Dienst schickt die Abschrift zur Auswertung an Claude (Anthropic); Gesprächspartner muss einverstanden sein.
import { esc } from './markdown.js';
import { gespeichertesToken } from './aufnahme.js';
import {
  bereinigeStatus, pruefliste, liveZustand, kontextFuerDienst, kartenFuerDienst, minutenText, llmHinweis,
} from './live-logik.js';
import { hole } from './dienst.js';
import { berichtHinweis } from './bericht.js';
import { uebernimmBericht } from './bericht-dienst.js';

const TAKT_MS = 1000;

const MARKE = { true: '✓', false: '✗', null: '·' };
function pruefHtml(status, erreichbar) {
  return pruefliste(status, erreichbar).map((p) => `<li class="${p.ok === true ? 'ok' : p.ok === false ? 'fehler' : ''}"><b>${MARKE[p.ok]}</b> ${esc(p.name)}${p.hinweis ? ` <small>${esc(p.hinweis)}</small>` : ''}</li>`).join('');
}

function pinHtml(zustand, status, karten) {
  if (zustand === 'offline') {
    return '<p class="akq-klein">Assistent nicht erreichbar. Er startet mit Windows; sonst auf dem PC <code>automatisierung\\gespraechs-assistent\\starten.ps1</code> ausführen.</p>';
  }
  if (zustand === 'wartet') return '<p class="akq-klein">Bereit. Sobald du „Aufnahme starten“ drückst, schreibt er mit und schlägt vor.</p>';
  const v = status.vorschlag;
  const hinweis = llmHinweis(status.llm);
  if (!v) return `<p class="akq-klein">${esc(hinweis || 'Hört zu … der erste Vorschlag kommt nach ein paar Sätzen.')}</p>`;
  return `
    ${v.hinweis ? `<p class="akq-live-lage">${esc(v.hinweis)}${v.unklar ? ' · <strong>unklar</strong>' : ''}</p>` : ''}
    ${v.sag ? `<p class="akq-live-sag"><span>Sag:</span> ${esc(v.sag)}</p>` : ''}
    ${v.frage ? `<p class="akq-live-frage"><span>Frag:</span> ${esc(v.frage)}</p>` : ''}
    ${v.einwand ? `<p class="akq-live-einwand"><span>Einwand${v.einwand.erkannt ? ` „${esc(v.einwand.erkannt)}“` : ''}:</span> ${esc(v.einwand.antwort)}</p>` : ''}
    ${v.karte ? `<p class="akq-klein akq-live-karte">Aus Karte ${esc(v.karte)}${kartenTitel(karten, v.karte)}</p>` : ''}
    ${hinweis ? `<p class="akq-klein">${esc(hinweis)}</p>` : ''}`;
}

function kartenTitel(karten, id) {
  const k = (Array.isArray(karten) ? karten : []).find((x) => x && x.id === id);
  return k && k.titel ? `: ${esc(k.titel)}` : '';
}

function abschriftHtml(status) {
  const WER = { sie: 'Er/Sie', ich: 'Ich' };
  const zeilen = status.segmente.map((s) => `<p class="${s.wer ? `wer-${s.wer}` : ''}"><time>${minutenText(s.t)}</time> ${s.wer ? `<b>${WER[s.wer]}:</b> ` : ''}${esc(s.text)}</p>`);
  if (status.partial) zeilen.push(`<p class="akq-live-partial">${esc(status.partial)}</p>`);
  return zeilen.join('') || '<p class="akq-klein">Noch nichts gehört.</p>';
}

// wurzel: Element mit [data-live-pin] und [data-live-text]; holeFirma liefert die aktuell angezeigte Firma.
export function starteLive(wurzel, holeFirma, holeKarten = () => []) {
  let aus = false;
  let timer = null;
  let kontextFuer = null;
  let kartenGesendet = -1;
  let berichtText = '';
  let letzteNr = -1;
  let letzterZustand = '';

  async function takt() {
    if (aus) return;
    const token = gespeichertesToken();
    const roh = token ? await hole('/status', token) : null;
    if (aus || !wurzel.isConnected) return;
    const status = roh ? bereinigeStatus(roh) : null;
    const zustand = liveZustand(status, Boolean(status));
    const pin = wurzel.querySelector('[data-live-pin]');
    const text = wurzel.querySelector('[data-live-text]');
    if (pin && (zustand !== letzterZustand || (status && status.vorschlagNr !== letzteNr) || (status && status.llm !== wurzel.dataset.llm))) {
      pin.innerHTML = pinHtml(zustand, status, holeKarten());
      letzterZustand = zustand;
      letzteNr = status ? status.vorschlagNr : -1;
      wurzel.dataset.llm = status ? status.llm : '';
      pin.classList.toggle('neu', zustand === 'laeuft' && Boolean(status && status.vorschlag));
    }
    if (text) {
      const unten = text.scrollHeight - text.scrollTop - text.clientHeight < 40;
      text.innerHTML = zustand === 'laeuft' ? abschriftHtml(status) : '';
      if (unten) text.scrollTop = text.scrollHeight;
    }
    if (status && token) {
      // Wissensdatenbank einmal an den Dienst geben (und neu, wenn er neu gestartet wurde oder Karten dazukamen).
      const karten = holeKarten();
      if (karten.length && (status.kartenAnzahl === 0 || kartenGesendet !== karten.length)) {
        kartenGesendet = karten.length;
        hole('/karten', token, kartenFuerDienst(karten));
      }
      const firma = holeFirma();
      const id = firma && (firma.id || firma.firma);
      if (id && id !== kontextFuer) {
        kontextFuer = id;
        hole('/kontext', token, kontextFuerDienst(firma));
      }
    }
    if (status && token) {
      const ergebnis = await uebernimmBericht(status, token);
      if (ergebnis && ergebnis.gespeichert) {
        berichtText = `Bericht gespeichert, siehe Startseite.${ergebnis.neueKarten ? ` ${ergebnis.neueKarten} neue Karte${ergebnis.neueKarten === 1 ? '' : 'n'} als Vorschlag gelernt.` : ''}`;
      } else if (ergebnis && ergebnis.fehler) {
        berichtText = `Bericht konnte nicht gespeichert werden: ${ergebnis.fehler}`;
      } else if (status.berichtStand !== 'fertig' && status.berichtStand !== 'keiner') {
        berichtText = berichtHinweis(status.berichtStand);
      }
    }
    const pruefEl = wurzel.querySelector('[data-live-check]');
    if (pruefEl) {
      const html = pruefHtml(status, Boolean(status));
      if (pruefEl.dataset.html !== html) { pruefEl.dataset.html = html; pruefEl.innerHTML = html; }
    }
    const berichtEl = wurzel.querySelector('[data-live-bericht]');
    if (berichtEl && berichtEl.textContent !== berichtText) berichtEl.textContent = berichtText;
    timer = setTimeout(takt, TAKT_MS);
  }

  const testKnopf = wurzel.querySelector('[data-live-test]');
  if (testKnopf) {
    testKnopf.addEventListener('click', async () => {
      const token = gespeichertesToken();
      if (!token) { testKnopf.textContent = 'Kürzel fehlt'; return; }
      testKnopf.disabled = true;
      const antwort = await hole('/test', token, {});
      testKnopf.textContent = antwort && antwort.ok ? 'Test läuft …' : (antwort ? 'Läuft schon' : 'Nicht erreichbar');
      setTimeout(() => { testKnopf.disabled = false; testKnopf.textContent = 'Test starten'; }, 12000);
    });
  }
  takt();
  return () => { aus = true; clearTimeout(timer); };
}
