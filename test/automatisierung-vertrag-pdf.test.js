import { test } from 'node:test';
import assert from 'node:assert/strict';
import { PDFDocument } from 'pdf-lib';
import { pdfSicher, baueVertragPdf, pdfDateiName } from '../automatisierung/vertrag-pdf.mjs';
import { mimeNachricht, istVertragsMail, mailEmpfaenger } from '../automatisierung/mail-senden-logik.js';

// 1x1 PNG
const BILD = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==';
const basis = { text: 'Vertrag\n\nMüller & Söhne zahlt 49,00 € „netto“ – monatlich.', name: 'Erika Muster', bild: BILD, unterschriebenAm: '2026-12-22T19:00:00Z', pruefsumme: 'a'.repeat(64) };

test('pdfSicher: Umlaute und Euro bleiben, nicht darstellbare Zeichen werden ersetzt', () => {
  assert.equal(pdfSicher('Grüße 5 € „x“ – y'), 'Grüße 5 € „x“ – y');
  assert.equal(pdfSicher('a → b ✓\tc 😀'), 'a -> b ?    c ?');
});

test('baueVertragPdf erzeugt ein lesbares PDF mit Unterschriftsbild', async () => {
  const bytes = await baueVertragPdf(basis);
  assert.equal(Buffer.from(bytes.slice(0, 5)).toString(), '%PDF-');
  const doc = await PDFDocument.load(bytes);
  assert.equal(doc.getPageCount(), 1);
  assert.match(Buffer.from(bytes).toString('latin1'), /\/Subtype\s*\/Image/);
});

test('baueVertragPdf: langer Text läuft auf mehrere Seiten, überlange Wörter brechen um', async () => {
  const bytes = await baueVertragPdf({ ...basis, text: `${'Ein Satz im Vertrag.\n'.repeat(200)}${'x'.repeat(500)}` });
  assert.ok((await PDFDocument.load(bytes)).getPageCount() > 2);
});

test('baueVertragPdf: ohne Unterschriftsbild gibt es kein PDF', async () => {
  await assert.rejects(() => baueVertragPdf({ ...basis, bild: null }), /Unterschrift/);
});

test('pdfDateiName ist ein harmloser Dateiname', () => {
  assert.equal(pdfDateiName('Müller & Söhne / "GmbH"\r\n'), 'Vertrag-Mueller-Soehne-GmbH.pdf');
  assert.equal(pdfDateiName(''), 'Vertrag-Kunde.pdf');
});

test('mimeNachricht mit Anhang: multipart mit Text und PDF', () => {
  const roh = mimeNachricht({ an: 'a@b.de', betreff: 'x', text: 'Hallo', anhang: { name: 'V.pdf', typ: 'application/pdf', daten: Buffer.from('%PDF-test') } });
  const grenze = /boundary="([^"]+)"/.exec(roh)[1];
  const teile = roh.split(`--${grenze}`);
  assert.equal(teile.length, 4);
  assert.match(teile[2], /Content-Disposition: attachment; filename="V\.pdf"/);
  assert.equal(Buffer.from(teile[2].split('\r\n\r\n')[1].replace(/\r\n/g, ''), 'base64').toString(), '%PDF-test');
  assert.ok(roh.endsWith(`--${grenze}--`));
});

test('keine Bcc-Zeile, wenn die Kopie an den Empfänger selbst ginge', () => {
  assert.doesNotMatch(mimeNachricht({ an: 'a@b.de', betreff: 'x', text: 'y', kopie: 'A@b.de' }), /Bcc:/);
});

test('Vertragsmail geht an die eigene Adresse aus .env', () => {
  const a = { vorlage: 'vertrag_unterschrieben', empfaenger: 'alt@b.de' };
  assert.equal(istVertragsMail(a), true);
  assert.equal(mailEmpfaenger(a, 'ich@b.de'), 'ich@b.de');
  assert.equal(mailEmpfaenger(a, ''), 'alt@b.de');
  assert.equal(mailEmpfaenger({ vorlage: 'mail_1', empfaenger: 'kunde@b.de' }, 'ich@b.de'), 'kunde@b.de');
});
