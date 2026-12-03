#!/usr/bin/env node
// Telegram-Brücke (läuft auf Marks PC, Long Polling, kein offener Port).
// Bedient nur Marks Chat. Befehle: /status, /erinnere <Text>, /firma <Name>. Freigaben und neue Meldungen kommen ungefragt.
// Braucht in automatisierung/.env: SUPABASE_SERVICE_ROLE_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID (optional ENV_DATEI).
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { readFile, writeFile } from 'node:fs/promises';
import { config } from 'dotenv';
import { createClient } from '@supabase/supabase-js';
import { parseBefehl, parseErinnerung, formatStatus, formatFirma, findeFirmen, formatAnrufMeldung, istErlaubt } from './logik.js';

const HIER = dirname(fileURLToPath(import.meta.url));
config({ path: process.env.ENV_DATEI || join(HIER, '..', '.env'), quiet: true });

const USER_ID = 'df0b24a6-6a74-4830-995c-84015161dcc3';
const TOKEN = process.env.TELEGRAM_BOT_TOKEN;
const CHAT = (process.env.TELEGRAM_CHAT_ID ?? '').trim();
if (!TOKEN || !process.env.SUPABASE_SERVICE_ROLE_KEY) { console.error('TELEGRAM_BOT_TOKEN oder SUPABASE_SERVICE_ROLE_KEY fehlt in .env.'); process.exit(2); }

const db = createClient('https://vogztxoaqbnuciboughd.supabase.co', process.env.SUPABASE_SERVICE_ROLE_KEY, { auth: { persistSession: false } });
const API = `https://api.telegram.org/bot${TOKEN}`;
const ZUSTAND = join(HIER, 'zustand.json');

const tg = async (methode, body = {}) => {
  const r = await fetch(`${API}/${methode}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  const j = await r.json();
  if (!j.ok) throw new Error(`Telegram ${methode}: ${j.description}`);
  return j.result;
};
const sende = (text, extra = {}) => tg('sendMessage', { chat_id: CHAT, text, ...extra });
const heuteIso = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };

const HILFE = 'Befehle:\n/status – was steht an\n/erinnere morgen 14:30 Anna anrufen – Termin oder To-do\n/firma Name – Kurzsteckbrief';

async function status() {
  const h = heuteIso();
  const [t, a, d] = await Promise.all([
    db.from('termine').select('titel,faellig_am,uhrzeit').eq('user_id', USER_ID).eq('erledigt', false).gte('faellig_am', h).order('faellig_am').limit(8),
    db.from('akquise_firmen').select('firma,wiedervorlage,naechster_schritt').eq('user_id', USER_ID).lte('wiedervorlage', h).order('wiedervorlage').limit(10),
    db.from('todos').select('text,faellig').eq('user_id', USER_ID).eq('erledigt', false).order('faellig', { nullsFirst: false }).limit(10),
  ]);
  return formatStatus({ termine: t.data ?? [], anrufe: a.data ?? [], todos: d.data ?? [] });
}

async function erinnere(arg) {
  const e = parseErinnerung(arg, new Date());
  if (!e) return 'Bitte so: /erinnere morgen 14:30 Anna anrufen (Text fehlt).';
  if (e.datum) {
    const { error } = await db.from('termine').insert({ user_id: USER_ID, titel: e.titel, faellig_am: e.datum, uhrzeit: e.uhrzeit, quelle: 'manuell' });
    return error ? `Fehler: ${error.message}` : `📅 Termin angelegt: ${e.datum}${e.uhrzeit ? ' ' + e.uhrzeit : ''} ${e.titel}`;
  }
  const { error } = await db.from('todos').insert({ user_id: USER_ID, text: e.titel });
  return error ? `Fehler: ${error.message}` : `✅ To-do angelegt: ${e.titel}`;
}

async function firma(arg) {
  const { data } = await db.from('akquise_firmen').select('*').eq('user_id', USER_ID);
  const t = findeFirmen(data ?? [], arg);
  if (!arg.trim()) return 'Bitte so: /firma Ahrens';
  if (t.length === 0) return 'Keine Firma gefunden.';
  if (t.length > 1) return 'Mehrere Treffer, bitte genauer:\n' + t.slice(0, 8).map((f) => `• ${f.firma}`).join('\n');
  const { data: an } = await db.from('akquise_anrufe').select('*').eq('user_id', USER_ID).eq('firma_id', t[0].id);
  return formatFirma(t[0], an ?? []);
}

async function behandle(update) {
  if (update.callback_query) {
    const cq = update.callback_query;
    const m = /^fg:([0-9a-f-]{36}):(ja|nein)$/.exec(cq.data ?? '');
    if (m) {
      const { error } = await db.from('freigaben').update({ status: m[2], entschieden_am: new Date().toISOString() })
        .eq('id', m[1]).eq('user_id', USER_ID).eq('status', 'offen');
      await tg('answerCallbackQuery', { callback_query_id: cq.id, text: error ? 'Fehler' : m[2] === 'ja' ? 'Freigegeben' : 'Abgelehnt' });
      if (!error) await tg('editMessageReplyMarkup', { chat_id: CHAT, message_id: cq.message.message_id, reply_markup: { inline_keyboard: [] } });
    }
    return;
  }
  const b = parseBefehl(update.message?.text);
  if (b.art === 'status') return sende(await status());
  if (b.art === 'erinnere') return sende(await erinnere(b.arg));
  if (b.art === 'firma') return sende(await firma(b.arg));
  return sende(HILFE);
}

async function schiebeVor() {
  const { data: fg } = await db.from('freigaben').select('*').eq('user_id', USER_ID).eq('status', 'offen').is('telegram_msg_id', null).limit(5);
  for (const f of fg ?? []) {
    const msg = await sende(`🔐 Freigabe nötig (${f.agent})\n${f.aktion}\n\n${f.text}`, {
      reply_markup: { inline_keyboard: [[{ text: '✅ Ja', callback_data: `fg:${f.id}:ja` }, { text: '❌ Nein', callback_data: `fg:${f.id}:nein` }]] } });
    await db.from('freigaben').update({ telegram_msg_id: msg.message_id }).eq('id', f.id);
  }
  let z = {}; try { z = JSON.parse(await readFile(ZUSTAND, 'utf8')); } catch { /* erster Start */ }
  const seit = z.letzteMeldung ?? new Date().toISOString();
  const { data: ml } = await db.from('meldungen').select('*').eq('user_id', USER_ID).gt('erstellt_am', seit).order('erstellt_am').limit(10);
  for (const m of ml ?? []) await sende(`🔔 ${m.titel}${m.text ? '\n' + m.text : ''}`);
  const neu = ml?.length ? ml[ml.length - 1].erstellt_am : seit;
  const seitAnruf = z.letzterAnruf ?? new Date().toISOString();
  const { data: an } = await db.from('akquise_anrufe').select('*').eq('user_id', USER_ID).gt('erstellt_am', seitAnruf).order('erstellt_am').limit(10);
  let neuAnruf = seitAnruf;
  for (const a of an ?? []) {
    const { data: fi } = await db.from('akquise_firmen').select('firma').eq('id', a.firma_id).maybeSingle();
    await sende(formatAnrufMeldung(a, fi));
    neuAnruf = a.erstellt_am;
  }
  if (neu !== z.letzteMeldung || neuAnruf !== z.letzterAnruf) await writeFile(ZUSTAND, JSON.stringify({ letzteMeldung: neu, letzterAnruf: neuAnruf }), 'utf8');
}

let offset = 0;
console.log(CHAT ? 'Telegram-Brücke läuft.' : 'Einrichtungsmodus: schreibe dem Bot eine Nachricht, die Chat-ID erscheint hier.');
let letzterVorschub = 0;
for (;;) {
  try {
    const ups = await tg('getUpdates', { offset, timeout: 25, allowed_updates: ['message', 'callback_query'] });
    for (const u of ups) {
      offset = u.update_id + 1;
      if (!CHAT) { console.log('Chat-ID:', u.message?.chat?.id); continue; }
      if (!istErlaubt(u, CHAT)) continue; // Fremde werden still ignoriert
      try { await behandle(u); } catch (e) { console.error(e); await sende('Fehler: ' + e.message).catch(() => {}); }
    }
    if (CHAT && Date.now() - letzterVorschub > 30000) { letzterVorschub = Date.now(); await schiebeVor(); }
  } catch (e) {
    console.error(e.message);
    await new Promise((r) => setTimeout(r, 5000));
  }
}
