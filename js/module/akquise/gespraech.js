// Gesprächsmodus (Laptop): alles für einen Anruf auf einem Bildschirm, im Vollbild.
// Links die Firma, in der Mitte der Anruf (erster Abschnitt des Textes "gespraech"),
// rechts Ablehnungen, Vorzimmer und "Warum ich überzeugt bin" (alle weiteren Abschnitte).
import {
  telLink, fuelleVorlage, teileGespraech, statusText, heuteIso, ergebnisLabel, datumKurz, naechsteFaellige,
} from './logik.js';
import { esc, zuHtml, abschnitte } from './markdown.js';
import { formularHtml, verbindeFormular } from './formular.js';
import { TEL_ICON } from './teile.js';
import { aufnahmeSeit, starteAufnahme, stoppeAufnahme, dauerText, gespeichertesToken, speichereToken } from './aufnahme.js';

import { starteLive } from './live.js';

let overlay = null;
let imVollbild = false;
let zeitgeber = null;
let stoppeLive = () => {};
let aktuelleFirma = null;

// Aufnahme-Knopf (Text, Laufzeit, Zustand) nach dem aktuellen Stand aktualisieren.
function zeigeAufnahme() {
  const knopf = overlay && overlay.querySelector('[data-aufnahme]');
  if (!knopf) return;
  const seit = aufnahmeSeit();
  knopf.classList.toggle('laeuft', seit !== null);
  knopf.setAttribute('aria-pressed', seit !== null ? 'true' : 'false');
  knopf.querySelector('[data-aufnahme-text]').textContent = seit !== null
    ? `Aufnahme läuft ${dauerText(Date.now() - seit)} · Stopp`
    : 'Aufnahme starten';
}

function beiTaste(e) {
  if (e.key === 'Escape' && !document.fullscreenElement) schliesseGespraech();
}

function beiVollbildWechsel() {
  // Esc beendet im Vollbild zuerst das Vollbild (die Taste erreicht die Seite nicht): dann auch den Modus schließen.
  if (imVollbild && !document.fullscreenElement) { imVollbild = false; schliesseGespraech(); }
}

export function schliesseGespraech() {
  if (!overlay) return;
  clearInterval(zeitgeber);
  zeitgeber = null;
  stoppeLive();
  stoppeLive = () => {};
  overlay.remove();
  overlay = null;
  document.body.classList.remove('akq-gespraech-offen');
  document.removeEventListener('keydown', beiTaste);
  document.removeEventListener('fullscreenchange', beiVollbildWechsel);
  if (document.fullscreenElement && document.exitFullscreen) { imVollbild = false; document.exitFullscreen().catch(() => {}); }
}

export function oeffneGespraech(firma, zustand, neuLaden) {
  schliesseGespraech();
  overlay = document.createElement('div');
  overlay.className = 'akq-gespraech';
  overlay.setAttribute('role', 'dialog');
  overlay.setAttribute('aria-modal', 'true');
  overlay.setAttribute('aria-label', 'Gesprächsmodus');
  document.body.appendChild(overlay);
  document.body.classList.add('akq-gespraech-offen');
  document.addEventListener('keydown', beiTaste);
  document.addEventListener('fullscreenchange', beiVollbildWechsel);
  const wurzel = document.documentElement;
  if (wurzel.requestFullscreen && !document.fullscreenElement) {
    wurzel.requestFullscreen().then(() => { imVollbild = true; }).catch(() => { /* ohne Vollbild: Overlay reicht */ });
  }
  zeichne(firma, zustand, neuLaden, '');
}

function texteFuer(firma, zustand) {
  const gespraech = zustand.texte.gespraech?.inhalt;
  if (gespraech) return teileGespraech(fuelleVorlage(gespraech, firma));
  const spick = zustand.texte.spickzettel?.inhalt;
  return { mitte: spick ? fuelleVorlage(spick, firma) : '', rechts: '' };
}

function zeichne(firma, zustand, neuLaden, hinweis) {
  if (!overlay) return;
  const heute = heuteIso();
  const tel = telLink(firma.telefon);
  const { mitte, rechts } = texteFuer(firma, zustand);
  const oben = [firma.rang ? `#${Number(firma.rang)}` : '', firma.prio ? `Prio ${firma.prio}` : '', firma.ort, firma.branche]
    .filter(Boolean).map(esc).join(' · ');

  overlay.innerHTML = `
    <div class="akq-gs-leiste">
      <strong>Gesprächsmodus</strong>
      <span class="akq-klein">Esc schließt</span>
      <button type="button" class="akq-aufnahme" data-aufnahme aria-pressed="false" title="Nimmt das Gespräch lokal auf diesem PC auf">
        <span class="akq-aufnahme-punkt" aria-hidden="true"></span><span data-aufnahme-text>Aufnahme starten</span>
      </button>
      <button type="button" class="knopf-neutral" data-schliessen>Schließen</button>
    </div>
    <div class="akq-gs-raster">
      <section class="akq-gs-spalte akq-gs-firma" aria-label="Firma">
        ${hinweis ? `<p class="akq-gespeichert" role="status">${esc(hinweis)}</p>` : ''}
        <p class="akq-oberzeile">${oben}</p>
        <h1>${esc(firma.firma)}</h1>
        <p class="akq-gs-anrede">${esc(firma.anrede || firma.chef || 'Chef unbekannt')}</p>
        ${firma.chef ? `<p class="akq-klein">${esc(firma.chef)}${firma.chef_rolle ? ` · ${esc(firma.chef_rolle)}` : ''}</p>` : ''}
        ${tel ? `<a class="akq-gs-nummer" href="${tel}">${TEL_ICON}<span>${esc(firma.telefon)}</span></a>` : '<p>Keine Telefonnummer hinterlegt.</p>'}
        ${firma.telefon_hinweis ? `<p class="akq-klein">${esc(firma.telefon_hinweis)}</p>` : ''}
        <p class="akq-status"><span>Stand:</span> ${esc(statusText(firma, heute))}${firma.empfang_name ? ` · Empfang: <strong>${esc(firma.empfang_name)}</strong>` : ''}</p>
        ${firma.naechster_schritt ? `<p class="akq-klein">Nächster Schritt: ${esc(firma.naechster_schritt)}</p>` : ''}
        <div class="akq-knoepfe">
          <button type="button" data-ergebnis-oeffnen>Ergebnis eintragen</button>
          <button type="button" class="knopf-neutral" data-naechste>Nächste Firma ›</button>
        </div>
        ${formularHtml(firma, heute).replace(' id="akq-formular"', '')}
        <h2>Sein Problem</h2><p>${esc(firma.problem || '')}</p>
        ${firma.vorsicht ? `<div class="akq-gs-vorsicht"><h2>Vorsicht</h2><p>${esc(firma.vorsicht)}</p></div>` : ''}
        ${firma.loesung ? `<h3>Deine KI-Lösung</h3><p class="akq-klein">${esc(firma.loesung)}</p>` : ''}
      </section>
      <section class="akq-gs-spalte akq-gs-anruf" aria-label="Dein Anruf">${zuHtml(mitte)}</section>
      <section class="akq-gs-spalte akq-gs-hilfe" aria-label="Live-Assistent und Ablehnungen">
        <nav class="akq-gs-reiter" aria-label="Rechte Spalte">
          <button type="button" class="chip aktiv" data-reiter="live">Live</button>
          <button type="button" class="chip" data-reiter="texte">Texte</button>
        </nav>
        <div class="akq-gs-pane akq-live" data-pane="live" aria-live="polite">
          <div class="akq-live-pin" data-live-pin></div>
          <div class="akq-live-abschrift" data-live-text></div>
        </div>
        <div class="akq-gs-pane" data-pane="texte" hidden>${rechts
    ? `<nav class="akq-gs-sprung" aria-label="Springen zu">${abschnitte(rechts).map((a) => `<button type="button" class="chip" data-ziel="${esc(a.id)}">${esc(a.titel)}</button>`).join('')}</nav>${zuHtml(rechts)}`
    : '<p class="lade">Der Text „Gesprächsmodus“ fehlt noch. Bis dahin stehen Einwände und Vorzimmer im Reiter „Skript“.</p>'}</div>
      </section>
    </div>`;

  overlay.querySelectorAll('[data-reiter]').forEach((b) => b.addEventListener('click', () => {
    overlay.querySelectorAll('[data-reiter]').forEach((x) => x.classList.toggle('aktiv', x === b));
    overlay.querySelectorAll('[data-pane]').forEach((p) => { p.hidden = p.dataset.pane !== b.dataset.reiter; });
  }));
  stoppeLive();
  stoppeLive = starteLive(overlay.querySelector('[data-pane="live"]'), () => aktuelleFirma);
  aktuelleFirma = firma;

  overlay.querySelector('[data-schliessen]').addEventListener('click', schliesseGespraech);
  overlay.querySelector('[data-aufnahme]').addEventListener('click', () => {
    if (!gespeichertesToken()) {
      const eingabe = window.prompt('Einmalige Einrichtung der Aufnahme: Bitte das Kürzel hier einfügen (Strg+V) und mit OK bestätigen. Du findest es in der Datei link-token.txt im Ordner %APPDATA%\\gespraechs-rekorder. Einfacher: Auf dem PC registrieren.ps1 mit -Verbinden ausführen, dann ist es automatisch drin.');
      if (eingabe === null) return;
      if (!speichereToken(eingabe)) { window.alert('Das Kürzel ist ungültig (32 Zeichen, 0-9 und a-f).'); return; }
    }
    if (aufnahmeSeit() !== null) stoppeAufnahme(); else starteAufnahme();
    zeigeAufnahme();
  });
  zeigeAufnahme();
  if (!zeitgeber) zeitgeber = setInterval(zeigeAufnahme, 1000);
  const form = overlay.querySelector('.akq-formular');
  overlay.querySelector('[data-ergebnis-oeffnen]').addEventListener('click', () => {
    form.hidden = false;
    form.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  });
  overlay.querySelector('[data-naechste]').addEventListener('click', () => {
    const naechste = naechsteFaellige(zustand.firmen, firma.id, heute);
    if (!naechste) { zeichne(firma, zustand, neuLaden, 'Gerade ist niemand sonst dran.'); return; }
    location.hash = `#/akquise/firma/${naechste.id}`;
    zeichne(naechste, zustand, neuLaden, '');
  });

  verbindeFormular(form, firma, zustand, heute, async (eingabe, naechste) => {
    const neu = (await neuLaden(`#/akquise/firma/${naechste ? naechste.id : firma.id}`)) || zustand;
    const ziel = (naechste && neu.firmen.find((f) => f.id === naechste.id)) || neu.firmen.find((f) => f.id === firma.id) || firma;
    const text = `Gespeichert bei ${firma.firma}: ${ergebnisLabel(eingabe.ergebnis)}`
      + `${eingabe.wiedervorlage ? ` (weiter am ${datumKurz(eingabe.wiedervorlage)})` : ''}. `
      + (naechste ? 'Jetzt dran: diese Firma.' : 'Für heute ist niemand mehr dran.');
    zeichne(ziel, neu, neuLaden, text);
  });

  overlay.querySelectorAll('[data-ziel]').forEach((b) => b.addEventListener('click', () => {
    const ziel = overlay.querySelector(`#${CSS.escape(b.dataset.ziel)}`);
    if (ziel) ziel.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }));
  overlay.querySelectorAll('.akq-gs-spalte').forEach((s) => { s.scrollTop = 0; });
}
