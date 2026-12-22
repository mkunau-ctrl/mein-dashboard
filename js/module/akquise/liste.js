// Anrufliste: Zahlen zum Ziel "1 von 100", Filter, Liste links und Steckbrief rechts (am Handy nacheinander).
import {
  FILTER, filtere, zaehleFilter, kennzahlen, statusText, heuteIso, kurz, BRANCHEN, nachBranche, sucheFirmen, gewaehltText,
} from './logik.js';
import { gewaehltAm } from './waehlen.js';
import { esc } from './markdown.js';
import { zeigeSteckbrief } from './steckbrief.js';
import { zahlenHtml } from './teile.js';

const FILTER_SCHLUESSEL = 'akquise-filter';
const BRANCHE_SCHLUESSEL = 'akquise-branche';
const SCHMAL = '(max-width: 999px)';
let suchtext = '';

// Scroll-Positionen über den Neuaufbau hinweg merken: Antippen einer Firma darf die Liste nicht nach oben werfen.
const scroll = { filter: null, liste: 0, fenster: 0 };

function gewaehlterFilter() {
  try { return localStorage.getItem(FILTER_SCHLUESSEL) || 'jetzt'; } catch { return 'jetzt'; }
}

function merkeFilter(id) {
  try { localStorage.setItem(FILTER_SCHLUESSEL, id); } catch { /* egal */ }
}

function gewaehlteBranche() {
  try { return localStorage.getItem(BRANCHE_SCHLUESSEL) === 'steuer' ? 'steuer' : 'alle'; } catch { return 'alle'; }
}

function zeileHtml(f, aktivId, heute) {
  const gewaehlt = gewaehltText(gewaehltAm(f));
  return `
        <button type="button" class="akq-zeile${f.id === aktivId ? ' aktiv' : ''}" data-id="${esc(f.id)}">
          <span class="akq-rang">${Number(f.rang) || ''}</span>
          <span class="akq-zeile-text">
            <strong>${esc(f.firma)}</strong>
            <small>${esc(f.ort || '')} · ${esc(f.anrede || f.chef || '')}</small>
            <small class="akq-zeile-status">${esc(statusText(f, heute))}${gewaehlt ? ` · ${esc(gewaehlt)}` : ''}</small>
            <small class="akq-zeile-problem">${esc(kurz(f.problem, 90))}</small>
          </span>
          ${f.prio === 'A' ? '<span class="akq-prio">A</span>' : ''}
        </button>`;
}

export function zeigeListe(container, zustand, auswahlId, neuLaden) {
  const heute = heuteIso();
  let filter = gewaehlterFilter();
  if (!FILTER.some((f) => f.id === filter)) filter = 'jetzt';
  const branche = gewaehlteBranche();
  const firmen = nachBranche(zustand.firmen, branche);
  const zaehler = zaehleFilter(firmen, heute);
  const liste = filtere(firmen, filter, heute);
  const ausgewaehlt = zustand.firmen.find((f) => f.id === auswahlId) || null;
  const imDetail = ausgewaehlt || liste[0] || null;
  const leer = filter === 'jetzt' ? 'Gerade ist niemand dran. Schau unter „Später“.' : 'Hier ist noch nichts.';
  const zeilen = () => {
    const gezeigt = suchtext.trim() ? sucheFirmen(firmen, suchtext) : liste;
    return gezeigt.length
      ? gezeigt.slice(0, 200).map((f) => zeileHtml(f, imDetail?.id, heute)).join('')
      : `<p class="lade akq-leer">${suchtext.trim() ? 'Nichts gefunden.' : leer}</p>`;
  };
  const schmal = window.matchMedia(SCHMAL).matches;

  const alteListe = container.querySelector('.akq-liste');
  const listeWarSichtbar = alteListe && alteListe.offsetParent !== null;
  if (alteListe && scroll.filter === filter) scroll.liste = alteListe.scrollTop;
  if (schmal && listeWarSichtbar) scroll.fenster = window.scrollY;
  if (scroll.filter !== filter) { scroll.liste = 0; scroll.fenster = 0; scroll.filter = filter; }

  container.innerHTML = `
    <section class="akq-schnellnavigation" aria-label="Firmen suchen">
      <label for="akq-suche">Suchen</label>
      <div class="akq-schnellnavigation-zeile">
        <input id="akq-suche" type="search" placeholder="Name, Ort, Chef, Telefon oder Rang" autocomplete="off" value="${esc(suchtext)}">
      </div>
    </section>
    <div class="chips akq-branchen" role="tablist" aria-label="Liste">
      ${BRANCHEN.map((x) => `<button type="button" class="chip${x.id === branche ? ' aktiv' : ''}" data-branche="${x.id}" role="tab" aria-selected="${x.id === branche}">${x.label} <span class="akq-anzahl">${nachBranche(zustand.firmen, x.id).length}</span></button>`).join('')}
    </div>
    <section class="akq-karte akq-kopf">${zahlenHtml(kennzahlen(zustand.anrufe, heute))}</section>
    <div class="chips akq-filter" role="tablist" aria-label="Filter">
      ${FILTER.map((f) => `<button type="button" class="chip${f.id === filter ? ' aktiv' : ''}" data-filter="${f.id}" role="tab" aria-selected="${f.id === filter}">${f.label} <span class="akq-anzahl">${zaehler[f.id]}</span></button>`).join('')}
    </div>
    <div class="akq-zweispaltig${ausgewaehlt ? ' hat-auswahl' : ''}">
      <div class="akq-liste punkt-liste">${zeilen()}</div>
      <div class="akq-detail" id="akq-detail">${imDetail ? '' : '<p class="lade">Wähle links eine Firma.</p>'}</div>
    </div>`;

  container.querySelectorAll('[data-filter]').forEach((b) => b.addEventListener('click', () => {
    merkeFilter(b.dataset.filter);
    zeigeListe(container, zustand, null, neuLaden);
    if (auswahlId) history.replaceState(null, '', '#/akquise/liste');
  }));
  container.querySelectorAll('[data-branche]').forEach((b) => b.addEventListener('click', () => {
    try { localStorage.setItem(BRANCHE_SCHLUESSEL, b.dataset.branche); } catch { /* egal */ }
    zeigeListe(container, zustand, null, neuLaden);
    if (auswahlId) history.replaceState(null, '', '#/akquise/liste');
  }));
  const listeEl = container.querySelector('.akq-liste');
  listeEl.addEventListener('click', (e) => {
    const zeile = e.target.closest('.akq-zeile');
    if (zeile) location.hash = `#/akquise/firma/${zeile.dataset.id}`;
  });
  const suche = container.querySelector('#akq-suche');
  suche.addEventListener('input', () => { suchtext = suche.value; listeEl.innerHTML = zeilen(); });
  suche.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter') return;
    event.preventDefault();
    const erste = listeEl.querySelector('.akq-zeile');
    if (erste) erste.click();
  });
  if (imDetail) zeigeSteckbrief(container.querySelector('#akq-detail'), imDetail, zustand, neuLaden);

  const neueListe = container.querySelector('.akq-liste');
  if (neueListe) neueListe.scrollTop = scroll.liste;
  if (schmal) {
    // Handy: Steckbrief von oben zeigen, zurück zur Liste an die alte Stelle.
    window.scrollTo({ top: ausgewaehlt ? 0 : scroll.fenster });
  } else if (ausgewaehlt) {
    // Laptop: nur scrollen, wenn der Anfang des Steckbriefs gerade oben aus dem Bild ist.
    const detail = container.querySelector('#akq-detail');
    const oben = detail.getBoundingClientRect().top;
    if (oben < 0) window.scrollBy({ top: oben - 16 });
  }
}
