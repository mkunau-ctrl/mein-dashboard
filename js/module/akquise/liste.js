// Anrufliste: Zahlen zum Ziel "1 von 100", Filter, Liste links und Steckbrief rechts (am Handy nacheinander).
import { FILTER, filtere, zaehleFilter, kennzahlen, statusText, heuteIso, kurz } from './logik.js';
import { esc } from './markdown.js';
import { zeigeSteckbrief } from './steckbrief.js';
import { zahlenHtml } from './teile.js';

const FILTER_SCHLUESSEL = 'akquise-filter';
const SCHMAL = '(max-width: 999px)';
const PERSONEN_SORTIERT = (firmen) => [...firmen].sort((a, b) =>
  (Number(a.rang) || Number.MAX_SAFE_INTEGER) - (Number(b.rang) || Number.MAX_SAFE_INTEGER)
  || String(a.firma || '').localeCompare(String(b.firma || ''), 'de'));

// Scroll-Positionen über den Neuaufbau hinweg merken: Antippen einer Firma darf die Liste nicht nach oben werfen.
const scroll = { filter: null, liste: 0, fenster: 0 };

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
  const personen = PERSONEN_SORTIERT(zustand.firmen);
  const schmal = window.matchMedia(SCHMAL).matches;

  const alteListe = container.querySelector('.akq-liste');
  const listeWarSichtbar = alteListe && alteListe.offsetParent !== null;
  if (alteListe && scroll.filter === filter) scroll.liste = alteListe.scrollTop;
  if (schmal && listeWarSichtbar) scroll.fenster = window.scrollY;
  if (scroll.filter !== filter) { scroll.liste = 0; scroll.fenster = 0; scroll.filter = filter; }

  container.innerHTML = `
    <section class="akq-schnellnavigation" aria-label="Person direkt auswählen">
      <label for="akq-person-suche">Direkt zu Person oder Rang</label>
      <div class="akq-schnellnavigation-zeile">
        <input id="akq-person-suche" type="search" list="akq-personen" placeholder="Rang oder Firmenname, z. B. 95" autocomplete="off">
        <datalist id="akq-personen">${personen.map((f) => `<option value="${esc(`#${Number(f.rang) || ''} · ${f.firma}`)}"></option>`).join('')}</datalist>
        <button type="button" class="knopf-neutral" data-person-oeffnen>Öffnen</button>
      </div>
      <small data-person-hinweis role="status" aria-live="polite"></small>
    </section>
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
  const personEingabe = container.querySelector('#akq-person-suche');
  const personHinweis = container.querySelector('[data-person-hinweis]');
  const oeffnePerson = () => {
    const suchtext = personEingabe.value.trim();
    if (!suchtext) return;
    const rangText = suchtext.match(/^#?\s*(\d+)(?:\s|$|[·.-])/);
    const treffer = rangText
      ? personen.find((f) => Number(f.rang) === Number(rangText[1]))
      : personen.find((f) => String(f.firma || '').toLocaleLowerCase('de').includes(suchtext.toLocaleLowerCase('de')));
    if (treffer) location.hash = `#/akquise/firma/${treffer.id}`;
    else personHinweis.textContent = 'Keine Firma mit diesem Rang oder Namen gefunden.';
  };
  container.querySelector('[data-person-oeffnen]').addEventListener('click', oeffnePerson);
  personEingabe.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') { event.preventDefault(); oeffnePerson(); }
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
