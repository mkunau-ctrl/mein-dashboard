// PDF eines unterschriebenen Vertrags (Text, Unterschriftsbild, Name, Zeitpunkt, Prüfsumme) für die Mail an Mark.
// Getestet in test/automatisierung-vertrag-pdf.test.js.
import { PDFDocument, StandardFonts, rgb } from 'pdf-lib';

const SEITE = [595.28, 841.89]; // A4
const RAND = 56;
const GROESSE = 10.5;
const ZEILE = 15;

// Die Standardschrift kann nur WinAnsi. Alles andere wird ersetzt, statt das PDF abbrechen zu lassen.
const ZUSATZ = '€‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ';
export function pdfSicher(text) {
  return [...String(text ?? '').replace(/→/g, '->').replace(/\t/g, '    ').replace(/\r/g, '')]
    .map((z) => {
      const c = z.codePointAt(0);
      return z === '\n' || (c >= 32 && c <= 126) || (c >= 160 && c <= 255) || ZUSATZ.includes(z) ? z : '?';
    }).join('');
}

export function pdfDateiName(firma) {
  const kurz = String(firma || '')
    .replace(/[äöüÄÖÜß]/g, (z) => ({ ä: 'ae', ö: 'oe', ü: 'ue', Ä: 'Ae', Ö: 'Oe', Ü: 'Ue', ß: 'ss' })[z])
    .replace(/[^A-Za-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60);
  return `Vertrag-${kurz || 'Kunde'}.pdf`;
}

// Umbruch an Wortgrenzen; ein Wort, das allein zu breit ist, wird hart getrennt.
function umbrechen(absatz, schrift, breite) {
  const passt = (s) => schrift.widthOfTextAtSize(s, GROESSE) <= breite;
  const zeilen = [];
  let zeile = '';
  for (let wort of absatz.split(' ')) {
    const versuch = zeile ? `${zeile} ${wort}` : wort;
    if (passt(versuch)) { zeile = versuch; continue; }
    if (zeile) zeilen.push(zeile);
    while (!passt(wort)) {
      let n = wort.length - 1;
      while (n > 1 && !passt(wort.slice(0, n))) n -= 1;
      zeilen.push(wort.slice(0, n));
      wort = wort.slice(n);
    }
    zeile = wort;
  }
  zeilen.push(zeile);
  return zeilen;
}

export async function baueVertragPdf({ text, name, bild, unterschriebenAm, pruefsumme }) {
  if (!/^data:image\/png;base64,/.test(bild || '')) throw new Error('Die Unterschrift fehlt im Vertrag.');
  const pdf = await PDFDocument.create();
  const schrift = await pdf.embedFont(StandardFonts.Helvetica);
  const fett = await pdf.embedFont(StandardFonts.HelveticaBold);
  const unterschrift = await pdf.embedPng(Buffer.from(bild.split(',')[1], 'base64'));
  const breite = SEITE[0] - 2 * RAND;
  const tinte = rgb(0.06, 0.09, 0.16);

  let seite = pdf.addPage(SEITE);
  let y = SEITE[1] - RAND;
  const platz = (hoehe) => { if (y - hoehe < RAND) { seite = pdf.addPage(SEITE); y = SEITE[1] - RAND; } };
  const schreibe = (zeile, font = schrift) => {
    platz(ZEILE);
    y -= ZEILE;
    if (zeile) seite.drawText(zeile, { x: RAND, y, size: GROESSE, font, color: tinte });
  };

  for (const absatz of pdfSicher(text).split('\n')) for (const z of umbrechen(absatz, schrift, breite)) schreibe(z);

  // Unterschriftsblock bleibt zusammen auf einer Seite.
  const mass = unterschrift.scaleToFit(220, 90);
  platz(mass.height + 7 * ZEILE);
  y -= ZEILE;
  schreibe('Unterschrift des Kunden', fett);
  y -= mass.height + 6;
  seite.drawImage(unterschrift, { x: RAND, y, width: mass.width, height: mass.height });
  seite.drawLine({ start: { x: RAND, y: y - 2 }, end: { x: RAND + 240, y: y - 2 }, thickness: 0.7, color: tinte });
  const wann = unterschriebenAm
    ? new Date(unterschriebenAm).toLocaleString('de-DE', { timeZone: 'Europe/Berlin', dateStyle: 'medium', timeStyle: 'short' })
    : '';
  schreibe(pdfSicher(`${name || ''}, unterschrieben am ${wann} Uhr`));
  for (const z of umbrechen(`Prüfsumme des Vertragstexts (SHA-256): ${pruefsumme || ''}`, schrift, breite)) schreibe(z);

  const seiten = pdf.getPages();
  seiten.forEach((s, i) => s.drawText(`Seite ${i + 1} von ${seiten.length}`, { x: SEITE[0] - RAND - 60, y: RAND / 2, size: 8, font: schrift, color: tinte }));
  return pdf.save({ useObjectStreams: false });
}
