// Ergebnis-Formular nach einem Anruf (v2), genutzt vom Steckbrief und vom Gesprächsmodus.
// Neu gegenüber v1: elf Ergebnisse, Wiedervorlage mit Uhrzeit und Schnellwahl, Zeit aus der Notiz,
// Termin-Block mit Eintrag in den Kalender, Bestätigungstext, Interesse/Phase/Variante, Versuchszähler.
import { trageErgebnisEin } from './daten.js';
import {
  ERGEBNISSE, MIT_WEM, vorschlagWiedervorlage, vorschlagMitWem, naechsteFaellige, versuchText, datumKurz,
} from './logik.js';
import { esc } from './markdown.js';
import { zeitAusText, schnellzeiten, minutenBerlin, wochentagKurz } from './zeit.js';
import { baueEingabe, pruefeEingabe } from './formular-logik.js';
import { bestaetigung, mailtoLink } from './termin-logik.js';
import { PHASEN } from './karten-logik.js';

const OHNE_WIEDERVORLAGE = new Set(['termin', 'gesperrt', 'ungueltig']);

export function formularHtml(firma, heute) {
  const wahl = (name, liste) => liste.map((e) => `
    <label class="chip akq-wahl-chip"><input type="radio" name="${name}" value="${e.id}"><span>${esc(e.label)}</span></label>`).join('');
  const schnell = schnellzeiten(heute, minutenBerlin()).map((s) => `
    <button type="button" class="chip" data-schnell data-datum="${s.datum}" data-zeit="${s.zeit || ''}">${esc(s.label)}</button>`).join('');
  const interesse = [['0', '0 · keins'], ['1', '1 · leicht'], ['2', '2 · deutlich'], ['3', '3 · stark']]
    .map(([v, l]) => `<label class="chip akq-wahl-chip"><input type="radio" name="interesse" value="${v}"><span>${l}</span></label>`).join('');
  return `
    <form class="akq-karte akq-formular" id="akq-formular" hidden>
      <div data-felder>
        <h2>Ergebnis eintragen</h2>
        <p class="akq-klein" data-versuch>${esc(versuchText(firma.versuche))}</p>
        <fieldset><legend>Was ist passiert?</legend><div class="akq-wahl">${wahl('ergebnis', ERGEBNISSE)}</div></fieldset>
        <fieldset><legend>Mit wem hast du gesprochen?</legend><div class="akq-wahl">${wahl('mit_wem', MIT_WEM)}</div></fieldset>
        <label class="akq-feld"><span>Name am Empfang</span><input name="empfang_name" value="${esc(firma.empfang_name || '')}" placeholder="z. B. Frau Schmidt" autocomplete="off"></label>
        <label class="akq-feld"><span>Notiz: sein Ärger in seinen Worten</span><textarea name="notiz" rows="3" placeholder="Was hat er erzählt? Was hat gezogen?"></textarea></label>
        <label class="akq-feld"><span>Nächster Schritt</span><input name="naechster_schritt" value="" placeholder="z. B. Freitag 16 Uhr noch mal anrufen" autocomplete="off"></label>
        <fieldset data-wv-block><legend>Wiedervorlage</legend>
          <div class="akq-zeitzeile">
            <label class="akq-feld"><span>Datum</span><input type="date" name="wiedervorlage" min="${heute}"></label>
            <label class="akq-feld"><span>Uhrzeit (optional)</span><input type="time" name="uhrzeit"></label>
          </div>
          <div class="akq-wahl" data-schnellzeiten>${schnell}</div>
          <p class="akq-klein" data-wv-hinweis></p>
        </fieldset>
        <fieldset data-termin-block hidden><legend>Termin</legend>
          <div class="akq-zeitzeile">
            <label class="akq-feld"><span>Datum</span><input type="date" name="termin_datum" min="${heute}"></label>
            <label class="akq-feld"><span>Uhrzeit</span><input type="time" name="termin_uhrzeit"></label>
          </div>
          <label class="akq-feld"><span>Ort oder Art</span><input name="termin_ort" list="akq-orte" placeholder="Video, Telefon oder Adresse" autocomplete="off"></label>
          <datalist id="akq-orte"><option value="Video"><option value="Telefon"><option value="Bei Ihnen vor Ort"></datalist>
          <p class="akq-klein">Der Termin kommt in deinen Kalender, die Erinnerung kommt als Push.</p>
        </fieldset>
        <div class="akq-genutzt" data-genutzt></div>
        <details class="akq-mehr"><summary>Mehr Angaben</summary>
          <fieldset><legend>Interesse</legend><div class="akq-wahl">${interesse}</div></fieldset>
          <label class="akq-feld"><span>Phase am Ende des Anrufs</span><select name="phase_ende"><option value="">automatisch</option>${PHASEN.map((p) => `<option value="${p.id}">${esc(p.label)}</option>`).join('')}</select></label>
          <fieldset><legend>Einstieg</legend><div class="akq-wahl">
            <label class="chip akq-wahl-chip"><input type="radio" name="variante" value="A"><span>Variante A</span></label>
            <label class="chip akq-wahl-chip"><input type="radio" name="variante" value="B"><span>Variante B</span></label></div></fieldset>
          <label class="akq-feld"><span>E-Mail-Adresse</span><input type="email" name="kontakt_mail" value="${esc(firma.kontakt_mail || '')}" placeholder="name@firma.de" autocomplete="off"></label>
          <label class="akq-feld"><span>Durchwahl</span><input name="durchwahl" value="${esc(firma.durchwahl || '')}" placeholder="z. B. -12" autocomplete="off"></label>
        </details>
        <p class="akq-meldung" role="status"></p>
        <div class="akq-knoepfe"><button type="submit">Speichern</button><button type="button" class="knopf-neutral" data-abbrechen>Abbrechen</button></div>
      </div>
      <div class="akq-bestaetigung" data-bestaetigung hidden></div>
    </form>`;
}

// Verdrahtet Vorschläge und Speichern. beiGespeichert(eingabe, naechste) läuft nach erfolgreichem Speichern.
// kontext.zusatz() liefert Angaben aus dem Gesprächsmodus: { einwaende, dauer_s, phase_ende }.
// Rückgabe: { setzeVorschlag({ ergebnis, mit_wem }) } für Karten, die ein Ergebnis nahelegen.
export function verbindeFormular(form, firma, zustand, heute, beiGespeichert, kontext = {}) {
  const meldung = form.querySelector('.akq-meldung');
  const hinweis = form.querySelector('[data-wv-hinweis]');
  const felder = form.querySelector('[data-felder]');
  const panel = form.querySelector('[data-bestaetigung]');
  let wvVonHand = false;
  let ergebnisVonHand = false;
  let mitWemVonHand = false;

  const ergebnis = () => form.querySelector('input[name="ergebnis"]:checked')?.value || '';
  const waehle = (name, wert) => {
    const r = form.querySelector(`input[name="${name}"][value="${wert}"]`);
    if (r) r.checked = true;
  };

  function zeitAusNotiz() {
    const text = `${form.elements.naechster_schritt.value} ${form.elements.notiz.value}`;
    const z = zeitAusText(text, heute);
    return z.datum && z.datum >= heute ? z : null;
  }

  function aktualisiereBloecke() {
    const e = ergebnis();
    form.querySelector('[data-termin-block]').hidden = e !== 'termin';
    form.querySelector('[data-wv-block]').hidden = OHNE_WIEDERVORLAGE.has(e);
  }

  function aktualisiereWiedervorlage() {
    if (wvVonHand) return;
    const e = ergebnis();
    const z = e && e !== 'termin' ? zeitAusNotiz() : null;
    if (z) {
      form.elements.wiedervorlage.value = z.datum;
      form.elements.uhrzeit.value = z.zeit || '';
      hinweis.textContent = `Aus deiner Notiz übernommen: ${wochentagKurz(z.datum)} ${datumKurz(z.datum).replace(/^\S+\s/, '')}${z.zeit ? ` ${z.zeit}` : ''}`;
    } else if (e && !OHNE_WIEDERVORLAGE.has(e)) {
      form.elements.wiedervorlage.value = vorschlagWiedervorlage(e, (firma.versuche || 0) + 1, heute);
      form.elements.uhrzeit.value = '';
      hinweis.textContent = '';
    }
  }

  form.querySelector('[data-abbrechen]').addEventListener('click', () => {
    form.hidden = true; form.reset();
    wvVonHand = false; ergebnisVonHand = false; mitWemVonHand = false;
    hinweis.textContent = ''; aktualisiereBloecke();
  });
  for (const name of ['wiedervorlage', 'uhrzeit']) {
    form.elements[name].addEventListener('input', () => { wvVonHand = true; hinweis.textContent = ''; });
  }
  form.querySelectorAll('[data-schnell]').forEach((b) => b.addEventListener('click', () => {
    form.elements.wiedervorlage.value = b.dataset.datum;
    form.elements.uhrzeit.value = b.dataset.zeit;
    wvVonHand = true;
    hinweis.textContent = '';
  }));
  form.querySelectorAll('input[name="mit_wem"]').forEach((r) => r.addEventListener('change', () => { mitWemVonHand = true; }));
  form.querySelectorAll('input[name="ergebnis"]').forEach((r) => r.addEventListener('change', () => {
    ergebnisVonHand = true;
    const wer = vorschlagMitWem(r.value);
    if (wer && !mitWemVonHand) waehle('mit_wem', wer);
    aktualisiereBloecke();
    aktualisiereWiedervorlage();
    if (r.value === 'termin' && !form.elements.termin_datum.value) {
      const z = zeitAusNotiz();
      if (z) { form.elements.termin_datum.value = z.datum; form.elements.termin_uhrzeit.value = z.zeit || ''; }
    }
  }));
  for (const name of ['notiz', 'naechster_schritt']) form.elements[name].addEventListener('change', aktualisiereWiedervorlage);

  function zeigeBestaetigung(eingabe, vorlage, terminFehler) {
    const b = bestaetigung(vorlage, { ...firma, anrede: firma.anrede }, eingabe.termin);
    const an = eingabe.kontakt_mail || firma.kontakt_mail || '';
    felder.hidden = true;
    panel.hidden = false;
    panel.innerHTML = `
      <h2>Termin gespeichert</h2>
      ${terminFehler ? `<p class="akq-meldung">Der Anruf ist gespeichert, aber der Kalender-Eintrag nicht (${esc(terminFehler)}). Bitte den Termin selbst eintragen.</p>` : '<p class="akq-klein">Im Kalender eingetragen, die Erinnerung kommt als Push.</p>'}
      <label class="akq-feld"><span>Betreff</span><input readonly value="${esc(b.betreff)}"></label>
      <label class="akq-feld"><span>Bestätigung an ${esc(an || 'die Firma')}</span><textarea readonly rows="9">${esc(b.text)}</textarea></label>
      <div class="akq-knoepfe">
        <button type="button" class="knopf-neutral" data-kopieren>Text kopieren</button>
        ${an ? `<a class="chip" href="${esc(mailtoLink(an, b.betreff, b.text))}">E-Mail öffnen</a>` : ''}
        <button type="button" data-weiter>Weiter ›</button>
      </div>`;
    panel.querySelector('[data-kopieren]').addEventListener('click', async (ev) => {
      try { await navigator.clipboard.writeText(b.text); ev.target.textContent = 'Kopiert'; } catch { ev.target.textContent = 'Kopieren nicht möglich'; }
    });
    panel.querySelector('[data-weiter]').addEventListener('click', () => beiGespeichert(eingabe, naechsteFaellige(zustand.firmen, firma.id, heute)));
  }

  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const daten = new FormData(form);
    const zusatz = kontext.zusatz ? kontext.zusatz() : {};
    const eingabe = baueEingabe({
      ...Object.fromEntries(daten.entries()),
      einwaende: zusatz.einwaende || [],
      dauer_s: zusatz.dauer_s ?? '',
      phase_ende: daten.get('phase_ende') || zusatz.phase_ende || '',
    });
    const probleme = pruefeEingabe(eingabe);
    if (probleme.length) { meldung.textContent = probleme.join(' '); return; }
    const knopf = form.querySelector('button[type="submit"]');
    knopf.disabled = true;
    meldung.textContent = 'Speichere …';
    try {
      const { terminFehler } = await trageErgebnisEin(firma, eingabe);
      const vorlage = zustand.texte.bestaetigung?.inhalt;
      if (eingabe.termin && vorlage) { zeigeBestaetigung(eingabe, vorlage, terminFehler); return; }
      await beiGespeichert(eingabe, naechsteFaellige(zustand.firmen, firma.id, heute));
    } catch (err) {
      meldung.textContent = `Fehler: ${err.message}`;
      knopf.disabled = false;
    }
  });

  return {
    // Eine geöffnete Karte darf ein Ergebnis oder "Mit wem" vorschlagen, aber nie überschreiben, was du selbst gewählt hast.
    setzeVorschlag({ ergebnis: e, mit_wem: wer }) {
      if (e && !ergebnisVonHand) { waehle('ergebnis', e); aktualisiereBloecke(); aktualisiereWiedervorlage(); }
      if (wer && !mitWemVonHand) waehle('mit_wem', wer);
    },
  };
}
