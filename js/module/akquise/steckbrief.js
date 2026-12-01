// Steckbrief einer Firma: Kopf mit Anruf-Knopf, Ergebnis-Formular, Spickzettel, Problem/Lösung, Verlauf.
import { trageErgebnisEin, setzeStatus } from './daten.js';
import {
  ERGEBNISSE, MIT_WEM, statusText, telLink, fuelleVorlage, fragenListe, ergebnisLabel,
  mitWemLabel, vorschlagWiedervorlage, vorschlagMitWem, zeitpunktText, datumKurz, heuteIso, anrufListe,
} from './logik.js';
import { esc, zuHtml } from './markdown.js';
import { TEL_ICON } from './teile.js';

function sichereUrl(url) {
  return /^https?:\/\//i.test(String(url || '')) ? url : '';
}

function formularHtml(firma, heute) {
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

function verlaufHtml(anrufe) {
  if (!anrufe.length) return '<p class="lade">Noch kein Anruf eingetragen.</p>';
  return `<ol class="akq-verlauf">${anrufe.map((a) => `
    <li><strong>${esc(ergebnisLabel(a.ergebnis))}</strong>${a.mit_wem ? ` · ${esc(mitWemLabel(a.mit_wem))}` : ''}
      <small>${esc(zeitpunktText(a.erstellt_am))}</small>
      ${a.notiz ? `<p>${esc(a.notiz)}</p>` : ''}
      ${a.naechster_schritt || a.wiedervorlage ? `<p class="akq-naechst">Nächster Schritt: ${esc(a.naechster_schritt || '')}${a.wiedervorlage ? ` (${esc(datumKurz(a.wiedervorlage))})` : ''}</p>` : ''}
    </li>`).join('')}</ol>`;
}

export function zeigeSteckbrief(el, firma, zustand, neuLaden) {
  const heute = heuteIso();
  const anrufe = zustand.anrufe.filter((a) => a.firma_id === firma.id);
  const tel = telLink(firma.telefon);
  const web = sichereUrl(firma.website);
  const spick = zustand.texte.spickzettel ? zuHtml(fuelleVorlage(zustand.texte.spickzettel.inhalt, firma)) : '';
  const fragen = fragenListe(firma.fragen);

  el.innerHTML = `
    <article class="akq-steckbrief">
      <a class="link-muted akq-zurueck" href="#/akquise/liste">‹ Zur Liste</a>
      <header class="akq-karte akq-sb-kopf">
        <p class="akq-oberzeile">#${Number(firma.rang) || ''} · Prio ${esc(firma.prio)} · ${esc(firma.ort || '')}</p>
        <h2>${esc(firma.firma)}</h2>
        <p class="akq-branche">${esc(firma.branche || '')}</p>
        <p class="akq-chef">Chef: <strong>${esc(firma.chef || 'unbekannt')}</strong>${firma.chef_rolle ? ` <small>(${esc(firma.chef_rolle)})</small>` : ''}</p>
        <div class="akq-aktionen">
          ${tel ? `<a class="akq-anrufen" href="${tel}">${TEL_ICON}<span>${esc(firma.telefon)}</span></a>` : ''}
          ${web ? `<a class="chip" href="${esc(web)}" target="_blank" rel="noopener noreferrer">Website</a>` : ''}
        </div>
        ${firma.telefon_hinweis ? `<p class="akq-klein">${esc(firma.telefon_hinweis)}</p>` : ''}
        <p class="akq-status"><span>Stand:</span> ${esc(statusText(firma, heute))}${firma.empfang_name ? ` · Empfang: ${esc(firma.empfang_name)}` : ''}</p>
        ${firma.naechster_schritt ? `<p class="akq-klein">Nächster Schritt: ${esc(firma.naechster_schritt)}</p>` : ''}
        <p class="akq-gespeichert" role="status" hidden></p>
        <div class="akq-knoepfe">
          <button type="button" data-ergebnis-oeffnen>Ergebnis eintragen</button>
          ${firma.status === 'termin' ? '<button type="button" class="knopf-neutral" data-kunde>Als Kunde markieren</button>' : ''}
        </div>
      </header>
      ${formularHtml(firma, heute)}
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

  const form = el.querySelector('#akq-formular');
  const meldung = form.querySelector('.akq-meldung');
  const wvFeld = form.elements.wiedervorlage;
  const wvLabel = form.querySelector('[data-wv-label]');
  let wvVonHand = false;

  el.querySelector('[data-ergebnis-oeffnen]').addEventListener('click', () => {
    form.hidden = false;
    form.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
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
    try {
      await trageErgebnisEin(firma, {
        ergebnis: daten.get('ergebnis'),
        mit_wem: daten.get('mit_wem'),
        notiz: daten.get('notiz'),
        naechster_schritt: daten.get('naechster_schritt'),
        wiedervorlage: daten.get('wiedervorlage'),
        empfang_name: daten.get('empfang_name'),
      });
      // Danach geht es direkt mit der nächsten fälligen Firma weiter (flüssig durchtelefonieren).
      const naechste = anrufListe(zustand.firmen.filter((f) => f.id !== firma.id), heute)[0];
      try {
        sessionStorage.setItem('akq-gespeichert', JSON.stringify({
          firma: firma.firma, ergebnis: ergebnisLabel(daten.get('ergebnis')), wiedervorlage: daten.get('wiedervorlage') || '', weiter: Boolean(naechste),
        }));
      } catch { /* ohne sessionStorage keine Bestätigung */ }
      await neuLaden(`#/akquise/firma/${naechste ? naechste.id : firma.id}`);
    } catch (err) {
      meldung.textContent = `Fehler: ${err.message}`;
      knopf.disabled = false;
    }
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
