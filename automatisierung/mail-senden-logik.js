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

export const VERTRAGS_VORLAGE = 'vertrag_unterschrieben';

export function istVertragsMail(auftrag) {
  return auftrag.vorlage === VERTRAGS_VORLAGE;
}

// Die Meldung über einen unterschriebenen Vertrag ist für Mark selbst: eigene Adresse aus .env hat Vorrang.
export function mailEmpfaenger(auftrag, eigene) {
  return istVertragsMail(auftrag) && eigene && istEmail(eigene) ? eigene : auftrag.empfaenger;
}

const base64Zeilen = (daten) => Buffer.from(daten).toString('base64').replace(/(.{76})/g, '$1\r\n');

export function mimeNachricht({ an, betreff, text, kopie, anhang }) {
  const betreffCodiert = `=?UTF-8?B?${Buffer.from(kopfWert(betreff), 'utf8').toString('base64')}?=`;
  const koerper = base64Zeilen(Buffer.from(String(text).replace(/\r?\n/g, '\r\n'), 'utf8'));
  const textKopf = ['Content-Type: text/plain; charset=UTF-8', 'Content-Transfer-Encoding: base64'];
  const bcc = kopie && istEmail(kopie) && kopie.toLowerCase() !== kopfWert(an).toLowerCase();
  const kopf = [
    `To: ${kopfWert(an)}`,
    ...(bcc ? [`Bcc: ${kopfWert(kopie)}`] : []),
    `Subject: ${betreffCodiert}`,
    'MIME-Version: 1.0',
  ];
  if (!anhang) return [...kopf, ...textKopf, '', koerper].join('\r\n');
  const grenze = 'teil_md_anhang_8f3a1c';
  const dateiName = kopfWert(anhang.name).replace(/"/g, '');
  return [
    ...kopf,
    `Content-Type: multipart/mixed; boundary="${grenze}"`,
    '',
    `--${grenze}`, ...textKopf, '', koerper,
    `--${grenze}`,
    `Content-Type: ${anhang.typ}; name="${dateiName}"`,
    `Content-Disposition: attachment; filename="${dateiName}"`,
    'Content-Transfer-Encoding: base64',
    '',
    base64Zeilen(anhang.daten),
    `--${grenze}--`,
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
