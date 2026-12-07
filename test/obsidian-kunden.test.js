import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  BLOCK_START, BLOCK_ENDE, kundenDateiName, baueKundenBlock, mischeKundenNotiz,
  gespraechDateiName, baueGespraechNotiz,
} from '../automatisierung/obsidian-kunden-logik.js';

const firma = { firma: 'Müller/Söhne: GmbH?', ort: 'Lemgo', branche: 'Elektro', telefon: '05261 123', status: 'angerufen',
  naechster_schritt: 'Rückruf Dienstag', wiedervorlage: '2026-12-08', problem: 'Anrufe gehen verloren' };
const anrufe = [
  { erstellt_am: '2026-12-01T09:00:00Z', ergebnis: 'nicht erreicht', notiz: 'Mailbox' },
  { erstellt_am: '2026-12-02T10:30:00Z', ergebnis: 'Rückruf', notiz: 'Chef im Termin', mit_wem: 'Empfang' },
];

test('kundenDateiName: keine verbotenen Zeichen', () => {
  const n = kundenDateiName(firma.firma);
  assert.ok(!/[\\/:*?"<>|]/.test(n), n);
  assert.ok(n.length > 0);
  assert.equal(kundenDateiName('  '), 'Unbenannt');
});

test('baueKundenBlock: Steckbrief und Anrufe, neueste zuerst', () => {
  const b = baueKundenBlock(firma, anrufe);
  assert.ok(b.startsWith(BLOCK_START) && b.trimEnd().endsWith(BLOCK_ENDE));
  assert.match(b, /05261 123/);
  assert.match(b, /Rückruf Dienstag/);
  assert.ok(b.indexOf('2026-12-02') < b.indexOf('2026-12-01'));
});

test('mischeKundenNotiz: ohne Bestand entsteht Kopfzeile und Block', () => {
  const block = baueKundenBlock(firma, anrufe);
  const t = mischeKundenNotiz(null, block, firma);
  assert.match(t, /^---\n/);
  assert.ok(t.includes(block));
});

test('mischeKundenNotiz: Marks Text vor und nach dem Block bleibt', () => {
  const alt = baueKundenBlock(firma, []);
  const bestand = `---\ntyp: kunde\n---\nMein Satz oben\n${alt}\nMein Satz unten\n`;
  const neu = baueKundenBlock(firma, anrufe);
  const t = mischeKundenNotiz(bestand, neu, firma);
  assert.ok(t.includes('Mein Satz oben') && t.includes('Mein Satz unten'));
  assert.ok(t.includes('Chef im Termin'));
  assert.equal(t.split(BLOCK_START).length, 2);
});

test('mischeKundenNotiz: Bestand ohne Block bekommt ihn angehängt', () => {
  const t = mischeKundenNotiz('Nur Text\n', baueKundenBlock(firma, anrufe), firma);
  assert.ok(t.startsWith('Nur Text'));
  assert.ok(t.includes(BLOCK_START));
});

test('Gespräch: Dateiname und Link auf die Kundennotiz', () => {
  assert.match(gespraechDateiName(anrufe[1], firma), /^2026-12-02 .+\.md$/);
  const n = baueGespraechNotiz(anrufe[1], firma);
  assert.ok(n.includes(`[[Akquise/Firmen/${kundenDateiName(firma.firma).replace(/\.md$/, '')}]]`));
  assert.match(n, /Chef im Termin/);
});
