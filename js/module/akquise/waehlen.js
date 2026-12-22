// Ein Tipp auf eine Telefonnummer wird gemerkt. Alle Anruf-Links tragen data-waehlen="<id>" (Kanzleien zusätzlich
// data-waehlen-tabelle). Ein Zuhörer für die ganze Seite, damit keine Stelle vergessen wird.
import { merkeGewaehlt } from './daten.js';
import { gewaehltText } from './logik.js';

// Frisch Gewähltes, bevor die Daten neu geladen sind.
export const frischGewaehlt = new Map();
export const gewaehltAm = (firma) => frischGewaehlt.get(firma.id) || firma.gewaehlt_am || null;

let bereit = false;

export function installiereWaehlMerker() {
  if (bereit || typeof document === 'undefined') return;
  bereit = true;
  document.addEventListener('click', (e) => {
    const link = e.target.closest?.('[data-waehlen]');
    if (!link) return;
    const id = link.dataset.waehlen;
    const iso = new Date().toISOString();
    frischGewaehlt.set(id, iso);
    merkeGewaehlt(link.dataset.waehlenTabelle || 'akquise_firmen', id, iso)
      .then(() => {
        const alt = link.parentElement?.querySelector(':scope > .akq-gewaehlt');
        const marke = alt || document.createElement('small');
        marke.className = 'akq-gewaehlt';
        marke.textContent = gewaehltText(iso);
        if (!alt && !link.classList.contains('akq-tel-mini')) link.after(marke);
      })
      .catch(() => {
        link.title = 'Der Anruf konnte nicht gemerkt werden.';
      });
  }, true);
}
