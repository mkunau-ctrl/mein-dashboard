import { test } from 'node:test';
import assert from 'node:assert/strict';
import { rekorderLink, tokenGueltig, tokenAusHash, dauerText, laeuftNoch, MAX_SEKUNDEN } from '../js/module/akquise/aufnahme.js';

const TOKEN = '0123456789abcdef0123456789abcdef';

test('tokenGueltig: genau 32 Hex-Zeichen klein', () => {
  assert.equal(tokenGueltig(TOKEN), true);
  assert.equal(tokenGueltig(TOKEN.toUpperCase()), false);
  assert.equal(tokenGueltig(TOKEN.slice(1)), false);
  assert.equal(tokenGueltig(`${TOKEN}x`), false);
  assert.equal(tokenGueltig(null), false);
  assert.equal(tokenGueltig('../../x'), false);
});

test('rekorderLink: nur start und stopp, immer mit Kuerzel, sonst Fehler', () => {
  assert.equal(rekorderLink('start', TOKEN), `gespraech-rekorder://start?t=${TOKEN}`);
  assert.equal(rekorderLink('stopp', TOKEN), `gespraech-rekorder://stopp?t=${TOKEN}`);
  assert.throws(() => rekorderLink('loeschen', TOKEN));
  assert.throws(() => rekorderLink('start'));
  assert.throws(() => rekorderLink('start', 'kurz'));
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

test('tokenAusHash: Kuerzel aus dem Einrichtungs-Link, sonst null', () => {
  assert.equal(tokenAusHash(`#/akquise?rekorder=${TOKEN}`), TOKEN);
  assert.equal(tokenAusHash(`#/akquise?rekorder=${TOKEN.toUpperCase()}`), TOKEN);
  assert.equal(tokenAusHash('#/akquise'), null);
  assert.equal(tokenAusHash('#/akquise?rekorder=zuKurz'), null);
  assert.equal(tokenAusHash(`#/akquise?rekorder=${TOKEN}00`), null);
  assert.equal(tokenAusHash(undefined), null);
});
