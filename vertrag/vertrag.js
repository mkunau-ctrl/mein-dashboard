// Kundenseite für den Vertrag: lesen, Änderungen live sehen, mit dem Finger unterschreiben. Kein Login, nur der Token im Link.
// Spricht ausschließlich die zwei Funktionen vertrag_lesen / vertrag_unterschreiben an (die Tabelle ist gesperrt).
const SUPABASE_URL = 'https://vogztxoaqbnuciboughd.supabase.co';
const SUPABASE_ANON_KEY = 'sb_publishable_zTN1v_De9oUhYNCstYf9nA_0dEaD8Y-';
const TAKT_MS = 2000;

const $ = (id) => document.getElementById(id);
const token = decodeURIComponent(location.hash.slice(1));
let version = 0;
let letzterText = null;
let status = '';
let sendet = false;

async function rpc(name, body) {
  const r = await fetch(`${SUPABASE_URL}/rest/v1/rpc/${name}`, {
    method: 'POST',
    headers: { apikey: SUPABASE_ANON_KEY, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const j = await r.json().catch(() => null);
  if (!r.ok) throw new Error(j?.message || 'Das hat nicht geklappt. Bitte versuchen Sie es noch einmal.');
  return j;
}

function banner(text, art = '') {
  const b = $('banner');
  b.hidden = !text;
  b.className = `banner ${art}`;
  b.textContent = text || '';
}

async function sha256Hex(text) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].map((x) => x.toString(16).padStart(2, '0')).join('');
}

async function zeige(v) {
  if (!v) {
    banner('Dieser Link ist ungültig. Bitte fragen Sie nach einem neuen.', 'warn');
    $('papier').hidden = true; $('formular').hidden = true;
    return false;
  }
  status = v.status;
  if (v.status === 'abgelaufen') { banner('Dieser Link ist abgelaufen. Bitte fragen Sie nach einem neuen.', 'warn'); $('papier').hidden = true; $('formular').hidden = true; return false; }
  if (v.status === 'zurueckgezogen') { banner('Dieser Vertrag wurde zurückgezogen.', 'warn'); $('papier').hidden = true; $('formular').hidden = true; return false; }
  version = v.version;
  $('papier').hidden = false;
  if (v.text !== letzterText) { $('text').textContent = v.text; letzterText = v.text; }
  if (v.status === 'entwurf') {
    banner('Entwurf: Der Vertrag wird gerade mit Ihnen besprochen. Änderungen erscheinen hier automatisch. Unterschreiben können Sie, sobald er freigegeben ist.');
    $('formular').hidden = true;
  } else if (v.status === 'freigegeben') {
    banner('Der Vertrag ist freigegeben. Bitte lesen und unten unterschreiben.', 'gut');
    $('formular').hidden = false;
    pad.groesse();
  } else if (v.status === 'unterschrieben') {
    const wann = v.unterschrieben_am ? new Date(v.unterschrieben_am).toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' }) : '';
    const lokal = await sha256Hex(v.text);
    banner(`Unterschrieben von ${v.name || ''}${wann ? ` am ${wann}` : ''}. Prüfsumme ${lokal === v.pruefsumme ? 'stimmt' : 'STIMMT NICHT'}: ${String(v.pruefsumme || '').slice(0, 16)} …`, lokal === v.pruefsumme ? 'gut' : 'warn');
    $('formular').hidden = true;
    $('druck').hidden = false;
    return false;
  }
  return true;
}

// ---- Unterschriftenfeld ----
const pad = (() => {
  const c = $('pad');
  const ctx = c.getContext('2d');
  let malt = false;
  let gezeichnet = false;
  const groesse = () => {
    if (gezeichnet) return;
    const dpr = window.devicePixelRatio || 1;
    const b = c.getBoundingClientRect();
    if (!b.width) return;
    c.width = Math.round(b.width * dpr); c.height = Math.round(b.height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.lineWidth = 2.5; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.strokeStyle = '#0b1530';
  };
  const punkt = (e) => { const b = c.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
  c.addEventListener('pointerdown', (e) => { malt = true; c.setPointerCapture(e.pointerId); const [x, y] = punkt(e); ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + 0.01, y); ctx.stroke(); gezeichnet = true; e.preventDefault(); });
  c.addEventListener('pointermove', (e) => { if (!malt) return; const [x, y] = punkt(e); ctx.lineTo(x, y); ctx.stroke(); e.preventDefault(); });
  const ende = () => { malt = false; };
  c.addEventListener('pointerup', ende); c.addEventListener('pointercancel', ende);
  return {
    groesse,
    leer: () => !gezeichnet,
    leeren: () => { gezeichnet = false; groesse(); ctx.clearRect(0, 0, c.width, c.height); },
    bild: () => c.toDataURL('image/png'),
  };
})();

$('leeren').addEventListener('click', () => pad.leeren());
$('drucken').addEventListener('click', () => window.print());

$('formular').addEventListener('submit', async (e) => {
  e.preventDefault();
  const fehler = $('fehler');
  fehler.textContent = '';
  const name = $('name').value.trim();
  if (name.length < 2) { fehler.textContent = 'Bitte tragen Sie Ihren vollen Namen ein.'; return; }
  if (pad.leer()) { fehler.textContent = 'Bitte unterschreiben Sie im Feld mit dem Finger.'; return; }
  if (!$('gelesen').checked) { fehler.textContent = 'Bitte bestätigen Sie, dass Sie den Vertrag gelesen haben.'; return; }
  sendet = true; $('senden').disabled = true;
  try {
    await rpc('vertrag_unterschreiben', { p_token: token, p_version: version, p_name: name, p_bild: pad.bild() });
    await zeige(await rpc('vertrag_lesen', { p_token: token }));
  } catch (err) {
    fehler.textContent = err.message;
  } finally {
    sendet = false; $('senden').disabled = false;
  }
});

async function lauf() {
  for (;;) {
    if (!sendet) {
      try {
        const weiter = await zeige(token.length >= 32 ? await rpc('vertrag_lesen', { p_token: token }) : null);
        if (!weiter) return;
      } catch { banner('Keine Verbindung. Die Seite versucht es gleich noch einmal.', 'warn'); }
    }
    await new Promise((r) => setTimeout(r, TAKT_MS));
  }
}
lauf();
