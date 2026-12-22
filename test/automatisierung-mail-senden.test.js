import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  base64url, ersetzeMeet, istZuAlt, kopfWert, mimeNachricht, kalenderEreignis, MAX_ALTER_MIN,
} from '../automatisierung/mail-senden-logik.js';

test('ersetzeMeet setzt den Link überall ein', () => {
  assert.equal(ersetzeMeet('A {meet} B {meet}', 'https://meet.google.com/x'), 'A https://meet.google.com/x B https://meet.google.com/x');
  assert.equal(ersetzeMeet('A {meet}', null), 'A {meet}');
});

test('istZuAlt: älter als das Limit wird nie gesendet', () => {
  const jetzt = Date.parse('2026-12-14T12:00:00Z');
  assert.equal(istZuAlt({ erstellt_am: '2026-12-14T11:45:00Z' }, jetzt), false);
  assert.equal(istZuAlt({ erstellt_am: new Date(jetzt - (MAX_ALTER_MIN + 1) * 60_000).toISOString() }, jetzt), true);
});

test('kopfWert entfernt Zeilenumbrüche (keine eingeschleusten Kopfzeilen)', () => {
  assert.equal(kopfWert('a@b.de\r\nBcc: x@y.de'), 'a@b.de Bcc: x@y.de');
});

test('mimeNachricht: UTF-8-Betreff, Base64-Text, Kopfzeilen', () => {
  const roh = mimeNachricht({ an: 'a@b.de', betreff: 'Gespräch', text: 'Grüße\nMark' });
  assert.match(roh, /^To: a@b\.de\r\n/);
  const betreff = /Subject: =\?UTF-8\?B\?(.+)\?=/.exec(roh)[1];
  assert.equal(Buffer.from(betreff, 'base64').toString('utf8'), 'Gespräch');
  const teile = roh.split('\r\n\r\n');
  assert.equal(Buffer.from(teile[1].replace(/\r\n/g, ''), 'base64').toString('utf8'), 'Grüße\r\nMark');
});

test('mimeNachricht: Blindkopie an die eigene Adresse, ungültige Kopie wird ignoriert', () => {
  const mit = mimeNachricht({ an: 'a@b.de', betreff: 'x', text: 'y', kopie: 'ich@beispiel.de' });
  assert.match(mit, /\r\nBcc: ich@beispiel\.de\r\n/);
  assert.doesNotMatch(mimeNachricht({ an: 'a@b.de', betreff: 'x', text: 'y' }), /Bcc:/);
  assert.doesNotMatch(mimeNachricht({ an: 'a@b.de', betreff: 'x', text: 'y', kopie: 'kein-email' }), /Bcc:/);
  assert.doesNotMatch(mimeNachricht({ an: 'a@b.de', betreff: 'x', text: 'y', kopie: 'a@b.de\r\nBcc: boese@x.de' }), /boese/);
});

test('base64url ohne +, / und =', () => {
  assert.equal(base64url(Buffer.from([0xfb, 0xff, 0xfe])), '-__-');
});

test('kalenderEreignis: 15 Minuten, Teilnehmer, Meet-Anfrage', () => {
  const e = kalenderEreignis({ betreff: 'Termin', termin_start: '2026-12-15T09:00:00.000Z', termin_dauer_min: 15, empfaenger: 'a@b.de' }, 'req-1');
  assert.equal(e.start.dateTime, '2026-12-15T09:00:00.000Z');
  assert.equal(e.end.dateTime, '2026-12-15T09:15:00.000Z');
  assert.deepEqual(e.attendees, [{ email: 'a@b.de' }]);
  assert.equal(e.conferenceData.createRequest.conferenceSolutionKey.type, 'hangoutsMeet');
  assert.equal(e.conferenceData.createRequest.requestId, 'req-1');
});
