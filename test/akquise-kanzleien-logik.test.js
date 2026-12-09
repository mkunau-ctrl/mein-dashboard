import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  filtere, zaehleStatus, bereinigeKanzlei, bereinigeKontakt, telLink,
  ergebnisZuStatus, statusText, telefonPruefungText,
} from '../js/module/akquise/kanzleien/logik.js';

const basis = {
  kanzlei: 'Förster & Partner', ort: 'Bad Salzuflen', telefon: '05222 94123', telefon_pruefung: 'offiziell',
  ansprechpartner: 'Carsten Förster', namen_pruefung: 'offiziell', status: 'neu',
  interesse: '', naechster_schritt: '', wiedervorlage: '', termin_am: '', hinweis: '', notiz: '',
};

const liste = [
  { id: 'a', nr: 3, kanzlei: 'Anja Hammermüller', ort: 'Lemgo', ansprechpartner: 'Anja Hammermüller', telefon: '05261 93760', status: 'neu' },
  { id: 'b', nr: 1, kanzlei: 'Vogelsteller & Kaufmann', ort: 'Lemgo', ansprechpartner: '', telefon: '05261 97660', status: 'termin' },
  { id: 'c', nr: 19, kanzlei: 'Förster & Partner', ort: 'Bad Salzuflen', ansprechpartner: 'Carsten Förster', telefon: '05222 94123', status: 'neu' },
];

test('filtere sortiert nach Nummer', () => {
  assert.deepEqual(filtere(liste).map((k) => k.nr), [1, 3, 19]);
});

test('filtere nach Status', () => {
  assert.deepEqual(filtere(liste, { status: 'neu' }).map((k) => k.id), ['a', 'c']);
  assert.equal(filtere(liste, { status: 'kein_interesse' }).length, 0);
});

test('Suche nach Name, Ort und Ansprechpartner, ohne Groß-/Kleinschreibung', () => {
  assert.deepEqual(filtere(liste, { suche: 'lemgo' }).map((k) => k.id), ['b', 'a']);
  assert.deepEqual(filtere(liste, { suche: 'FÖRSTER' }).map((k) => k.id), ['c']);
});

test('Suche nach Telefonnummer funktioniert ab drei Ziffern, ignoriert Leerzeichen', () => {
  assert.deepEqual(filtere(liste, { suche: '05261 9' }).map((k) => k.id), ['b', 'a']);
  assert.deepEqual(filtere(liste, { suche: '05222' }).map((k) => k.id), ['c']);
  assert.equal(filtere(liste, { suche: '05' }).length, 0); // zwei Ziffern sind zu wenig für die Telefonsuche
});

test('zaehleStatus zählt alle Status, auch leere mit 0', () => {
  const z = zaehleStatus(liste);
  assert.equal(z.neu, 2);
  assert.equal(z.termin, 1);
  assert.equal(z.pilot, 0);
  assert.equal(Object.keys(z).length, 12);
});

test('bereinigeKanzlei macht leere Felder zu null und trimmt', () => {
  const k = bereinigeKanzlei({ ...basis, kanzlei: '  Förster & Partner  ', email: '   ', interesse: 'hoch' });
  assert.equal(k.kanzlei, 'Förster & Partner');
  assert.equal(k.email, null);
  assert.equal(k.interesse, 'hoch');
  assert.equal(k.wiedervorlage, null);
  assert.equal(k.hinweis, '');
});

test('bereinigeKanzlei lehnt fehlenden Namen und unbekannte Werte ab', () => {
  assert.throws(() => bereinigeKanzlei({ ...basis, kanzlei: '  ' }), /Kanzleiname fehlt/);
  assert.throws(() => bereinigeKanzlei({ ...basis, status: 'irgendwas' }), /Unbekannter Status/);
  assert.throws(() => bereinigeKanzlei({ ...basis, interesse: 'riesig' }), /Interesse/);
  assert.throws(() => bereinigeKanzlei({ ...basis, namen_pruefung: 'widerspruechlich' }), /Prüfstand des Ansprechpartners/);
  assert.throws(() => bereinigeKanzlei({ ...basis, wiedervorlage: '9.12.2026' }), /Wiedervorlage/);
});

test('bereinigeKontakt verlangt Kanzlei und gültiges Ergebnis', () => {
  const z = bereinigeKontakt('k1', { ergebnis: 'empfang', mit_wem: ' Frau Sprick ', notiz: ' zurückrufen ' });
  assert.deepEqual(z, { kanzlei_id: 'k1', ergebnis: 'empfang', mit_wem: 'Frau Sprick', notiz: 'zurückrufen' });
  assert.throws(() => bereinigeKontakt('', { ergebnis: 'empfang' }), /Keine Kanzlei/);
  assert.throws(() => bereinigeKontakt('k1', { ergebnis: 'vielleicht' }), /Gesprächsergebnis/);
});

test('ergebnisZuStatus schlägt passenden Status vor', () => {
  assert.equal(ergebnisZuStatus('entscheider'), 'entscheider_erreicht');
  assert.equal(ergebnisZuStatus('nicht_erreicht'), 'nicht_angerufen');
  assert.equal(ergebnisZuStatus('unbekannt'), null);
});

test('telLink macht eine internationale Nummer daraus', () => {
  assert.equal(telLink('05261 97660'), 'tel:+49526197660');
  assert.equal(telLink('05231 3080590'), 'tel:+4952313080590');
  assert.equal(telLink(''), null);
  assert.equal(telLink(null), null);
});

test('Beschriftungen', () => {
  assert.equal(statusText('termin'), 'Termin vereinbart');
  assert.equal(telefonPruefungText('widerspruechlich'), 'widersprüchlich');
  assert.equal(statusText('gibt-es-nicht'), '');
});
