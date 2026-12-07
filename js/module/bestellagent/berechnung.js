// Reine Logik des Bestellagent-Moduls (kein Netz, kein DOM).

export const OFFEN = ['Vorschlag bereit', 'Rückfrage nötig', 'Rückfrage gesendet (Demo)',
  'An Mitarbeiter übergeben', 'In Bearbeitung durch Mitarbeiter'];

export const STATUS_ALLE = [...OFFEN, 'Freigegeben', 'Abgelehnt'];

export const FILTER = [
  { id: 'alle', titel: 'Alle' },
  { id: 'offen', titel: 'Offen' },
  { id: 'rueckfrage', titel: 'Rückfrage' },
  { id: 'hinweis', titel: 'Mit Hinweis' },
  { id: 'erledigt', titel: 'Erledigt' },
];

const RUECKFRAGE = new Set(['Rückfrage nötig', 'Rückfrage gesendet (Demo)']);

export function istOffen(a) {
  return OFFEN.includes(a?.status);
}

export function filtere(anfragen, filter, suche = '') {
  const text = String(suche || '').trim().toLowerCase();
  return (anfragen || []).filter((a) => {
    if (filter === 'offen' && !istOffen(a)) return false;
    if (filter === 'rueckfrage' && !RUECKFRAGE.has(a.status)) return false;
    if (filter === 'hinweis' && !a.hinweis) return false;
    if (filter === 'erledigt' && istOffen(a)) return false;
    if (!text) return true;
    return [a.kunde, a.betreff, a.status].some((t) => String(t ?? '').toLowerCase().includes(text));
  });
}

// Neueste Eingänge zuerst; ohne Datum ans Ende.
export function sortiere(anfragen) {
  return [...(anfragen || [])].sort((a, b) => {
    const x = a.eingang ? Date.parse(a.eingang) : -Infinity;
    const y = b.eingang ? Date.parse(b.eingang) : -Infinity;
    return y - x;
  });
}

export function kennzahlen(anfragen) {
  const liste = anfragen || [];
  const nach = {};
  for (const s of STATUS_ALLE) nach[s] = 0;
  for (const a of liste) nach[a.status] = (nach[a.status] ?? 0) + 1;
  return {
    gesamt: liste.length,
    offen: liste.filter(istOffen).length,
    rueckfrage: liste.filter((a) => RUECKFRAGE.has(a.status)).length,
    mitHinweis: liste.filter((a) => a.hinweis).length,
    bereit: nach['Vorschlag bereit'],
    erledigt: nach['Freigegeben'] + nach['Abgelehnt'],
    nachStatus: nach,
  };
}

// Verlauf: kumulierte Anzahl in Reihenfolge des Eingangs (keine erfundenen Trends).
export function verlauf(anfragen, pruefe) {
  let n = 0;
  return sortiere(anfragen).reverse().map((a) => { n += pruefe(a) ? 1 : 0; return n; });
}

// Punkte für eine kleine Linie (SVG-Polyline), Werte auf Breite x Höhe skaliert.
export function linienPunkte(werte, breite = 120, hoehe = 36) {
  if (!werte || werte.length === 0) return '';
  const max = Math.max(...werte, 1);
  const schritt = werte.length > 1 ? breite / (werte.length - 1) : 0;
  return werte.map((w, i) => `${(i * schritt).toFixed(1)},${(hoehe - (w / max) * (hoehe - 4) - 2).toFixed(1)}`).join(' ');
}

export function datumKurz(iso) {
  if (!iso) return '–';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '–';
  return d.toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
}
