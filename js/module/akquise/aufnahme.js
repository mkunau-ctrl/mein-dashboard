// Aufnahme-Knopf im Gesprächsmodus: startet und stoppt den lokalen Gesprächs-Rekorder auf Marks PC.
// Der Browser kann keine Programme starten. Deshalb ruft er einen Link wie gespraech-rekorder://start auf,
// den Windows an automatisierung/rekorder-link/handler.ps1 weitergibt (einmalig mit registrieren.ps1 angemeldet).
// Ton und Abschrift bleiben lokal auf dem PC (kaltakquise\anrufe), nichts davon geht ins Netz.

export const REKORDER_SCHEMA = 'gespraech-rekorder';
export const MAX_SEKUNDEN = 5400; // der Rekorder beendet sich nach 90 Minuten von selbst
const SPEICHER = 'akq-aufnahme-seit';
const TOKEN_SPEICHER = 'akq-rekorder-token';

// Das Kürzel (32 Hex-Zeichen) liegt nur lokal: auf dem PC in %APPDATA%\gespraechs-rekorder\link-token.txt und
// im Browser in localStorage. Ohne es lehnt der Handler jeden Link ab, so kann keine fremde Webseite die Aufnahme starten.
export function tokenGueltig(token) {
  return typeof token === 'string' && /^[0-9a-f]{32}$/.test(token);
}

export function rekorderLink(aktion, token) {
  if (aktion !== 'start' && aktion !== 'stopp') throw new Error(`Unbekannte Aufnahme-Aktion: ${aktion}`);
  if (!tokenGueltig(token)) throw new Error('Rekorder-Kürzel fehlt oder ist ungültig');
  return `${REKORDER_SCHEMA}://${aktion}?t=${token}`;
}

// Findet in einem Adress-Anhang wie "#/akquise?rekorder=<32 Hex>" das Kürzel (sonst null).
export function tokenAusHash(hash) {
  const m = /[?&#]rekorder=([0-9a-fA-F]{32})(?![0-9a-fA-F])/.exec(String(hash || ''));
  return m ? m[1].toLowerCase() : null;
}

// Beim App-Start: kommt das Kürzel in der Adresse (registrieren.ps1 öffnet das Dashboard so), speichern und
// sofort aus der Adresse entfernen. Der Anhang nach # geht nie an einen Server.
export function uebernimmTokenAusAdresse() {
  try {
    const t = tokenAusHash(location.hash);
    if (!t) return false;
    history.replaceState(null, '', `${location.pathname}${location.search}#/akquise`);
    // Ein schon gespeichertes Kürzel wird nie von einem Link überschrieben (sonst könnte ein fremder Link es austauschen).
    // Nach registrieren.ps1 -NeuesKuerzel das alte im Browser löschen: localStorage.removeItem('akq-rekorder-token').
    if (gespeichertesToken()) return false;
    return speichereToken(t);
  } catch { return false; }
}

export function gespeichertesToken() {
  try {
    const t = (localStorage.getItem(TOKEN_SPEICHER) || '').trim().toLowerCase();
    return tokenGueltig(t) ? t : null;
  } catch { return null; }
}

export function speichereToken(eingabe) {
  const t = String(eingabe || '').trim().toLowerCase();
  if (!tokenGueltig(t)) return false;
  try { localStorage.setItem(TOKEN_SPEICHER, t); } catch { return false; }
  return true;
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
  ausloesen(rekorderLink('start', gespeichertesToken()));
  try { localStorage.setItem(SPEICHER, String(jetzt)); } catch { /* ohne Speicher: Knopf zeigt nur diese Sitzung */ }
  return jetzt;
}

export function stoppeAufnahme() {
  ausloesen(rekorderLink('stopp', gespeichertesToken()));
  try { localStorage.removeItem(SPEICHER); } catch { /* egal */ }
}
