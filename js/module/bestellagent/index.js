import { registriere } from '../../registry.js';
import { ladeAlles } from './daten.js';
import { FILTER, filtere, sortiere, kennzahlen, verlauf, istOffen, linienPunkte, datumKurz } from './berechnung.js';

const LEER = { anfragen: [], meldungen: [] };

function el(tag, klasse, text) {
  const e = document.createElement(tag);
  if (klasse) e.className = klasse;
  if (text !== undefined && text !== null) e.textContent = String(text);
  return e;
}

function linie(werte) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 120 36');
  svg.setAttribute('width', '120');
  svg.setAttribute('height', '36');
  svg.setAttribute('aria-hidden', 'true');
  const p = document.createElementNS(ns, 'polyline');
  p.setAttribute('points', linienPunkte(werte));
  p.setAttribute('fill', 'none');
  p.setAttribute('stroke', 'currentColor');
  p.setAttribute('stroke-width', '2');
  p.setAttribute('stroke-linecap', 'round');
  p.setAttribute('stroke-linejoin', 'round');
  svg.appendChild(p);
  return svg;
}

function kachel(titel, zahl, werte) {
  const k = el('div', 'stat-karte');
  k.appendChild(el('small', null, titel));
  k.appendChild(el('strong', null, zahl));
  if (werte.length > 1) k.appendChild(linie(werte));
  return k;
}

function protokollZeilen(daten) {
  const liste = Array.isArray(daten?.protokoll) ? daten.protokoll : [];
  const box = el('div', 'punkt-liste');
  if (liste.length === 0) box.appendChild(el('p', 'lade', 'Noch kein Protokoll.'));
  for (const p of liste) {
    const z = el('div', 'punkt-zeile');
    const info = el('div', 'punkt-info');
    info.appendChild(el('strong', null, `${p.akteur ?? ''}: ${p.aktion ?? ''}`));
    info.appendChild(el('small', null, `${datumKurz(p.zeit)}${p.details ? ` · ${p.details}` : ''}`));
    z.appendChild(info);
    box.appendChild(z);
  }
  return box;
}

function zeichne(wurzel, daten, zustand) {
  wurzel.replaceChildren();
  const z = kennzahlen(daten.anfragen);
  const kopf = el('div', 'stat-grid');
  kopf.appendChild(kachel('Offen', z.offen, verlauf(daten.anfragen, istOffen)));
  kopf.appendChild(kachel('Rückfrage', z.rueckfrage, verlauf(daten.anfragen, (a) => a.status.startsWith('Rückfrage'))));
  kopf.appendChild(kachel('Mit Hinweis', z.mitHinweis, verlauf(daten.anfragen, (a) => a.hinweis)));
  kopf.appendChild(kachel('Gesamt', z.gesamt, []));
  wurzel.appendChild(kopf);

  const hinweis = el('p', 'lade', 'Der Agent bestellt und sendet nie selbst. Alles braucht die Freigabe eines Mitarbeiters.');
  wurzel.appendChild(hinweis);

  const chips = el('div', 'chips');
  for (const f of FILTER) {
    const c = el('button', `chip${zustand.filter === f.id ? ' aktiv' : ''}`, f.titel);
    c.type = 'button';
    c.addEventListener('click', () => { zustand.filter = f.id; zeichne(wurzel, daten, zustand); });
    chips.appendChild(c);
  }
  wurzel.appendChild(chips);

  const suche = document.createElement('input');
  suche.type = 'search';
  suche.placeholder = 'Kunde oder Betreff suchen …';
  suche.value = zustand.suche;
  suche.style.width = '100%';
  suche.addEventListener('change', () => { zustand.suche = suche.value; zeichne(wurzel, daten, zustand); });
  wurzel.appendChild(suche);

  const treffer = sortiere(filtere(daten.anfragen, zustand.filter, zustand.suche));
  const liste = el('div', 'punkt-liste');
  if (treffer.length === 0) liste.appendChild(el('p', 'lade', 'Keine Anfragen. Der Agent meldet sich hier, sobald Mails verarbeitet sind.'));
  for (const a of treffer) {
    const block = el('div', 'punkt-zeile');
    block.style.flexDirection = 'column';
    block.style.alignItems = 'stretch';
    const zeile = el('div');
    zeile.style.display = 'flex';
    zeile.style.gap = '12px';
    const info = el('div', 'punkt-info');
    info.appendChild(el('strong', null, a.kunde || 'Unbekannt'));
    info.appendChild(el('small', null, `${a.betreff ?? ''} · ${datumKurz(a.eingang)}`));
    zeile.appendChild(info);
    const status = el('small', null, a.hinweis ? `${a.status} · Hinweis` : a.status);
    status.style.marginLeft = 'auto';
    zeile.appendChild(status);
    block.appendChild(zeile);
    const det = el('details');
    det.appendChild(el('summary', 'lade', 'Protokoll'));
    det.appendChild(protokollZeilen(a.daten));
    block.appendChild(det);
    liste.appendChild(block);
  }
  wurzel.appendChild(liste);

  if (daten.meldungen.length > 0) {
    const k2 = el('div', 'section-head');
    k2.appendChild(el('h2', null, 'Letzte Meldungen'));
    wurzel.appendChild(k2);
    const m = el('div', 'punkt-liste');
    for (const x of daten.meldungen.slice(0, 8)) {
      const zeile = el('div', 'punkt-zeile');
      const info = el('div', 'punkt-info');
      info.appendChild(el('strong', null, x.titel));
      info.appendChild(el('small', null, `${x.text ?? ''} · ${datumKurz(x.erstellt_am)}`));
      zeile.appendChild(info);
      m.appendChild(zeile);
    }
    wurzel.appendChild(m);
  }
}

let aktuellerContainer = null;
let zustand = { filter: 'alle', suche: '' };

async function lade(container) {
  const wurzel = container.querySelector('[data-bestellagent]');
  if (!wurzel) return;
  let daten = LEER;
  try {
    daten = await ladeAlles();
  } catch (e) {
    wurzel.replaceChildren(el('p', 'lade', `Konnte nicht laden: ${e.message}`));
    return;
  }
  zeichne(wurzel, daten, zustand);
}

registriere({
  id: 'bestellagent',
  titel: 'Bestellagent',
  async init(container) {
    aktuellerContainer = container;
    container.replaceChildren();
    const kopf = el('div', 'modul-kopf');
    kopf.appendChild(el('h2', null, 'Bestellagent'));
    container.appendChild(kopf);
    const wurzel = el('div');
    wurzel.dataset.bestellagent = '1';
    wurzel.appendChild(el('p', 'lade', 'Lade …'));
    container.appendChild(wurzel);
    await lade(container);
  },
  async aktualisieren() {
    if (aktuellerContainer) await lade(aktuellerContainer);
  },
});
