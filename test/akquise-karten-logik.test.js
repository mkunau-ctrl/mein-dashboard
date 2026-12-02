import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  GRUPPEN, PHASEN, WEICHE, normalisiere, sortiereKarten, aktiveKarten, filtereKarten, kartePerId, kartePerTaste,
  schnellwahl, sucheKarten, kartenVorschlag, weicheAusTaste, tasteAusEvent, statusZaehlung, naechstePhase,
} from '../js/module/akquise/karten-logik.js';

const K = (id, extra = {}) => ({
  id, gruppe: id.slice(0, 2), nr: Number(id.slice(3)), titel: `Titel ${id}`, kurz: '', status: 'aktiv',
  trigger_woerter: [], trigger_beispiele: [], taste: null, phase: null, ergebnis_code: null, mit_wem_code: null, ...extra,
});

const KARTEN = [
  K('EW-02', { taste: '8', titel: 'Bei uns läuft alles', trigger_woerter: ['läuft alles', 'zufrieden'], trigger_beispiele: ['Bei uns läuft alles.'] }),
  K('WE-02', { taste: '1', phase: 'wer', titel: 'Empfang', ergebnis_code: 'vorzimmer', mit_wem_code: 'vorzimmer' }),
  K('WE-01', { phase: 'wer', titel: 'Chef selbst' }),
  K('VZ-06', { taste: '2', titel: 'Bitte schriftlich', trigger_woerter: ['schriftlich', 'per post'], status: 'vorschlag' }),
  K('EW-10', { titel: 'Alter Einwand', status: 'archiv' }),
  K('EW-03', { taste: '9', titel: 'Kein Bedarf', trigger_woerter: ['kein bedarf'] }),
];

test('Gruppen und Phasen: Reihenfolge und Beschriftung', () => {
  assert.deepEqual(GRUPPEN.map((g) => g.id), ['VB', 'LT', 'WE', 'VZ', 'ST', 'EW', 'FR', 'ER', 'TE', 'RE', 'NA', 'RZ']);
  assert.deepEqual(PHASEN.map((p) => p.id), ['wer', 'start', 'problem', 'erzaehlen', 'termin', 'ende']);
});

test('normalisiere: klein, ohne Umlaute und Satzzeichen', () => {
  assert.equal(normalisiere('  Bei uns LÄUFT alles! '), 'bei uns laeuft alles');
  assert.equal(normalisiere('Größe, Straße'), 'groesse strasse');
  assert.equal(normalisiere(null), '');
});

test('sortiereKarten: nach Gruppe, dann Nummer', () => {
  assert.deepEqual(sortiereKarten(KARTEN).map((k) => k.id), ['WE-01', 'WE-02', 'VZ-06', 'EW-02', 'EW-03', 'EW-10']);
});

test('aktiveKarten: Archiv fällt weg, Vorschläge bleiben sichtbar', () => {
  assert.deepEqual(aktiveKarten(KARTEN).map((k) => k.id).sort(), ['EW-02', 'EW-03', 'VZ-06', 'WE-01', 'WE-02']);
});

test('filtereKarten: Gruppe und Status', () => {
  assert.deepEqual(filtereKarten(KARTEN, { gruppe: 'EW' }).map((k) => k.id), ['EW-02', 'EW-03']);
  assert.deepEqual(filtereKarten(KARTEN, { status: 'vorschlag' }).map((k) => k.id), ['VZ-06']);
  assert.deepEqual(filtereKarten(KARTEN, { status: 'aktiv', gruppe: 'WE' }).map((k) => k.id), ['WE-01', 'WE-02']);
  assert.equal(filtereKarten(KARTEN, {}).length, 5);
});

test('kartePerId und kartePerTaste', () => {
  assert.equal(kartePerId(KARTEN, 'VZ-06').titel, 'Bitte schriftlich');
  assert.equal(kartePerId(KARTEN, 'ZZ-99'), null);
  assert.equal(kartePerTaste(KARTEN, '8').id, 'EW-02');
  assert.equal(kartePerTaste(KARTEN, '5'), null);
});

test('schnellwahl: Karten mit Taste in Tastenreihenfolge', () => {
  assert.deepEqual(schnellwahl(KARTEN).map((k) => [k.taste, k.id]), [['1', 'WE-02'], ['2', 'VZ-06'], ['8', 'EW-02'], ['9', 'EW-03']]);
});

test('sucheKarten: findet über Trigger-Wörter, Titel und ID, tolerant bei Umlauten', () => {
  assert.equal(sucheKarten(KARTEN, 'laeuft alles')[0].id, 'EW-02');
  assert.equal(sucheKarten(KARTEN, 'LÄUFT')[0].id, 'EW-02');
  assert.equal(sucheKarten(KARTEN, 'per post')[0].id, 'VZ-06');
  assert.equal(sucheKarten(KARTEN, 'ew-03')[0].id, 'EW-03');
  assert.equal(sucheKarten(KARTEN, 'bedarf')[0].id, 'EW-03');
  assert.deepEqual(sucheKarten(KARTEN, 'xyzxyz'), []);
  assert.deepEqual(sucheKarten(KARTEN, '   '), []);
});

test('sucheKarten: Trigger-Wort schlägt Titel, archivierte Karten kommen nicht vor', () => {
  const karten = [K('EW-05', { titel: 'Schriftlich schicken' }), K('EW-06', { trigger_woerter: ['schriftlich'] }), K('EW-07', { trigger_woerter: ['schriftlich'], status: 'archiv' })];
  assert.deepEqual(sucheKarten(karten, 'schriftlich').map((k) => k.id), ['EW-06', 'EW-05']);
});

test('kartenVorschlag: Ergebnis und Mit-wem nur wenn die Karte eines nennt', () => {
  assert.deepEqual(kartenVorschlag(kartePerId(KARTEN, 'WE-02')), { ergebnis: 'vorzimmer', mit_wem: 'vorzimmer' });
  assert.deepEqual(kartenVorschlag(kartePerId(KARTEN, 'EW-02')), { ergebnis: '', mit_wem: '' });
  assert.deepEqual(kartenVorschlag(null), { ergebnis: '', mit_wem: '' });
});

test('Weiche: Buchstabentaste → Karte und Mit-wem', () => {
  assert.deepEqual(WEICHE.map((w) => w.taste), ['c', 'b', 'k', 'm', 'w', 'n']);
  assert.deepEqual(weicheAusTaste('B'), { taste: 'b', label: 'Büro / Empfang', karte: 'WE-02', mit_wem: 'vorzimmer' });
  assert.equal(weicheAusTaste('c').karte, 'WE-01');
  assert.equal(weicheAusTaste('c').mit_wem, 'chef');
  assert.equal(weicheAusTaste('x'), null);
});

test('tasteAusEvent: Ziffern, Buchstaben, F-Tasten, Sonderzeichen; Modifier und Eingabefelder ignorieren', () => {
  const ev = (key, extra = {}) => ({ key, ctrlKey: false, metaKey: false, altKey: false, target: { tagName: 'DIV' }, ...extra });
  assert.equal(tasteAusEvent(ev('1')), '1');
  assert.equal(tasteAusEvent(ev('C')), 'c');
  assert.equal(tasteAusEvent(ev('F1')), 'F1');
  assert.equal(tasteAusEvent(ev('/')), '/');
  assert.equal(tasteAusEvent(ev('Escape')), 'Escape');
  assert.equal(tasteAusEvent(ev('c', { ctrlKey: true })), null);
  assert.equal(tasteAusEvent(ev('c', { metaKey: true })), null);
  assert.equal(tasteAusEvent(ev('c', { altKey: true })), null);
  assert.equal(tasteAusEvent(ev('1', { target: { tagName: 'INPUT' } })), null);
  assert.equal(tasteAusEvent(ev('1', { target: { tagName: 'TEXTAREA' } })), null);
  assert.equal(tasteAusEvent(ev('1', { target: { tagName: 'SELECT' } })), null);
  assert.equal(tasteAusEvent(ev('1', { target: { tagName: 'DIV', isContentEditable: true } })), null);
  // Escape und Strg+Enter müssen auch im Eingabefeld ankommen
  assert.equal(tasteAusEvent(ev('Escape', { target: { tagName: 'INPUT' } })), 'Escape');
  assert.equal(tasteAusEvent(ev('Enter', { ctrlKey: true, target: { tagName: 'TEXTAREA' } })), 'Strg+Enter');
  assert.equal(tasteAusEvent(ev('Enter')), null);
});

test('statusZaehlung', () => {
  assert.deepEqual(statusZaehlung(KARTEN), { aktiv: 4, vorschlag: 1, archiv: 1, gesamt: 6 });
});

test('naechstePhase: vorwärts, am Ende bleibt es', () => {
  assert.equal(naechstePhase('wer'), 'start');
  assert.equal(naechstePhase('termin'), 'ende');
  assert.equal(naechstePhase('ende'), 'ende');
  assert.equal(naechstePhase(''), 'wer');
});
