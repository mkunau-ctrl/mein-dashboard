// Gespräch mit dem lokalen Assistenten (Marks PC): reine Logik ohne DOM und ohne Netz, getestet in test/akquise-dienst.test.js.
// Der Dienst automatisierung/gespraechs-assistent/assistent.py antwortet nur an 127.0.0.1. Es gibt keine Live-Ansicht mehr:
// Er nimmt mit, wertet nach dem Auflegen aus und liefert einen Recap (Zusammenfassung, Skript-Treue, Termin).
// Die Abschrift selbst verlässt den Dienst nie in Richtung Dashboard.

import { bereinigeBericht } from './bericht.js';

export const DIENST_ADRESSE = 'http://127.0.0.1:47831';
const KARTEN_ID = /^[A-Za-z0-9-]{1,24}$/;
const BERICHT_STAENDE = ['keiner', 'schreibt', 'fertig', 'zu_kurz', 'fehler'];
export const LEISE_DB = -55;

const LLM_TEXTE = {
  bereit: '',
  'nicht angemeldet': 'Die KI ist nicht angemeldet: einmal „claude /login“ im Terminal ausführen.',
  fehler: 'Die KI hat gerade nicht geantwortet.',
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
  const pegel = (w) => (Number.isFinite(w) ? Math.max(-120, Math.min(0, w)) : null);
  return {
    aktiv: d.aktiv === true,
    seit: Number.isFinite(d.seit) ? d.seit : null,
    woerter: Number.isInteger(d.woerter) && d.woerter >= 0 ? d.woerter : 0,
    llm: Object.hasOwn(LLM_TEXTE, d.llm) ? d.llm : 'bereit',
    kartenAnzahl: Number.isInteger(d.karten_anzahl) ? d.karten_anzahl : 0,
    kontextGesetzt: d.kontext_gesetzt === true,
    skriptGesetzt: d.skript_gesetzt === true,
    pegelDb: pegel(d.pegel_db),
    gegen: d.gegen === true,
    pegelGegenDb: pegel(d.pegel_gegen_db),
    berichtStand: BERICHT_STAENDE.includes(d.bericht_stand) ? d.bericht_stand : 'keiner',
    berichtNr: Number.isInteger(d.bericht_nr) ? d.bericht_nr : 0,
    bericht: bereinigeBericht(d.bericht),
  };
}

export function llmHinweis(llm) {
  return LLM_TEXTE[llm] || '';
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

// Marks Soll-Ablauf (Gesprächsskript) für den Vergleich im Recap: reiner Text ohne Markdown-Zierrat, gekürzt.
export function skriptFuerDienst(skript) {
  const t = typeof skript === 'string' ? skript : '';
  return { text: t.replace(/[*_`#>|]/g, '').replace(/\n{3,}/g, '\n\n').trim().slice(0, 9000) };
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
        // "aktiv" setzt, geht nur der Titel an den Dienst (für die Doppelt-Prüfung), nie der Text.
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

// Was der Aufnahme-Block im Gesprächsmodus zeigt. Gibt { art, titel, text } zurück:
// art: aus (Dienst nicht erreichbar / nicht eingerichtet), bereit, laeuft, schreibt, zu_kurz, fehler.
export function aufnahmeAnzeige(status, erreichbar, hatToken) {
  if (!hatToken) return { art: 'aus', titel: 'Aufnahme nicht eingerichtet', text: 'Einmal das Kürzel eintragen (Knopf „Aufnahme starten“), dann läuft alles von allein.' };
  if (!erreichbar || !status) return { art: 'aus', titel: 'Assistent nicht erreichbar', text: 'Er startet mit Windows. Sonst auf dem PC automatisierung\\gespraechs-assistent\\starten.ps1 ausführen.' };
  if (status.aktiv) {
    const leise = status.pegelDb !== null && status.pegelDb <= LEISE_DB && (!status.gegen || (status.pegelGegenDb !== null && status.pegelGegenDb <= LEISE_DB));
    const quelle = status.gegen ? 'Du und die Gegenseite werden getrennt aufgenommen.' : 'Nur dein Mikrofon: die Gegenseite hörst du nur, wenn du über den Laptop telefonierst.';
    return { art: 'laeuft', titel: 'Aufnahme läuft', text: `${leise ? 'Kaum Ton: Mikrofon prüfen (Windows-Lautstärke).' : quelle} Nach dem Auflegen kommt der Recap.` };
  }
  if (status.berichtStand === 'schreibt') return { art: 'schreibt', titel: 'Recap wird geschrieben …', text: 'Dauert etwa eine Minute. Du kannst schon weitermachen.' };
  if (status.berichtStand === 'zu_kurz') return { art: 'zu_kurz', titel: 'Zu kurz für einen Recap', text: 'Zu wenig gehört, nichts gespeichert.' };
  if (status.berichtStand === 'fehler') return { art: 'fehler', titel: 'Recap ging schief', text: llmHinweis(status.llm) || 'Die KI hat nicht geantwortet.' };
  return { art: 'bereit', titel: 'Aufnahme bereit', text: 'Startet mit dem Gesprächsmodus von allein.' };
}
