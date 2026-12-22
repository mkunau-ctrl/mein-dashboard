// Akquise → Kanzleien (#/akquise/kanzleien und #/akquise/kanzleien/<id>): Steuerkanzleien OWL.
// Liste mit Filter und Suche, darunter der Steckbrief mit Prüfstand, Status und Anrufverlauf.
import { gewaehltText } from '../logik.js';
import { esc } from '../markdown.js';
import { ladeKanzleienUndKontakte, speichereKanzlei, legeKontaktAn } from './daten.js';
import {
  STATUS, TELEFON_PRUEFUNG, NAMEN_PRUEFUNG, INTERESSE, NAECHSTER_SCHRITT, ERGEBNIS,
  filtere, zaehleStatus, statusText, telefonPruefungText, namenPruefungText, ergebnisText,
  ergebnisZuStatus, bereinigeKanzlei, telLink,
} from './logik.js';

const zustand = { daten: null, status: 'alle', suche: '' };

const optionen = (liste, gewaehlt, leer = null) => [
  ...(leer !== null ? [`<option value="">${esc(leer)}</option>`] : []),
  ...liste.map(([id, txt]) => `<option value="${esc(id)}"${id === gewaehlt ? ' selected' : ''}>${esc(txt)}</option>`),
].join('');

const datum = (iso) => (iso ? new Date(iso).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' }) : '–');

function zeigeMeldung(container, text, art = 'ok') {
  const el = container.querySelector('[data-meldung]');
  if (!el) return;
  el.textContent = text;
  el.dataset.art = art;
}

function listeHtml(kanzleien, aktivId) {
  const liste = filtere(zustand.daten.kanzleien, { status: zustand.status, suche: zustand.suche });
  if (!liste.length) return '<p class="akq-klein">Keine Kanzlei passt zum Filter.</p>';
  return `<ul class="kz-liste">${liste.map((k) => `
    <li><a class="kz-zeile${k.id === aktivId ? ' aktiv' : ''}" href="#/akquise/kanzleien/${esc(k.id)}">
      <span class="kz-nr">${Number(k.nr) || ''}</span>
      <span class="kz-text"><strong>${esc(k.kanzlei)}</strong>
        <small>${esc([k.ort, statusText(k.status)].filter(Boolean).join(' · '))}</small></span>
      <span class="kz-pruefung" data-pruefung="${esc(k.telefon_pruefung)}">${esc(telefonPruefungText(k.telefon_pruefung))}</span>
    </a></li>`).join('')}</ul>`;
}

function steckbriefHtml(k) {
  const kontakte = zustand.daten.kontakte.filter((z) => z.kanzlei_id === k.id);
  const tel = telLink(k.telefon);
  return `
    <section class="akq-karte kz-steckbrief">
      <h2>${esc(k.kanzlei)}</h2>
      <p class="akq-klein">${esc([k.ort, k.telefon].filter(Boolean).join(' · '))}
        ${tel ? ` · <a href="${esc(tel)}" data-waehlen="${esc(k.id)}" data-waehlen-tabelle="akquise_kanzleien">anrufen</a>` : ''}
        · letzter Kontakt: ${esc(datum(k.letzter_kontakt))}${k.gewaehlt_am ? ` · ${esc(gewaehltText(k.gewaehlt_am))}` : ''}</p>

      <form data-form="kanzlei" class="kz-form">
        <input type="hidden" name="id" value="${esc(k.id)}">
        <label>Kanzleiname<input name="kanzlei" value="${esc(k.kanzlei)}" required></label>
        <label>Ort<input name="ort" value="${esc(k.ort ?? '')}"></label>
        <label>Telefon<input name="telefon" value="${esc(k.telefon ?? '')}"></label>
        <label>Prüfstand Telefon<select name="telefon_pruefung">${optionen(TELEFON_PRUEFUNG, k.telefon_pruefung)}</select></label>
        <label>Ansprechpartner<input name="ansprechpartner" value="${esc(k.ansprechpartner ?? '')}"></label>
        <label>Prüfstand Name<select name="namen_pruefung">${optionen(NAMEN_PRUEFUNG, k.namen_pruefung)}</select></label>
        <label>Status<select name="status">${optionen(STATUS, k.status)}</select></label>
        <label>Interesse<select name="interesse">${optionen(INTERESSE, k.interesse ?? '', 'noch offen')}</select></label>
        <label>Nächster Schritt<select name="naechster_schritt">${optionen(NAECHSTER_SCHRITT, k.naechster_schritt ?? '', 'noch offen')}</select></label>
        <label>Wiedervorlage<input type="date" name="wiedervorlage" value="${esc(k.wiedervorlage ?? '')}"></label>
        <label>Hauptproblem<textarea name="problem" rows="2">${esc(k.problem ?? '')}</textarea></label>
        <label>Software<input name="software" value="${esc(k.software ?? '')}"></label>
        <label>KI-Erfahrung<input name="ki_erfahrung" value="${esc(k.ki_erfahrung ?? '')}"></label>
        <label>Zeitaufwand<input name="zeitaufwand" value="${esc(k.zeitaufwand ?? '')}"></label>
        <label>E-Mail<input type="email" name="email" value="${esc(k.email ?? '')}"></label>
        <label>Hinweis zur Prüfung<textarea name="hinweis" rows="2">${esc(k.hinweis ?? '')}</textarea></label>
        <label>Notiz<textarea name="notiz" rows="3">${esc(k.notiz ?? '')}</textarea></label>
        <button type="submit">Kanzlei speichern</button>
      </form>

      <h3>Anrufverlauf</h3>
      <form data-form="anruf" class="kz-form">
        <input type="hidden" name="kanzlei_id" value="${esc(k.id)}">
        <label>Ergebnis<select name="ergebnis">${optionen(ERGEBNIS, '')}</select></label>
        <label>Mit wem gesprochen<input name="mit_wem"></label>
        <label>Gesprächsnotiz<textarea name="notiz" rows="3"></textarea></label>
        <label class="kz-check"><input type="checkbox" name="status_setzen" checked> Status entsprechend setzen</label>
        <button type="submit">Anruf speichern</button>
      </form>
      <ul class="kz-verlauf">${kontakte.length ? kontakte.map((z) => `
        <li><strong>${esc(datum(z.erstellt_am))}</strong> · ${esc(ergebnisText(z.ergebnis))}${z.mit_wem ? ` · ${esc(z.mit_wem)}` : ''}
          ${z.notiz ? `<div>${esc(z.notiz)}</div>` : ''}</li>`).join('') : '<li class="akq-klein">Noch kein Anruf erfasst.</li>'}</ul>
    </section>`;
}

function rendern(container, detailId) {
  const k = detailId ? zustand.daten.kanzleien.find((x) => x.id === detailId) : null;
  const zaehl = zaehleStatus(zustand.daten.kanzleien);
  container.innerHTML = `
    <section class="akq-karte kz-kopf">
      <p class="akq-klein">${zustand.daten.kanzleien.length} Kanzleien in OWL · Telefonnummern und Namen mit Prüfstand, siehe Notiz „Steuerkanzleien-Datenbank“ im Vault.</p>
      <div class="kz-suche">
        <input type="search" data-suche placeholder="Name, Ort, Ansprechpartner oder Telefon" value="${esc(zustand.suche)}" autocomplete="off">
        <select data-status aria-label="Status-Filter">
          <option value="alle">Alle Status</option>
          ${STATUS.map(([id, txt]) => `<option value="${esc(id)}"${id === zustand.status ? ' selected' : ''}>${esc(txt)} (${zaehl[id]})</option>`).join('')}
        </select>
      </div>
      <p class="kz-meldung" data-meldung role="status" aria-live="polite"></p>
    </section>
    <div class="kz-zweispaltig">
      <div data-liste>${listeHtml(zustand.daten.kanzleien, k?.id)}</div>
      <div data-detail>${k ? steckbriefHtml(k) : '<p class="akq-klein">Eine Kanzlei aus der Liste antippen.</p>'}</div>
    </div>`;

  const suche = container.querySelector('[data-suche]');
  suche.addEventListener('input', () => {
    zustand.suche = suche.value;
    container.querySelector('[data-liste]').innerHTML = listeHtml(zustand.daten.kanzleien, k?.id);
  });
  container.querySelector('[data-status]').addEventListener('change', (e) => {
    zustand.status = e.target.value;
    container.querySelector('[data-liste]').innerHTML = listeHtml(zustand.daten.kanzleien, k?.id);
  });
}

// Ein Formular speichern, danach neu laden und die Ansicht erneut zeichnen (die Liste bleibt gefiltert).
async function speichern(container, detailId, vorgang, erfolgsText) {
  try {
    await vorgang();
    zustand.daten = await ladeKanzleienUndKontakte();
    rendern(container, detailId);
    zeigeMeldung(container, erfolgsText);
  } catch (e) {
    zeigeMeldung(container, e.message, 'fehler');
  }
}

export async function zeigeKanzleien(container, detailId) {
  container.innerHTML = '<p class="lade">Lädt …</p>';
  try {
    if (!zustand.daten) zustand.daten = await ladeKanzleienUndKontakte();
  } catch (e) {
    container.innerHTML = `<p class="lade">Fehler: ${esc(e.message)}</p>`;
    return;
  }
  rendern(container, detailId);

  // Formular-Absendungen über den Container (wird bei jeder Ansicht neu zugewiesen, daher keine Doppelauslösung).
  container.onsubmit = (e) => {
    e.preventDefault();
    const form = e.target;
    const werte = Object.fromEntries(new FormData(form));
    if (form.dataset.form === 'kanzlei') {
      let felder;
      try { felder = bereinigeKanzlei(werte); } catch (err) { zeigeMeldung(container, err.message, 'fehler'); return; }
      speichern(container, werte.id, () => speichereKanzlei(werte.id, felder), 'Kanzlei gespeichert.');
    } else if (form.dataset.form === 'anruf') {
      const neuerStatus = form.querySelector('[name="status_setzen"]').checked ? ergebnisZuStatus(werte.ergebnis) : null;
      speichern(container, detailId, () => legeKontaktAn(werte.kanzlei_id, werte, neuerStatus), 'Anruf gespeichert.');
    }
  };
}
