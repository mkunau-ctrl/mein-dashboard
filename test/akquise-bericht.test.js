import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  bereinigeBericht, karteAusNeu, berichtZeile, neuesterBericht, dauerKurz, berichtHinweis, mitBeispielen,
  bereinigeSkript, bereinigeTermin, eingabeAusBericht, skriptNoteText,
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
    'naechster_schritt', 'neue_karten', 'skript', 'termin', 'zusammenfassung']);
  assert.deepEqual(z.neue_karten, ['LN-1']);
  assert.equal(z.termin, null);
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
  assert.match(berichtHinweis('zu_kurz'), /Recap/);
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

test('bereinigeSkript: Note 1 bis 5, kurze Listen, Unsinn wird null', () => {
  const s = bereinigeSkript({ note: 4, gehalten: ['Einstieg', '', 5], abgewichen: ['x'.repeat(400)], fehlte: ['a', 'b', 'c', 'd'] });
  assert.equal(s.note, 4);
  assert.deepEqual(s.gehalten, ['Einstieg']);
  assert.equal(s.abgewichen[0].length, 160);
  assert.equal(s.fehlte.length, 3);
  assert.equal(bereinigeSkript({ note: 9, gehalten: ['x'] }).note, null);
  for (const muell of [null, 'x', [], {}, { note: 0 }, { note: 4.5 }]) assert.equal(bereinigeSkript(muell), null);
});

test('bereinigeTermin: nur echte Daten und HH:MM, sonst kein Termin', () => {
  assert.deepEqual(bereinigeTermin({ datum: '2026-12-17', zeit: '10:00', ort: ' vor Ort ' }), { datum: '2026-12-17', zeit: '10:00', ort: 'vor Ort', eingetragen: false });
  assert.equal(bereinigeTermin({ datum: '2026-12-17', zeit: '25:00' }).zeit, null);
  assert.equal(bereinigeTermin({ datum: '2026-12-17', zeit: '9:00' }).zeit, null);
  assert.equal(bereinigeTermin({ datum: '2026-12-17', eingetragen: true }).eingetragen, true);
  for (const muell of [null, {}, 'x', { datum: 'morgen' }, { datum: '2026-02-30' }, { datum: '2026-13-01' }, { datum: 5 }]) assert.equal(bereinigeTermin(muell), null);
});

test('bereinigeBericht: Skript und Termin kommen mit, fehlende bleiben null', () => {
  const b = bereinigeBericht({ zusammenfassung: 'ok', skript: { note: 5 }, termin: { datum: '2026-12-17', zeit: '10:00' } });
  assert.equal(b.skript.note, 5);
  assert.equal(b.termin.datum, '2026-12-17');
  const leer = bereinigeBericht({ zusammenfassung: 'ok' });
  assert.equal(leer.skript, null);
  assert.equal(leer.termin, null);
});

test('berichtZeile: Termin mit Hinweis, ob er schon eingetragen wurde', () => {
  const b = bereinigeBericht({ zusammenfassung: 'ok', firma_id: ID, termin: { datum: '2026-12-17', zeit: '10:00', ort: 'Video' }, skript: { note: 3 } });
  const z = berichtZeile(b, [], true);
  assert.deepEqual(z.termin, { datum: '2026-12-17', zeit: '10:00', ort: 'Video', eingetragen: true });
  assert.equal(z.skript.note, 3);
  assert.equal(berichtZeile(b, []).termin.eingetragen, false);
});

test('eingabeAusBericht: Termin wird zur Termin-Eingabe wie im Formular', () => {
  const b = bereinigeBericht({
    zusammenfassung: 'Chef hat Donnerstag um zehn zugesagt.', firma_id: ID, ergebnis: 'gespraech', dauer_s: 240,
    naechster_schritt: 'Unterlagen schicken', termin: { datum: '2026-12-17', zeit: '10:00', ort: 'vor Ort' },
  });
  const e = eingabeAusBericht(b);
  assert.equal(e.ergebnis, 'termin');
  assert.deepEqual(e.termin, { datum: '2026-12-17', zeit: '10:00', ort: 'vor Ort' });
  assert.equal(e.wiedervorlage, '2026-12-17');
  assert.match(e.rueckruf_um, /^2026-12-17T/);
  assert.match(e.notiz, /^Automatisch aus dem Recap: Chef/);
  assert.equal(e.naechster_schritt, 'Unterlagen schicken');
  assert.equal(e.dauer_s, 240);
});

test('eingabeAusBericht: Termin ohne Ort bekommt "noch offen", ohne Uhrzeit bleibt sie leer', () => {
  const e = eingabeAusBericht(bereinigeBericht({ zusammenfassung: 'z', firma_id: ID, termin: { datum: '2026-12-17' } }));
  assert.equal(e.termin.ort, 'noch offen');
  assert.equal(e.termin.zeit, null);
  assert.equal(e.rueckruf_um, null);
});

test('eingabeAusBericht: "Termin" ohne echtes Datum und Rückruf ohne Datum zählen nur als geführtes Gespräch', () => {
  for (const ergebnis of ['termin', 'rueckruf']) {
    const e = eingabeAusBericht(bereinigeBericht({ zusammenfassung: 'z', firma_id: ID, ergebnis }));
    assert.equal(e.ergebnis, 'gespraech');
    assert.equal(e.termin, null);
    assert.equal(e.wiedervorlage, '');
  }
});

test('eingabeAusBericht: nichts eintragen ohne Firma, ohne Ergebnis oder bei Sperr-Ergebnissen', () => {
  assert.equal(eingabeAusBericht(null), null);
  assert.equal(eingabeAusBericht(bereinigeBericht({ zusammenfassung: 'z', ergebnis: 'kein_interesse' })), null);   // keine Firma
  assert.equal(eingabeAusBericht(bereinigeBericht({ zusammenfassung: 'z', firma_id: ID })), null);                 // kein Ergebnis
  for (const ergebnis of ['gesperrt', 'ungueltig']) assert.equal(eingabeAusBericht(bereinigeBericht({ zusammenfassung: 'z', firma_id: ID, ergebnis })), null);
  for (const ergebnis of ['nicht_erreicht', 'mailbox', 'vorzimmer', 'gespraech', 'kein_interesse', 'unterlagen', 'spaeter']) {
    assert.equal(eingabeAusBericht(bereinigeBericht({ zusammenfassung: 'z', firma_id: ID, ergebnis })).ergebnis, ergebnis);
  }
});

test('skriptNoteText: Worte für die Note, Unsinn bleibt leer', () => {
  assert.equal(skriptNoteText(5), 'sehr nah am Skript');
  assert.equal(skriptNoteText(1), 'kaum am Skript');
  assert.equal(skriptNoteText(7), '');
});
