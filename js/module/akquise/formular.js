// Ergebnis-Formular nach einem Anruf, genutzt vom Steckbrief und vom Gesprächsmodus.
import { trageErgebnisEin } from './daten.js';
import { ERGEBNISSE, MIT_WEM, vorschlagWiedervorlage, vorschlagMitWem, naechsteFaellige } from './logik.js';
import { esc } from './markdown.js';

export function formularHtml(firma, heute) {
  const wahl = (name, liste) => liste.map((e) => `
    <label class="chip akq-wahl-chip"><input type="radio" name="${name}" value="${e.id}"><span>${esc(e.label)}</span></label>`).join('');
  return `
    <form class="akq-karte akq-formular" id="akq-formular" hidden>
      <h2>Ergebnis eintragen</h2>
      <fieldset><legend>Was ist passiert?</legend><div class="akq-wahl">${wahl('ergebnis', ERGEBNISSE)}</div></fieldset>
      <fieldset><legend>Mit wem hast du gesprochen?</legend><div class="akq-wahl">${wahl('mit_wem', MIT_WEM)}</div></fieldset>
      <label class="akq-feld"><span>Name am Empfang</span><input name="empfang_name" value="${esc(firma.empfang_name || '')}" placeholder="z. B. Frau Schmidt" autocomplete="off"></label>
      <label class="akq-feld"><span>Notiz: sein Ärger in seinen Worten</span><textarea name="notiz" rows="3" placeholder="Was hat er erzählt? Was hat gezogen?"></textarea></label>
      <label class="akq-feld"><span>Nächster Schritt</span><input name="naechster_schritt" value="" placeholder="z. B. Donnerstag 14 Uhr noch mal anrufen" autocomplete="off"></label>
      <label class="akq-feld"><span data-wv-label>Wiedervorlage</span><input type="date" name="wiedervorlage" min="${heute}"></label>
      <p class="akq-meldung" role="status"></p>
      <div class="akq-knoepfe"><button type="submit">Speichern</button><button type="button" class="knopf-neutral" data-abbrechen>Abbrechen</button></div>
    </form>`;
}

// Verdrahtet Vorschläge und Speichern. beiGespeichert(eingabe, naechste) läuft nach erfolgreichem Speichern.
export function verbindeFormular(form, firma, zustand, heute, beiGespeichert) {
  const meldung = form.querySelector('.akq-meldung');
  const wvFeld = form.elements.wiedervorlage;
  const wvLabel = form.querySelector('[data-wv-label]');
  let wvVonHand = false;

  form.querySelector('[data-abbrechen]').addEventListener('click', () => { form.hidden = true; form.reset(); wvVonHand = false; });
  wvFeld.addEventListener('input', () => { wvVonHand = true; });
  form.querySelectorAll('input[name="ergebnis"]').forEach((r) => r.addEventListener('change', () => {
    const ergebnis = r.value;
    wvLabel.textContent = ergebnis === 'termin' ? 'Termin am' : 'Wiedervorlage';
    if (!wvVonHand) wvFeld.value = vorschlagWiedervorlage(ergebnis, (firma.versuche || 0) + 1, heute);
    const wer = vorschlagMitWem(ergebnis);
    if (wer && !form.querySelector('input[name="mit_wem"]:checked')) {
      const ziel = form.querySelector(`input[name="mit_wem"][value="${wer}"]`);
      if (ziel) ziel.checked = true;
    }
  }));

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const daten = new FormData(form);
    if (!daten.get('ergebnis')) { meldung.textContent = 'Bitte wähle, was passiert ist.'; return; }
    const knopf = form.querySelector('button[type="submit"]');
    knopf.disabled = true;
    meldung.textContent = 'Speichere …';
    const eingabe = {
      ergebnis: daten.get('ergebnis'),
      mit_wem: daten.get('mit_wem'),
      notiz: daten.get('notiz'),
      naechster_schritt: daten.get('naechster_schritt'),
      wiedervorlage: daten.get('wiedervorlage'),
      empfang_name: daten.get('empfang_name'),
    };
    try {
      await trageErgebnisEin(firma, eingabe);
      await beiGespeichert(eingabe, naechsteFaellige(zustand.firmen, firma.id, heute));
    } catch (err) {
      meldung.textContent = `Fehler: ${err.message}`;
      knopf.disabled = false;
    }
  });
}
