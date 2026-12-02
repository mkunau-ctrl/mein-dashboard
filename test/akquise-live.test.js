import { test } from 'node:test';
import assert from 'node:assert/strict';
import { bereinigeStatus, liveZustand, kontextFuerDienst, minutenText, llmHinweis } from '../js/module/akquise/live-logik.js';

test('minutenText: mm:ss', () => {
  assert.equal(minutenText(75), '01:15');
  assert.equal(minutenText(-3), '00:00');
  assert.equal(minutenText('x'), '00:00');
});

test('bereinigeStatus: kuerzt, filtert leere Segmente, wirft Unsinn weg', () => {
  assert.equal(bereinigeStatus(null), null);
  assert.equal(bereinigeStatus('x'), null);
  const s = bereinigeStatus({
    aktiv: true, partial: ' hallo ', llm: 'denkt', vorschlag_nr: 3,
    segmente: [{ t: 4, text: 'Guten Tag' }, { t: 5, text: '   ' }, null],
    vorschlag: { sag: 'a'.repeat(500), frage: null, einwand: { erkannt: 'teuer', antwort: 'Kein Problem' }, unklar: true },
  });
  assert.equal(s.aktiv, true);
  assert.equal(s.partial, 'hallo');
  assert.equal(s.segmente.length, 1);
  assert.equal(s.vorschlag.sag.length, 300);
  assert.equal(s.vorschlag.einwand.antwort, 'Kein Problem');
  assert.equal(s.vorschlag.unklar, true);
  assert.equal(s.vorschlagNr, 3);
});

test('bereinigeStatus: unbekannter KI-Zustand wird bereit, Einwand ohne Antwort faellt weg', () => {
  const s = bereinigeStatus({ llm: '<script>', vorschlag: { sag: 'x', einwand: { erkannt: 'a', antwort: '' } } });
  assert.equal(s.llm, 'bereit');
  assert.equal(s.vorschlag.einwand, null);
});

test('liveZustand: offline, wartet, laeuft', () => {
  assert.equal(liveZustand(null, false), 'offline');
  assert.equal(liveZustand({ aktiv: false }, true), 'wartet');
  assert.equal(liveZustand({ aktiv: true }, true), 'laeuft');
});

test('llmHinweis: nur bekannte Zustaende, Login-Hinweis nennt claude /login', () => {
  assert.equal(llmHinweis('bereit'), '');
  assert.match(llmHinweis('nicht angemeldet'), /claude \/login/);
  assert.equal(llmHinweis('gibtsnicht'), '');
});

test('kontextFuerDienst: nur bekannte Felder, gekuerzt', () => {
  const k = kontextFuerDienst({ firma: 'A GmbH', telefon: '0123', problem: 'x'.repeat(900) });
  assert.deepEqual(Object.keys(k.firma).sort(), ['firma', 'problem']);
  assert.equal(k.firma.problem.length, 600);
});
