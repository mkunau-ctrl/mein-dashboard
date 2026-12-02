import { test } from 'node:test';
import assert from 'node:assert/strict';
import { rekorderLink, dauerText, laeuftNoch, MAX_SEKUNDEN } from '../js/module/akquise/aufnahme.js';

test('rekorderLink: nur start und stopp, sonst Fehler', () => {
  assert.equal(rekorderLink('start'), 'gespraech-rekorder://start');
  assert.equal(rekorderLink('stopp'), 'gespraech-rekorder://stopp');
  assert.throws(() => rekorderLink('loeschen'));
  assert.throws(() => rekorderLink(''));
});

test('dauerText: Minuten:Sekunden, ab einer Stunde mit Stunden', () => {
  assert.equal(dauerText(0), '0:00');
  assert.equal(dauerText(9000), '0:09');
  assert.equal(dauerText(75000), '1:15');
  assert.equal(dauerText(3725000), '1:02:05');
  assert.equal(dauerText(-5), '0:00');
  assert.equal(dauerText(undefined), '0:00');
});

test('laeuftNoch: bis 90 Minuten ja, danach hat der Rekorder selbst gestoppt', () => {
  const start = 1_000_000;
  assert.equal(laeuftNoch(start, start + 1000), true);
  assert.equal(laeuftNoch(start, start + (MAX_SEKUNDEN - 1) * 1000), true);
  assert.equal(laeuftNoch(start, start + MAX_SEKUNDEN * 1000), false);
  assert.equal(laeuftNoch(NaN, start), false);
  assert.equal(laeuftNoch(start, start - 1), false);
});
