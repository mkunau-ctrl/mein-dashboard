// Holt den Recap vom lokalen Assistenten, legt ihn in Supabase ab und quittiert ihn beim Dienst.
// Wird vom Gesprächsmodus (alle 2 Sekunden mit dem Status) und von der Startseite (beim Öffnen und solange ein Bericht geschrieben wird) benutzt.
import { hole } from './dienst.js';
import { gespeichertesToken } from './aufnahme.js';
import { bereinigeStatus } from './dienst-logik.js';
import { BERICHT_SPEICHER } from './bericht.js';
import { speichereBericht } from './daten.js';

let laeuft = false;

function schonGespeichert(erzeugt) {
  try { return localStorage.getItem(BERICHT_SPEICHER) === String(erzeugt); } catch { return false; }
}
function merkeGespeichert(erzeugt) {
  try { localStorage.setItem(BERICHT_SPEICHER, String(erzeugt)); } catch { /* egal: dann nur doppelte Absicherung weniger */ }
}

// status: bereinigter Status des Dienstes. Gibt { gespeichert, neueKarten, fehler, anruf, termin, eintragFehler, bericht } zurück,
// oder null wenn nichts zu tun war.
export async function uebernimmBericht(status, token) {
  if (!status || !status.bericht || status.berichtStand !== 'fertig' || !token || laeuft) return null;
  laeuft = true;
  try {
    let ergebnis = { gespeichert: false, neueKarten: 0, fehler: '', anruf: false, termin: false, eintragFehler: '', bericht: status.bericht };
    if (!schonGespeichert(status.bericht.erzeugt)) {
      try {
        const r = await speichereBericht(status.bericht);
        merkeGespeichert(status.bericht.erzeugt);
        ergebnis = { gespeichert: true, neueKarten: r.neueKarten, fehler: r.kartenFehler, anruf: r.anruf, termin: r.termin,
          eintragFehler: r.eintragFehler, bericht: status.bericht };
      } catch (e) {
        return { gespeichert: false, neueKarten: 0, fehler: e.message, anruf: false, termin: false, eintragFehler: '', bericht: status.bericht };  // nicht quittieren: nächster Takt versucht es erneut
      }
    }
    await hole('/bericht-erhalten', token, { nr: status.berichtNr });
    return ergebnis;
  } finally { laeuft = false; }
}

// Einmal nachsehen (Startseite): gibt den bereinigten Status zurück (oder null, wenn der Dienst nicht antwortet) und das Ergebnis.
export async function pruefeBerichtImDienst() {
  const token = gespeichertesToken();
  if (!token) return { status: null, ergebnis: null };
  const roh = await hole('/status', token);
  const status = roh ? bereinigeStatus(roh) : null;
  const ergebnis = status ? await uebernimmBericht(status, token) : null;
  return { status, ergebnis };
}
