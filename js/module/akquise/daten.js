// Einzige Datei des Akquise-Bereichs mit Supabase-Zugriff.
import { supabase } from '../../supabase.js';
import { aenderungNachAnruf } from './logik.js';
import { anrufZeile } from './formular-logik.js';
import { terminZeile } from './termin-logik.js';

function fehler(kontext, error) {
  return new Error(`${kontext}: ${error?.message ?? 'unbekannter Fehler'}`);
}

export async function ladeAlles() {
  const [firmen, anrufe, texte, situationen, behauptungen] = await Promise.all([
    supabase.from('akquise_firmen').select('*').order('rang'),
    supabase.from('akquise_anrufe').select('*').order('erstellt_am', { ascending: false }).limit(1000),
    supabase.from('akquise_texte').select('schluessel, titel, inhalt, aktualisiert_am'),
    supabase.from('akquise_situationen').select('*').order('gruppe').order('nr'),
    supabase.from('akquise_behauptungen').select('nr, satz, wo, stand, stand_text, empfehlung').order('nr'),
  ]);
  for (const [name, r] of Object.entries({ firmen, anrufe, texte })) {
    if (r.error) throw fehler(`Laden (${name})`, r.error);
  }
  return {
    firmen: firmen.data,
    anrufe: anrufe.data,
    texte: Object.fromEntries(texte.data.map((t) => [t.schluessel, t])),
    // Die Karten sind neu: fehlen sie (noch nicht angelegt, Netzfehler), läuft der Rest trotzdem.
    situationen: situationen.error ? [] : situationen.data,
    behauptungen: behauptungen.error ? [] : behauptungen.data,
    kartenFehler: situationen.error ? situationen.error.message : '',
  };
}

// Für die Home-Karte: dieselben Daten, aber ein Fehler hier darf Home nicht kaputt machen.
export async function ladeFuerHome() {
  try { return await ladeAlles(); } catch (e) {
    return { fehler: e.message, firmen: [], anrufe: [], texte: {}, situationen: [], behauptungen: [], kartenFehler: '' };
  }
}

// Speichert den Anruf, bei "Termin" auch den Eintrag in den Terminen (Erinnerung kommt vom Push-System),
// und aktualisiert die Firma. Ein Fehler beim Termin ist nur eine Warnung: der Anruf ist dann trotzdem gespeichert.
export async function trageErgebnisEin(firma, eingabe) {
  const { error: anrufFehler } = await supabase.from('akquise_anrufe').insert(anrufZeile(firma, eingabe));
  if (anrufFehler) throw fehler('Anruf speichern', anrufFehler);

  const aenderung = aenderungNachAnruf(firma, eingabe, new Date().toISOString());
  let terminFehler = '';
  if (eingabe.termin) {
    const { data, error } = await supabase.from('termine').insert(terminZeile(firma, eingabe.termin)).select('id').single();
    if (error) terminFehler = error.message;
    else aenderung.termin_id = data.id;
  }

  const { error } = await supabase.from('akquise_firmen').update(aenderung).eq('id', firma.id);
  if (error) throw fehler('Firma aktualisieren', error);
  return { terminFehler };
}

export async function setzeStatus(firma, status) {
  const { error } = await supabase.from('akquise_firmen')
    .update({ status, aktualisiert_am: new Date().toISOString() }).eq('id', firma.id);
  if (error) throw fehler('Status setzen', error);
}

// Karte freigeben (aktiv), als Vorschlag zurücknehmen oder archivieren.
export async function setzeKartenStatus(karte, status) {
  const { error } = await supabase.from('akquise_situationen')
    .update({ status, aktualisiert_am: new Date().toISOString() }).eq('id', karte.id);
  if (error) throw fehler('Karte speichern', error);
}
