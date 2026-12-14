// TalkMe-Kosten live auf Home: was die Spracherkennung (ElevenLabs) und die KI-Glättung/Prompts (OpenRouter) heute, in 7 Tagen und im Monat gekostet haben.
// TalkMe meldet jedes Diktat nur als Zahl (Cent, Art, Menge) an die Tabelle talkme_kosten, nie Text oder Audio.
import { supabase } from '../../supabase.js';
import { ARTEN, ladeAb, summen, formatiereKosten, vorZeit } from './talkme-kosten-logik.js';

function esc(s) { return String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }

async function lade() {
  const { data, error } = await supabase.from('talkme_kosten').select('zeit, art, cent, menge')
    .gte('zeit', ladeAb()).order('zeit', { ascending: false }).limit(5000);
  if (error) throw error;
  return data || [];
}

function html(s) {
  const l = s.letzte;
  const arten = Object.entries(ARTEN).filter(([id]) => s.proArtHeute[id] > 0)
    .map(([id, name]) => `${name} ${formatiereKosten(s.proArtHeute[id])}`).join(' · ');
  return `
    <div class="section-head"><h2>TalkMe-Kosten</h2><span class="akq-klein tk-live">live</span></div>
    <div class="stat-grid stat-grid-drei">
      <div class="stat"><div class="stat-lbl">Heute</div><div class="stat-val">${formatiereKosten(s.heute)}</div></div>
      <div class="stat"><div class="stat-lbl">7 Tage</div><div class="stat-val">${formatiereKosten(s.woche)}</div></div>
      <div class="stat"><div class="stat-lbl">Monat</div><div class="stat-val">${formatiereKosten(s.monat)}</div></div>
    </div>
    <p class="akq-klein">${s.anzahlHeute ? `${s.anzahlHeute} Meldung${s.anzahlHeute === 1 ? '' : 'en'} heute${arten ? ` · ${esc(arten)}` : ''}` : 'Heute noch nichts diktiert'}${l ? ` · zuletzt ${esc(ARTEN[l.art] || l.art)} ${esc(formatiereKosten(l.cent))}, ${esc(vorZeit(l.zeit))}` : ''}</p>`;
}

export async function zeigeTalkmeKosten(el) {
  if (!el) return;
  let zeilen = [];
  const male = () => { if (el.isConnected) el.innerHTML = html(summen(zeilen)); };
  const neu = async () => {
    try { zeilen = await lade(); male(); } catch (e) { if (el.isConnected) el.innerHTML = `<p class="akq-klein">TalkMe-Kosten nicht ladbar: ${esc(e.message || e)}</p>`; }
  };
  el.innerHTML = '<p class="lade">Lade TalkMe-Kosten …</p>';
  await neu();
  // Live: jede neue Zeile sofort, dazu alle 15 s die Zeitangaben auffrischen und zur Sicherheit neu laden.
  const kanal = supabase.channel(`talkme-kosten-${Math.random().toString(36).slice(2)}`)
    .on('postgres_changes', { event: 'INSERT', schema: 'public', table: 'talkme_kosten' }, (p) => {
      if (p.new) { zeilen = [p.new, ...zeilen]; male(); }
    }).subscribe();
  const takt = setInterval(() => {
    if (!el.isConnected) { clearInterval(takt); supabase.removeChannel(kanal); return; }
    neu();
  }, 15000);
}
