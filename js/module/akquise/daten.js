// Einzige Datei des Akquise-Bereichs mit Supabase-Zugriff.
import { supabase } from '../../supabase.js';
import { aenderungNachAnruf } from './logik.js';
import { anrufZeile } from './formular-logik.js';
import { terminZeile } from './termin-logik.js';
import { bereinigeBericht, karteAusNeu, berichtZeile, mitBeispielen } from './bericht.js';

function fehler(kontext, error) {
  return new Error(`${kontext}: ${error?.message ?? 'unbekannter Fehler'}`);
}

export async function ladeAlles() {
  const [firmen, anrufe, texte, situationen, behauptungen, berichte] = await Promise.all([
    supabase.from('akquise_firmen').select('*').order('rang'),
    supabase.from('akquise_anrufe').select('*').order('erstellt_am', { ascending: false }).limit(1000),
    supabase.from('akquise_texte').select('schluessel, titel, inhalt, aktualisiert_am'),
    supabase.from('akquise_situationen').select('*').order('gruppe').order('nr'),
    supabase.from('akquise_behauptungen').select('nr, satz, wo, stand, stand_text, empfehlung').order('nr'),
    supabase.from('akquise_berichte').select('*').order('erstellt_am', { ascending: false }).limit(5),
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
    // Berichte sind neu: fehlt die Tabelle noch, bleibt die Startseite trotzdem heil.
    berichte: berichte.error ? [] : berichte.data,
    kartenFehler: situationen.error ? situationen.error.message : '',
  };
}

// Für die Home-Karte: dieselben Daten, aber ein Fehler hier darf Home nicht kaputt machen.
export async function ladeFuerHome() {
  try { return await ladeAlles(); } catch (e) {
    return { fehler: e.message, firmen: [], anrufe: [], texte: {}, situationen: [], behauptungen: [], berichte: [], kartenFehler: '' };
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

// Die letzten Berichte für die Startseite (nur die neuesten, ein Fehler gibt eine leere Liste).
export async function ladeBerichte() {
  const { data, error } = await supabase.from('akquise_berichte').select('*').order('erstellt_am', { ascending: false }).limit(5);
  return error ? [] : data;
}

// Legt den Bericht aus dem Live-Assistenten ab und die neu gelernten Kartenvorschläge dazu (status 'vorschlag', quelle 'gelernt').
// Ein Fehler bei den Karten ist nur eine Warnung: der Bericht wird trotzdem gespeichert.
export async function speichereBericht(roh) {
  const b = bereinigeBericht(roh);
  if (!b) throw new Error('Bericht unbrauchbar');
  const karten = b.neue_karten.map((k, i) => karteAusNeu(k, b.erzeugt, i));
  let kartenFehler = '';
  let angelegt = karten;
  if (karten.length) {
    const { error } = await supabase.from('akquise_situationen').upsert(karten, { onConflict: 'user_id,id', ignoreDuplicates: true });
    if (error) { kartenFehler = error.message; angelegt = []; }
  }
  const { error } = await supabase.from('akquise_berichte').insert(berichtZeile(b, angelegt.map((k) => k.id)));
  if (error) throw fehler('Bericht speichern', error);
  const beispieleFehler = await ergaenzeBeispiele(b.beispiele);
  return { neueKarten: angelegt.length, kartenFehler: kartenFehler || beispieleFehler };
}

// Echte Formulierungen der Gegenseite an die passenden Karten hängen (nur anhängen, nichts löschen). Fehler hier sind nur Warnungen.
async function ergaenzeBeispiele(beispiele) {
  if (!beispiele.length) return '';
  try {
    const ids = [...new Set(beispiele.map((e) => e.karte))];
    const { data, error } = await supabase.from('akquise_situationen').select('id, trigger_beispiele').in('id', ids);
    if (error) return error.message;
    for (const karte of data) {
      const neu = mitBeispielen(karte.trigger_beispiele, beispiele.filter((e) => e.karte === karte.id).map((e) => e.satz));
      if (!neu) continue;
      const { error: fehlerUpdate } = await supabase.from('akquise_situationen')
        .update({ trigger_beispiele: neu, aktualisiert_am: new Date().toISOString() }).eq('id', karte.id);
      if (fehlerUpdate) return fehlerUpdate.message;
    }
    return '';
  } catch (e) { return e.message; }
}
