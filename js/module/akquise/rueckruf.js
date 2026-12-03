// Rückruf-Seite (#/akquise/rueckruf): Doppel-Alt-Gr auf dem PC startet die Aufnahme und öffnet diese Seite.
// Hier die anrufende Firma suchen und antippen: der Gesprächsmodus öffnet sich mit ihren Daten.
import { esc } from './markdown.js';
import { heuteIso, statusText } from './logik.js';
import { rueckrufTreffer } from './rueckruf-logik.js';
import { oeffneGespraech } from './gespraech.js';

export function zeigeRueckruf(el, zustand, neuLaden) {
  el.innerHTML = `
    <section class="akq-karte akq-rueckruf">
      <h2>Wer ruft gerade an?</h2>
      <p class="akq-klein">Die Aufnahme läuft schon. Name, Ort oder Telefonnummer tippen und die Firma antippen.</p>
      <input type="search" class="akq-rueckruf-suche" data-rueckruf-suche placeholder="Firma, Name, Ort oder Nummer" autocomplete="off" autofocus>
      <ul class="akq-rueckruf-liste" data-rueckruf-liste></ul>
    </section>`;
  const feld = el.querySelector('[data-rueckruf-suche]');
  const liste = el.querySelector('[data-rueckruf-liste]');
  const heute = heuteIso();

  function zeige() {
    const treffer = rueckrufTreffer(zustand.firmen, feld.value, heute);
    liste.innerHTML = treffer.length
      ? treffer.map((f) => `<li><button type="button" class="akq-rueckruf-firma" data-id="${esc(f.id)}">
          <strong>${esc(f.firma)}</strong>
          <span class="akq-klein">${esc([f.chef, f.ort, statusText(f, heute)].filter(Boolean).join(' · '))}</span>
        </button></li>`).join('')
      : '<li class="lade">Keine Firma gefunden. Neue Firma bitte später in der Liste anlegen.</li>';
  }
  feld.addEventListener('input', zeige);
  liste.addEventListener('click', (e) => {
    const b = e.target.closest('[data-id]');
    if (!b) return;
    const firma = zustand.firmen.find((f) => String(f.id) === b.dataset.id);
    if (!firma) return;
    location.hash = `#/akquise/firma/${firma.id}`;
    oeffneGespraech(firma, zustand, neuLaden);
  });
  zeige();
  feld.focus();
}
