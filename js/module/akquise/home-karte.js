// Akquise-Karte ganz oben auf Home: wer noch anzurufen ist, was dabei herauskam, Zahlen zum Ziel "1 von 100".
import { anrufListe, aufwaermPlaetze, kennzahlen, heuteIso, telLink, ergebnisLabel, zeitpunktText, kurz, statusText, datumKurz } from './logik.js';
import { esc } from './markdown.js';
import { zahlenHtml, TEL_ICON } from './teile.js';

const SICHTBAR = 5;

export function zeigeAkquiseKarte(el, daten) {
  if (!el) return;
  if (!daten || daten.fehler) {
    el.innerHTML = '<div class="section-head"><h2>Akquise</h2><a href="#/akquise" class="link-muted">Öffnen</a></div><p class="lade"></p>';
    el.querySelector('.lade').textContent = `Akquise konnte nicht geladen werden${daten?.fehler ? `: ${daten.fehler}` : '.'}`;
    return;
  }
  const heute = heuteIso();
  const dran = anrufListe(daten.firmen, heute);
  const termine = daten.firmen
    .filter((f) => f.status === 'termin' && f.wiedervorlage && f.wiedervorlage >= heute)
    .sort((a, b) => a.wiedervorlage.localeCompare(b.wiedervorlage));
  const namen = new Map(daten.firmen.map((f) => [f.id, f.firma]));
  const zuletzt = daten.anrufe.slice(0, 3);
  const warm = aufwaermPlaetze(daten.firmen);
  const warmText = warm ? ` Zum Warmwerden: Platz ${Number(warm.von)} bis ${Number(warm.bis)} (ganz unten in der Liste).` : '';

  el.innerHTML = `
    <div class="section-head"><h2>Akquise: noch anrufen <span class="akq-anzahl">${dran.length}</span></h2><a href="#/akquise" class="link-muted">Alle anzeigen</a></div>
    <div class="akq-karte akq-home">
      ${zahlenHtml(kennzahlen(daten.anrufe, heute))}
      ${termine.length ? `<p class="akq-home-termin">Nächster Termin: <strong>${esc(termine[0].firma)}</strong> am ${esc(datumKurz(termine[0].wiedervorlage))}</p>` : ''}
      <div class="akq-home-liste">${dran.slice(0, SICHTBAR).map((f) => `
        <div class="akq-home-zeile" data-id="${esc(f.id)}" role="link" tabindex="0">
          <span class="akq-rang">${Number(f.rang) || ''}</span>
          <span class="akq-zeile-text"><strong>${esc(f.firma)}</strong><small>${esc(f.ort || '')} · ${esc(f.anrede || f.chef || '')} · ${esc(statusText(f, heute))}</small></span>
          ${telLink(f.telefon) ? `<a class="akq-tel-mini" href="${telLink(f.telefon)}" aria-label="${esc(f.firma)} anrufen" title="${esc(f.telefon)}">${TEL_ICON}</a>` : ''}
        </div>`).join('') || '<p class="lade">Für heute ist niemand mehr dran.</p>'}
      </div>
      ${dran.length > SICHTBAR ? `<a class="link-muted akq-mehr" href="#/akquise">und ${dran.length - SICHTBAR} weitere</a>` : ''}
    </div>
    <div class="section-head"><h2>Was dabei herauskam</h2></div>
    <div class="punkt-liste akq-ergebnisse">${zuletzt.length ? zuletzt.map((a) => `
      <div class="punkt-zeile" data-id="${esc(a.firma_id)}" role="link" tabindex="0">
        <div class="punkt-info"><strong>${esc(namen.get(a.firma_id) || 'Firma')}: ${esc(ergebnisLabel(a.ergebnis))}</strong>
          <small>${esc(zeitpunktText(a.erstellt_am))}${a.notiz ? ` · ${esc(kurz(a.notiz, 90))}` : ''}</small></div>
      </div>`).join('') : `<p class="lade">Noch keine Anrufe eingetragen.${warmText}</p>`}
    </div>`;

  el.querySelectorAll('[data-id]').forEach((zeile) => {
    const oeffne = () => { location.hash = `#/akquise/firma/${zeile.dataset.id}`; };
    zeile.addEventListener('click', oeffne);
    zeile.addEventListener('keydown', (e) => { if (e.key === 'Enter') oeffne(); });
  });
  el.querySelectorAll('.akq-tel-mini').forEach((a) => a.addEventListener('click', (e) => e.stopPropagation()));
}
