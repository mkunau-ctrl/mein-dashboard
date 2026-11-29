// Aus den PC-Hub-Manifesteinträgen abgeleitete, secretfreie Katalogmetadaten.
export function toolsAusManifesten(manifeste) {
  return manifeste.map(({ id, name, beschreibung }) => ({
    id,
    name,
    text: beschreibung,
  }));
}

export function obsidianStatus({ vorhanden = true, letzteAenderung } = {}) {
  if (!vorhanden) return { titel: 'Sync noch nicht eingerichtet', text: 'Der lokale Sync benötigt den Obsidian-Vault und Zugangsdaten in der lokalen .env-Datei.' };
  return { titel: letzteAenderung ? `Letzter Sync: ${letzteAenderung}` : 'Lokaler Sync ist eingerichtet', text: 'Agentenwissen wird lokal zwischen dem Ordner Agenten/ und dem Dashboard abgeglichen. Der Browser kann den lokalen Sync-Status nicht direkt auslesen.' };
}
