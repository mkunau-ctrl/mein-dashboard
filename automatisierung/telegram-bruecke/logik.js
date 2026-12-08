// Reine Logik der Telegram-Brücke (kein Netz). Befehle, Datums-Erkennung, Textformate.
const pad = (n) => String(n).padStart(2, '0');
const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const plusTage = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const tag = (s) => String(s ?? '').slice(0, 10);

export function parseBefehl(text) {
  const t = String(text ?? '').trim();
  if (!t.startsWith('/')) return { art: 'unbekannt' };
  const [kopf, ...rest] = t.split(/\s+/);
  const name = kopf.slice(1).replace(/@.*$/, '').toLowerCase();
  const arg = rest.join(' ');
  if (name === 'status') return { art: 'status' };
  if (name === 'erinnere') return { art: 'erinnere', arg };
  if (name === 'firma') return { art: 'firma', arg };
  return { art: 'hilfe' };
}

export function parseErinnerung(arg, heute = new Date()) {
  const tokens = String(arg ?? '').trim().split(/\s+/).filter(Boolean);
  let datum = null; let uhrzeit = null;
  const start = new Date(heute.getFullYear(), heute.getMonth(), heute.getDate());
  const erster = (tokens[0] ?? '').toLowerCase();
  const m = erster.match(/^(\d{1,2})\.(\d{1,2})\.?(\d{4})?$/);
  if (erster === 'heute') { datum = iso(start); tokens.shift(); }
  else if (erster === 'morgen') { datum = iso(plusTage(start, 1)); tokens.shift(); }
  else if (erster === 'übermorgen' || erster === 'uebermorgen') { datum = iso(plusTage(start, 2)); tokens.shift(); }
  else if (m) {
    let d = new Date(m[3] ? Number(m[3]) : start.getFullYear(), Number(m[2]) - 1, Number(m[1]));
    if (!m[3] && d < start) d = new Date(d.getFullYear() + 1, d.getMonth(), d.getDate());
    datum = iso(d); tokens.shift();
  }
  if (datum) {
    if ((tokens[0] ?? '').toLowerCase() === 'um') tokens.shift();
    const z = (tokens[0] ?? '').match(/^(\d{1,2})(?::(\d{2}))?$/);
    if (z && Number(z[1]) < 24 && (z[2] !== undefined || (tokens[1] ?? '').toLowerCase() === 'uhr')) {
      uhrzeit = `${pad(Number(z[1]))}:${z[2] ?? '00'}`;
      tokens.shift();
      if ((tokens[0] ?? '').toLowerCase() === 'uhr') tokens.shift();
    }
  }
  const titel = tokens.join(' ').trim();
  return titel ? { titel, datum, uhrzeit } : null;
}

export function formatStatus({ termine = [], anrufe = [], todos = [] }) {
  if (!termine.length && !anrufe.length && !todos.length) return 'Heute steht nichts an. 🎉';
  const teile = [];
  if (termine.length) teile.push('📅 Termine\n' + termine.map((t) => `• ${tag(t.faellig_am)}${t.uhrzeit ? ' ' + t.uhrzeit : ''} ${t.titel}`).join('\n'));
  if (anrufe.length) teile.push('📞 Fällige Anrufe\n' + anrufe.map((a) => `• ${a.firma}${a.naechster_schritt ? ' – ' + a.naechster_schritt : ''}`).join('\n'));
  if (todos.length) teile.push('✅ Offene To-dos\n' + todos.map((t) => `• ${t.text}${t.faellig ? ' (bis ' + tag(t.faellig) + ')' : ''}`).join('\n'));
  return teile.join('\n\n');
}

export function findeFirmen(liste, name) {
  const q = String(name ?? '').trim().toLowerCase();
  if (!q) return [];
  return liste.filter((f) => String(f.firma ?? '').toLowerCase().includes(q));
}

export function formatFirma(f, anrufe = []) {
  const k = [f.firma, [f.ort, f.branche].filter(Boolean).join(' · '), f.telefon && `Tel: ${f.telefon}`, f.status && `Status: ${f.status}`,
    f.naechster_schritt && `Nächster Schritt: ${f.naechster_schritt}`, f.wiedervorlage && `Wiedervorlage: ${tag(f.wiedervorlage)}`].filter(Boolean);
  const v = [...anrufe].sort((a, b) => String(b.erstellt_am).localeCompare(String(a.erstellt_am))).slice(0, 3)
    .map((a) => `• ${tag(a.erstellt_am)} ${a.ergebnis ?? '?'}${a.notiz ? ': ' + a.notiz : ''}`);
  return k.join('\n') + (v.length ? '\n\nLetzte Anrufe\n' + v.join('\n') : '');
}

export function formatAnrufMeldung(anruf, firma) {
  const z = [`📞 Gespräch gespeichert: ${firma?.firma ?? 'unbekannte Firma'}`];
  if (anruf.ergebnis) z.push(`Ergebnis: ${anruf.ergebnis}`);
  if (anruf.notiz) z.push(String(anruf.notiz).slice(0, 300));
  if (anruf.naechster_schritt) z.push(`Nächster Schritt: ${anruf.naechster_schritt}`);
  if (anruf.wiedervorlage) z.push(`Wiedervorlage: ${tag(anruf.wiedervorlage)}`);
  return z.join('\n');
}

export function istErlaubt(update, erlaubteChatId) {
  const erlaubt = String(erlaubteChatId ?? '').trim();
  if (!erlaubt) return false;
  const id = update?.message?.chat?.id ?? update?.callback_query?.message?.chat?.id;
  return id !== undefined && String(id) === erlaubt;
}

// Setzt oder ersetzt eine KEY=Wert-Zeile in einem .env-Text (für einrichten.mjs/.ps1).
export function setzeEnvZeile(inhalt, key, wert) {
  const zeile = `${key}=${wert}`;
  const zeilen = String(inhalt ?? '').split(/\r?\n/);
  const i = zeilen.findIndex((z) => z.startsWith(`${key}=`));
  if (i >= 0) zeilen[i] = zeile;
  else {
    while (zeilen.length && zeilen[zeilen.length - 1] === '') zeilen.pop();
    zeilen.push(zeile);
  }
  return zeilen.join('\n').replace(/\n*$/, '\n');
}
