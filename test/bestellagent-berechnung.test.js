import { test } from 'node:test';
import assert from 'node:assert/strict';
import { filtere, sortiere, kennzahlen, verlauf, linienPunkte, istOffen, datumKurz } from '../js/module/bestellagent/berechnung.js';
import { ladeAlles, setzeClient } from '../js/module/bestellagent/daten.js';

const A = [
  { kunde: 'Müller GmbH', betreff: 'Motor 2,2 kW', status: 'Vorschlag bereit', hinweis: false, eingang: '2026-12-01T08:00:00Z' },
  { kunde: 'Bauer', betreff: 'Typenschild', status: 'Rückfrage nötig', hinweis: false, eingang: '2026-12-02T08:00:00Z' },
  { kunde: 'Schmidt', betreff: 'ATEX', status: 'An Mitarbeiter übergeben', hinweis: true, eingang: '2026-12-03T08:00:00Z' },
  { kunde: 'Alt', betreff: 'x', status: 'Freigegeben', hinweis: false, eingang: null },
];

test('istOffen unterscheidet offene und erledigte Anfragen', () => {
  assert.equal(istOffen(A[0]), true);
  assert.equal(istOffen(A[3]), false);
});

test('filtere nach Filter und Suche', () => {
  assert.equal(filtere(A, 'offen').length, 3);
  assert.equal(filtere(A, 'rueckfrage').length, 1);
  assert.equal(filtere(A, 'hinweis').length, 1);
  assert.equal(filtere(A, 'erledigt').length, 1);
  assert.equal(filtere(A, 'alle', 'müller').length, 1);
  assert.equal(filtere(null, 'alle').length, 0);
});

test('sortiere: neueste zuerst, ohne Datum ans Ende', () => {
  assert.deepEqual(sortiere(A).map((a) => a.kunde), ['Schmidt', 'Bauer', 'Müller GmbH', 'Alt']);
});

test('kennzahlen zaehlt korrekt', () => {
  const z = kennzahlen(A);
  assert.equal(z.gesamt, 4);
  assert.equal(z.offen, 3);
  assert.equal(z.rueckfrage, 1);
  assert.equal(z.mitHinweis, 1);
  assert.equal(z.bereit, 1);
  assert.equal(z.erledigt, 1);
});

test('verlauf ist kumuliert in Eingangsreihenfolge', () => {
  assert.deepEqual(verlauf(A.slice(0, 3), istOffen), [1, 2, 3]);
});

test('linienPunkte: leer, ein Wert, mehrere Werte', () => {
  assert.equal(linienPunkte([]), '');
  assert.equal(linienPunkte([2]).split(' ').length, 1);
  assert.equal(linienPunkte([1, 2, 3]).split(' ').length, 3);
});

test('datumKurz faengt Unsinn ab', () => {
  assert.equal(datumKurz(null), '–');
  assert.equal(datumKurz('kaputt'), '–');
});

test('ladeAlles liest beide Tabellen und meldet Fehler', async () => {
  const baue = (fehler) => ({
    from: (tabelle) => {
      const q = { select: () => q, order: () => q, limit: () => q, eq: () => q,
        then: (res) => res({ data: fehler ? null : [{ t: tabelle }], error: fehler ? { message: 'kaputt' } : null }) };
      return q;
    },
  });
  setzeClient(baue(false));
  const d = await ladeAlles();
  assert.equal(d.anfragen[0].t, 'bestellagent_anfragen');
  assert.equal(d.meldungen[0].t, 'meldungen');
  setzeClient(baue(true));
  await assert.rejects(ladeAlles(), /kaputt/);
});
