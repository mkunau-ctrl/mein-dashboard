#!/usr/bin/env node
// Versand-Dienst: holt Aufträge aus mail_auftraege (Status "bereit"), erzeugt bei Terminvorlagen den Google-Meet-Link
// (Calendar) und sendet die Mail über Gmail. Läuft nur auf Marks PC. Schlüssel nur in automatisierung/.env:
//   SUPABASE_SERVICE_ROLE_KEY, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN (per google-einrichten.mjs)
// Aufruf: node mail-senden.mjs            (läuft dauerhaft, prüft alle 3 Sekunden)
//         node mail-senden.mjs --einmal   (ein Durchgang, dann Ende)
// Im Log stehen nie Adressen, Betreff oder Text.
import { config } from 'dotenv';
import { createClient } from '@supabase/supabase-js';
import { randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { base64url, ersetzeMeet, istZuAlt, istVertragsMail, mailEmpfaenger, mimeNachricht, kalenderEreignis } from './mail-senden-logik.js';
import { baueVertragPdf, pdfDateiName } from './vertrag-pdf.mjs';
import { istEmail } from '../js/module/akquise/mail-logik.js';

const HIER = dirname(fileURLToPath(import.meta.url));
config({ path: join(HIER, '.env') });

const SUPABASE_URL = 'https://vogztxoaqbnuciboughd.supabase.co';
const DASHBOARD_USER_ID = 'df0b24a6-6a74-4830-995c-84015161dcc3';
const TAKT_MS = 3000;

for (const k of ['SUPABASE_SERVICE_ROLE_KEY', 'GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'GOOGLE_REFRESH_TOKEN']) {
  if (!process.env[k]) { console.error(`Fehlt in automatisierung/.env: ${k}`); process.exit(1); }
}

const supabase = createClient(SUPABASE_URL, process.env.SUPABASE_SERVICE_ROLE_KEY, { auth: { persistSession: false } });
const log = (t) => console.log(`${new Date().toISOString()} ${t}`);

let zugriff = { token: '', bis: 0 };
async function zugriffsToken() {
  if (zugriff.token && Date.now() < zugriff.bis - 60_000) return zugriff.token;
  const r = await fetch('https://oauth2.googleapis.com/token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      client_id: process.env.GOOGLE_CLIENT_ID, client_secret: process.env.GOOGLE_CLIENT_SECRET,
      refresh_token: process.env.GOOGLE_REFRESH_TOKEN, grant_type: 'refresh_token',
    }),
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok || !j.access_token) throw new Error(`Google-Anmeldung fehlgeschlagen (${j.error || r.status}). Bitte google-einrichten.mjs erneut ausführen.`);
  zugriff = { token: j.access_token, bis: Date.now() + (j.expires_in || 3600) * 1000 };
  return zugriff.token;
}

async function google(url, opt = {}) {
  const r = await fetch(url, { ...opt, headers: { Authorization: `Bearer ${await zugriffsToken()}`, 'Content-Type': 'application/json' } });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(`Google ${r.status}: ${j.error?.message || 'Fehler'}`);
  return j;
}

// Der Dienst liest mit dem Hauptschlüssel, deshalb hier ausdrücklich nur eigene, unterschriebene Verträge.
async function vertragsAnhang(vertragId) {
  if (!vertragId) throw new Error('Zum Auftrag fehlt der Vertrag, deshalb kein PDF.');
  const { data: v, error } = await supabase.from('vertraege').select('*')
    .eq('id', vertragId).eq('user_id', DASHBOARD_USER_ID).eq('status', 'unterschrieben').maybeSingle();
  if (error || !v) throw new Error(`Unterschriebener Vertrag nicht gefunden${error ? `: ${error.message}` : ''}.`);
  const daten = await baueVertragPdf({ text: v.text_final, name: v.unterschrift_name, bild: v.unterschrift_bild, unterschriebenAm: v.unterschrieben_am, pruefsumme: v.pruefsumme });
  return { name: pdfDateiName(v.felder?.firma), typ: 'application/pdf', daten };
}

async function bearbeite(a) {
  const an = mailEmpfaenger(a, process.env.MAIL_KOPIE_AN);
  if (!istEmail(an)) throw new Error('Ungültige E-Mail-Adresse.');
  let text = a.text;
  let meet = null;
  if (a.termin_start) {
    const e = await google('https://www.googleapis.com/calendar/v3/calendars/primary/events?conferenceDataVersion=1&sendUpdates=none',
      { method: 'POST', body: JSON.stringify(kalenderEreignis(a, randomUUID())) });
    meet = e.hangoutLink || e.conferenceData?.entryPoints?.find((p) => p.entryPointType === 'video')?.uri || null;
    if (!meet) throw new Error('Google hat keinen Meet-Link geliefert.');
    text = ersetzeMeet(text, meet);
  }
  if (/\{meet\}/.test(text)) throw new Error('Der Text enthält {meet}, aber die Vorlage hat keinen Termin.');
  const anhang = istVertragsMail(a) ? await vertragsAnhang(a.vertrag_id) : null;
  await google('https://gmail.googleapis.com/gmail/v1/users/me/messages/send',
    { method: 'POST', body: JSON.stringify({ raw: base64url(mimeNachricht({ an, betreff: a.betreff, text, anhang, kopie: process.env.MAIL_KOPIE_AN })) }) });
  return meet;
}

async function durchgang() {
  const { data: offen, error } = await supabase.from('mail_auftraege').select('*')
    .eq('user_id', DASHBOARD_USER_ID).eq('status', 'bereit').order('erstellt_am').limit(5);
  if (error) { log(`Abfrage fehlgeschlagen: ${error.message}`); return 0; }
  for (const a of offen) {
    // Auftrag für sich reservieren: nur wer den Status von "bereit" auf "wird_gesendet" setzt, sendet (kein Doppelversand).
    const { data: beansprucht } = await supabase.from('mail_auftraege').update({ status: 'wird_gesendet' })
      .eq('id', a.id).eq('status', 'bereit').select('id');
    if (!beansprucht?.length) continue;
    try {
      // Die eigene Vertragsmeldung wird auch spät noch gesendet (z. B. wenn der PC beim Unterschreiben aus war).
      if (!istVertragsMail(a) && istZuAlt(a)) throw new Error('Auftrag war zu alt und wurde nicht gesendet. Bitte neu senden.');
      const meet = await bearbeite(a);
      await supabase.from('mail_auftraege').update({ status: 'gesendet', gesendet_am: new Date().toISOString(), meet_link: meet }).eq('id', a.id);
      log(`Auftrag ${a.id.slice(0, 8)} gesendet${meet ? ' (mit Meet-Link)' : ''}`);
    } catch (e) {
      await supabase.from('mail_auftraege').update({ status: 'fehler', fehler: String(e.message).slice(0, 300) }).eq('id', a.id);
      log(`Auftrag ${a.id.slice(0, 8)} fehlgeschlagen: ${e.message}`);
    }
  }
  return offen.length;
}

if (process.argv.includes('--einmal')) {
  await durchgang();
} else {
  log('Versand-Dienst läuft.');
  for (;;) {
    try { await durchgang(); } catch (e) { log(`Durchgang abgebrochen: ${e.message}`); }
    await new Promise((r) => setTimeout(r, TAKT_MS));
  }
}
