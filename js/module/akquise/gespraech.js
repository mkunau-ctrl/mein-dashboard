// Gesprächsmodus (Laptop): alles für einen Anruf auf einem Bildschirm, im Vollbild.
// Links die Firma und das Ergebnis-Formular, in der Mitte der Anruf: Weiche "Wer ist dran?", Phasenband,
// Schnellwahl und die geöffnete Situationskarte über dem Skript, rechts Live-Assistent, Karten und Texte.
// Tasten (nicht im Eingabefeld): C B K M W N = Weiche, 1-0/F1/F2 = Schnellwahl, / = Suche, Esc = Karte zu, Strg+Enter = Speichern.
import {
  telLink, fuelleVorlage, teileGespraech, statusText, heuteIso, ergebnisLabel, datumKurz, naechsteFaellige,
} from './logik.js';
import { esc, zuHtml, abschnitte } from './markdown.js';
import { formularHtml, verbindeFormular } from './formular.js';
import { TEL_ICON } from './teile.js';
import { aufnahmeSeit, starteAufnahme, stoppeAufnahme, dauerText, gespeichertesToken, speichereToken } from './aufnahme.js';
import { setzeKartenStatus } from './daten.js';
import {
  kartePerId, kartePerTaste, filtereKarten, sucheKarten, kartenVorschlag, weicheAusTaste, tasteAusEvent,
} from './karten-logik.js';
import { weicheHtml, phasenHtml, schnellwahlHtml, karteHtml, kartenListeHtml, kartenPaneHtml } from './karten.js';

import { starteLive } from './live.js';
import { hole } from './dienst.js';

let overlay = null;
let imVollbild = false;
let zeitgeber = null;
let dienstTimer = null;
let stoppeLive = () => {};
let aktuelleFirma = null;
let aktuellerZustand = null;
let formSteuerung = null;

const neuerAnruf = (firmaId = '') => ({
  firmaId, phase: 'wer', offen: null, genutzt: [], start: Date.now(), suche: '', gruppe: '', status: '', weiche: '',
});
let gs = neuerAnruf();

const karten = () => aktuellerZustand?.situationen || [];

// Wahrer Zustand laut Dienst (true/false), null wenn der Dienst nicht antwortet. Der Browser-Speicher allein kann falsch liegen
// (anderer Tab, andere Adresse, Neuladen), dann schickte der Knopf "start" statt "stopp".
let dienstAktiv = null;
let dienstSeit = null;
async function fragDienst() {
  const t = gespeichertesToken();
  if (!t) { dienstAktiv = null; return; }
  const st = await hole('/status', t);
  if (!st || typeof st.aktiv !== 'boolean') { dienstAktiv = null; return; }
  if (st.aktiv && !dienstAktiv) dienstSeit = aufnahmeSeit() ?? Date.now();
  dienstAktiv = st.aktiv;
}
function laeuftAufnahme() {
  return dienstAktiv !== null ? dienstAktiv : aufnahmeSeit() !== null;
}
async function warteAufZustand(soll, maxMs) {
  const ende = Date.now() + maxMs;
  while (Date.now() < ende) {
    await fragDienst();
    if (dienstAktiv === soll || dienstAktiv === null) return;
    await new Promise((r) => setTimeout(r, 600));
  }
}

// Aufnahme-Knopf (Text, Laufzeit, Zustand) nach dem aktuellen Stand aktualisieren.
function zeigeAufnahme() {
  const knopf = overlay && overlay.querySelector('[data-aufnahme]');
  if (!knopf) return;
  const laeuft = laeuftAufnahme();
  const seit = laeuft ? (aufnahmeSeit() ?? dienstSeit ?? Date.now()) : null;
  knopf.classList.toggle('laeuft', seit !== null);
  knopf.setAttribute('aria-pressed', seit !== null ? 'true' : 'false');
  knopf.querySelector('[data-aufnahme-text]').textContent = seit !== null
    ? `Aufnahme läuft ${dauerText(Date.now() - seit)} · Stopp`
    : 'Aufnahme starten';
  const uhr = overlay.querySelector('[data-uhr]');
  if (uhr) uhr.textContent = `Anruf ${dauerText(Date.now() - gs.start)}`;
}

// ---------- Karten, Weiche, Phasen ----------
function zeigeReiter(name) {
  overlay.querySelectorAll('[data-reiter]').forEach((x) => x.classList.toggle('aktiv', x.dataset.reiter === name));
  overlay.querySelectorAll('[data-pane]').forEach((p) => { p.hidden = p.dataset.pane !== name; });
}

function zeigePhase() {
  overlay.querySelectorAll('[data-phase]').forEach((b) => b.classList.toggle('aktiv', b.dataset.phase === gs.phase));
}

function zeigeGenutzt() {
  const ziel = overlay.querySelector('[data-genutzt]');
  if (!ziel) return;
  ziel.innerHTML = gs.genutzt.length
    ? `<p class="akq-klein">Karten in diesem Anruf (landen als Einwände im Verlauf):</p><div class="akq-wahl">${gs.genutzt.map((id) => `
        <span class="chip akq-genutzt-chip">${esc(id)} <button type="button" data-entfernen="${esc(id)}" aria-label="${esc(id)} entfernen">×</button></span>`).join('')}</div>`
    : '';
  ziel.querySelectorAll('[data-entfernen]').forEach((b) => b.addEventListener('click', () => {
    gs.genutzt = gs.genutzt.filter((id) => id !== b.dataset.entfernen);
    zeigeGenutzt();
  }));
}

function zeigeKartenListe() {
  const ziel = overlay.querySelector('[data-kliste]');
  if (!ziel) return;
  const liste = gs.suche.trim()
    ? sucheKarten(karten(), gs.suche).filter((k) => (!gs.status || k.status === gs.status) && (!gs.gruppe || k.gruppe === gs.gruppe))
    : filtereKarten(karten(), { gruppe: gs.gruppe, status: gs.status });
  ziel.innerHTML = kartenListeHtml(liste);
  ziel.querySelectorAll('[data-karte]').forEach((b) => b.addEventListener('click', () => oeffneKarte(b.dataset.karte)));
}

function zeichneKartenPane() {
  const pane = overlay.querySelector('[data-pane="karten"]');
  if (!pane) return;
  pane.innerHTML = kartenPaneHtml({
    karten: karten(), texte: aktuellerZustand.texte, fehler: aktuellerZustand.kartenFehler,
    suche: gs.suche, gruppe: gs.gruppe, status: gs.status,
  });
  const suche = pane.querySelector('[data-ksuche]');
  if (suche) {
    suche.addEventListener('input', () => { gs.suche = suche.value; zeigeKartenListe(); });
    suche.addEventListener('keydown', (e) => {
      if (e.key !== 'Enter') return;
      e.preventDefault();
      const erste = pane.querySelector('[data-kliste] [data-karte]');
      if (erste) oeffneKarte(erste.dataset.karte);
    });
  }
  pane.querySelectorAll('[data-gruppe]').forEach((b) => b.addEventListener('click', () => { gs.gruppe = b.dataset.gruppe; zeichneKartenPane(); }));
  pane.querySelectorAll('[data-kstatus]').forEach((b) => b.addEventListener('click', () => { gs.status = b.dataset.kstatus; zeichneKartenPane(); }));
  zeigeKartenListe();
}

function zeigeOffeneKarte() {
  const kasten = overlay.querySelector('[data-karte-offen]');
  const karte = gs.offen ? kartePerId(karten(), gs.offen) : null;
  kasten.hidden = !karte;
  if (!karte) { kasten.innerHTML = ''; return; }
  kasten.innerHTML = karteHtml(karte, aktuelleFirma, karten());
  kasten.querySelector('[data-karte-zu]').addEventListener('click', schliesseKarte);
  kasten.querySelectorAll('.akq-kartenlink').forEach((b) => b.addEventListener('click', () => oeffneKarte(b.dataset.karte)));
  kasten.querySelectorAll('[data-karten-status]').forEach((b) => b.addEventListener('click', async () => {
    b.disabled = true;
    try {
      await setzeKartenStatus(karte, b.dataset.kartenStatus);
      karte.status = b.dataset.kartenStatus;
      if (karte.status === 'archiv') schliesseKarte(); else zeigeOffeneKarte();
      zeichneKartenPane();
      overlay.querySelector('[data-schnellwahl]').innerHTML = schnellwahlHtml(karten());
      verbindeSchnellwahl();
    } catch (err) { b.disabled = false; window.alert(err.message); }
  }));
  overlay.querySelector('.akq-gs-anruf').scrollTop = 0;
}

function oeffneKarte(id) {
  const karte = kartePerId(karten(), id);
  if (!karte) return;
  gs.offen = id;
  if (!gs.genutzt.includes(id)) gs.genutzt.push(id);
  if (karte.phase) { gs.phase = karte.phase; zeigePhase(); }
  if (formSteuerung) formSteuerung.setzeVorschlag(kartenVorschlag(karte));
  zeigeOffeneKarte();
  zeigeGenutzt();
}

function schliesseKarte() {
  gs.offen = null;
  zeigeOffeneKarte();
}

function waehleWeiche(w) {
  gs.weiche = w.taste;
  gs.phase = 'wer';
  zeigePhase();
  overlay.querySelectorAll('[data-weiche]').forEach((b) => b.classList.toggle('aktiv', b.dataset.weiche === w.taste));
  oeffneKarte(w.karte);
  if (formSteuerung) formSteuerung.setzeVorschlag({ mit_wem: w.mit_wem });
}

function verbindeSchnellwahl() {
  overlay.querySelectorAll('[data-schnellwahl] [data-karte]').forEach((b) => b.addEventListener('click', () => oeffneKarte(b.dataset.karte)));
}

function beiTaste(e) {
  if (!overlay) return;
  const taste = tasteAusEvent(e);
  if (!taste) return;
  if (taste === 'Escape') {
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target?.tagName)) { e.target.blur(); return; }
    if (gs.offen) { schliesseKarte(); return; }
    if (!document.fullscreenElement) schliesseGespraech();
    return;
  }
  if (taste === 'Strg+Enter') {
    const form = overlay.querySelector('.akq-formular');
    if (form && !form.hidden) { e.preventDefault(); form.requestSubmit(); }
    return;
  }
  if (taste === '/') {
    e.preventDefault();
    zeigeReiter('karten');
    overlay.querySelector('[data-ksuche]')?.focus();
    return;
  }
  const weiche = weicheAusTaste(taste);
  if (weiche) { e.preventDefault(); waehleWeiche(weiche); return; }
  const karte = kartePerTaste(karten(), taste);
  if (karte) { e.preventDefault(); oeffneKarte(karte.id); }
}

// Der Aufnahme-Knopf öffnet einen Windows-Link; der Browser beendet dabei oft das Vollbild. Das darf den Modus nicht schließen.
let vollbildPauseBis = 0;

function beiVollbildWechsel() {
  // Esc beendet im Vollbild zuerst das Vollbild (die Taste erreicht die Seite nicht): dann auch den Modus schließen.
  if (imVollbild && !document.fullscreenElement) {
    imVollbild = false;
    if (Date.now() < vollbildPauseBis) return;
    schliesseGespraech();
  }
}

export function schliesseGespraech() {
  if (!overlay) return;
  clearInterval(zeitgeber);
  zeitgeber = null;
  clearInterval(dienstTimer);
  dienstTimer = null;
  stoppeLive();
  stoppeLive = () => {};
  overlay.remove();
  overlay = null;
  formSteuerung = null;
  document.body.classList.remove('akq-gespraech-offen');
  document.removeEventListener('keydown', beiTaste);
  document.removeEventListener('fullscreenchange', beiVollbildWechsel);
  if (document.fullscreenElement && document.exitFullscreen) { imVollbild = false; document.exitFullscreen().catch(() => {}); }
}

export function oeffneGespraech(firma, zustand, neuLaden) {
  schliesseGespraech();
  gs = neuerAnruf(firma.id);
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
  if (gs.firmaId !== firma.id) gs = neuerAnruf(firma.id);
  aktuellerZustand = zustand;
  aktuelleFirma = firma;
  const heute = heuteIso();
  const tel = telLink(firma.telefon);
  const { mitte, rechts } = texteFuer(firma, zustand);
  const oben = [firma.rang ? `#${Number(firma.rang)}` : '', firma.prio ? `Prio ${firma.prio}` : '', firma.ort, firma.branche]
    .filter(Boolean).map(esc).join(' · ');

  overlay.innerHTML = `
    <div class="akq-gs-leiste">
      <strong>Gesprächsmodus</strong>
      <span class="akq-klein">Esc schließt</span>
      <button type="button" class="chip akq-uhr" data-uhr title="Gesprächsdauer; Klick setzt auf null">Anruf 00:00</button>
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
      <section class="akq-gs-spalte akq-gs-anruf" aria-label="Dein Anruf">
        <div class="akq-weiche" role="group" aria-label="Wer ist dran?">
          <span class="akq-klein">Wer ist dran?</span>${weicheHtml(gs.weiche)}
        </div>
        <nav class="akq-phasen" aria-label="Phase des Anrufs">${phasenHtml(gs.phase)}</nav>
        <div class="akq-schnellwahl" data-schnellwahl aria-label="Schnellwahl">${schnellwahlHtml(zustand.situationen || [])}</div>
        <div class="akq-karte-offen" data-karte-offen hidden></div>
        <div data-skript>${zuHtml(mitte)}</div>
      </section>
      <section class="akq-gs-spalte akq-gs-hilfe" aria-label="Live-Assistent, Karten und Texte">
        <nav class="akq-gs-reiter" aria-label="Rechte Spalte">
          <button type="button" class="chip aktiv" data-reiter="live">Live</button>
          <button type="button" class="chip" data-reiter="karten">Karten</button>
          <button type="button" class="chip" data-reiter="texte">Texte</button>
        </nav>
        <div class="akq-gs-pane akq-live" data-pane="live" aria-live="polite">
          <details class="akq-live-test"><summary>Testmodus</summary>
            <ul class="akq-live-pruef" data-live-check></ul>
            <button type="button" class="chip" data-live-test>Test starten</button>
            <p class="akq-klein">Zeigt in ein paar Sekunden erfundene Sätze und einen Vorschlag, auch ohne Aufnahme.</p>
          </details>
          <div class="akq-live-pin" data-live-pin></div>
          <p class="akq-klein akq-live-bericht" data-live-bericht aria-live="polite"></p>
          <div class="akq-live-abschrift" data-live-text></div>
        </div>
        <div class="akq-gs-pane" data-pane="karten" hidden></div>
        <div class="akq-gs-pane" data-pane="texte" hidden>${rechts
    ? `<nav class="akq-gs-sprung" aria-label="Springen zu">${abschnitte(rechts).map((a) => `<button type="button" class="chip" data-ziel="${esc(a.id)}">${esc(a.titel)}</button>`).join('')}</nav>${zuHtml(rechts)}`
    : '<p class="lade">Der Text „Gesprächsmodus“ fehlt noch. Bis dahin stehen Einwände und Vorzimmer im Reiter „Skript“.</p>'}</div>
      </section>
    </div>`;

  overlay.querySelectorAll('[data-reiter]').forEach((b) => b.addEventListener('click', () => zeigeReiter(b.dataset.reiter)));
  stoppeLive();
  stoppeLive = starteLive(overlay.querySelector('[data-pane="live"]'), () => aktuelleFirma, karten);

  overlay.querySelector('[data-schliessen]').addEventListener('click', schliesseGespraech);
  overlay.querySelector('[data-uhr]').addEventListener('click', () => { gs.start = Date.now(); zeigeAufnahme(); });
  overlay.querySelector('[data-aufnahme]').addEventListener('click', () => {
    if (!gespeichertesToken()) {
      const eingabe = window.prompt('Einmalige Einrichtung der Aufnahme: Bitte das Kürzel hier einfügen (Strg+V) und mit OK bestätigen. Du findest es in der Datei link-token.txt im Ordner %APPDATA%\\gespraechs-rekorder. Einfacher: Auf dem PC registrieren.ps1 mit -Verbinden ausführen, dann ist es automatisch drin.');
      if (eingabe === null) return;
      if (!speichereToken(eingabe)) { window.alert('Das Kürzel ist ungültig (32 Zeichen, 0-9 und a-f).'); return; }
    }
    vollbildPauseBis = Date.now() + 5000;
    if (laeuftAufnahme()) { stoppeAufnahme(); dienstAktiv = false; } else { starteAufnahme(); dienstAktiv = true; dienstSeit = Date.now(); }
    zeigeAufnahme();
  });
  zeigeAufnahme();
  if (!zeitgeber) zeitgeber = setInterval(zeigeAufnahme, 1000);
  if (!dienstTimer) dienstTimer = setInterval(fragDienst, 2000);
  fragDienst();
  const form = overlay.querySelector('.akq-formular');
  overlay.querySelector('[data-ergebnis-oeffnen]').addEventListener('click', () => {
    form.hidden = false;
    form.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  });
  overlay.querySelector('[data-naechste]').addEventListener('click', async () => {
    const naechste = naechsteFaellige(zustand.firmen, firma.id, heute);
    if (!naechste) { zeichne(firma, zustand, neuLaden, 'Gerade ist niemand sonst dran.'); return; }
    // Ein Klick: laufende Aufnahme beenden, zur nächsten Firma wechseln und dort neu aufnehmen.
    const warAn = laeuftAufnahme();
    location.hash = `#/akquise/firma/${naechste.id}`;
    zeichne(naechste, zustand, neuLaden, warAn ? 'Nächste Firma, Aufnahme wird neu gestartet …' : '');
    if (!warAn || !gespeichertesToken()) return;
    vollbildPauseBis = Date.now() + 15000;
    stoppeAufnahme();
    await warteAufZustand(false, 12000);
    if (overlay && aktuelleFirma && aktuelleFirma.id === naechste.id) {
      starteAufnahme(); dienstAktiv = true; dienstSeit = Date.now();
      zeigeAufnahme();
    }
  });

  formSteuerung = verbindeFormular(form, firma, zustand, heute, async (eingabe, naechste) => {
    const neu = (await neuLaden(`#/akquise/firma/${naechste ? naechste.id : firma.id}`)) || zustand;
    const ziel = (naechste && neu.firmen.find((f) => f.id === naechste.id)) || neu.firmen.find((f) => f.id === firma.id) || firma;
    const text = `Gespeichert bei ${firma.firma}: ${ergebnisLabel(eingabe.ergebnis)}`
      + `${eingabe.wiedervorlage ? ` (weiter am ${datumKurz(eingabe.wiedervorlage)})` : ''}. `
      + (naechste ? 'Jetzt dran: diese Firma.' : 'Für heute ist niemand mehr dran.');
    gs = neuerAnruf('');
    zeichne(ziel, neu, neuLaden, text);
  }, {
    zusatz: () => {
      const sekunden = Math.round((Date.now() - gs.start) / 1000);
      return { einwaende: gs.genutzt, dauer_s: sekunden >= 5 ? sekunden : '', phase_ende: gs.phase };
    },
  });

  overlay.querySelectorAll('[data-weiche]').forEach((b) => b.addEventListener('click', () => waehleWeiche(weicheAusTaste(b.dataset.weiche))));
  overlay.querySelectorAll('[data-phase]').forEach((b) => b.addEventListener('click', () => { gs.phase = b.dataset.phase; zeigePhase(); }));
  verbindeSchnellwahl();
  zeichneKartenPane();
  zeigeOffeneKarte();
  zeigeGenutzt();

  overlay.querySelectorAll('[data-ziel]').forEach((b) => b.addEventListener('click', () => {
    const ziel = overlay.querySelector(`#${CSS.escape(b.dataset.ziel)}`);
    if (ziel) ziel.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }));
  overlay.querySelectorAll('.akq-gs-spalte').forEach((s) => { s.scrollTop = 0; });
}
