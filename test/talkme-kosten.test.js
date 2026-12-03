import { test } from 'node:test';
import assert from 'node:assert/strict';
import { summen, formatiereKosten, vorZeit, ladeAb } from '../js/module/home/talkme-kosten-logik.js';

const jetzt = new Date(2026, 11, 3, 16, 30, 0); // 3. Dezember 2026, lokal
const z = (tag, std, art, cent) => ({ zeit: new Date(2026, 11, tag, std, 0, 0).toISOString(), art, cent });

test('summen: heute, 7 Tage, Monat und Aufschluesselung', () => {
  const s = summen([z(3, 10, 'erkennung', 0.2), z(3, 11, 'glaettung', 0.05), z(1, 9, 'prompt', 2.5), z(30 - 30 + 2, 8, 'erkennung', 1)], jetzt);
  assert.ok(Math.abs(s.heute - 0.25) < 1e-9);
  assert.equal(s.anzahlHeute, 2);
  assert.ok(Math.abs(s.woche - 3.75) < 1e-9);
  assert.ok(Math.abs(s.monat - 3.75) < 1e-9);
  assert.ok(Math.abs(s.proArtHeute.erkennung - 0.2) < 1e-9);
  assert.equal(s.letzte.art, 'glaettung');
});

test('summen: Vormonat zaehlt nicht zum Monat, aber zur Woche', () => {
  const s = summen([{ zeit: new Date(2026, 10, 30, 12).toISOString(), art: 'erkennung', cent: 4 }], jetzt);
  assert.equal(s.monat, 0);
  assert.equal(s.woche, 4);
});

test('summen: kaputte Zeilen werden ignoriert, leer ist null', () => {
  assert.equal(summen([{ zeit: 'x', art: 'erkennung', cent: 1 }, { zeit: jetzt.toISOString(), art: 'erkennung', cent: 'abc' }], jetzt).heute, 0);
  assert.equal(summen(null, jetzt).letzte, null);
});

test('formatiereKosten', () => {
  assert.equal(formatiereKosten(0.156), '0,16 ct');
  assert.equal(formatiereKosten(12.34), '12,3 ct');
  assert.equal(formatiereKosten(250), '2,50 €');
  assert.equal(formatiereKosten(0), '0,00 ct');
});

test('vorZeit', () => {
  assert.equal(vorZeit(new Date(jetzt.getTime() - 2000).toISOString(), jetzt), 'gerade eben');
  assert.equal(vorZeit(new Date(jetzt.getTime() - 30000).toISOString(), jetzt), 'vor 30 s');
  assert.equal(vorZeit(new Date(jetzt.getTime() - 7200000).toISOString(), jetzt), 'vor 2 h');
});

test('ladeAb: frueherer von Monatsanfang und vor 7 Tagen', () => {
  assert.ok(new Date(ladeAb(jetzt)) <= new Date(2026, 11, 1));
  assert.ok(new Date(ladeAb(new Date(2026, 11, 20))) <= new Date(2026, 11, 1));
});
