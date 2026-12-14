#!/usr/bin/env node
// Einmalig: meldet Marks Google-Konto für den Versand-Dienst an und schreibt GOOGLE_REFRESH_TOKEN in automatisierung/.env.
// Vorher in .env eintragen: GOOGLE_CLIENT_ID und GOOGLE_CLIENT_SECRET (OAuth-Client vom Typ "Desktop-App").
// Rechte: nur Kalendereinträge anlegen und E-Mails senden. Der Token wird nie ausgegeben.
import { config } from 'dotenv';
import http from 'node:http';
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { execFile } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ENV = join(dirname(fileURLToPath(import.meta.url)), '.env');
config({ path: ENV });
const { GOOGLE_CLIENT_ID: id, GOOGLE_CLIENT_SECRET: geheim } = process.env;
if (!id || !geheim) { console.error('Trage zuerst GOOGLE_CLIENT_ID und GOOGLE_CLIENT_SECRET in automatisierung/.env ein.'); process.exit(1); }

const SCOPES = ['https://www.googleapis.com/auth/calendar.events', 'https://www.googleapis.com/auth/gmail.send'].join(' ');
const zustand = Math.random().toString(36).slice(2);

const server = http.createServer(async (req, res) => {
  const u = new URL(req.url, 'http://127.0.0.1');
  if (u.pathname !== '/') { res.writeHead(404).end(); return; }
  if (u.searchParams.get('state') !== zustand || !u.searchParams.get('code')) { res.writeHead(400).end('Ungültige Anfrage.'); return; }
  try {
    const r = await fetch('https://oauth2.googleapis.com/token', {
      method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({ code: u.searchParams.get('code'), client_id: id, client_secret: geheim, redirect_uri: umleitung, grant_type: 'authorization_code' }),
    });
    const j = await r.json();
    if (!j.refresh_token) throw new Error(j.error_description || 'Google hat keinen Refresh-Token geliefert.');
    let inhalt = existsSync(ENV) ? readFileSync(ENV, 'utf8') : '';
    inhalt = /^GOOGLE_REFRESH_TOKEN=.*$/m.test(inhalt) ? inhalt.replace(/^GOOGLE_REFRESH_TOKEN=.*$/m, `GOOGLE_REFRESH_TOKEN=${j.refresh_token}`) : `${inhalt.replace(/\s*$/, '\n')}GOOGLE_REFRESH_TOKEN=${j.refresh_token}\n`;
    writeFileSync(ENV, inhalt);
    res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' }).end('Fertig. Du kannst dieses Fenster schließen.');
    console.log('Fertig: GOOGLE_REFRESH_TOKEN steht jetzt in automatisierung/.env.');
  } catch (e) {
    res.writeHead(500, { 'Content-Type': 'text/plain; charset=utf-8' }).end('Fehlgeschlagen, siehe Terminal.');
    console.error(e.message);
  }
  server.close();
});

let umleitung = '';
server.listen(0, '127.0.0.1', () => {
  umleitung = `http://127.0.0.1:${server.address().port}`;
  const url = 'https://accounts.google.com/o/oauth2/v2/auth?' + new URLSearchParams({
    client_id: id, redirect_uri: umleitung, response_type: 'code', scope: SCOPES, access_type: 'offline', prompt: 'consent', state: zustand,
  });
  console.log('Öffne im Browser (falls es sich nicht von selbst öffnet):\n' + url);
  execFile('rundll32', ['url.dll,FileProtocolHandler', url], () => {});
});
