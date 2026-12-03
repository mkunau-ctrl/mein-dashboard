// Rückruf-Seite: Wer ruft gerade an? Schnelle Suche über Firma, Ansprechpartner, Ort und Telefonnummer.
import { anrufListe } from './logik.js';

const ziffern = (t) => String(t || '').replace(/\D+/g, '');
const klein = (t) => String(t || '').toLowerCase();

// Ohne Eingabe: zuerst die, bei denen ein Rückruf erwartet wird (Status "rueckruf"), dann die heute fälligen.
// Mit Eingabe: Treffer in Firma, Chef, Ort, Branche oder (ab 3 Ziffern) Telefonnummer, ohne Leerzeichen/Vorwahl-Schreibweise.
export function rueckrufTreffer(firmen, eingabe, heute, max = 12) {
  const liste = Array.isArray(firmen) ? firmen : [];
  const text = klein(eingabe).trim();
  if (!text) {
    const rueck = liste.filter((f) => f.status === 'rueckruf');
    const rest = anrufListe(liste, heute).filter((f) => f.status !== 'rueckruf');
    return [...rueck, ...rest].slice(0, max);
  }
  const nummer = ziffern(text);
  const nummerSuche = nummer.length >= 3 && /^[\d\s+()/-]+$/.test(text);
  return liste.filter((f) => {
    if (nummerSuche) {
      const t = ziffern(f.telefon).replace(/^(0049|49)/, '0');
      const n = nummer.replace(/^(0049|49)/, '0');
      return t.includes(n);
    }
    return [f.firma, f.chef, f.ort, f.branche, f.empfang_name].some((x) => klein(x).includes(text));
  }).slice(0, max);
}
