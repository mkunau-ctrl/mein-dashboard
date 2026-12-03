// Reine Logik der TalkMe-Kosten-Karte (ohne DOM und ohne Netz), getestet in test/talkme-kosten.test.js.
// Zeilen: { zeit (ISO), art: 'erkennung'|'glaettung'|'prompt', cent, menge }.

export const ARTEN = { erkennung: 'Erkennung', glaettung: 'Glättung', prompt: 'Prompt' };

function tagStart(d) { return new Date(d.getFullYear(), d.getMonth(), d.getDate()); }

/** Ab wann Zeilen gebraucht werden: Monatsanfang oder vor 7 Tagen, je nachdem was früher ist. */
export function ladeAb(jetzt = new Date()) {
  const monat = new Date(jetzt.getFullYear(), jetzt.getMonth(), 1);
  const woche = new Date(tagStart(jetzt).getTime() - 6 * 86400000);
  return (woche < monat ? woche : monat).toISOString();
}

export function summen(zeilen, jetzt = new Date()) {
  const heute0 = tagStart(jetzt).getTime();
  const woche0 = heute0 - 6 * 86400000;
  const monat0 = new Date(jetzt.getFullYear(), jetzt.getMonth(), 1).getTime();
  const r = { heute: 0, woche: 0, monat: 0, anzahlHeute: 0, proArtHeute: { erkennung: 0, glaettung: 0, prompt: 0 }, letzte: null };
  for (const z of zeilen || []) {
    const t = new Date(z.zeit).getTime();
    const c = Number(z.cent);
    if (!Number.isFinite(t) || !Number.isFinite(c)) continue;
    if (t >= monat0) r.monat += c;
    if (t >= woche0) r.woche += c;
    if (t >= heute0) {
      r.heute += c;
      r.anzahlHeute += 1;
      if (z.art in r.proArtHeute) r.proArtHeute[z.art] += c;
    }
    if (!r.letzte || t > new Date(r.letzte.zeit).getTime()) r.letzte = z;
  }
  return r;
}

/** 0,15 ct / 12,3 ct / 1,23 € */
export function formatiereKosten(cent) {
  const c = Number(cent) || 0;
  if (c >= 100) return `${(c / 100).toFixed(2).replace('.', ',')} €`;
  if (c >= 10) return `${c.toFixed(1).replace('.', ',')} ct`;
  return `${c.toFixed(2).replace('.', ',')} ct`;
}

export function vorZeit(iso, jetzt = new Date()) {
  const s = Math.max(0, Math.round((jetzt.getTime() - new Date(iso).getTime()) / 1000));
  if (s < 5) return 'gerade eben';
  if (s < 60) return `vor ${s} s`;
  if (s < 3600) return `vor ${Math.floor(s / 60)} min`;
  if (s < 86400) return `vor ${Math.floor(s / 3600)} h`;
  return `vor ${Math.floor(s / 86400)} Tagen`;
}
