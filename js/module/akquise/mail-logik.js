// E-Mail an die Firma aus dem Gesprächsmodus: Vorlagen füllen, Auftrag bauen. Reine Logik, getestet in test/akquise-mail.test.js.
// Vorlagen stehen privat in akquise_texte (Schlüssel "mail_…"). Aufbau einer Vorlage:
//   Betreff: …
//   Termin: ja          (optional; dann Datum und Uhrzeit wählen und der Dienst erzeugt einen Google-Meet-Link)
//   <Leerzeile>
//   Text mit {anrede}, {firma}, {chef}, {termin_datum}, {termin_uhrzeit}, {meet}, {zusammenfassung}
import { fuelleVorlage } from './logik.js';
import { datumLang } from './termin-logik.js';
import { berlinZuIso } from './zeit.js';

export const MAIL_PRAEFIX = 'mail_';

export function istEmail(text) {
  return /^[^\s@<>(),;:"]+@[^\s@<>(),;:"]+\.[^\s@<>(),;:"]{2,}$/.test(String(text || '').trim());
}

// Sprache am Telefon wird oft falsch geschrieben ("klammeraffe", "punkt"): einfache Bereinigung beim Einfügen.
export function bereinigeEmail(text) {
  return String(text || '').trim().replace(/^mailto:/i, '').replace(/\s+/g, '').toLowerCase();
}

// Alle Vorlagen aus den Texten, sortiert nach Schlüssel.
export function mailVorlagen(texte) {
  return Object.entries(texte || {})
    .filter(([schluessel]) => schluessel.startsWith(MAIL_PRAEFIX))
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([schluessel, t]) => ({ id: schluessel, titel: t.titel || schluessel, mitTermin: /^Termin:[ \t]*ja\b/im.test(t.inhalt || ''), roh: t.inhalt || '' }));
}

// Standard für die Terminwahl: nächster Werktag 10:00 (deutsche Zeit), als { datum, zeit }.
export function standardTermin(heuteIso) {
  const d = new Date(`${heuteIso}T12:00:00Z`);
  do { d.setUTCDate(d.getUTCDate() + 1); } while ([0, 6].includes(d.getUTCDay()));
  return { datum: d.toISOString().slice(0, 10), zeit: '10:00' };
}

// Hat der Recap einen Termin erkannt (und liegt er nicht in der Vergangenheit), kommt die Terminvorlage mit Datum
// und Uhrzeit schon vorausgewählt. Ohne Uhrzeit im Gespräch: 10:00. Gibt null zurück, wenn nichts vorzubelegen ist.
export function vorbelegungAusBericht(bericht, vorlagen, heuteIso) {
  const t = bericht && bericht.termin;
  if (!t || typeof t.datum !== 'string' || t.datum < heuteIso) return null;
  const vorlage = (vorlagen || []).find((v) => v.mitTermin);
  if (!vorlage) return null;
  return { vorlageId: vorlage.id, termin: { datum: t.datum, zeit: t.zeit || '10:00' } };
}

// Füllt eine Vorlage. {meet} bleibt stehen: den Link erzeugt erst der Dienst beim Senden.
// Ohne Zusammenfassung verschwindet der Platzhalter samt seiner Zeile.
export function baueMail(vorlage, firma, { termin = null, zusammenfassung = '' } = {}) {
  const mitTermin = /^Termin:[ \t]*ja\b/im.test(vorlage || '');
  let text = fuelleVorlage(vorlage || '', firma)
    .replace(/\{termin_datum\}/g, termin ? datumLang(termin.datum) : '{termin_datum}')
    .replace(/\{termin_uhrzeit\}/g, termin ? termin.zeit : '{termin_uhrzeit}');
  const zf = String(zusammenfassung || '').trim();
  text = zf ? text.replace(/\{zusammenfassung\}/g, zf) : text.replace(/^.*\{zusammenfassung\}.*\r?\n?/gm, '');
  const betreffTreffer = /^Betreff:[ \t]*(.*)\r?\n?/m.exec(text);
  const betreff = betreffTreffer ? betreffTreffer[1].trim() : '';
  if (betreffTreffer) text = text.replace(betreffTreffer[0], '');
  text = text.replace(/^Termin:[ \t]*ja[ \t]*\r?\n?/im, '').replace(/^\s*\n/, '').trim();
  return { betreff, text, mitTermin };
}

// Platzhalter, die noch offen sind (außer {meet}, das der Dienst ersetzt): vor dem Senden anzeigen.
export function offeneStellen(text) {
  return [...new Set(String(text || '').match(/\{[^}\s]+\}/g) || [])].filter((p) => p !== '{meet}');
}

// Zeile für mail_auftraege. Wirft bei unbrauchbaren Angaben, damit nie etwas Halbfertiges rausgeht.
export function mailAuftragZeile(firma, vorlageId, mail, empfaenger, termin = null) {
  const an = bereinigeEmail(empfaenger);
  if (!istEmail(an)) throw new Error('Die E-Mail-Adresse sieht nicht richtig aus.');
  if (!mail.betreff) throw new Error('Die Vorlage hat keine Betreffzeile.');
  if (!mail.text) throw new Error('Die Vorlage ist leer.');
  const offen = offeneStellen(mail.text + ' ' + mail.betreff);
  if (offen.length) throw new Error(`In der Mail stehen noch offene Stellen: ${offen.join(', ')}`);
  let terminStart = null;
  if (mail.mitTermin) {
    terminStart = termin ? berlinZuIso(termin.datum, termin.zeit) : null;
    if (!terminStart) throw new Error('Bitte Datum und Uhrzeit für den Termin wählen.');
  }
  return {
    firma_id: firma.id,
    empfaenger: an,
    vorlage: vorlageId,
    betreff: mail.betreff,
    text: mail.text,
    termin_start: terminStart,
    termin_dauer_min: 15,
  };
}

export function statusZeile(a) {
  const uhr = (iso) => new Date(iso).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Berlin' });
  if (a.status === 'gesendet') return `Gesendet um ${uhr(a.gesendet_am)} an ${a.empfaenger}`;
  if (a.status === 'fehler') return `Fehler: ${a.fehler || 'unbekannt'}`;
  if (a.status === 'wird_gesendet') return 'Wird gesendet …';
  return 'Wartet auf den Versand-Dienst …';
}
