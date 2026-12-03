import { test } from 'node:test';
import assert from 'node:assert/strict';
import { berechneStatistik } from '../js/module/akquise/statistik-logik.js';

const JETZT = new Date('2026-12-03T12:00:00Z');
const firmen = [{ id: 'f1', branche: 'Handwerk' }, { id: 'f2', branche: 'Kanzlei' }];
const anruf = (felder) => ({ firma_id: 'f1', ergebnis: 'nicht_erreicht', mit_wem: null, einwaende: [], erstellt_am: '2026-12-03T09:30:00Z', ...felder });

test('leer: alles null, keine Division durch null', () => {
  const s = berechneStatistik([], [], JETZT);
  assert.equal(s.gesamt, 0);
  assert.equal(s.quoteChef, 0);
  assert.equal(s.quoteTermin, 0);
  assert.equal(s.dauerSchnittS, null);
  assert.equal(s.tage.length, 7);
});

test('Quoten, Termine und Durchschnitte', () => {
  const s = berechneStatistik([
    anruf({}),
    anruf({ ergebnis: 'mailbox' }),
    anruf({ ergebnis: 'gespraech', mit_wem: 'chef', dauer_s: 120, interesse: 4, variante: 'A' }),
    anruf({ ergebnis: 'termin', mit_wem: 'chef', dauer_s: 240, interesse: 5, variante: 'A', firma_id: 'f2' }),
  ], firmen, JETZT);
  assert.equal(s.gesamt, 4);
  assert.equal(s.erreicht, 2);
  assert.equal(s.quoteErreicht, 50);
  assert.equal(s.chef, 2);
  assert.equal(s.termine, 1);
  assert.equal(s.quoteTermin, 50);
  assert.equal(s.dauerSchnittS, 180);
  assert.equal(s.interesseSchnitt, 4.5);
  assert.deepEqual(s.varianten, [{ name: 'A', anrufe: 2, chef: 2, termine: 1 }]);
});

test('Branche, Einwände, Tage und Tageszeit', () => {
  const s = berechneStatistik([
    anruf({ einwaende: ['kein Bedarf', 'zu teuer'] }),
    anruf({ einwaende: ['kein Bedarf'], firma_id: 'f2', ergebnis: 'termin', mit_wem: 'chef' }),
    anruf({ erstellt_am: '2026-12-02T08:10:00Z', firma_id: 'unbekannt' }),
  ], firmen, JETZT);
  assert.deepEqual(s.einwaende[0], { name: 'kein Bedarf', n: 2 });
  assert.equal(s.nachBranche.find((b) => b.name === 'Kanzlei').termine, 1);
  assert.ok(s.nachBranche.some((b) => b.name === 'Ohne Branche'));
  assert.equal(s.heute, 2);
  assert.equal(s.woche, 3);
  assert.equal(s.tage[5].anrufe, 1);
  assert.deepEqual(s.nachStunde.map((h) => h.stunde), [9, 10]);
});
