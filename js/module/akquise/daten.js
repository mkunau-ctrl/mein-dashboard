// Einzige Datei des Akquise-Bereichs mit Supabase-Zugriff.
import { supabase } from '../../supabase.js';
import { aenderungNachAnruf } from './logik.js';
import { anrufZeile } from './formular-logik.js';
import { terminZeile } from './termin-logik.js';
import { bereinigeBericht, karteAusNeu, berichtZeile, mitBeispielen, eingabeAusBericht } from './bericht.js';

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

// Legt den Recap aus dem Assistenten ab, trägt Anruf und Termin ein und legt die neu gelernten Kartenvorschläge dazu
// (status 'vorschlag', quelle 'gelernt'). Fehler bei Karten oder beim Eintragen sind nur Warnungen: der Recap wird trotzdem gespeichert.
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
  const eintrag = await traegeAusBerichtEin(b);
  const { error } = await supabase.from('akquise_berichte').insert(berichtZeile(b, angelegt.map((k) => k.id), eintrag.termin));
  if (error) throw fehler('Bericht speichern', error);
  const beispieleFehler = await ergaenzeBeispiele(b.beispiele);
  return {
    neueKarten: angelegt.length, kartenFehler: kartenFehler || beispieleFehler,
    anruf: eintrag.anruf, termin: eintrag.termin, eintragFehler: eintrag.fehler,
  };
}

// Trägt den Anruf und, wenn einer vereinbart wurde, den Termin ein. Nichts doppelt: gibt es für die Firma schon einen Anruf
// aus der Zeit dieser Aufnahme (Mark hat selbst eingetragen), kommt nur ein fehlender Termin dazu; ein gleicher Termin
// (Titel und Tag) wird nie ein zweites Mal angelegt. Gibt { anruf, termin, fehler } zurück, wirft nie.
async function traegeAusBerichtEin(b) {
  const aus = { anruf: false, termin: false, fehler: '' };
  const eingabe = eingabeAusBericht(b);
  if (!eingabe) return aus;
  try {
    const { data: firma, error: firmaFehler } = await supabase.from('akquise_firmen').select('*').eq('id', b.firma_id).maybeSingle();
    if (firmaFehler || !firma) { aus.fehler = firmaFehler ? firmaFehler.message : 'Firma nicht gefunden'; return aus; }
    const seit = new Date(b.erzeugt - ((b.dauer_s || 0) + 600) * 1000).toISOString();
    const { data: vorhanden, error: anrufFehler } = await supabase.from('akquise_anrufe')
      .select('id').eq('firma_id', firma.id).gte('erstellt_am', seit).limit(1);
    if (anrufFehler) { aus.fehler = anrufFehler.message; return aus; }
    const schonAngerufen = Array.isArray(vorhanden) && vorhanden.length > 0;
    let terminSchonDa = false;
    if (eingabe.termin) {
      const zeile = terminZeile(firma, eingabe.termin);
      const { data: gleich } = await supabase.from('termine').select('id').eq('titel', zeile.titel).eq('faellig_am', zeile.faellig_am).limit(1);
      terminSchonDa = Array.isArray(gleich) && gleich.length > 0;
      aus.termin = true; // der Termin steht danach im Kalender, egal ob dieser Lauf ihn anlegt oder er schon da war
      if (schonAngerufen) {
        if (!terminSchonDa) {
          const { data, error } = await supabase.from('termine').insert(zeile).select('id').single();
          if (error) { aus.termin = false; aus.fehler = error.message; return aus; }
          const { error: upErr } = await supabase.from('akquise_firmen').update({
            status: 'termin', wiedervorlage: eingabe.termin.datum, rueckruf_um: eingabe.rueckruf_um, termin_id: data.id,
            aktualisiert_am: new Date().toISOString(),
          }).eq('id', firma.id);
          if (upErr) aus.fehler = upErr.message;
        }
        return aus;
      }
    }
    if (schonAngerufen) return aus;
    const ergebnis = await trageErgebnisEin(firma, terminSchonDa ? { ...eingabe, termin: null } : eingabe);
    aus.anruf = true;
    aus.fehler = ergebnis.terminFehler;
    if (ergebnis.terminFehler) aus.termin = false;
  } catch (e) { aus.fehler = e.message; aus.termin = false; }
  return aus;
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

// ---------- E-Mail an die Firma (Auftrag für den lokalen Versand-Dienst, siehe mail-logik.js) ----------
export async function speichereEmail(firma, email) {
  const wert = email ? email : null;
  const { error } = await supabase.from('akquise_firmen')
    .update({ email: wert, aktualisiert_am: new Date().toISOString() }).eq('id', firma.id);
  if (error) throw fehler('E-Mail speichern', error);
  firma.email = wert;
}

export async function legeMailAuftragAn(zeile) {
  const { data, error } = await supabase.from('mail_auftraege').insert(zeile).select('*').single();
  if (error) throw fehler('Mail-Auftrag anlegen', error);
  return data;
}

export async function ladeMailAuftraege(firmaId, anzahl = 5) {
  const { data, error } = await supabase.from('mail_auftraege').select('*')
    .eq('firma_id', firmaId).order('erstellt_am', { ascending: false }).limit(anzahl);
  if (error) return [];
  return data;
}

// ---------- Vertrag per QR-Code (Tabelle vertraege, Kundenseite liest über Funktionen, siehe vertrag-logik.js) ----------
export async function ladeVertrag(firmaId) {
  const { data, error } = await supabase.from('vertraege').select('*')
    .eq('firma_id', firmaId).neq('status', 'zurueckgezogen').order('erstellt_am', { ascending: false }).limit(1);
  if (error) throw fehler('Vertrag laden', error);
  return data[0] || null;
}

export async function legeVertragAn(zeile) {
  const { data, error } = await supabase.from('vertraege').insert(zeile).select('*').single();
  if (error) throw fehler('Vertrag anlegen', error);
  return data;
}

export async function aendereVertrag(id, aenderung) {
  const { data, error } = await supabase.from('vertraege').update(aenderung).eq('id', id).select('*').single();
  if (error) throw fehler('Vertrag speichern', error);
  return data;
}

export async function merkeGewaehlt(tabelle, id, iso = new Date().toISOString()) {
  const { error } = await supabase.from(tabelle).update({ gewaehlt_am: iso }).eq('id', id);
  if (error) throw fehler('Anruf merken', error);
}
