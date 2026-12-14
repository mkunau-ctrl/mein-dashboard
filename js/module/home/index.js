import { registriere } from '../../registry.js';
import { parseHash } from '../../router.js';
import { ladeAlles } from './daten.js';
import { zeigeSucheIn } from '../suche/index.js';
import { gesamtKontostand, summeProMonat, warenwert, erwarteterWarenwert, schuldenSumme } from '../finanzen/berechnung.js';
import { sortiereSendungen, sortiereTermine } from '../sendungen/berechnung.js';
import { hakeTerminAb } from '../sendungen/daten.js';
import { zeigeOffen } from '../todos/offen.js';
import { zeigeAkquiseKarte } from '../akquise/home-karte.js';
import { zeigeWetter } from './wetter.js';
import { zeigeTalkmeKosten } from './talkme-kosten.js';

const HOME_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/></svg>';
const WALLET_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18"/><circle cx="16.5" cy="14.5" r="1.1" fill="currentColor" stroke="none"/></svg>';
const BOX_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8l9-5 9 5-9 5-9-5Z"/><path d="M3 8v8l9 5 9-5V8"/><path d="M12 13v8"/></svg>';
const AUSGABE_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 3h14v18l-3-2-2 2-2-2-2 2-2-2-3 2V3z"/><path d="M8 8h8M8 12h8"/></svg>';
const KALENDER_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/></svg>';

function zuletztGesehen(schluessel) {
  try {
    return localStorage.getItem(`home-zuletzt-gesehen-${schluessel}`) || '1970-01-01T00:00:00Z';
  } catch {
    return '1970-01-01T00:00:00Z';
  }
}

function merkeAlsGesehen(schluessel) {
  try {
    localStorage.setItem(`home-zuletzt-gesehen-${schluessel}`, new Date().toISOString());
  } catch {
    // localStorage nicht verfuegbar (privater Modus o. Ae.) - Punkt zeigt dann bei jedem Besuch, kein Blocker.
  }
}

function istNeu(eintrag, schluessel) {
  return Boolean(eintrag.erstellt_am) && eintrag.erstellt_am > zuletztGesehen(schluessel);
}

function esc(s) {
  return String(s).replace(/[&<>"]/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function heute() {
  return new Date().toISOString().slice(0, 10);
}

function begruessung() {
  const stunde = new Date().getHours();
  if (stunde < 11) return 'Guten Morgen';
  if (stunde < 18) return 'Guten Tag';
  return 'Guten Abend';
}

function heutigesDatum() {
  return new Date().toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
}

let zustand = null;
let containerRef = null;

async function ladeZustand() {
  zustand = await ladeAlles();
}

function abschnitt(titel, ziel, zeilenHtml) {
  return `
    <div class="section-head"><h2>${titel}</h2><a href="${ziel}" class="link-muted">Alle anzeigen</a></div>
    <div class="punkt-liste">${zeilenHtml || '<p class="lade">Nichts Offenes.</p>'}</div>`;
}

function renderHome(container) {
  const { finanzen, todos, sendungen, handyreparatur } = zustand;
  const gesetzt = finanzen.konten.length > 0;
  const stand = gesetzt ? gesamtKontostand(finanzen.konten, finanzen.expenses, finanzen.einnahmen, heute()) : null;
  const wert = warenwert(finanzen.teile, handyreparatur.auftraege);
  const inklWarenwert = gesetzt ? stand + wert : null;
  const wertErwartet = erwarteterWarenwert(finanzen.teile, handyreparatur.auftraege);
  const { forderungen, verbindlichkeiten } = schuldenSumme(finanzen.schulden, finanzen.zahlungen);
  const schuldenSaldo = forderungen - verbindlichkeiten;
  const gesamtMin = gesetzt ? stand + wert + schuldenSaldo : null;
  const gesamtErw = gesetzt ? stand + wertErwartet + schuldenSaldo : null;
  const eur = (v) => `${v.toFixed(2)} €`;
  const heuteDatum = new Date();
  const ausgabenMonat = summeProMonat(finanzen.expenses, heuteDatum.getFullYear(), heuteDatum.getMonth() + 1);
  const monatPraefix = heute().slice(0, 7);
  const einnahmenMonat = finanzen.einnahmen.filter((e) => String(e.datum).startsWith(monatPraefix)).reduce((sum, e) => sum + e.betrag, 0);

  const termineListe = sortiereTermine(sendungen.termine).slice(0, 3);
  const sendungenListe = sortiereSendungen(sendungen.sendungen).filter((s) => s.status !== 'zugestellt').slice(0, 3);

  const termineHtml = termineListe
    .map((t) => `<div class="punkt-zeile"><div class="icon-badge">${KALENDER_ICON}</div><div class="punkt-info"><strong>${esc(t.titel)}</strong><small>fällig ${t.faellig_am}${t.uhrzeit ? ` · ${esc(t.uhrzeit)} Uhr` : ''}${t.ort ? ` · ${esc(t.ort)}` : ''}</small></div>${istNeu(t, 'termine') ? '<span class="dot"></span>' : ''}<div class="punkt-aktionen"><button type="button" data-termin-ab="${t.id}" title="Abhaken">✓</button></div></div>`)
    .join('');
  const sendungenHtml = sendungenListe
    .map((s) => `<div class="punkt-zeile"><div class="icon-badge">${BOX_ICON}</div><div class="punkt-info"><strong>${esc(s.haendler)}</strong><small>${esc(s.status)}</small></div>${istNeu(s, 'sendungen') ? '<span class="dot"></span>' : ''}</div>`)
    .join('');
  container.innerHTML = `
    <div id="home-suche"></div>
    <div class="home-begruessung">
      <p class="greeting">${begruessung()},</p>
      <h1>Mark</h1>
      <p class="date">${heutigesDatum()}</p>
    </div>
    <div class="home-oben">
      <section id="home-akquise" class="home-akquise"></section>
      <section class="home-todos">
        <div class="section-head"><h2>To-dos <span class="akq-anzahl">${todos.offen.length}</span></h2><a href="#/todos/erledigt" class="link-muted">Erledigte</a></div>
        <div id="home-todo-liste"></div>
      </section>
    </div>
    <section id="home-talkme" class="home-talkme"></section>
    <div class="stat-karte gross" id="home-kontostand" style="cursor:pointer;">
      <small>Kontostand</small>
      <span>${gesetzt ? stand.toFixed(2) + ' €' : '–'}</span>
      ${gesetzt ? `<small>${inklWarenwert.toFixed(2)} € inkl. Warenwert</small>` : ''}
    </div>
    <div class="stat-grid stat-grid-finanz">
      <div class="stat" data-ziel="warenwert" style="cursor:pointer;">
        <div class="stat-lbl">Warenwert</div>
        <div class="stat-val gruen">${eur(wertErwartet)}</div>
        <div class="stat-val rot">${eur(wert)}</div></div>
      <div class="stat" data-schulden style="cursor:pointer;">
        <div class="stat-lbl">Schulden</div>
        <div class="stat-val gruen">${eur(forderungen)}</div>
        <div class="stat-val rot">${eur(verbindlichkeiten)}</div></div>
      <div class="stat" data-ziel="gesamt" style="cursor:pointer;">
        <div class="stat-lbl">Gesamt</div>
        <div class="stat-val gruen">${gesetzt ? eur(gesamtErw) : '–'}</div>
        <div class="stat-val rot">${gesetzt ? eur(gesamtMin) : '–'}</div></div>
    </div>
    <div class="stat-grid">
      <div class="stat" data-einaus style="grid-column:1/-1;cursor:pointer;"><div class="stat-lbl">Einnahmen und Ausgaben ${heuteDatum.toLocaleDateString('de-DE', { month: 'long' })}</div>
        <div class="stat-val gruen">+${eur(einnahmenMonat)}</div>
        <div class="stat-val rot">−${eur(ausgabenMonat)}</div></div>
    </div>
    <section>${abschnitt('Nächste Termine', '#/sendungen/termine', termineHtml)}</section>
    <section>${abschnitt('Aktuelle Sendungen', '#/sendungen/pakete', sendungenHtml)}</section>
    <section><div class="section-head"><h2>Wetter Lemgo</h2></div><div id="home-wetter"><p class="lade">Lade Wetter …</p></div></section>`;

  zeigeSucheIn(container.querySelector('#home-suche'));
  zeigeWetter(container.querySelector('#home-wetter'));
  zeigeTalkmeKosten(container.querySelector('#home-talkme'));
  // Seit 2026-12-01: Akquise ganz oben, daneben bzw. darunter die kompletten offenen To-dos (statt der drei neuesten).
  zeigeAkquiseKarte(container.querySelector('#home-akquise'), zustand.akquise);
  zeigeOffen(container.querySelector('#home-todo-liste'), todos, async () => {
    await ladeZustand();
    if (containerRef === container && container.isConnected) renderHome(container);
  }).catch((e) => { container.querySelector('#home-todo-liste').textContent = `To-dos konnten nicht angezeigt werden: ${e.message}`; });

  container.querySelectorAll('[data-termin-ab]').forEach((b) => {
    b.addEventListener('click', async () => {
      b.disabled = true;
      try {
        await hakeTerminAb(b.dataset.terminAb);
        await ladeZustand();
        if (containerRef === container && container.isConnected) renderHome(container);
      } catch (err) { alert(err.message); b.disabled = false; }
    });
  });

  if (gesetzt) {
    container.querySelector('#home-kontostand').addEventListener('click', () => {
      location.hash = '#/home/kontostand';
    });
  }
  container.querySelector('[data-schulden]').addEventListener('click', () => {
    location.hash = '#/finanzen/uebersicht/schulden';
  });
  container.querySelector('[data-einaus]').addEventListener('click', () => {
    location.hash = '#/finanzen/uebersicht/einnahmen-ausgaben';
  });
  container.querySelectorAll('.stat[data-ziel]').forEach((el) => {
    el.addEventListener('click', () => { location.hash = `#/home/${el.dataset.ziel}`; });
  });

  merkeAlsGesehen('termine');
  merkeAlsGesehen('sendungen');
  merkeAlsGesehen('todos');
}

async function zeigeAktuelleAnsicht() {
  const { unterseite } = parseHash(location.hash);
  if (unterseite === 'kontostand') {
    const { zeigeKontostandDetail } = await import('./kontostand.js');
    containerRef.innerHTML = '';
    await zeigeKontostandDetail(containerRef, zustand);
  } else if (unterseite === 'gesamt') {
    const { zeigeGesamtDetail } = await import('./gesamt.js');
    containerRef.innerHTML = '';
    await zeigeGesamtDetail(containerRef, zustand);
  } else if (unterseite === 'warenwert') {
    const { zeigeWarenwertDetail } = await import('./warenwert.js');
    containerRef.innerHTML = '';
    await zeigeWarenwertDetail(containerRef, zustand);
  } else {
    renderHome(containerRef);
  }
}

function beiHashwechsel() {
  const { modul } = parseHash(location.hash);
  if (modul === 'home' && containerRef && containerRef.isConnected) zeigeAktuelleAnsicht();
}

registriere({
  id: 'home',
  titel: 'Home',
  icon: HOME_ICON,
  async init(container) {
    containerRef = container;
    window.addEventListener('hashchange', beiHashwechsel);
    if (zustand) await zeigeAktuelleAnsicht();
    await ladeZustand();
    if (containerRef === container && containerRef.isConnected) await zeigeAktuelleAnsicht();
  },
});
