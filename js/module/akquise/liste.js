// Anrufliste: Zahlen zum Ziel "1 von 100", Filter, Liste links und Steckbrief rechts (am Handy nacheinander).
import { FILTER, filtere, zaehleFilter, kennzahlen, statusText, heuteIso, kurz } from './logik.js';
import { esc } from './markdown.js';
import { zeigeSteckbrief } from './steckbrief.js';
import { zahlenHtml } from './teile.js';

const FILTER_SCHLUESSEL = 'akquise-filter';

function gewaehlterFilter() {
  try { return localStorage.getItem(FILTER_SCHLUESSEL) || 'jetzt'; } catch { return 'jetzt'; }
}

function merkeFilter(id) {
  try { localStorage.setItem(FILTER_SCHLUESSEL, id); } catch { /* egal */ }
}

export function zeigeListe(container, zustand, auswahlId, neuLaden) {
  const heute = heuteIso();
  let filter = gewaehlterFilter();
  if (!FILTER.some((f) => f.id === filter)) filter = 'jetzt';
  const zaehler = zaehleFilter(zustand.firmen, heute);
  const liste = filtere(zustand.firmen, filter, heute);
  const ausgewaehlt = zustand.firmen.find((f) => f.id === auswahlId) || null;
  const imDetail = ausgewaehlt || liste[0] || null;

  container.innerHTML = `
    <section class="akq-karte akq-kopf">${zahlenHtml(kennzahlen(zustand.anrufe, heute))}</section>
    <div class="chips akq-filter" role="tablist" aria-label="Filter">
      ${FILTER.map((f) => `<button type="button" class="chip${f.id === filter ? ' aktiv' : ''}" data-filter="${f.id}" role="tab" aria-selected="${f.id === filter}">${f.label} <span class="akq-anzahl">${zaehler[f.id]}</span></button>`).join('')}
    </div>
    <div class="akq-zweispaltig${ausgewaehlt ? ' hat-auswahl' : ''}">
      <div class="akq-liste punkt-liste">${liste.length ? liste.map((f) => `
        <button type="button" class="akq-zeile${imDetail && f.id === imDetail.id ? ' aktiv' : ''}" data-id="${esc(f.id)}">
          <span class="akq-rang">${Number(f.rang) || ''}</span>
          <span class="akq-zeile-text">
            <strong>${esc(f.firma)}</strong>
            <small>${esc(f.ort || '')} · ${esc(f.anrede || f.chef || '')}</small>
            <small class="akq-zeile-status">${esc(statusText(f, heute))}</small>
            <small class="akq-zeile-problem">${esc(kurz(f.problem, 90))}</small>
          </span>
          ${f.prio === 'A' ? '<span class="akq-prio">A</span>' : ''}
        </button>`).join('') : `<p class="lade akq-leer">${filter === 'jetzt' ? 'Gerade ist niemand dran. Schau unter „Später“.' : 'Hier ist noch nichts.'}</p>`}
      </div>
      <div class="akq-detail" id="akq-detail">${imDetail ? '' : '<p class="lade">Wähle links eine Firma.</p>'}</div>
    </div>`;

  container.querySelectorAll('[data-filter]').forEach((b) => b.addEventListener('click', () => {
    merkeFilter(b.dataset.filter);
    zeigeListe(container, zustand, null, neuLaden);
    if (auswahlId) history.replaceState(null, '', '#/akquise/liste');
  }));
  container.querySelectorAll('.akq-zeile').forEach((b) => b.addEventListener('click', () => {
    location.hash = `#/akquise/firma/${b.dataset.id}`;
  }));
  if (imDetail) zeigeSteckbrief(container.querySelector('#akq-detail'), imDetail, zustand, neuLaden);
  if (ausgewaehlt && window.matchMedia('(max-width: 999px)').matches) window.scrollTo({ top: 0 });
}
