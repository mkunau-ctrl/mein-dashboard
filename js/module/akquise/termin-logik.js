// Termin eintragen und Bestätigung vorbereiten. Reine Logik, getestet in test/akquise-formular-logik.test.js.
import { fuelleVorlage } from './logik.js';

export function datumLang(iso) {
  if (!iso) return '';
  return new Date(`${iso}T12:00:00Z`).toLocaleDateString('de-DE', {
    weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC',
  });
}

// Zeile für die Tabelle termine. Die Erinnerung kommt vom bestehenden Push-System.
export function terminZeile(firma, t) {
  return {
    titel: `Gespräch mit ${firma.firma}`,
    faellig_am: t.datum,
    uhrzeit: t.zeit,
    ort: t.ort,
    notiz: 'Akquise-Gespräch, 15 Minuten',
    quelle: 'manuell',
  };
}

// Vorlage `bestaetigung`: erste Zeile "Betreff: …" wird abgetrennt, der Rest ist der Text.
export function bestaetigung(vorlage, firma, t) {
  if (!vorlage) return { betreff: '', text: '' };
  const gefuellt = fuelleVorlage(vorlage, firma)
    .replace(/\{termin_datum\}/g, datumLang(t.datum))
    .replace(/\{termin_uhrzeit\}/g, t.zeit || '')
    .replace(/\{termin_ort\}/g, t.ort || '');
  const m = /^Betreff:[ \t]*(.*)\r?\n?/.exec(gefuellt);
  if (!m) return { betreff: '', text: gefuellt.trim() };
  return { betreff: m[1].trim(), text: gefuellt.slice(m[0].length).trim() };
}

export function mailtoLink(an, betreff, text) {
  return `mailto:${an || ''}?subject=${encodeURIComponent(betreff)}&body=${encodeURIComponent(text)}`;
}
