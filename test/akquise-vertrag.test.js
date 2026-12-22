import test from 'node:test';
import assert from 'node:assert/strict';
import {
  vertragVorlage, felderStandard, parseZahl, formatEuro, preiseText, baueVertragText, freigabeProbleme,
  neuerToken, vertragsLink, istLokal, sha256Hex, vertragStatusText, LUECKE,
} from '../js/module/akquise/vertrag-logik.js';

const ROH = 'Vertrag mit {firma} ({ansprechperson})\n{leistungen}\n{preise}\nLaufzeit {laufzeit} Monate, Kündigung {kuendigung} Monate, Start {start}, Stand {datum}.';

test('vertragVorlage: erste Vorlage mit Präfix, leere werden übersprungen', () => {
  assert.equal(vertragVorlage({ mail_1: { inhalt: 'x' } }), null);
  assert.equal(vertragVorlage({ vertrag_1: { inhalt: '  ' } }), null);
  const v = vertragVorlage({ vertrag_2: { titel: 'B', inhalt: 'b' }, vertrag_1: { titel: 'A', inhalt: 'a' } });
  assert.deepEqual(v, { id: 'vertrag_1', titel: 'A', roh: 'a' });
});

test('felderStandard übernimmt Firma und Chef', () => {
  const f = felderStandard({ firma: 'Muster GmbH', chef: 'Frau Beispiel' });
  assert.equal(f.firma, 'Muster GmbH');
  assert.equal(f.ansprechperson, 'Frau Beispiel');
  assert.equal(f.laufzeit, '12');
});

test('parseZahl: deutsche und englische Schreibweise, Müll gibt null', () => {
  assert.equal(parseZahl('1.234,50'), 1234.5);
  assert.equal(parseZahl('99'), 99);
  assert.equal(parseZahl('99,9 €'), 99.9);
  assert.equal(parseZahl('1234.5'), 1234.5);
  assert.equal(parseZahl(''), null);
  assert.equal(parseZahl('abc'), null);
  assert.equal(parseZahl('-5'), null);
});

test('formatEuro und preiseText', () => {
  assert.match(formatEuro(1234.5), /^1\.234,50\s€$/u);
  assert.equal(preiseText({}), LUECKE);
  assert.match(preiseText({ einmalig: '500' }), /^Einmalige Einrichtung: 500,00\s€ netto$/u);
  const beide = preiseText({ einmalig: '500', monatlich: '99' });
  assert.equal(beide.split('\n').length, 2);
  assert.match(beide, /Laufende Vergütung: 99,00\s€ netto pro Monat/u);
});

test('baueVertragText: Platzhalter gefüllt, leere Felder als sichtbare Lücke', () => {
  const t = baueVertragText(ROH, { firma: 'Muster GmbH', ansprechperson: '', leistungen: 'KI-Assistent', monatlich: '99', laufzeit: '12', kuendigung: '3', start: '2027-01-15' }, '2026-12-22');
  assert.match(t, /^Vertrag mit Muster GmbH \(________\)/);
  assert.match(t, /KI-Assistent/);
  assert.match(t, /Start 15\.01\.2027, Stand 22\.12\.2026\./);
  assert.ok(t.includes(LUECKE));
});

test('baueVertragText: unbekannte Platzhalter bleiben stehen, HTML wird nicht angefasst', () => {
  const t = baueVertragText('{unbekannt} <b>{firma}</b>', { firma: 'A & B' }, '2026-12-22');
  assert.equal(t, '{unbekannt} <b>A & B</b>');
});

test('freigabeProbleme: alles da = leer, sonst genaue Hinweise', () => {
  const gut = { firma: 'A', leistungen: 'x', monatlich: '10', laufzeit: '12', ansprechperson: 'B', kuendigung: '3', start: '2027-01-01' };
  assert.deepEqual(freigabeProbleme(gut, baueVertragText(ROH, gut, '2026-12-22')), []);
  const schlecht = freigabeProbleme({ firma: '', leistungen: '', laufzeit: '0' }, 'Text ________');
  assert.deepEqual(schlecht, ['Firma fehlt', 'Leistungen fehlen', 'Preis fehlt', 'Laufzeit fehlt', 'Im Text sind noch Lücken']);
});

test('freigabeProbleme: übrig gebliebene Platzhalter blockieren die Freigabe', () => {
  const gut = { firma: 'A', leistungen: 'x', monatlich: '10', laufzeit: '12' };
  assert.deepEqual(freigabeProbleme(gut, 'Anschrift {anbieter_anschrift}'), ['Im Text stehen noch unausgefüllte Platzhalter']);
});

test('neuerToken: 43 URL-sichere Zeichen, jedes Mal anders', () => {
  const a = neuerToken();
  const b = neuerToken();
  assert.match(a, /^[A-Za-z0-9_-]{43}$/);
  assert.notEqual(a, b);
  assert.equal(neuerToken(() => new Uint8Array(32).fill(255)), '_'.repeat(42) + '8');
});

test('vertragsLink: Token im Fragment, Seite neben der App', () => {
  assert.equal(vertragsLink('https://portal-start.vercel.app/dashboard/', 'abc'), 'https://portal-start.vercel.app/dashboard/vertrag/#abc');
  assert.equal(vertragsLink('https://x.github.io/mein-dashboard/index.html', 'abc'), 'https://x.github.io/mein-dashboard/vertrag/#abc');
});

test('istLokal erkennt Entwicklungsadressen', () => {
  assert.equal(istLokal('http://localhost:8000/'), true);
  assert.equal(istLokal('http://127.0.0.1:8765/'), true);
  assert.equal(istLokal('https://portal-start.vercel.app/dashboard/'), false);
});

test('sha256Hex: bekannter Wert', async () => {
  assert.equal(await sha256Hex('abc'), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
});

test('vertragStatusText: eigene Zeile je Status', () => {
  assert.match(vertragStatusText({ status: 'entwurf' }), /Entwurf/);
  assert.match(vertragStatusText({ status: 'freigegeben' }), /kann jetzt unterschreiben/);
  assert.match(vertragStatusText({ status: 'unterschrieben', unterschrift_name: 'Max Muster', unterschrieben_am: '2026-12-22T10:00:00Z' }), /Max Muster/);
  assert.equal(vertragStatusText(null), '');
});
