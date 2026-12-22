import test from 'node:test';
import assert from 'node:assert/strict';
import { sucheFirmen, nachBranche, istSteuerberater, gewaehltText } from '../js/module/akquise/logik.js';

const F = [
  { rang: 2, firma: 'Dach Muster GmbH', ort: 'Lemgo', chef: 'Max Muster', telefon: '05261 123456', branche: 'Dachdecker' },
  { rang: 1, firma: 'Beispiel & Partner', ort: 'Detmold', chef: 'Erika Beispiel', telefon: '05231 999999', branche: 'Steuerberatung' },
  { rang: 12, firma: 'Kanzlei Nord', ort: 'Lage', chef: '', telefon: '', branche: '' },
];

test('sucheFirmen: Name, Ort, mehrere Wörter, nach Rang sortiert', () => {
  assert.deepEqual(sucheFirmen(F, 'muster lemgo').map((f) => f.rang), [2]);
  assert.deepEqual(sucheFirmen(F, 'e').map((f) => f.rang), [1, 2, 12]);
  assert.deepEqual(sucheFirmen(F, 'xyz'), []);
  assert.deepEqual(sucheFirmen(F, '  '), []);
});

test('sucheFirmen: Zahl ist der Rang, lange Zahl die Telefonnummer', () => {
  assert.deepEqual(sucheFirmen(F, '#1').map((f) => f.rang), [1]);
  assert.deepEqual(sucheFirmen(F, '12').map((f) => f.rang), [12]);
  assert.deepEqual(sucheFirmen(F, '05261 123').map((f) => f.rang), [2]);
});

test('nachBranche: Steuerberater erkennt Branche oder Kanzlei im Namen', () => {
  assert.equal(istSteuerberater(F[0]), false);
  assert.deepEqual(nachBranche(F, 'steuer').map((f) => f.rang), [1, 12]);
  assert.equal(nachBranche(F, 'alle').length, 3);
});

test('gewaehltText: deutsche Zeit, leer bei nichts', () => {
  assert.equal(gewaehltText('2026-12-22T13:03:00Z'), 'Gewählt: 22.12., 14:03');
  assert.equal(gewaehltText(null), '');
  assert.equal(gewaehltText('quatsch'), '');
});
