import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  bereinigeBericht, karteAusNeu, berichtZeile, neuesterBericht, dauerKurz, berichtHinweis, mitBeispielen,
} from '../js/module/akquise/bericht.js';

const ID = '0f0f0f0f-0f0f-4f0f-8f0f-0f0f0f0f0f0f';

test('bereinigeBericht: wirft Unsinn und leere Zusammenfassung weg', () => {
  for (const roh of [null, undefined, 'x', 5, {}, { zusammenfassung: '   ' }]) assert.equal(bereinigeBericht(roh), null);
});

test('bereinigeBericht: kuerzt, filtert, korrigiert unbekannte Werte', () => {
  const b = bereinigeBericht({
    zusammenfassung: 'a'.repeat(900), ergebnis: 'quatsch', firma_id: 'x\'; drop', dauer_s: -4, erzeugt: 1700000000000,
    einwaende: [{ erkannt: 'haben wir schon', lief_gut: true }, { erkannt: '' }, null],
    karten_genutzt: ['EW-06', 'kaputt id!', 5],
    neue_karten: [{ gruppe: 'XX', titel: 'Neu', antwort: 'Sag das' }, { titel: 'ohne antwort' }, { gruppe: 'FR', titel: 't', antwort: 'a' }],
  });
  assert.equal(b.zusammenfassung.length, 700);
  assert.equal(b.ergebnis, null);
  assert.equal(b.firma_id, null);
  assert.equal(b.dauer_s, null);
  assert.deepEqual(b.einwaende, [{ erkannt: 'haben wir schon', lief_gut: true }]);
  assert.deepEqual(b.karten_genutzt, ['EW-06']);
  assert.deepEqual(b.neue_karten.map((k) => k.gruppe), ['NA', 'FR']);
});

test('bereinigeBericht: gueltige Firma-ID und bekanntes Ergebnis bleiben', () => {
  const b = bereinigeBericht({ zusammenfassung: 'ok', firma_id: ID.toUpperCase(), ergebnis: 'termin', dauer_s: 62.9 });
  assert.equal(b.firma_id, ID);
  assert.equal(b.ergebnis, 'termin');
  assert.equal(b.dauer_s, 62);
});

test('karteAusNeu: Vorschlag aus dem Gespraech, ID stabil aus dem Zeitpunkt', () => {
  const neu = { gruppe: 'EW', titel: 'T', antwort: 'A', folgefrage: null, warum: 'fehlte' };
  const t = new Date(2026, 11, 2, 18, 45).getTime();
  const k0 = karteAusNeu(neu, t, 0);
  const k1 = karteAusNeu(neu, t, 1);
  assert.equal(k0.id, 'LN-261202-1845-1');
  assert.notEqual(k0.id, k1.id);
  assert.equal(karteAusNeu(neu, t, 0).id, k0.id);
  assert.equal(k0.status, 'vorschlag');
  assert.equal(k0.quelle, 'gelernt');
  assert.equal(k0.nr, 900);
});

test('berichtZeile: nur Spalten der Tabelle akquise_berichte', () => {
  const b = bereinigeBericht({ zusammenfassung: 'ok', firma_id: ID, neue_karten: [{ titel: 't', antwort: 'a' }] });
  const z = berichtZeile(b, ['LN-1']);
  assert.deepEqual(Object.keys(z).sort(), ['besser', 'dauer_s', 'einwaende', 'ergebnis', 'firma_id', 'gut', 'karten_genutzt',
    'naechster_schritt', 'neue_karten', 'zusammenfassung']);
  assert.deepEqual(z.neue_karten, ['LN-1']);
});

test('neuesterBericht: nimmt den jüngsten, leere Liste gibt null', () => {
  assert.equal(neuesterBericht([]), null);
  assert.equal(neuesterBericht(null), null);
  const r = neuesterBericht([{ id: 1, erstellt_am: '2026-12-01T10:00:00Z' }, { id: 2, erstellt_am: '2026-12-02T10:00:00Z' }]);
  assert.equal(r.id, 2);
});

test('dauerKurz und berichtHinweis', () => {
  assert.equal(dauerKurz(45), '45 s');
  assert.equal(dauerKurz(125), '2 min 5 s');
  assert.match(berichtHinweis('schreibt'), /geschrieben/);
  assert.equal(berichtHinweis('keiner'), '');
});

test('bereinigeBericht: Beispielsaetze nur mit gueltiger Karten-ID und Text', () => {
  const b = bereinigeBericht({
    zusammenfassung: 'ok',
    beispiele: [{ karte: 'EW-06', satz: 'zu teuer' }, { karte: 'bad id!', satz: 'x' }, { karte: 'EW-02', satz: '' }, null],
  });
  assert.deepEqual(b.beispiele, [{ karte: 'EW-06', satz: 'zu teuer' }]);
});

test('mitBeispielen: haengt neue an, ohne Doppelte, hoechstens 8, nichts geloescht', () => {
  assert.deepEqual(mitBeispielen(['a'], ['b', 'B', 'a ']), ['a', 'b']);
  assert.equal(mitBeispielen(['a'], ['A']), null);
  assert.deepEqual(mitBeispielen(null, ['x']), ['x']);
  const voll = ['1', '2', '3', '4', '5', '6', '7', '8'];
  assert.equal(mitBeispielen(voll, ['9']).length, 8);
  assert.equal(mitBeispielen(voll, ['9'])[0], '1');
});
