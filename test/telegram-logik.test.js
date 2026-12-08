import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseBefehl, parseErinnerung, formatStatus, formatFirma, findeFirmen, formatAnrufMeldung, setzeEnvZeile, istErlaubt } from '../automatisierung/telegram-bruecke/logik.js';

const heute = new Date(2026, 11, 2); // 2. Dezember 2026

test('parseBefehl', () => {
  assert.deepEqual(parseBefehl('/status'), { art: 'status' });
  assert.deepEqual(parseBefehl('/status@MeinBot'), { art: 'status' });
  assert.deepEqual(parseBefehl('/erinnere morgen Anna anrufen'), { art: 'erinnere', arg: 'morgen Anna anrufen' });
  assert.deepEqual(parseBefehl('/firma Ahrens'), { art: 'firma', arg: 'Ahrens' });
  assert.equal(parseBefehl('/start').art, 'hilfe');
  assert.equal(parseBefehl('hallo').art, 'unbekannt');
  assert.equal(parseBefehl('').art, 'unbekannt');
});

test('parseErinnerung: ohne Text null', () => {
  assert.equal(parseErinnerung('', heute), null);
  assert.equal(parseErinnerung('   ', heute), null);
  assert.equal(parseErinnerung('morgen 14:30', heute), null);
});

test('parseErinnerung: Datum und Uhrzeit', () => {
  assert.deepEqual(parseErinnerung('morgen 14:30 Anna anrufen', heute), { titel: 'Anna anrufen', datum: '2026-12-03', uhrzeit: '14:30' });
  assert.deepEqual(parseErinnerung('heute Angebot schicken', heute), { titel: 'Angebot schicken', datum: '2026-12-02', uhrzeit: null });
  assert.deepEqual(parseErinnerung('übermorgen Rechnung', heute), { titel: 'Rechnung', datum: '2026-12-04', uhrzeit: null });
  assert.deepEqual(parseErinnerung('5.12. um 9 Uhr Müller', heute), { titel: 'Müller', datum: '2026-12-05', uhrzeit: '09:00' });
  assert.deepEqual(parseErinnerung('3.1. Steuer', heute), { titel: 'Steuer', datum: '2027-01-03', uhrzeit: null });
});

test('parseErinnerung: ohne Datum wird es ein To-do', () => {
  assert.deepEqual(parseErinnerung('Visitenkarten bestellen', heute), { titel: 'Visitenkarten bestellen', datum: null, uhrzeit: null });
});

test('formatStatus: leer und gefüllt', () => {
  assert.match(formatStatus({ termine: [], anrufe: [], todos: [] }), /nichts/i);
  const t = formatStatus({ termine: [{ titel: 'Zahnarzt', faellig_am: '2026-12-02', uhrzeit: '09:00' }],
    anrufe: [{ firma: 'Ahrens', wiedervorlage: '2026-12-02', naechster_schritt: 'Rückruf' }], todos: [{ text: 'Miete', faellig: null }] });
  assert.match(t, /Zahnarzt/); assert.match(t, /09:00/); assert.match(t, /Ahrens/); assert.match(t, /Miete/);
});

test('findeFirmen und formatFirma', () => {
  const l = [{ firma: 'Ahrens Fachmarkt' }, { firma: 'Ahrens Bau' }, { firma: 'Müller' }];
  assert.equal(findeFirmen(l, 'müller').length, 1);
  assert.equal(findeFirmen(l, 'ahrens').length, 2);
  assert.equal(findeFirmen(l, 'xyz').length, 0);
  assert.equal(findeFirmen(l, '').length, 0);
  const t = formatFirma({ firma: 'Müller', telefon: '0123', status: 'neu', naechster_schritt: 'Anrufen' }, [{ erstellt_am: '2026-12-01T10:00:00Z', ergebnis: 'Mailbox' }]);
  assert.match(t, /0123/); assert.match(t, /Mailbox/);
});

test('formatAnrufMeldung: Firma, Ergebnis, nächster Schritt, Wiedervorlage', () => {
  const t = formatAnrufMeldung({ ergebnis: 'rueckruf', notiz: 'Chef im Termin', naechster_schritt: 'Dienstag anrufen', wiedervorlage: '2026-12-08' }, { firma: 'Ahrens' });
  assert.match(t, /Ahrens/); assert.match(t, /rueckruf/); assert.match(t, /Dienstag anrufen/); assert.match(t, /2026-12-08/);
  assert.match(formatAnrufMeldung({}, null), /unbekannte Firma/i);
});

test('istErlaubt: nur Marks Chat', () => {
  assert.equal(istErlaubt({ message: { chat: { id: 42 } } }, '42'), true);
  assert.equal(istErlaubt({ callback_query: { message: { chat: { id: 42 } } } }, 42), true);
  assert.equal(istErlaubt({ message: { chat: { id: 7 } } }, '42'), false);
  assert.equal(istErlaubt({}, '42'), false);
  assert.equal(istErlaubt({ message: { chat: { id: 42 } } }, ''), false);
});

test('setzeEnvZeile: ersetzt vorhandene Zeile, hängt neue an, lässt Rest unverändert', () => {
  assert.equal(setzeEnvZeile('A=1\nTELEGRAM_CHAT_ID=\nB=2\n', 'TELEGRAM_CHAT_ID', '42'), 'A=1\nTELEGRAM_CHAT_ID=42\nB=2\n');
  assert.equal(setzeEnvZeile('A=1\n', 'TELEGRAM_BOT_TOKEN', 'x'), 'A=1\nTELEGRAM_BOT_TOKEN=x\n');
  assert.equal(setzeEnvZeile('', 'K', 'v'), 'K=v\n');
  assert.equal(setzeEnvZeile('A=1', 'K', 'v'), 'A=1\nK=v\n');
});
