// Live-Assistent im Gesprächsmodus: reine Logik (ohne DOM, ohne Netz), getestet in test/akquise-live.test.js.
// Der Dienst automatisierung/gespraechs-assistent/assistent.py läuft auf Marks PC und antwortet nur an 127.0.0.1.

export const LIVE_ADRESSE = 'http://127.0.0.1:47831';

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
    } : null,
    vorschlagNr: Number.isInteger(d.vorschlag_nr) ? d.vorschlag_nr : 0,
    llm: Object.hasOwn(LLM_TEXTE, d.llm) ? d.llm : 'bereit',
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
  for (const k of ['firma', 'ort', 'branche', 'chef', 'problem', 'loesung', 'vorsicht']) if (nimm(k)) aus[k] = nimm(k);
  return { firma: aus };
}
