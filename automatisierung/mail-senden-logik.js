// Reine Logik des Versand-Dienstes (mail-senden.mjs): Meet-Link einsetzen, Mail und Kalendereintrag bauen. Getestet in test/automatisierung-mail-senden.test.js.

import { istEmail } from '../js/module/akquise/mail-logik.js';

export const MAX_ALTER_MIN = 30; // ältere Aufträge werden nie mehr gesendet (z. B. nach längerem Ausfall des Dienstes)

export function base64url(buffer) {
  return Buffer.from(buffer).toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export function ersetzeMeet(text, link) {
  return String(text).replace(/\{meet\}/g, link || '{meet}');
}

export function istZuAlt(auftrag, jetzt = Date.now()) {
  return jetzt - new Date(auftrag.erstellt_am).getTime() > MAX_ALTER_MIN * 60_000;
}

// Kopfzeilen dürfen kein Zeilenende enthalten (sonst könnte jemand weitere Kopfzeilen einschleusen).
export function kopfWert(text) {
  return String(text).replace(/[\r\n]+/g, ' ').trim();
}

export function mimeNachricht({ an, betreff, text, kopie }) {
  const betreffCodiert = `=?UTF-8?B?${Buffer.from(kopfWert(betreff), 'utf8').toString('base64')}?=`;
  const koerper = Buffer.from(String(text).replace(/\r?\n/g, '\r\n'), 'utf8').toString('base64').replace(/(.{76})/g, '$1\r\n');
  return [
    `To: ${kopfWert(an)}`,
    ...(kopie && istEmail(kopie) ? [`Bcc: ${kopfWert(kopie)}`] : []),
    `Subject: ${betreffCodiert}`,
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=UTF-8',
    'Content-Transfer-Encoding: base64',
    '',
    koerper,
  ].join('\r\n');
}

export function kalenderEreignis(auftrag, requestId) {
  const start = new Date(auftrag.termin_start);
  const ende = new Date(start.getTime() + (auftrag.termin_dauer_min || 15) * 60_000);
  return {
    summary: kopfWert(auftrag.betreff),
    description: 'Akquise-Gespräch (automatisch angelegt)',
    start: { dateTime: start.toISOString(), timeZone: 'Europe/Berlin' },
    end: { dateTime: ende.toISOString(), timeZone: 'Europe/Berlin' },
    attendees: [{ email: auftrag.empfaenger }],
    conferenceData: { createRequest: { requestId, conferenceSolutionKey: { type: 'hangoutsMeet' } } },
  };
}
