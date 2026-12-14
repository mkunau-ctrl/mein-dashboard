// Recap nach einem Anruf: reine Logik (ohne DOM, ohne Netz), getestet in test/akquise-bericht.test.js.
// Der Assistent (automatisierung/gespraechs-assistent) schreibt den Recap nach dem Stopp und hält ihn im Arbeitsspeicher,
// bis das Dashboard ihn holt, in Supabase ablegt (akquise_berichte) und quittiert. Die Abschrift selbst wird nie gespeichert.
// Der Recap enthält Zusammenfassung, Ergebnis, Skript-Treue und einen vereinbarten Termin; der Termin wird automatisch eingetragen.
// Neue Kartenvorschläge aus dem Gespräch kommen als status "vorschlag", quelle "gelernt" in akquise_situationen.

import { berlinZuIso } from './zeit.js';

const GRUPPEN = ['VB', 'LT', 'WE', 'VZ', 'ST', 'EW', 'FR', 'ER', 'TE', 'RE', 'NA', 'RZ'];
const ERGEBNISSE = ['nicht_erreicht', 'mailbox', 'vorzimmer', 'rueckruf', 'gespraech', 'termin', 'kein_interesse',
  'gesperrt', 'unterlagen', 'spaeter', 'ungueltig'];
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const KARTEN_ID = /^[A-Za-z0-9-]{1,24}$/;
const DATUM = /^\d{4}-\d{2}-\d{2}$/;
const UHRZEIT = /^([01]\d|2[0-3]):[0-5]\d$/;

export const BERICHT_SPEICHER = 'akq-bericht-gespeichert';

function text(wert, max) {
  if (typeof wert !== 'string') return null;
  const t = wert.trim().slice(0, max);
  return t || null;
}

// Skript-Treue: Note 1 bis 5 und kurze Listen. null, wenn nichts Brauchbares drinsteht.
export function bereinigeSkript(w) {
  if (!w || typeof w !== 'object') return null;
  const note = Number.isInteger(w.note) && w.note >= 1 && w.note <= 5 ? w.note : null;
  const liste = (l, n) => (Array.isArray(l) ? l : []).slice(0, n).map((x) => text(x, 160)).filter(Boolean);
  const aus = { note, gehalten: liste(w.gehalten, 4), abgewichen: liste(w.abgewichen, 4), fehlte: liste(w.fehlte, 3) };
  return note || aus.gehalten.length || aus.abgewichen.length || aus.fehlte.length ? aus : null;
}

// Vereinbarter Termin: nur ein echtes Datum (JJJJ-MM-TT), Uhrzeit nur als HH:MM. Sonst null (kein Termin).
export function bereinigeTermin(t) {
  if (!t || typeof t !== 'object' || typeof t.datum !== 'string' || !DATUM.test(t.datum.trim())) return null;
  const datum = t.datum.trim();
  const d = new Date(`${datum}T12:00:00Z`);
  if (Number.isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== datum) return null;
  const zeit = typeof t.zeit === 'string' && UHRZEIT.test(t.zeit.trim()) ? t.zeit.trim() : null;
  return { datum, zeit, ort: text(t.ort, 120), eingetragen: t.eingetragen === true };
}

// Nimmt den Bericht aus dem Dienst und gibt eine sichere, gekürzte Form zurück (null bei Unsinn).
export function bereinigeBericht(b) {
  if (!b || typeof b !== 'object') return null;
  const zusammenfassung = text(b.zusammenfassung, 700);
  if (!zusammenfassung) return null;
  const liste = (w) => (Array.isArray(w) ? w : []);
  return {
    firma_id: typeof b.firma_id === 'string' && UUID.test(b.firma_id) ? b.firma_id.toLowerCase() : null,
    dauer_s: Number.isFinite(b.dauer_s) && b.dauer_s >= 0 ? Math.floor(b.dauer_s) : null,
    erzeugt: Number.isFinite(b.erzeugt) ? Math.floor(b.erzeugt) : Date.now(),
    zusammenfassung,
    ergebnis: ERGEBNISSE.includes(b.ergebnis) ? b.ergebnis : null,
    naechster_schritt: text(b.naechster_schritt, 200),
    gut: text(b.gut, 200),
    besser: text(b.besser, 200),
    skript: bereinigeSkript(b.skript),
    termin: bereinigeTermin(b.termin),
    einwaende: liste(b.einwaende).slice(0, 6)
      .map((e) => ({ erkannt: text(e && e.erkannt, 120), lief_gut: Boolean(e && e.lief_gut === true) }))
      .filter((e) => e.erkannt),
    karten_genutzt: liste(b.karten_genutzt).filter((i) => typeof i === 'string' && KARTEN_ID.test(i)).slice(0, 20),
    beispiele: liste(b.beispiele).slice(0, 4)
      .map((e) => ({ karte: e && typeof e.karte === 'string' && KARTEN_ID.test(e.karte) ? e.karte : null, satz: text(e && e.satz, 120) }))
      .filter((e) => e.karte && e.satz),
    neue_karten: liste(b.neue_karten).slice(0, 3)
      .map((k) => ({
        gruppe: GRUPPEN.includes(k && k.gruppe) ? k.gruppe : 'NA',
        titel: text(k && k.titel, 160),
        antwort: text(k && k.antwort, 300),
        folgefrage: text(k && k.folgefrage, 200),
        warum: text(k && k.warum, 240),
      }))
      .filter((k) => k.titel && k.antwort),
  };
}

const zwei = (n) => String(n).padStart(2, '0');

// Eine neu gelernte Karte als Zeile für akquise_situationen. Die ID ist aus dem Erzeugungszeitpunkt des Berichts
// abgeleitet, damit ein zweites Speichern denselben Bericht nicht doppelt anlegt.
export function karteAusNeu(neu, erzeugt, nr) {
  const d = new Date(erzeugt);
  const id = `LN-${String(d.getFullYear()).slice(2)}${zwei(d.getMonth() + 1)}${zwei(d.getDate())}-${zwei(d.getHours())}${zwei(d.getMinutes())}-${nr + 1}`;
  return {
    id, gruppe: neu.gruppe, nr: 900 + nr, titel: neu.titel, antwort: neu.antwort,
    folgefrage: neu.folgefrage, warum: neu.warum, quelle: 'gelernt', status: 'vorschlag',
  };
}

// Fügt die neuen Beispielsätze an die Beispiele einer Karte an: ohne Doppelte (Groß/Klein egal), höchstens 8, nichts wird gelöscht.
// Gibt die neue Liste zurück oder null, wenn sich nichts ändert.
export function mitBeispielen(vorhanden, neue) {
  const alt = (Array.isArray(vorhanden) ? vorhanden : []).filter((x) => typeof x === 'string');
  const schluessel = new Set(alt.map((x) => x.trim().toLowerCase()));
  const dazu = [];
  for (const n of neue) {
    const k = n.trim().toLowerCase();
    if (k && !schluessel.has(k)) { schluessel.add(k); dazu.push(n.trim()); }
  }
  if (!dazu.length) return null;
  return [...alt, ...dazu].slice(0, 8);
}

export function berichtZeile(b, neueKartenIds, terminEingetragen = false) {
  return {
    firma_id: b.firma_id, dauer_s: b.dauer_s, zusammenfassung: b.zusammenfassung, ergebnis: b.ergebnis,
    naechster_schritt: b.naechster_schritt, gut: b.gut, besser: b.besser, einwaende: b.einwaende,
    karten_genutzt: b.karten_genutzt, neue_karten: neueKartenIds,
    skript: b.skript, termin: b.termin ? { ...b.termin, eingetragen: terminEingetragen } : null,
  };
}

// Ergebnisse, die der Recap selbst eintragen darf. "Nicht mehr anrufen" und "Nummer falsch" setzen eine Firma dauerhaft
// aus der Liste und bleiben Marks Entscheidung.
const AUTO_ERGEBNISSE = new Set(['nicht_erreicht', 'mailbox', 'vorzimmer', 'gespraech', 'termin', 'kein_interesse', 'unterlagen', 'spaeter']);

// Die Eingabe für trageErgebnisEin (wie aus dem Formular), oder null, wenn der Recap nichts eintragen soll.
// Ein Termin braucht ein echtes Datum, sonst zählt das Gespräch nur als geführt; ein Rückruf ohne Datum ebenso.
export function eingabeAusBericht(b) {
  if (!b || !b.firma_id) return null;
  let ergebnis = b.termin ? 'termin' : b.ergebnis;
  if (ergebnis === 'termin' && !b.termin) ergebnis = 'gespraech';
  if (ergebnis === 'rueckruf') ergebnis = 'gespraech';
  if (!AUTO_ERGEBNISSE.has(ergebnis)) return null;
  const termin = ergebnis === 'termin' ? { datum: b.termin.datum, zeit: b.termin.zeit, ort: b.termin.ort || 'noch offen' } : null;
  return {
    ergebnis, mit_wem: '', notiz: `Automatisch aus dem Recap: ${b.zusammenfassung}`.slice(0, 600),
    naechster_schritt: b.naechster_schritt || '', empfang_name: '',
    wiedervorlage: termin ? termin.datum : '', rueckruf_um: termin && termin.zeit ? berlinZuIso(termin.datum, termin.zeit) : null,
    termin, interesse: null, dauer_s: b.dauer_s, einwaende: [], variante: null, phase_ende: null, kontakt_mail: '', durchwahl: '',
  };
}

// Kurzer Text für die Startseite: wie gut hat sich Mark ans Skript gehalten?
export function skriptNoteText(note) {
  return ({ 1: 'kaum am Skript', 2: 'wenig am Skript', 3: 'teilweise am Skript', 4: 'meist am Skript', 5: 'sehr nah am Skript' })[note] || '';
}

// Für die Startseite: der neueste Bericht zuerst.
export function neuesterBericht(berichte) {
  const liste = Array.isArray(berichte) ? berichte : [];
  return [...liste].sort((a, b) => String(b.erstellt_am).localeCompare(String(a.erstellt_am)))[0] || null;
}

export function dauerKurz(sekunden) {
  const s = Math.max(0, Math.floor(Number(sekunden) || 0));
  return s >= 60 ? `${Math.floor(s / 60)} min ${s % 60} s` : `${s} s`;
}

const BERICHT_HINWEISE = {
  schreibt: 'Recap wird geschrieben …',
  zu_kurz: 'Die Aufnahme war zu kurz für einen Recap.',
  fehler: 'Der Recap ging schief, die KI hat nicht geantwortet.',
};
export function berichtHinweis(stand) {
  return BERICHT_HINWEISE[stand] || '';
}
