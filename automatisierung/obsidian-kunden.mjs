#!/usr/bin/env node
// Schreibt Firmen und Gespräche aus Supabase als Notizen in den Obsidian-Vault (einseitig, löscht nie).
//   node automatisierung/obsidian-kunden.mjs            # schreiben
//   node automatisierung/obsidian-kunden.mjs --trocken  # nur anzeigen
// Braucht in automatisierung/.env: SUPABASE_SERVICE_ROLE_KEY, OBSIDIAN_VAULT (optional ENV_DATEI = anderer .env-Pfad).
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { mkdir, readFile, writeFile, access } from 'node:fs/promises';
import { config } from 'dotenv';
import { createClient } from '@supabase/supabase-js';
import { kundenDateiName, baueKundenBlock, mischeKundenNotiz, gespraechDateiName, baueGespraechNotiz } from './obsidian-kunden-logik.js';

const HIER = dirname(fileURLToPath(import.meta.url));
config({ path: process.env.ENV_DATEI || join(HIER, '.env') });

const USER_ID = 'df0b24a6-6a74-4830-995c-84015161dcc3';
const vault = process.env.OBSIDIAN_VAULT;
if (!vault || !process.env.SUPABASE_SERVICE_ROLE_KEY) { console.error('OBSIDIAN_VAULT oder SUPABASE_SERVICE_ROLE_KEY fehlt in .env.'); process.exit(2); }
const trocken = process.argv.includes('--trocken');
const client = createClient('https://vogztxoaqbnuciboughd.supabase.co', process.env.SUPABASE_SERVICE_ROLE_KEY, { auth: { persistSession: false } });

const lies = async (p) => { try { return await readFile(p, 'utf8'); } catch { return null; } };
const gibtEs = async (p) => { try { await access(p); return true; } catch { return false; } };

const { data: firmen, error: e1 } = await client.from('akquise_firmen').select('*').eq('user_id', USER_ID);
const { data: anrufe, error: e2 } = await client.from('akquise_anrufe').select('*').eq('user_id', USER_ID);
if (e1 || e2) { console.error(e1 ?? e2); process.exit(1); }

const proFirma = new Map();
for (const a of anrufe) (proFirma.get(a.firma_id) ?? proFirma.set(a.firma_id, []).get(a.firma_id)).push(a);
await mkdir(join(vault, 'Akquise', 'Firmen'), { recursive: true });
await mkdir(join(vault, 'Akquise', 'Gespräche'), { recursive: true });

let kunden = 0, neuG = 0, geaendert = 0;
for (const f of firmen) {
  const liste = proFirma.get(f.id) ?? [];
  const pfad = join(vault, 'Akquise', 'Firmen', `${kundenDateiName(f.firma)}.md`);
  const alt = await lies(pfad);
  const neu = mischeKundenNotiz(alt, baueKundenBlock(f, liste), f);
  kunden++;
  if (neu !== alt) { geaendert++; if (!trocken) await writeFile(pfad, neu, 'utf8'); }
  for (const a of liste) {
    const gp = join(vault, 'Akquise', 'Gespräche', gespraechDateiName(a, f));
    if (await gibtEs(gp)) continue; // nie überschreiben
    neuG++;
    if (!trocken) await writeFile(gp, baueGespraechNotiz(a, f), 'utf8');
  }
}
console.log(`${trocken ? '[Trockenlauf] ' : ''}Kunden: ${kunden} Firmen, ${geaendert} geändert; Gespräche neu: ${neuG}.`);
