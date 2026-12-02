// Ergebnis-Formular v2: Rohwerte aus dem Formular → saubere Eingabe, Prüfung, Datenbankzeile.
// Reine Logik, getestet in test/akquise-formular-logik.test.js.
import { berlinZuIso } from './zeit.js';

const text = (v) => String(v ?? '').trim();
const zahl = (v) => {
  if (v === '' || v === null || v === undefined) return null;
  const n = Math.round(Number(v));
  return Number.isFinite(n) ? n : null;
};

export function baueEingabe(w) {
  const ergebnis = text(w.ergebnis);
  const istTermin = ergebnis === 'termin';
  const termin = istTermin ? { datum: text(w.termin_datum), zeit: text(w.termin_uhrzeit), ort: text(w.termin_ort) } : null;
  const wiedervorlage = istTermin ? termin.datum : text(w.wiedervorlage);
  const uhr = istTermin ? termin.zeit : text(w.uhrzeit);
  return {
    ergebnis,
    mit_wem: text(w.mit_wem),
    notiz: text(w.notiz),
    naechster_schritt: text(w.naechster_schritt),
    empfang_name: text(w.empfang_name),
    wiedervorlage,
    rueckruf_um: wiedervorlage && uhr ? berlinZuIso(wiedervorlage, uhr) : null,
    termin,
    interesse: zahl(w.interesse),
    dauer_s: zahl(w.dauer_s),
    einwaende: [...new Set((w.einwaende || []).map(text).filter(Boolean))],
    variante: text(w.variante) || null,
    phase_ende: text(w.phase_ende) || null,
    kontakt_mail: text(w.kontakt_mail),
    durchwahl: text(w.durchwahl),
  };
}

const MIT_DATUM = new Set(['rueckruf', 'unterlagen', 'spaeter']);

export function pruefeEingabe(e) {
  if (!e.ergebnis) return ['Bitte ein Ergebnis wählen.'];
  const fehler = [];
  if (MIT_DATUM.has(e.ergebnis) && !e.wiedervorlage) fehler.push('Bitte ein Datum für die Wiedervorlage wählen.');
  if (e.ergebnis === 'termin' && !(e.termin?.datum && e.termin?.zeit && e.termin?.ort)) {
    fehler.push('Bitte Datum, Uhrzeit und Ort des Termins eintragen.');
  }
  if (e.kontakt_mail && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e.kontakt_mail)) fehler.push('Die Mailadresse sieht nicht richtig aus.');
  return fehler;
}

// Zeile für akquise_anrufe (leere Werte als null).
export function anrufZeile(firma, e) {
  return {
    firma_id: firma.id,
    ergebnis: e.ergebnis,
    mit_wem: e.mit_wem || null,
    notiz: e.notiz,
    naechster_schritt: e.naechster_schritt || null,
    wiedervorlage: e.wiedervorlage || null,
    einwaende: e.einwaende,
    phase_ende: e.phase_ende,
    variante: e.variante,
    dauer_s: e.dauer_s,
    interesse: e.interesse,
    rueckruf_um: e.rueckruf_um,
    kontakt_mail: e.kontakt_mail || null,
  };
}
