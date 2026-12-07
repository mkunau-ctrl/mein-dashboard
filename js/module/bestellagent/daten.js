// Supabase-Zugriff des Bestellagent-Moduls (nur Lesen). Client fuer Tests injizierbar.

let eigenerClient = null;

export function setzeClient(client) {
  eigenerClient = client;
}

async function holeClient() {
  if (eigenerClient) return eigenerClient;
  const { supabase } = await import('../../supabase.js');
  return supabase;
}

function pruefe(kontext, antwort) {
  if (antwort?.error) throw new Error(`${kontext}: ${antwort.error.message ?? 'unbekannter Fehler'}`);
  return antwort?.data ?? [];
}

export async function ladeAlles() {
  const client = await holeClient();
  const [anfragen, meldungen] = await Promise.all([
    client.from('bestellagent_anfragen').select('*').order('eingang', { ascending: false }).limit(300),
    client.from('meldungen').select('*').eq('art', 'bestellagent').order('erstellt_am', { ascending: false }).limit(50),
  ]);
  return {
    anfragen: pruefe('Anfragen laden', anfragen),
    meldungen: pruefe('Meldungen laden', meldungen),
  };
}
