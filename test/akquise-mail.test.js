import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  istEmail, bereinigeEmail, mailVorlagen, standardTermin, baueMail, offeneStellen, mailAuftragZeile, statusZeile, vorbelegungAusBericht,
} from '../js/module/akquise/mail-logik.js';

const firma = { id: 'f1', firma: 'Muster GmbH', anrede: 'Herr Muster', chef: 'Max Muster' };
const KURZ = 'Betreff: Kurz vorab, {firma}\n\nGuten Tag {anrede},\n\nwie besprochen.\n{zusammenfassung}\n\nMark';
const TERMIN = 'Betreff: Termin am {termin_datum}\nTermin: ja\n\nGuten Tag {anrede},\n\n{termin_datum}, {termin_uhrzeit} Uhr\nVideo: {meet}\n\nMark';

test('istEmail und bereinigeEmail', () => {
  assert.equal(istEmail('info@muster.de'), true);
  assert.equal(istEmail('info@muster'), false);
  assert.equal(istEmail('info muster@x.de'), false);
  assert.equal(istEmail(''), false);
  assert.equal(bereinigeEmail('  Info@Muster.DE '), 'info@muster.de');
  assert.equal(bereinigeEmail('mailto:a@b.de'), 'a@b.de');
});

test('mailVorlagen nimmt nur mail_-Texte und erkennt Termin: ja', () => {
  const v = mailVorlagen({
    skript: { titel: 'S', inhalt: 'x' }, mail_b: { titel: 'B', inhalt: TERMIN }, mail_a: { titel: 'A', inhalt: KURZ },
  });
  assert.deepEqual(v.map((x) => x.id), ['mail_a', 'mail_b']);
  assert.equal(v[0].mitTermin, false);
  assert.equal(v[1].mitTermin, true);
});

test('standardTermin ist der nächste Werktag um 10:00', () => {
  assert.deepEqual(standardTermin('2026-12-14'), { datum: '2026-12-15', zeit: '10:00' }); // Montag
  assert.deepEqual(standardTermin('2026-12-18'), { datum: '2026-12-21', zeit: '10:00' }); // Freitag
});

test('baueMail füllt Betreff, Anrede und lässt {meet} stehen', () => {
  const m = baueMail(TERMIN, firma, { termin: { datum: '2026-12-15', zeit: '10:00' } });
  assert.equal(m.mitTermin, true);
  assert.match(m.betreff, /^Termin am Dienstag, 15\. Dezember 2026$/);
  assert.match(m.text, /^Guten Tag Herr Muster,/);
  assert.match(m.text, /10:00 Uhr/);
  assert.match(m.text, /\{meet\}/);
  assert.doesNotMatch(m.text, /Termin: ja|Betreff:/);
});

test('Zusammenfassung: gefüllt oder Zeile weg', () => {
  assert.match(baueMail(KURZ, firma, { zusammenfassung: 'Sie suchen Entlastung am Telefon.' }).text, /Entlastung am Telefon/);
  const ohne = baueMail(KURZ, firma, {}).text;
  assert.doesNotMatch(ohne, /zusammenfassung/);
  assert.match(ohne, /wie besprochen\.\n\nMark/);
});

test('offeneStellen ignoriert {meet}', () => {
  assert.deepEqual(offeneStellen('Hallo {Name}, Link {meet}'), ['{Name}']);
});

test('mailAuftragZeile: Pflichtprüfungen', () => {
  const kurz = baueMail(KURZ, firma, {});
  const z = mailAuftragZeile(firma, 'mail_a', kurz, ' INFO@muster.de ');
  assert.equal(z.empfaenger, 'info@muster.de');
  assert.equal(z.termin_start, null);
  assert.throws(() => mailAuftragZeile(firma, 'mail_a', kurz, 'kaputt'), /E-Mail-Adresse/);
  assert.throws(() => mailAuftragZeile(firma, 'mail_a', { ...kurz, betreff: '' }, 'a@b.de'), /Betreff/);
  const offen = baueMail('Betreff: X\n\nHallo {Name}', firma, {});
  assert.throws(() => mailAuftragZeile(firma, 'm', offen, 'a@b.de'), /offene Stellen/);
});

test('mailAuftragZeile: Terminvorlage braucht Termin und liefert UTC', () => {
  const t = baueMail(TERMIN, firma, { termin: { datum: '2026-12-15', zeit: '10:00' } });
  assert.throws(() => mailAuftragZeile(firma, 'mail_b', t, 'a@b.de', null), /Datum und Uhrzeit/);
  const z = mailAuftragZeile(firma, 'mail_b', t, 'a@b.de', { datum: '2026-12-15', zeit: '10:00' });
  assert.equal(z.termin_start, '2026-12-15T09:00:00.000Z'); // Winterzeit: 10:00 Berlin = 09:00 UTC
});

test('statusZeile', () => {
  assert.match(statusZeile({ status: 'gesendet', gesendet_am: '2026-12-14T13:32:00Z', empfaenger: 'a@b.de' }), /Gesendet um 14:32 an a@b.de/);
  assert.match(statusZeile({ status: 'fehler', fehler: 'kaputt' }), /Fehler: kaputt/);
  assert.match(statusZeile({ status: 'bereit' }), /Wartet/);
});

test('vorbelegungAusBericht: Termin aus dem Recap wählt die Terminvorlage vor', () => {
  const vorlagen = [{ id: 'mail_a', mitTermin: false }, { id: 'mail_b', mitTermin: true }];
  assert.deepEqual(vorbelegungAusBericht({ termin: { datum: '2026-12-17', zeit: '14:30' } }, vorlagen, '2026-12-15'),
    { vorlageId: 'mail_b', termin: { datum: '2026-12-17', zeit: '14:30' } });
  assert.equal(vorbelegungAusBericht({ termin: { datum: '2026-12-17', zeit: null } }, vorlagen, '2026-12-15').termin.zeit, '10:00');
  assert.equal(vorbelegungAusBericht({ termin: { datum: '2026-12-10', zeit: '10:00' } }, vorlagen, '2026-12-15'), null); // Vergangenheit
  assert.equal(vorbelegungAusBericht({ termin: null }, vorlagen, '2026-12-15'), null);
  assert.equal(vorbelegungAusBericht(undefined, vorlagen, '2026-12-15'), null);
  assert.equal(vorbelegungAusBericht({ termin: { datum: '2026-12-17' } }, [{ id: 'mail_a', mitTermin: false }], '2026-12-15'), null);
});
