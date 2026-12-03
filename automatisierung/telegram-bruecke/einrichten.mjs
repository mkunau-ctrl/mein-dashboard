#!/usr/bin/env node
// Einmalige Einrichtung: wartet auf die erste Nachricht an den Bot, speichert deine Chat-ID in automatisierung/.env
// (TELEGRAM_CHAT_ID) und antwortet "Verbunden". Braucht TELEGRAM_BOT_TOKEN in der .env (optional ENV_DATEI).
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { readFile, writeFile } from 'node:fs/promises';
import { config } from 'dotenv';
import { setzeEnvZeile } from './logik.js';

const HIER = dirname(fileURLToPath(import.meta.url));
const ENV = process.env.ENV_DATEI || join(HIER, '..', '.env');
config({ path: ENV, quiet: true });
const TOKEN = process.env.TELEGRAM_BOT_TOKEN;
if (!TOKEN) { console.error('TELEGRAM_BOT_TOKEN fehlt in automatisierung/.env'); process.exit(2); }
const API = `https://api.telegram.org/bot${TOKEN}`;
const tg = async (m, body = {}) => {
  const j = await (await fetch(`${API}/${m}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })).json();
  if (!j.ok) throw new Error(`Telegram ${m}: ${j.description}`);
  return j.result;
};

const ich = await tg('getMe');
console.log(`Bot gefunden: @${ich.username}. Schreibe ihm jetzt in Telegram eine Nachricht (z. B. "hallo") ...`);
let offset = 0;
for (;;) {
  const ups = await tg('getUpdates', { offset, timeout: 25, allowed_updates: ['message'] });
  for (const u of ups) {
    offset = u.update_id + 1;
    const chat = u.message?.chat;
    if (chat?.type !== 'private') continue;
    const alt = await readFile(ENV, 'utf8').catch(() => '');
    await writeFile(ENV, setzeEnvZeile(alt, 'TELEGRAM_CHAT_ID', String(chat.id)), 'utf8');
    await tg('sendMessage', { chat_id: chat.id, text: 'Verbunden ✅\nBefehle: /status, /erinnere morgen 14:30 Anna anrufen, /firma Name' });
    console.log('Fertig: Chat-ID gespeichert. Du kannst die Brücke jetzt starten.');
    process.exit(0);
  }
}
