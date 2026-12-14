// Kleiner Abruf des lokalen Assistenten (nur 127.0.0.1, nur mit dem Rekorder-Kürzel). Gemeinsam für den Gesprächsmodus
// und die Startseite. Gibt null zurück, wenn der Dienst nicht erreichbar ist oder nicht antwortet.
import { DIENST_ADRESSE } from './dienst-logik.js';

const ZEITLIMIT_MS = 2500;

export async function hole(pfad, token, body) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), ZEITLIMIT_MS);
  try {
    const r = await fetch(`${DIENST_ADRESSE}${pfad}`, {
      method: body ? 'POST' : 'GET',
      headers: { 'X-Rekorder': token, ...(body ? { 'Content-Type': 'application/json' } : {}) },
      body: body ? JSON.stringify(body) : undefined,
      signal: ctrl.signal,
      cache: 'no-store',
    });
    return r.ok ? await r.json() : null;
  } catch { return null; } finally { clearTimeout(timer); }
}
