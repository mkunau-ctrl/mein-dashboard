// Vertrag per QR-Code: Felder, Vertragstext, Link, Status. Reine Logik, getestet in test/akquise-vertrag.test.js.
// Der Vertragstext (Vorlage "vertrag_1") steht privat in akquise_texte, nicht im Repo. Platzhalter:
//   {anbieter_anschrift} {firma} {ansprechperson} {leistungen} {preise} {laufzeit} {kuendigung} {start} {datum}
// Fehlt ein Wert, steht im Text eine sichtbare Lücke, damit der Kunde nie einen halb leeren Vertrag unterschreibt.

export const VERTRAG_PRAEFIX = 'vertrag_';
export const LUECKE = '________';

// Erste Vorlage mit dem Präfix "vertrag_" (sortiert), oder null.
export function vertragVorlage(texte) {
  const treffer = Object.entries(texte || {})
    .filter(([schluessel, t]) => schluessel.startsWith(VERTRAG_PRAEFIX) && (t.inhalt || '').trim())
    .sort(([a], [b]) => a.localeCompare(b))[0];
  return treffer ? { id: treffer[0], titel: treffer[1].titel || treffer[0], roh: treffer[1].inhalt } : null;
}

export function felderStandard(firma, anbieterAnschrift = '') {
  return {
    anbieter_anschrift: anbieterAnschrift,
    firma: firma.firma || '',
    ansprechperson: firma.chef || '',
    leistungen: '',
    einmalig: '',
    monatlich: '',
    laufzeit: '12',
    kuendigung: '3',
    start: '',
  };
}

// "1.234,50", "1234,5", "1234.5" -> Zahl, sonst null. Leer -> null.
export function parseZahl(text) {
  const s = String(text ?? '').trim().replace(/\s|€/g, '');
  if (!s) return null;
  const norm = /,/.test(s) ? s.replace(/\./g, '').replace(',', '.') : s;
  if (!/^\d+(\.\d+)?$/.test(norm)) return null;
  const n = Number(norm);
  return Number.isFinite(n) ? n : null;
}

export function formatEuro(zahl) {
  return `${new Intl.NumberFormat('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(zahl)} €`;
}

export function datumDeutsch(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ''));
  return m ? `${m[3]}.${m[2]}.${m[1]}` : '';
}

// Zeilen für den Preisabschnitt; nur ausgefüllte Beträge, sonst Lücke.
export function preiseText(felder) {
  const einmalig = parseZahl(felder.einmalig);
  const monatlich = parseZahl(felder.monatlich);
  const zeilen = [];
  if (einmalig !== null) zeilen.push(`Einmalige Einrichtung: ${formatEuro(einmalig)} netto`);
  if (monatlich !== null) zeilen.push(`Laufende Vergütung: ${formatEuro(monatlich)} netto pro Monat`);
  return zeilen.length ? zeilen.join('\n') : LUECKE;
}

export function baueVertragText(roh, felder, heuteIso) {
  const f = felder || {};
  const wert = (v) => (String(v ?? '').trim() || LUECKE);
  const werte = {
    anbieter_anschrift: wert(f.anbieter_anschrift),
    firma: wert(f.firma),
    ansprechperson: wert(f.ansprechperson),
    leistungen: wert(f.leistungen),
    preise: preiseText(f),
    laufzeit: wert(f.laufzeit),
    kuendigung: wert(f.kuendigung),
    start: datumDeutsch(f.start) || LUECKE,
    datum: datumDeutsch(heuteIso) || LUECKE,
  };
  return String(roh || '').replace(/\{(\w+)\}/g, (ganz, name) => (name in werte ? werte[name] : ganz)).trim();
}

// Was fehlt, bevor Mark freigeben darf? Leere Liste = freigabefähig.
export function freigabeProbleme(felder, text) {
  const f = felder || {};
  const probleme = [];
  if (!String(f.firma || '').trim()) probleme.push('Firma fehlt');
  if (!String(f.leistungen || '').trim()) probleme.push('Leistungen fehlen');
  if (parseZahl(f.einmalig) === null && parseZahl(f.monatlich) === null) probleme.push('Preis fehlt');
  const laufzeit = Number(f.laufzeit);
  if (!(laufzeit > 0)) probleme.push('Laufzeit fehlt');
  if (String(text || '').includes(LUECKE)) probleme.push('Im Text sind noch Lücken');
  if (/\{\w+\}/.test(String(text || ''))) probleme.push('Im Text stehen noch unausgefüllte Platzhalter');
  return probleme;
}

// Zufälliger Token, 43 Zeichen (256 Bit), URL-sicher.
export function neuerToken(zufall = (n) => crypto.getRandomValues(new Uint8Array(n))) {
  const bytes = zufall(32);
  let s = '';
  for (const b of bytes) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

// Kundenlink: Token im Fragment (#), damit er nicht in Server-Logs landet.
export function vertragsLink(basisUrl, token) {
  return `${new URL('vertrag/', basisUrl).href}#${token}`;
}

export function istLokal(url) {
  try {
    const h = new URL(url).hostname;
    return h === 'localhost' || h === '127.0.0.1' || h === '[::1]' || h.endsWith('.localhost');
  } catch { return false; }
}

export async function sha256Hex(text) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

export function vertragStatusText(v) {
  if (!v) return '';
  const wann = v.unterschrieben_am ? new Date(v.unterschrieben_am).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' }) : '';
  switch (v.status) {
    case 'entwurf': return 'Entwurf. Der Kunde sieht Änderungen sofort, kann aber noch nicht unterschreiben.';
    case 'freigegeben': return 'Freigegeben. Der Kunde kann jetzt unterschreiben.';
    case 'unterschrieben': return `Unterschrieben von ${v.unterschrift_name || 'Kunde'}${wann ? ` am ${wann}` : ''}.`;
    case 'zurueckgezogen': return 'Zurückgezogen. Der Link zeigt dem Kunden einen Hinweis.';
    default: return v.status;
  }
}
