// Einziger Supabase-Zugriff des Kanzlei-Bereichs (Tabellen akquise_kanzleien und akquise_kanzlei_kontakte).
import { supabase } from '../../../supabase.js';
import { bereinigeKontakt } from './logik.js';

function fehler(kontext, error) {
  return new Error(`${kontext}: ${error?.message ?? 'unbekannter Fehler'}`);
}

export async function ladeKanzleienUndKontakte() {
  const [kanzleien, kontakte] = await Promise.all([
    supabase.from('akquise_kanzleien').select('*').order('nr'),
    supabase.from('akquise_kanzlei_kontakte').select('*').order('erstellt_am', { ascending: false }).limit(1000),
  ]);
  if (kanzleien.error) throw fehler('Laden der Kanzleien', kanzleien.error);
  if (kontakte.error) throw fehler('Laden des Anrufverlaufs', kontakte.error);
  return { kanzleien: kanzleien.data, kontakte: kontakte.data };
}

export async function speichereKanzlei(id, felder) {
  const { error } = await supabase.from('akquise_kanzleien')
    .update({ ...felder, aktualisiert_am: new Date().toISOString() })
    .eq('id', id);
  if (error) throw fehler('Speichern der Kanzlei', error);
}

// Legt den Anruf an. Ist ein neuer Status angegeben, wird er gesetzt; letzter_kontakt wird immer aktualisiert.
export async function legeKontaktAn(kanzleiId, roh, neuerStatus) {
  const zeile = bereinigeKontakt(kanzleiId, roh);
  const { error } = await supabase.from('akquise_kanzlei_kontakte').insert(zeile);
  if (error) throw fehler('Speichern des Anrufs', error);

  const jetzt = new Date().toISOString();
  const aenderung = { letzter_kontakt: jetzt, aktualisiert_am: jetzt };
  if (neuerStatus) aenderung.status = neuerStatus;
  const { error: fehler2 } = await supabase.from('akquise_kanzleien').update(aenderung).eq('id', kanzleiId);
  if (fehler2) throw fehler('Aktualisieren der Kanzlei', fehler2);
}
