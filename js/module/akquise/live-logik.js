// Live-Assistent im Gesprächsmodus: reine Logik (ohne DOM, ohne Netz), getestet in test/akquise-live.test.js.
// Der Dienst automatisierung/gespraechs-assistent/assistent.py läuft auf Marks PC und antwortet nur an 127.0.0.1.

import { bereinigeBericht } from './bericht.js';

export const LIVE_ADRESSE = 'http://127.0.0.1:47831';
const KARTEN_ID = /^[A-Za-z0-9-]{1,24}$/;
const BERICHT_STAENDE = ['keiner', 'schreibt', 'fertig', 'zu_kurz', 'fehler'];

const LLM_TEXTE = {
  bereit: '',
  denkt: 'KI denkt …',
  'nicht angemeldet': 'KI ist nicht angemeldet: einmal „claude /login“ im Terminal ausführen.',
  fehler: 'KI hat gerade nicht geantwortet, versucht es gleich nochmal.',
};

function text(wert, max) {
  return typeof wert === 'string' ? wert.trim().slice(0, max) : '';
}

export function minutenText(sekunden) {
  const s = Math.max(0, Math.floor(Number(sekunden) || 0));
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}

// Nimmt die Antwort des Dienstes und gibt eine sichere, gekürzte Form zurück (null bei Unsinn).
export function bereinigeStatus(d) {
  if (!d || typeof d !== 'object') return null;
  const v = d.vorschlag && typeof d.vorschlag === 'object' ? d.vorschlag : null;
  const einwand = v && v.einwand && typeof v.einwand === 'object' && text(v.einwand.antwort, 300)
    ? { erkannt: text(v.einwand.erkannt, 120), antwort: text(v.einwand.antwort, 300) } : null;
  return {
    aktiv: d.aktiv === true,
    partial: text(d.partial, 400),
    segmente: (Array.isArray(d.segmente) ? d.segmente : []).slice(-80)
      .map((s) => ({ t: Math.max(0, Math.floor(Number(s && s.t) || 0)), text: text(s && s.text, 600) }))
      .filter((s) => s.text),
    vorschlag: v ? {
      hinweis: text(v.hinweis, 120), sag: text(v.sag, 300), frage: text(v.frage, 200), einwand, unklar: v.unklar === true,
      karte: typeof v.karte === 'string' && KARTEN_ID.test(v.karte) ? v.karte : null,
    } : null,
    vorschlagNr: Number.isInteger(d.vorschlag_nr) ? d.vorschlag_nr : 0,
    llm: Object.hasOwn(LLM_TEXTE, d.llm) ? d.llm : 'bereit',
    kartenAnzahl: Number.isInteger(d.karten_anzahl) ? d.karten_anzahl : 0,
    berichtStand: BERICHT_STAENDE.includes(d.bericht_stand) ? d.bericht_stand : 'keiner',
    berichtNr: Number.isInteger(d.bericht_nr) ? d.bericht_nr : 0,
    bericht: bereinigeBericht(d.bericht),
  };
}

export function llmHinweis(llm) {
  return LLM_TEXTE[llm] || '';
}

// Welcher Zustand wird gezeigt? offline = Dienst nicht erreichbar, wartet = läuft, aber keine Aufnahme, laeuft = Mitschrift.
export function liveZustand(status, erreichbar) {
  if (!erreichbar || !status) return 'offline';
  return status.aktiv ? 'laeuft' : 'wartet';
}

export function kontextFuerDienst(firma) {
  const f = firma || {};
  const nimm = (k) => text(f[k], 600);
  const aus = {};
  for (const k of ['firma', 'ort', 'branche', 'chef', 'anrede', 'anlass', 'problem', 'loesung', 'vorsicht']) if (nimm(k)) aus[k] = nimm(k);
  const antwort = { firma: aus };
  if (typeof f.id === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(f.id)) antwort.firma_id = f.id;
  return antwort;
}

// Die Wissensdatenbank (Karten) für den Dienst: nur Felder, die die KI braucht, gekürzt. Das Archiv bleibt draußen.
export function kartenFuerDienst(karten) {
  const liste = (w, n, l) => (Array.isArray(w) ? w : []).slice(0, n).map((x) => text(x, l)).filter(Boolean);
  return {
    karten: (Array.isArray(karten) ? karten : [])
      .filter((k) => k && typeof k.id === 'string' && KARTEN_ID.test(k.id) && k.status !== 'archiv')
      .slice(0, 400)
      .map((k) => {
        const status = k.status === 'aktiv' ? 'aktiv' : 'vorschlag';
        const quelle = k.quelle === 'gelernt' ? 'gelernt' : null;
        // Vom Gespräch gelernte Karten enthalten Text, der ursprünglich von der Gegenseite stammt. Bis Mark sie auf
        // "aktiv" setzt, geht nur der Titel an den Dienst (für die Doppelt-Prüfung), nie der Text für die Live-Vorschläge.
        if (quelle && status !== 'aktiv') return { id: k.id, gruppe: text(k.gruppe, 4), status, quelle, titel: text(k.titel, 160) };
        return {
          id: k.id, gruppe: text(k.gruppe, 4), status, quelle,
          titel: text(k.titel, 160), kurz: text(k.kurz, 200), bedeutung: text(k.bedeutung, 200),
          antwort: text(k.antwort, 260), folgefrage: text(k.folgefrage, 160), nicht_sagen: text(k.nicht_sagen, 160),
          trigger_woerter: liste(k.trigger_woerter, 8, 40), trigger_beispiele: liste(k.trigger_beispiele, 4, 120),
        };
      }),
  };
}
