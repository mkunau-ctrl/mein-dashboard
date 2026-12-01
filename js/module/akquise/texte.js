// Reiter "Skript" und "Mein Angebot": Markdown aus akquise_texte, Abschnitte als Karten mit Sprungleiste.
import { zuHtml, abschnitte, esc } from './markdown.js';
import { datumKurz } from './logik.js';

export function zeigeText(container, zustand, schluessel) {
  const text = zustand.texte[schluessel];
  if (!text) {
    container.innerHTML = '<p class="lade">Für diesen Reiter ist noch kein Text hinterlegt.</p>';
    return;
  }
  const teile = abschnitte(text.inhalt);
  container.innerHTML = `
    ${teile.length > 2 ? `<nav class="chips akq-sprung" aria-label="Abschnitte">${teile.map((t) => `<button type="button" class="chip" data-ziel="${esc(t.id)}">${esc(t.titel)}</button>`).join('')}</nav>` : ''}
    <div class="akq-text akq-text-${esc(schluessel)}">${zuHtml(text.inhalt)}</div>
    <p class="akq-klein akq-stand">${esc(text.titel)} · Stand ${esc(datumKurz(text.aktualisiert_am))}</p>`;
  container.querySelectorAll('[data-ziel]').forEach((b) => b.addEventListener('click', () => {
    const ziel = container.querySelector(`#${CSS.escape(b.dataset.ziel)}`);
    if (ziel) ziel.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }));
}
