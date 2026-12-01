// Einzige Datei des Akquise-Bereichs mit Supabase-Zugriff.
import { supabase } from '../../supabase.js';
import { aenderungNachAnruf } from './logik.js';

function fehler(kontext, error) {
  return new Error(`${kontext}: ${error?.message ?? 'unbekannter Fehler'}`);
}

export async function ladeAlles() {
  const [firmen, anrufe, texte] = await Promise.all([
    supabase.from('akquise_firmen').select('*').order('rang'),
    supabase.from('akquise_anrufe').select('*').order('erstellt_am', { ascending: false }).limit(1000),
    supabase.from('akquise_texte').select('schluessel, titel, inhalt, aktualisiert_am'),
  ]);
  for (const [name, r] of Object.entries({ firmen, anrufe, texte })) {
    if (r.error) throw fehler(`Laden (${name})`, r.error);
  }
  return {
    firmen: firmen.data,
    anrufe: anrufe.data,
    texte: Object.fromEntries(texte.data.map((t) => [t.schluessel, t])),
  };
}

// Für die Home-Karte: dieselben Daten, aber ein Fehler hier darf Home nicht kaputt machen.
export async function ladeFuerHome() {
  try { return await ladeAlles(); } catch (e) { return { fehler: e.message, firmen: [], anrufe: [], texte: {} }; }
}

export async function trageErgebnisEin(firma, eingabe) {
  const { error: anrufFehler } = await supabase.from('akquise_anrufe').insert({
    firma_id: firma.id,
    ergebnis: eingabe.ergebnis,
    mit_wem: eingabe.mit_wem || null,
    notiz: (eingabe.notiz || '').trim(),
    naechster_schritt: (eingabe.naechster_schritt || '').trim() || null,
    wiedervorlage: eingabe.wiedervorlage || null,
  });
  if (anrufFehler) throw fehler('Anruf speichern', anrufFehler);
  const { error } = await supabase.from('akquise_firmen')
    .update(aenderungNachAnruf(firma, eingabe, new Date().toISOString())).eq('id', firma.id);
  if (error) throw fehler('Firma aktualisieren', error);
}

export async function setzeStatus(firma, status) {
  const { error } = await supabase.from('akquise_firmen')
    .update({ status, aktualisiert_am: new Date().toISOString() }).eq('id', firma.id);
  if (error) throw fehler('Status setzen', error);
}
