// Statistik zu den Anrufen: reine Rechnung (ohne DOM und ohne Netz), getestet in test/akquise-statistik.test.js.
// Grundlage sind akquise_anrufe (jede Zeile ein Anruf) und akquise_firmen (für die Branche). Es werden nur Zahlen
// gerechnet, nichts aus Gesprächen gespeichert.
import { ERGEBNISSE, datumBerlin, heuteIso, plusTage } from './logik.js';

// Diese Ergebnisse heißen: niemand Zuständiges war dran.
const NICHT_ERREICHT = new Set(['nicht_erreicht', 'mailbox', 'ungueltig']);

const anteil = (teil, ganz) => (ganz ? Math.round((teil / ganz) * 100) : 0);
const schnitt = (zahlen) => (zahlen.length ? zahlen.reduce((a, b) => a + b, 0) / zahlen.length : null);

function stundeBerlin(isoZeit) {
  const h = new Date(isoZeit).toLocaleString('de-DE', { hour: '2-digit', hour12: false, timeZone: 'Europe/Berlin' });
  return Number.parseInt(h, 10) % 24;
}

function gruppiere(anrufe, schluessel) {
  const map = new Map();
  for (const a of anrufe) {
    const name = schluessel(a);
    if (!name) continue;
    const g = map.get(name) ?? { name, anrufe: 0, chef: 0, termine: 0 };
    g.anrufe += 1;
    if (a.mit_wem === 'chef') g.chef += 1;
    if (a.ergebnis === 'termin') g.termine += 1;
    map.set(name, g);
  }
  return [...map.values()].sort((a, b) => b.anrufe - a.anrufe || b.termine - a.termine);
}

export function berechneStatistik(anrufe = [], firmen = [], jetzt = new Date()) {
  const heute = heuteIso(jetzt);
  const brancheVon = new Map(firmen.map((f) => [f.id, f.branche || '']));
  const gesamt = anrufe.length;
  const erreicht = anrufe.filter((a) => !NICHT_ERREICHT.has(a.ergebnis)).length;
  const chef = anrufe.filter((a) => a.mit_wem === 'chef').length;
  const termine = anrufe.filter((a) => a.ergebnis === 'termin').length;
  const unterlagen = anrufe.filter((a) => a.ergebnis === 'unterlagen').length;
  const interessen = anrufe.map((a) => a.interesse).filter((n) => Number.isFinite(n));
  const dauern = anrufe.map((a) => a.dauer_s).filter((n) => Number.isFinite(n) && n > 0);

  const tage = [];
  for (let i = 6; i >= 0; i -= 1) {
    const tag = plusTage(heute, -i);
    tage.push({ tag, anrufe: anrufe.filter((a) => datumBerlin(a.erstellt_am) === tag).length });
  }

  const stunden = new Map();
  for (const a of anrufe) {
    const h = stundeBerlin(a.erstellt_am);
    const s = stunden.get(h) ?? { stunde: h, anrufe: 0, erreicht: 0 };
    s.anrufe += 1;
    if (!NICHT_ERREICHT.has(a.ergebnis)) s.erreicht += 1;
    stunden.set(h, s);
  }

  const einwaende = new Map();
  for (const a of anrufe) for (const e of a.einwaende || []) einwaende.set(e, (einwaende.get(e) ?? 0) + 1);

  return {
    gesamt,
    heute: tage[6].anrufe,
    woche: tage.reduce((s, t) => s + t.anrufe, 0),
    erreicht, chef, termine, unterlagen,
    quoteErreicht: anteil(erreicht, gesamt),
    quoteChef: anteil(chef, gesamt),
    quoteTermin: anteil(termine, chef),
    interesseSchnitt: schnitt(interessen),
    dauerSchnittS: dauern.length ? Math.round(schnitt(dauern)) : null,
    verteilung: ERGEBNISSE.map((e) => ({ id: e.id, label: e.label, n: anrufe.filter((a) => a.ergebnis === e.id).length }))
      .map((e) => ({ ...e, anteil: anteil(e.n, gesamt) })),
    tage,
    nachBranche: gruppiere(anrufe, (a) => brancheVon.get(a.firma_id) || 'Ohne Branche').slice(0, 8),
    nachStunde: [...stunden.values()].sort((a, b) => a.stunde - b.stunde)
      .map((s) => ({ ...s, quote: anteil(s.erreicht, s.anrufe) })),
    einwaende: [...einwaende].map(([name, n]) => ({ name, n })).sort((a, b) => b.n - a.n).slice(0, 6),
    varianten: gruppiere(anrufe, (a) => a.variante),
  };
}
