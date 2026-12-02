import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  berlinZuIso, zeitAusText, schnellzeiten, plusMonate, minutenBerlin, wochentagKurz,
} from '../js/module/akquise/zeit.js';

const HEUTE = '2026-12-01'; // ein Dienstag

test('berlinZuIso: deutsche Uhrzeit in Winter- und Sommerzeit', () => {
  assert.equal(berlinZuIso('2026-12-04', '16:00'), '2026-12-04T15:00:00.000Z');
  assert.equal(berlinZuIso('2026-07-10', '16:00'), '2026-07-10T14:00:00.000Z');
  assert.equal(berlinZuIso('2026-12-04', '08:05'), '2026-12-04T07:05:00.000Z');
  assert.equal(berlinZuIso('', '16:00'), null);
  assert.equal(berlinZuIso('2026-12-04', ''), null);
});

test('minutenBerlin und wochentagKurz', () => {
  assert.equal(minutenBerlin(new Date('2026-12-01T09:30:00Z')), 10 * 60 + 30);
  assert.equal(minutenBerlin(new Date('2026-07-01T09:30:00Z')), 11 * 60 + 30);
  assert.equal(wochentagKurz('2026-12-04'), 'Fr');
  assert.equal(wochentagKurz('2026-12-06'), 'So');
});

test('plusMonate: bleibt im Monat, auch am Monatsende', () => {
  assert.equal(plusMonate('2026-12-01', 6), '2027-06-01');
  assert.equal(plusMonate('2026-01-31', 1), '2026-02-28');
  assert.equal(plusMonate('2026-11-30', 3), '2027-02-28');
});

test('zeitAusText: die beiden Fehler vom 2026-12-02 (Freitag 16 Uhr, heute später)', () => {
  assert.deepEqual(zeitAusText('Chef ist erst am Freitag da. Freitag 16 Uhr anrufen', HEUTE), { datum: '2026-12-04', zeit: '16:00' });
  assert.deepEqual(zeitAusText('heute später', HEUTE), { datum: HEUTE, zeit: null });
});

test('zeitAusText: heute, morgen, übermorgen und Tageszeiten', () => {
  assert.deepEqual(zeitAusText('morgen früh', HEUTE), { datum: '2026-12-02', zeit: '08:00' });
  assert.deepEqual(zeitAusText('Übermorgen nachmittags', HEUTE), { datum: '2026-12-03', zeit: '15:00' });
  assert.deepEqual(zeitAusText('morgen vormittag', HEUTE), { datum: '2026-12-02', zeit: '10:00' });
  assert.deepEqual(zeitAusText('heute abend', HEUTE), { datum: HEUTE, zeit: '17:30' });
});

test('zeitAusText: Wochentag ist immer der nächste, nie heute', () => {
  assert.deepEqual(zeitAusText('Montag 9:30', HEUTE), { datum: '2026-12-07', zeit: '09:30' });
  assert.deepEqual(zeitAusText('Dienstag', HEUTE), { datum: '2026-12-08', zeit: null });
  assert.deepEqual(zeitAusText('am Mittwoch', HEUTE), { datum: '2026-12-02', zeit: null });
  assert.deepEqual(zeitAusText('Samstag', HEUTE), { datum: '2026-12-05', zeit: null });
});

test('zeitAusText: nur eine Uhrzeit, ohne Tag', () => {
  assert.deepEqual(zeitAusText('nach 17 Uhr', HEUTE), { datum: null, zeit: '17:00' });
  assert.deepEqual(zeitAusText('um 14.30 Uhr', HEUTE), { datum: null, zeit: '14:30' });
  assert.deepEqual(zeitAusText('gegen 9:05', HEUTE), { datum: null, zeit: '09:05' });
});

test('zeitAusText: in zwei Wochen, in 6 Monaten, nächste Woche', () => {
  assert.deepEqual(zeitAusText('in zwei Wochen', HEUTE), { datum: '2026-12-15', zeit: null });
  assert.deepEqual(zeitAusText('in 6 Monaten', HEUTE), { datum: '2027-06-01', zeit: null });
  assert.deepEqual(zeitAusText('in einem Monat', HEUTE), { datum: '2027-01-01', zeit: null });
  assert.deepEqual(zeitAusText('in drei Tagen', HEUTE), { datum: '2026-12-04', zeit: null });
  assert.deepEqual(zeitAusText('nächste Woche Dienstag', HEUTE), { datum: '2026-12-08', zeit: null });
  assert.deepEqual(zeitAusText('nächste Woche', HEUTE), { datum: '2026-12-07', zeit: null });
});

test('zeitAusText: Kalenderdatum mit und ohne Jahr', () => {
  assert.deepEqual(zeitAusText('ruft am 15.12. zurück', HEUTE), { datum: '2026-12-15', zeit: null });
  assert.deepEqual(zeitAusText('erst am 3.1. wieder da', HEUTE), { datum: '2027-01-03', zeit: null });
  assert.deepEqual(zeitAusText('15.12.2026 um 10 Uhr', HEUTE), { datum: '2026-12-15', zeit: '10:00' });
  assert.deepEqual(zeitAusText('15.12.26', HEUTE), { datum: '2026-12-15', zeit: null });
});

test('zeitAusText: der erste genannte Tag gewinnt, Unsinn bleibt leer', () => {
  assert.deepEqual(zeitAusText('heute später, sonst Freitag', HEUTE), { datum: HEUTE, zeit: null });
  assert.deepEqual(zeitAusText('Freitag oder heute', HEUTE), { datum: '2026-12-04', zeit: null });
  assert.deepEqual(zeitAusText('kein Termin genannt', HEUTE), { datum: null, zeit: null });
  assert.deepEqual(zeitAusText('', HEUTE), { datum: null, zeit: null });
  assert.deepEqual(zeitAusText(null, HEUTE), { datum: null, zeit: null });
  assert.deepEqual(zeitAusText('Die Zahl 12.12 ist keine Uhrzeit', HEUTE), { datum: null, zeit: null });
  assert.deepEqual(zeitAusText('25 Uhr', HEUTE), { datum: null, zeit: null });
});

test('schnellzeiten: heute 16:00, morgen 8:00, Freitag 16:00, in zwei Wochen, in sechs Monaten', () => {
  const z = schnellzeiten(HEUTE, 10 * 60);
  assert.deepEqual(z.map((x) => [x.id, x.label, x.datum, x.zeit]), [
    ['heute', 'Heute 16:00', '2026-12-01', '16:00'],
    ['morgen', 'Morgen 8:00', '2026-12-02', '08:00'],
    ['freitag', 'Fr 16:00', '2026-12-04', '16:00'],
    ['zwei_wochen', 'In 2 Wochen', '2026-12-15', null],
    ['sechs_monate', 'In 6 Monaten', '2027-06-01', null],
  ]);
});

test('schnellzeiten: heute rutscht auf den Abend und fällt danach weg', () => {
  assert.deepEqual(schnellzeiten(HEUTE, 16 * 60)[0], { id: 'heute', label: 'Heute 18:00', datum: HEUTE, zeit: '18:00' });
  assert.equal(schnellzeiten(HEUTE, 18 * 60).some((x) => x.id === 'heute'), false);
});

test('schnellzeiten: keine doppelten Tage, Wochenende wird übersprungen', () => {
  // Donnerstag: morgen ist schon Freitag, also kein zweiter Freitag-Knopf
  const donnerstag = schnellzeiten('2026-12-03', 10 * 60);
  assert.equal(donnerstag.some((x) => x.id === 'freitag'), false);
  assert.equal(donnerstag.find((x) => x.id === 'morgen').datum, '2026-12-04');
  // Freitag: morgen wäre Samstag, also Montag mit Wochentag im Namen
  const freitag = schnellzeiten('2026-12-04', 10 * 60);
  const morgen = freitag.find((x) => x.id === 'morgen');
  assert.equal(morgen.datum, '2026-12-07');
  assert.equal(morgen.label, 'Mo 8:00');
});
