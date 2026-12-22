// Vertrag im Gesprächsmodus und im Steckbrief: Felder live bearbeiten, QR-Code zeigen, freigeben.
// Der Kunde sieht den Vertrag unter vertrag/#<token> (eigene Seite, ohne Login) und unterschreibt dort mit dem Finger.
import { esc } from './markdown.js';
import { heuteIso } from './logik.js';
import qrcode from '../../vendor/qrcode.mjs';
import { ladeVertrag, legeVertragAn, aendereVertrag } from './daten.js';
import { istEmail, bereinigeEmail } from './mail-logik.js';
import {
  vertragVorlage, felderStandard, baueVertragText, freigabeProbleme, neuerToken, vertragsLink, istLokal, vertragStatusText,
} from './vertrag-logik.js';

const MEINE_ADRESSE = 'akquise_meine_adresse';
const MEINE_ANSCHRIFT = 'akquise_meine_anschrift';

export function vertragHtml(firma, zustand) {
  const vorlage = vertragVorlage(zustand.texte);
  return `
    <section class="akq-karte akq-vertrag" data-vertrag>
      <h2>Vertrag</h2>
      ${vorlage ? '<div data-vertrag-inhalt><p class="lade">Lädt …</p></div>' : '<p class="lade">Keine Vertragsvorlage (Schlüssel „vertrag_1“) gefunden.</p>'}
    </section>`;
}

function qrSvg(text) {
  const q = qrcode(0, 'M');
  q.addData(text);
  q.make();
  return q.createSvgTag({ cellSize: 6, margin: 3, scalable: true });
}

const FELDER = [
  ['anbieter_anschrift', 'Deine Anschrift (steht im Vertrag)', 'text'],
  ['ansprechperson', 'Ansprechperson (Unterzeichner)', 'text'],
  ['leistungen', 'Leistungen', 'textarea'],
  ['einmalig', 'Einmalig netto (€)', 'zahl'],
  ['monatlich', 'Monatlich netto (€)', 'zahl'],
  ['laufzeit', 'Laufzeit (Monate)', 'zahl'],
  ['kuendigung', 'Kündigungsfrist (Monate)', 'zahl'],
  ['start', 'Start', 'date'],
];

export function verbindeVertrag(el, firma, zustand) {
  const wurzel = el.querySelector('[data-vertrag]');
  const vorlage = vertragVorlage(zustand.texte);
  const inhalt = wurzel?.querySelector('[data-vertrag-inhalt]');
  if (!wurzel || !vorlage || !inhalt) return;
  let vertrag = null;
  let timer = null;
  let speichert = Promise.resolve();

  const meineAdresse = () => bereinigeEmail(localStorage.getItem(MEINE_ADRESSE) || '');

  const zeichne = () => {
    if (!vertrag) {
      inhalt.innerHTML = `
        <p class="akq-klein">Im Call Preis und Parameter festlegen. Der Kunde scannt einen QR-Code und sieht jede Änderung sofort. Unterschreiben kann er erst nach deiner Freigabe.</p>
        <label class="akq-feld"><span>Meine Adresse (Bestätigung, wenn unterschrieben)</span>
          <input type="email" inputmode="email" autocomplete="off" autocapitalize="off" spellcheck="false" data-v-meine value="${esc(meineAdresse())}" placeholder="ich@beispiel.de"></label>
        <p class="akq-meldung" role="status" data-v-meldung></p>
        <div class="akq-knoepfe"><button type="button" data-v-neu>Vertrag starten</button></div>`;
      return;
    }
    const f = vertrag.felder || {};
    const gesperrt = vertrag.status === 'unterschrieben';
    const link = vertragsLink(location.href, vertrag.token);
    inhalt.innerHTML = `
      <p class="akq-vertrag-status" data-v-status></p>
      <div class="akq-vertrag-qr" data-v-qr>
        <div class="akq-vertrag-svg" data-v-svg></div>
        <div class="akq-vertrag-link">
          <p class="akq-klein">Der Kunde scannt den Code oder bekommt den Link:</p>
          <input type="text" readonly data-v-link value="${esc(link)}" aria-label="Link für den Kunden">
          <div class="akq-knoepfe"><button type="button" class="knopf-neutral" data-v-kopieren>Link kopieren</button></div>
          ${istLokal(location.href) ? '<p class="akq-meldung">Achtung: Du bist auf einer lokalen Adresse. Der Kunde kann diesen Link nicht öffnen. Öffne das Dashboard über die Vercel-Adresse.</p>' : ''}
        </div>
      </div>
      <div class="akq-vertrag-felder">
        ${FELDER.map(([schluessel, titel, art]) => `
          <label class="akq-feld"><span>${esc(titel)}</span>
            ${art === 'textarea'
    ? `<textarea rows="4" data-v-feld="${schluessel}" ${gesperrt ? 'disabled' : ''}>${esc(f[schluessel] || '')}</textarea>`
    : `<input type="${art === 'date' ? 'date' : 'text'}" ${art === 'zahl' ? 'inputmode="decimal"' : ''} data-v-feld="${schluessel}" value="${esc(f[schluessel] || '')}" ${gesperrt ? 'disabled' : ''}>`}
          </label>`).join('')}
      </div>
      <details class="akq-vertrag-text"><summary>Vertragstext ansehen</summary><pre data-v-text>${esc(vertrag.text_final)}</pre></details>
      <p class="akq-meldung" role="status" data-v-meldung></p>
      <div class="akq-knoepfe" data-v-knoepfe>
        ${gesperrt ? '' : vertrag.status === 'freigegeben'
    ? '<button type="button" data-v-zurueck>Zurück zum Entwurf</button>'
    : '<button type="button" data-v-freigeben>Zum Unterschreiben freigeben</button>'}
        ${gesperrt ? '' : '<button type="button" class="knopf-neutral" data-v-zurueckziehen>Zurückziehen</button>'}
      </div>`;
    inhalt.querySelector('[data-v-svg]').innerHTML = qrSvg(link);
    zeigeStatus();
  };

  const q = (n) => inhalt.querySelector(`[data-v-${n}]`);
  const meldung = (t) => { const m = q('meldung'); if (m) m.textContent = t; };
  const zeigeStatus = () => { const s = q('status'); if (s) s.textContent = vertragStatusText(vertrag); };

  const felderAusMaske = () => {
    const f = { ...(vertrag?.felder || {}) };
    inhalt.querySelectorAll('[data-v-feld]').forEach((i) => { f[i.dataset.vFeld] = i.value; });
    return f;
  };

  // Änderungen gehen leicht verzögert raus (Tippen), der Kunde sieht sie beim nächsten Abruf (alle 2 Sekunden).
  const speichere = () => {
    clearTimeout(timer);
    meldung('Speichert …');
    timer = setTimeout(() => {
      speichert = speichert.then(async () => {
        try {
          const felder = felderAusMaske();
          const text = baueVertragText(vorlage.roh, felder, heuteIso());
          vertrag = await aendereVertrag(vertrag.id, { felder, text_final: text });
          q('text').textContent = vertrag.text_final;
          zeigeStatus();
          meldung('Gespeichert. Der Kunde sieht es jetzt.');
        } catch (e) { meldung(e.message); }
      });
    }, 600);
  };

  const setzeStatus = async (status) => {
    await speichert;
    clearTimeout(timer);
    const felder = felderAusMaske();
    const text = baueVertragText(vorlage.roh, felder, heuteIso());
    if (status === 'freigegeben') {
      const probleme = freigabeProbleme(felder, text);
      if (probleme.length) { meldung(`Noch nicht freigabefähig: ${probleme.join(', ')}.`); return; }
    }
    try {
      vertrag = await aendereVertrag(vertrag.id, { felder, text_final: text, status });
      if (status === 'zurueckgezogen') { vertrag = null; }
      zeichne();
      if (vertrag) meldung(status === 'freigegeben' ? 'Freigegeben. Der Kunde kann unterschreiben.' : '');
    } catch (e) { meldung(e.message); }
  };

  // Solange der Vertrag offen ist, prüfen wir, ob der Kunde unterschrieben hat.
  const beobachte = async () => {
    for (let i = 0; i < 1800 && wurzel.isConnected; i += 1) {
      await new Promise((r) => setTimeout(r, 2500));
      if (!vertrag || vertrag.status === 'unterschrieben') return;
      try {
        const neu = await ladeVertrag(firma.id);
        if (neu && neu.id === vertrag.id && neu.status === 'unterschrieben') {
          vertrag = neu;
          zeichne();
          meldung('Der Kunde hat unterschrieben.');
          return;
        }
      } catch { /* nächster Versuch */ }
    }
  };

  inhalt.addEventListener('click', async (e) => {
    const knopf = e.target.closest('button');
    if (!knopf) return;
    if (knopf.matches('[data-v-neu]')) {
      const an = bereinigeEmail(q('meine').value);
      if (an && !istEmail(an)) { meldung('Die E-Mail-Adresse sieht nicht richtig aus.'); return; }
      localStorage.setItem(MEINE_ADRESSE, an);
      knopf.disabled = true;
      try {
        const felder = felderStandard(firma, localStorage.getItem(MEINE_ANSCHRIFT) || '');
        vertrag = await legeVertragAn({
          firma_id: firma.id, token: neuerToken(), felder, text_final: baueVertragText(vorlage.roh, felder, heuteIso()),
          benachrichtigung_an: an || null,
        });
        zeichne();
        beobachte();
      } catch (err) { meldung(err.message); knopf.disabled = false; }
    } else if (knopf.matches('[data-v-freigeben]')) await setzeStatus('freigegeben');
    else if (knopf.matches('[data-v-zurueck]')) await setzeStatus('entwurf');
    else if (knopf.matches('[data-v-zurueckziehen]')) await setzeStatus('zurueckgezogen');
    else if (knopf.matches('[data-v-kopieren]')) {
      try { await navigator.clipboard.writeText(q('link').value); meldung('Link kopiert.'); } catch { q('link').select(); meldung('Link markiert, bitte kopieren.'); }
    }
  });
  inhalt.addEventListener('input', (e) => {
    if (!e.target.matches('[data-v-feld]')) return;
    if (e.target.dataset.vFeld === 'anbieter_anschrift') localStorage.setItem(MEINE_ANSCHRIFT, e.target.value);
    speichere();
  });

  ladeVertrag(firma.id).then((v) => {
    vertrag = v;
    zeichne();
    if (vertrag && vertrag.status !== 'unterschrieben') beobachte();
  }).catch((e) => { inhalt.innerHTML = `<p class="akq-meldung">${esc(e.message)}</p>`; });
}
