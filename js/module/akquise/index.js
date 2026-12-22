// Akquise-Bereich (#/akquise): Anrufliste mit Steckbriefen, Gesprächsskript, "Mein Angebot".
// Daten und Texte liegen in Supabase (akquise_*), das Repo enthält nur die Oberfläche.
import { registriere } from '../../registry.js';
import { parseHash } from '../../router.js';
import { ICONS } from '../../icons.js';
import { ladeAlles } from './daten.js';
import { zeigeListe } from './liste.js';
import { zeigeText } from './texte.js';
import { zeigeStatistik } from './statistik.js';
import { zeigeRueckruf } from './rueckruf.js';
import { zeigeKanzleien } from './kanzleien/index.js';
import { installiereWaehlMerker } from './waehlen.js';

installiereWaehlMerker();

const TABS = [['liste', 'Anrufliste'], ['kanzleien', 'Kanzleien'], ['skript', 'Skript'], ['angebot', 'Angebot'], ['statistik', 'Statistik']];

let zustand = null;
let containerRef = null;
let horchtAufHash = false;

async function ladeZustand() {
  zustand = await ladeAlles();
}

function baueRahmen(container) {
  container.innerHTML = `
    <nav class="tab-leiste">${TABS.map(([id, txt]) => `<button data-tab="${id}" type="button">${txt}</button>`).join('')}</nav>
    <div id="akq-inhalt"><p class="lade">Lädt …</p></div>`;
  container.querySelectorAll('.tab-leiste button').forEach((b) => {
    b.addEventListener('click', () => { location.hash = `#/akquise/${b.dataset.tab}`; });
  });
}

// Lädt neu und zeigt dann entweder die Zielseite (z. B. die nächste Firma nach "Speichern") oder die aktuelle.
async function neuLaden(zielHash) {
  await ladeZustand();
  if (zielHash && zielHash !== location.hash) { location.hash = zielHash; return zustand; }
  if (containerRef && containerRef.isConnected) zeigeAktuelleAnsicht();
  return zustand;
}

function zeigeAktuelleAnsicht() {
  const { unterseite, detail } = parseHash(location.hash);
  const tab = TABS.some(([id]) => id === unterseite) ? unterseite : 'liste';
  containerRef.querySelectorAll('.tab-leiste button').forEach((b) => {
    const aktiv = b.dataset.tab === tab;
    b.classList.toggle('aktiv', aktiv);
    // Am Handy ist die Leiste breiter als der Bildschirm: den gewählten Reiter in die Mitte holen (nur waagerecht).
    if (aktiv && b.scrollIntoView) b.scrollIntoView({ inline: 'center', block: 'nearest' });
  });
  const inhalt = containerRef.querySelector('#akq-inhalt');
  if (!zustand) return;
  try {
    if (unterseite === 'rueckruf') zeigeRueckruf(inhalt, zustand, neuLaden);
    else if (tab === 'liste') zeigeListe(inhalt, zustand, unterseite === 'firma' ? detail : null, neuLaden);
    else if (tab === 'statistik') zeigeStatistik(inhalt, zustand);
    else if (tab === 'kanzleien') zeigeKanzleien(inhalt, unterseite === 'kanzleien' ? detail : null);
    else zeigeText(inhalt, zustand, tab);
  } catch (e) {
    inhalt.innerHTML = '<p class="lade"></p>';
    inhalt.firstChild.textContent = `Fehler: ${e.message}`;
  }
}

function beiHashwechsel() {
  const { modul } = parseHash(location.hash);
  if (modul === 'akquise' && containerRef && containerRef.isConnected) zeigeAktuelleAnsicht();
}

registriere({
  id: 'akquise',
  titel: 'Akquise',
  icon: ICONS.akquise,
  async init(container) {
    containerRef = container;
    baueRahmen(container);
    if (!horchtAufHash) { window.addEventListener('hashchange', beiHashwechsel); horchtAufHash = true; }
    if (zustand) zeigeAktuelleAnsicht();
    await ladeZustand();
    if (containerRef === container && containerRef.isConnected) zeigeAktuelleAnsicht();
  },
  async aktualisieren() {
    await neuLaden();
  },
});
