// Aufnahme-Knopf im Gesprächsmodus: startet und stoppt den lokalen Gesprächs-Rekorder auf Marks PC.
// Der Browser kann keine Programme starten. Deshalb ruft er einen Link wie gespraech-rekorder://start auf,
// den Windows an automatisierung/rekorder-link/handler.ps1 weitergibt (einmalig mit registrieren.ps1 angemeldet).
// Ton und Abschrift bleiben lokal auf dem PC (kaltakquise\anrufe), nichts davon geht ins Netz.

export const REKORDER_SCHEMA = 'gespraech-rekorder';
export const MAX_SEKUNDEN = 5400; // der Rekorder beendet sich nach 90 Minuten von selbst
const SPEICHER = 'akq-aufnahme-seit';

export function rekorderLink(aktion) {
  if (aktion !== 'start' && aktion !== 'stopp') throw new Error(`Unbekannte Aufnahme-Aktion: ${aktion}`);
  return `${REKORDER_SCHEMA}://${aktion}`;
}

// 75 Sekunden -> "1:15", 3725 Sekunden -> "1:02:05"
export function dauerText(ms) {
  const gesamt = Math.max(0, Math.floor((Number(ms) || 0) / 1000));
  const h = Math.floor(gesamt / 3600);
  const m = Math.floor((gesamt % 3600) / 60);
  const s = gesamt % 60;
  const zwei = (n) => String(n).padStart(2, '0');
  return h > 0 ? `${h}:${zwei(m)}:${zwei(s)}` : `${m}:${zwei(s)}`;
}

// Läuft die Aufnahme laut Startzeit noch? Nach 90 Minuten hat der Rekorder von selbst gestoppt.
export function laeuftNoch(seitMs, jetztMs) {
  if (!Number.isFinite(seitMs) || !Number.isFinite(jetztMs)) return false;
  const vergangen = (jetztMs - seitMs) / 1000;
  return vergangen >= 0 && vergangen < MAX_SEKUNDEN;
}

function ausloesen(link) {
  const a = document.createElement('a');
  a.href = link;
  a.style.display = 'none';
  document.body.appendChild(a);
  a.click();
  a.remove();
}

// Startzeit merken, damit der Knopf nach dem Schließen/Öffnen des Modus (oder Neuladen) weiß, dass es läuft.
export function aufnahmeSeit(jetzt = Date.now()) {
  try {
    const wert = Number(localStorage.getItem(SPEICHER));
    return laeuftNoch(wert, jetzt) ? wert : null;
  } catch { return null; }
}

export function starteAufnahme(jetzt = Date.now()) {
  ausloesen(rekorderLink('start'));
  try { localStorage.setItem(SPEICHER, String(jetzt)); } catch { /* ohne Speicher: Knopf zeigt nur diese Sitzung */ }
  return jetzt;
}

export function stoppeAufnahme() {
  ausloesen(rekorderLink('stopp'));
  try { localStorage.removeItem(SPEICHER); } catch { /* egal */ }
}
