// Steuerkanzleien-Akquise: reine Logik ohne Supabase, damit sie testbar bleibt.
// Die Listen unten sind die Schlüssel der Datenbank (CHECK-Constraints in der Migration 2026-12-09-akquise-kanzleien.sql).

export const STATUS = [
  ['neu', 'Neu'],
  ['nicht_angerufen', 'Noch nicht angerufen'],
  ['empfang_erreicht', 'Empfang erreicht'],
  ['entscheider_erreicht', 'Entscheider erreicht'],
  ['rueckruf', 'Rückruf vereinbart'],
  ['qualifiziert', 'Qualifiziert'],
  ['termin', 'Termin vereinbart'],
  ['demo', 'Demo vorbereitet'],
  ['angebot', 'Angebot erstellt'],
  ['pilot', 'Pilotkunde'],
  ['kein_interesse', 'Kein Interesse'],
  ['nicht_kontaktieren', 'Nicht kontaktieren'],
];

export const TELEFON_PRUEFUNG = [
  ['offiziell', 'offiziell bestätigt'],
  ['verzeichnis', 'nur Verzeichnis'],
  ['widerspruechlich', 'widersprüchlich'],
  ['ungeprueft', 'ungeprüft'],
];

export const NAMEN_PRUEFUNG = [
  ['offiziell', 'offiziell bestätigt'],
  ['verzeichnis', 'nur Verzeichnis'],
  ['ungeprueft', 'ungeprüft'],
];

export const INTERESSE = [['hoch', 'Hoch'], ['mittel', 'Mittel'], ['niedrig', 'Niedrig']];

export const NAECHSTER_SCHRITT = [['anruf', 'Anruf'], ['demo', 'Demo'], ['rueckruf', 'Rückruf'], ['absage', 'Absage'], ['klaeren', 'Klären']];

export const ERGEBNIS = [
  ['nicht_erreicht', 'Nicht erreicht'],
  ['empfang', 'Am Empfang'],
  ['entscheider', 'Entscheider erreicht'],
  ['rueckruf', 'Rückruf vereinbart'],
  ['termin', 'Termin vereinbart'],
  ['kein_interesse', 'Kein Interesse'],
  ['nicht_kontaktieren', 'Nicht kontaktieren'],
];

// Welcher Status nach einem Anruf naheliegt (wird im Formular vorgeschlagen, nicht erzwungen).
const ERGEBNIS_STATUS = {
  nicht_erreicht: 'nicht_angerufen',
  empfang: 'empfang_erreicht',
  entscheider: 'entscheider_erreicht',
  rueckruf: 'rueckruf',
  termin: 'termin',
  kein_interesse: 'kein_interesse',
  nicht_kontaktieren: 'nicht_kontaktieren',
};

const beschriftung = (liste, schluessel) => {
  const eintrag = liste.find(([k]) => k === schluessel);
  return eintrag ? eintrag[1] : '';
};

export const statusText = (s) => beschriftung(STATUS, s);
export const telefonPruefungText = (p) => beschriftung(TELEFON_PRUEFUNG, p);
export const namenPruefungText = (p) => beschriftung(NAMEN_PRUEFUNG, p);
export const ergebnisText = (e) => beschriftung(ERGEBNIS, e);
export const ergebnisZuStatus = (e) => ERGEBNIS_STATUS[e] ?? null;

const norm = (s) => String(s ?? '').toLowerCase();
const ziffern = (s) => String(s ?? '').replace(/\D/g, '');

// Sortiert nach Nummer; Suche über Name, Ort, Ansprechpartner und Telefonnummer (ab 3 Ziffern).
export function filtere(kanzleien, { status = 'alle', suche = '' } = {}) {
  const q = norm(suche).trim();
  const qz = ziffern(suche);
  return [...kanzleien]
    .sort((a, b) => (a.nr ?? 999) - (b.nr ?? 999) || String(a.kanzlei).localeCompare(String(b.kanzlei), 'de'))
    .filter((k) => status === 'alle' || k.status === status)
    .filter((k) => {
      if (!q) return true;
      if ([k.kanzlei, k.ort, k.ansprechpartner].some((f) => norm(f).includes(q))) return true;
      return qz.length >= 3 && ziffern(k.telefon).includes(qz);
    });
}

export function zaehleStatus(kanzleien) {
  const zahl = Object.fromEntries(STATUS.map(([id]) => [id, 0]));
  for (const k of kanzleien) if (k.status in zahl) zahl[k.status] += 1;
  return zahl;
}

const textOderNull = (v) => {
  const t = typeof v === 'string' ? v.trim() : '';
  return t === '' ? null : t;
};

const inListe = (liste, wert) => liste.some(([k]) => k === wert);

// Prüft und säubert das Kanzlei-Formular. Wirft Fehler mit Klartext, damit das Formular ihn anzeigen kann.
export function bereinigeKanzlei(roh) {
  const k = {
    kanzlei: textOderNull(roh.kanzlei),
    ort: textOderNull(roh.ort),
    telefon: textOderNull(roh.telefon),
    ansprechpartner: textOderNull(roh.ansprechpartner),
    problem: textOderNull(roh.problem),
    software: textOderNull(roh.software),
    ki_erfahrung: textOderNull(roh.ki_erfahrung),
    zeitaufwand: textOderNull(roh.zeitaufwand),
    email: textOderNull(roh.email),
    hinweis: typeof roh.hinweis === 'string' ? roh.hinweis.trim() : '',
    notiz: typeof roh.notiz === 'string' ? roh.notiz.trim() : '',
    telefon_pruefung: roh.telefon_pruefung,
    namen_pruefung: roh.namen_pruefung,
    status: roh.status,
    interesse: textOderNull(roh.interesse),
    naechster_schritt: textOderNull(roh.naechster_schritt),
    wiedervorlage: textOderNull(roh.wiedervorlage),
    termin_am: textOderNull(roh.termin_am),
  };
  if (!k.kanzlei) throw new Error('Der Kanzleiname fehlt.');
  if (!inListe(TELEFON_PRUEFUNG, k.telefon_pruefung)) throw new Error('Unbekannter Prüfstand der Telefonnummer.');
  if (!inListe(NAMEN_PRUEFUNG, k.namen_pruefung)) throw new Error('Unbekannter Prüfstand des Ansprechpartners.');
  if (!inListe(STATUS, k.status)) throw new Error('Unbekannter Status.');
  if (k.interesse !== null && !inListe(INTERESSE, k.interesse)) throw new Error('Unbekanntes Interesse.');
  if (k.naechster_schritt !== null && !inListe(NAECHSTER_SCHRITT, k.naechster_schritt)) throw new Error('Unbekannter nächster Schritt.');
  if (k.wiedervorlage !== null && !/^\d{4}-\d{2}-\d{2}$/.test(k.wiedervorlage)) throw new Error('Wiedervorlage bitte als Datum wählen.');
  return k;
}

export function bereinigeKontakt(kanzleiId, roh) {
  if (!kanzleiId) throw new Error('Keine Kanzlei gewählt.');
  if (!inListe(ERGEBNIS, roh.ergebnis)) throw new Error('Bitte ein Gesprächsergebnis wählen.');
  return {
    kanzlei_id: kanzleiId,
    ergebnis: roh.ergebnis,
    mit_wem: textOderNull(roh.mit_wem),
    notiz: typeof roh.notiz === 'string' ? roh.notiz.trim() : '',
  };
}

// tel:-Link für Handy-Wahl: 05261 97660 -> tel:+4952197660
export function telLink(telefon) {
  const d = ziffern(telefon);
  if (!d) return null;
  const international = d.startsWith('0') ? `49${d.slice(1)}` : d;
  return `tel:+${international}`;
}
