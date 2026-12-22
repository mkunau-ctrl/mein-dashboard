// Steckbrief einer Firma: Kopf mit Anruf-Knopf, Ergebnis-Formular, Spickzettel, Problem/Lösung, Verlauf.
import { setzeStatus } from './daten.js';
import {
  statusText, telLink, fuelleVorlage, fragenListe, ergebnisLabel, mitWemLabel, zeitpunktText, datumKurz, heuteIso, uhrBerlin,
} from './logik.js';
import { formularHtml, verbindeFormular } from './formular.js';
import { oeffneGespraech } from './gespraech.js';
import { esc, zuHtml } from './markdown.js';
import { TEL_ICON } from './teile.js';
import { mailHtml, verbindeMail } from './mail.js';
import { vertragHtml, verbindeVertrag } from './vertrag.js';
import { gewaehltAm } from './waehlen.js';
import { gewaehltText } from './logik.js';

function sichereUrl(url) {
  return /^https?:\/\//i.test(String(url || '')) ? url : '';
}

// Neue Angaben aus Formular v2 (alle optional, ältere Anrufe haben sie nicht).
function anrufDetails(a) {
  return [
    a.interesse !== null && a.interesse !== undefined ? `Interesse ${a.interesse} von 3` : '',
    a.dauer_s ? `${Math.max(1, Math.round(a.dauer_s / 60))} Min` : '',
    a.variante ? `Einstieg ${a.variante}` : '',
    a.einwaende?.length ? `Karten: ${a.einwaende.join(', ')}` : '',
  ].filter(Boolean).join(' · ');
}

function verlaufHtml(anrufe) {
  if (!anrufe.length) return '<p class="lade">Noch kein Anruf eingetragen.</p>';
  return `<ol class="akq-verlauf">${anrufe.map((a) => `
    <li><strong>${esc(ergebnisLabel(a.ergebnis))}</strong>${a.mit_wem ? ` · ${esc(mitWemLabel(a.mit_wem))}` : ''}
      <small>${esc(zeitpunktText(a.erstellt_am))}</small>
      ${a.notiz ? `<p>${esc(a.notiz)}</p>` : ''}
      ${a.naechster_schritt || a.wiedervorlage ? `<p class="akq-naechst">Nächster Schritt: ${esc(a.naechster_schritt || '')}${a.wiedervorlage ? ` (${esc(datumKurz(a.wiedervorlage))}${a.rueckruf_um ? ` ${esc(uhrBerlin(a.rueckruf_um))}` : ''})` : ''}</p>` : ''}
      ${anrufDetails(a) ? `<p class="akq-klein">${esc(anrufDetails(a))}</p>` : ''}
    </li>`).join('')}</ol>`;
}

export function zeigeSteckbrief(el, firma, zustand, neuLaden) {
  const heute = heuteIso();
  const personen = [...zustand.firmen].sort((a, b) =>
    (Number(a.rang) || Number.MAX_SAFE_INTEGER) - (Number(b.rang) || Number.MAX_SAFE_INTEGER)
    || String(a.firma || '').localeCompare(String(b.firma || ''), 'de'));
  const personenIndex = personen.findIndex((f) => f.id === firma.id);
  const rangAnzeige = Number(firma.rang) || (personenIndex >= 0 ? personenIndex + 1 : '–');
  const vorherige = personenIndex > 0 ? personen[personenIndex - 1] : null;
  const naechste = personenIndex >= 0 && personenIndex < personen.length - 1 ? personen[personenIndex + 1] : null;
  const anrufe = zustand.anrufe.filter((a) => a.firma_id === firma.id);
  const tel = telLink(firma.telefon);
  const web = sichereUrl(firma.website);
  const spick = zustand.texte.spickzettel ? zuHtml(fuelleVorlage(zustand.texte.spickzettel.inhalt, firma)) : '';
  const fragen = fragenListe(firma.fragen);

  el.innerHTML = `
    <article class="akq-steckbrief">
      <nav class="akq-sb-leiste" aria-label="Zwischen Personen wechseln">
        <a class="link-muted akq-zurueck" href="#/akquise/liste">‹ Liste</a>
        <span class="akq-sb-stelle"><strong>Rang ${rangAnzeige}</strong>${personenIndex >= 0 ? ` · ${personenIndex + 1} von ${personen.length}` : ''}</span>
        <span class="akq-sb-pfeile">
          <button type="button" class="knopf-neutral" data-person-vorher ${vorherige ? '' : 'disabled'} aria-label="Vorherige Person">←</button>
          <button type="button" class="knopf-neutral" data-person-naechste ${naechste ? '' : 'disabled'} aria-label="Nächste Person">→</button>
        </span>
      </nav>
      <header class="akq-karte akq-sb-kopf">
        <p class="akq-oberzeile">#${Number(firma.rang) || ''} · Prio ${esc(firma.prio)} · ${esc(firma.ort || '')}</p>
        <h2>${esc(firma.firma)}</h2>
        <p class="akq-branche">${esc(firma.branche || '')}</p>
        <p class="akq-chef">Chef: <strong>${esc(firma.chef || 'unbekannt')}</strong>${firma.chef_rolle ? ` <small>(${esc(firma.chef_rolle)})</small>` : ''}</p>
        <div class="akq-aktionen">
          ${tel ? `<a class="akq-anrufen" href="${tel}" data-waehlen="${esc(firma.id)}">${TEL_ICON}<span>${esc(firma.telefon)}</span></a>` : ''}
          ${web ? `<a class="chip" href="${esc(web)}" target="_blank" rel="noopener noreferrer">Website</a>` : ''}
        </div>
        ${firma.telefon_hinweis ? `<p class="akq-klein">${esc(firma.telefon_hinweis)}</p>` : ''}
        <p class="akq-status"><span>Stand:</span> ${esc(statusText(firma, heute))}${gewaehltAm(firma) ? ` · ${esc(gewaehltText(gewaehltAm(firma)))}` : ''}${firma.empfang_name ? ` · Empfang: ${esc(firma.empfang_name)}` : ''}</p>
        ${firma.naechster_schritt ? `<p class="akq-klein">Nächster Schritt: ${esc(firma.naechster_schritt)}</p>` : ''}
        <p class="akq-gespeichert" role="status" hidden></p>
        <div class="akq-knoepfe">
          <button type="button" data-ergebnis-oeffnen>Ergebnis eintragen</button>
          <button type="button" class="knopf-neutral nur-breit" data-gespraech title="Alles für den Anruf auf einem Bildschirm">Gesprächsmodus</button>
          ${firma.status === 'termin' ? '<button type="button" class="knopf-neutral" data-kunde>Als Kunde markieren</button>' : ''}
        </div>
      </header>
      ${formularHtml(firma, heute)}
      ${mailHtml(firma, zustand)}
      ${vertragHtml(firma, zustand)}
      <section class="akq-karte akq-kern">
        <h2>Das Problem</h2><p>${esc(firma.problem || '')}</p>
        <h3>Deine KI-Lösung</h3><p>${esc(firma.loesung || '')}</p>
        <h3>Sein Nutzen</h3><p>${esc(firma.nutzen || '')}</p>
      </section>
      ${firma.vorsicht ? `<section class="akq-karte akq-vorsicht"><h2>Vorsicht am Telefon</h2><p>${esc(firma.vorsicht)}</p></section>` : ''}
      ${spick}
      ${fragen.length ? `<section class="akq-karte"><h2>Deine Fragen</h2><ol>${fragen.map((f) => `<li>${esc(f)}</li>`).join('')}</ol></section>` : ''}
      <section class="akq-karte"><h2>Woher du das weißt</h2><p>${esc(firma.befund || '')}</p>
        ${firma.groesse ? `<p class="akq-klein">Größe: ${esc(firma.groesse)}</p>` : ''}
        ${firma.quelle ? `<p class="akq-klein">Quelle: ${esc(firma.quelle)}</p>` : ''}</section>
      <section class="akq-karte"><h2>Verlauf</h2>${verlaufHtml(anrufe)}</section>
    </article>`;

  const vorherKnopf = el.querySelector('[data-person-vorher]');
  const weiterKnopf = el.querySelector('[data-person-naechste]');
  if (vorherige) vorherKnopf.addEventListener('click', () => { location.hash = `#/akquise/firma/${vorherige.id}`; });
  if (naechste) weiterKnopf.addEventListener('click', () => { location.hash = `#/akquise/firma/${naechste.id}`; });

  // Auf dem Touchscreen mit einer klaren horizontalen Geste zur Rang-Nachbarfirma wechseln.
  let wischStart = null;
  const artikel = el.querySelector('.akq-steckbrief');
  artikel.addEventListener('touchstart', (event) => {
    if (event.touches.length !== 1 || event.target.closest('a, button, input, textarea, select, nav, [contenteditable="true"]')) {
      wischStart = null;
      return;
    }
    wischStart = { x: event.touches[0].clientX, y: event.touches[0].clientY };
  }, { passive: true });
  artikel.addEventListener('touchend', (event) => {
    if (!wischStart || event.changedTouches.length !== 1) return;
    const dx = event.changedTouches[0].clientX - wischStart.x;
    const dy = event.changedTouches[0].clientY - wischStart.y;
    wischStart = null;
    if (Math.abs(dx) < 65 || Math.abs(dx) < Math.abs(dy) * 1.35) return;
    const ziel = dx < 0 ? naechste : vorherige;
    if (ziel) location.hash = `#/akquise/firma/${ziel.id}`;
  }, { passive: true });
  artikel.addEventListener('touchcancel', () => { wischStart = null; }, { passive: true });

  verbindeMail(el, firma, zustand);
  verbindeVertrag(el, firma, zustand);
  const form = el.querySelector('#akq-formular');
  el.querySelector('[data-ergebnis-oeffnen]').addEventListener('click', () => {
    form.hidden = false;
    form.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  el.querySelector('[data-gespraech]').addEventListener('click', () => oeffneGespraech(firma, zustand, neuLaden));
  verbindeFormular(form, firma, zustand, heute, async (eingabe, naechste) => {
    // Danach geht es direkt mit der nächsten fälligen Firma weiter (flüssig durchtelefonieren).
    try {
      sessionStorage.setItem('akq-gespeichert', JSON.stringify({
        firma: firma.firma, ergebnis: ergebnisLabel(eingabe.ergebnis), wiedervorlage: eingabe.wiedervorlage || '', weiter: Boolean(naechste),
      }));
    } catch { /* ohne sessionStorage keine Bestätigung */ }
    await neuLaden(`#/akquise/firma/${naechste ? naechste.id : firma.id}`);
  });

  const kundeKnopf = el.querySelector('[data-kunde]');
  if (kundeKnopf) {
    kundeKnopf.addEventListener('click', async () => {
      if (!confirm(`${firma.firma} als Kunde markieren?`)) return;
      kundeKnopf.disabled = true;
      try { await setzeStatus(firma, 'kunde'); await neuLaden(); } catch (err) { alert(err.message); kundeKnopf.disabled = false; }
    });
  }

  // Bestätigung nach dem Speichern: erscheint einmal auf dem nächsten Steckbrief.
  try {
    const gemerkt = JSON.parse(sessionStorage.getItem('akq-gespeichert') || 'null');
    if (gemerkt) {
      sessionStorage.removeItem('akq-gespeichert');
      const hinweis = el.querySelector('.akq-gespeichert');
      hinweis.hidden = false;
      hinweis.textContent = `Gespeichert bei ${gemerkt.firma}: ${gemerkt.ergebnis}`
        + `${gemerkt.wiedervorlage ? ` (weiter am ${datumKurz(gemerkt.wiedervorlage)})` : ''}. `
        + (gemerkt.weiter ? 'Jetzt dran: diese Firma.' : 'Für heute ist niemand mehr dran.');
    }
  } catch { /* sessionStorage nicht verfügbar: Hinweis entfällt */ }
}
