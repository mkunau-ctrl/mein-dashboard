// Situationskarten im Gesprächsmodus: nur HTML-Bausteine (kein Netz, kein Zustand).
// Die Verdrahtung steht in gespraech.js. Alle Texte laufen durch esc()/zuHtml(), die HTML maskieren.
import { fuelleVorlage } from './logik.js';
import { esc, zuHtml } from './markdown.js';
import { GRUPPEN, PHASEN, WEICHE, schnellwahl, statusZaehlung } from './karten-logik.js';

const kurzTitel = (t, n = 26) => (String(t).length > n ? `${String(t).slice(0, n - 1)}…` : String(t));

export function weicheHtml(aktiv = '') {
  return WEICHE.map((w) => `
    <button type="button" class="chip akq-weiche-knopf${w.taste === aktiv ? ' aktiv' : ''}" data-weiche="${w.taste}" title="Taste ${w.taste.toUpperCase()}">
      <kbd>${w.taste.toUpperCase()}</kbd> ${esc(w.label)}</button>`).join('');
}

export function phasenHtml(aktiv) {
  return PHASEN.map((p, i) => `
    <button type="button" class="chip akq-phase${p.id === aktiv ? ' aktiv' : ''}" data-phase="${p.id}"><span>${i + 1}</span> ${esc(p.label)}</button>`).join('');
}

export function schnellwahlHtml(karten) {
  const liste = schnellwahl(karten);
  if (!liste.length) return '';
  return liste.map((k) => `
    <button type="button" class="chip akq-schnell" data-karte="${esc(k.id)}" title="${esc(k.id)}: ${esc(k.titel)}">
      <kbd>${esc(k.taste)}</kbd> ${esc(kurzTitel(k.titel))}</button>`).join('');
}

// Verweise wie "ST-01" im Text werden zu Knöpfen, wenn es die Karte gibt.
function verlinkeVerweise(html, karten) {
  const ids = new Set(karten.map((k) => k.id));
  return html.replace(/\b([A-Z]{2}-\d{2})\b/g, (m, id) => (ids.has(id)
    ? `<button type="button" class="akq-kartenlink" data-karte="${id}">${id}</button>` : m));
}

function block(titel, markdown, firma, karten, extraKlasse = '') {
  const md = String(markdown || '').trim();
  if (!md) return '';
  return `<div class="akq-kb ${extraKlasse}"><h3>${esc(titel)}</h3>${verlinkeVerweise(zuHtml(fuelleVorlage(md, firma)), karten)}</div>`;
}

export function karteHtml(karte, firma, karten) {
  const gruppe = GRUPPEN.find((g) => g.id === karte.gruppe)?.label || karte.gruppe;
  const beispiele = (karte.trigger_beispiele || []).map((b) => `- ${b}`).join('\n');
  const antwort = String(karte.antwort || '').trim()
    ? fuelleVorlage(karte.antwort, firma).split('\n').map((z) => `> ${z}`).join('\n') : '';
  return `
    <article class="akq-karte-offen-inhalt" data-karte-id="${esc(karte.id)}">
      <header class="akq-kb-kopf">
        <span class="akq-kb-id">${esc(karte.id)}</span>
        <span class="akq-klein">${esc(gruppe)}</span>
        ${karte.status === 'vorschlag' ? '<span class="akq-kb-vorschlag" title="Noch nicht freigegeben">Vorschlag</span>' : ''}
        <button type="button" class="knopf-neutral akq-kb-zu" data-karte-zu aria-label="Karte schließen">Schließen (Esc)</button>
      </header>
      <h2>${esc(karte.titel)}</h2>
      ${karte.kurz ? `<p class="akq-klein">${esc(karte.kurz)}</p>` : ''}
      ${block('Er sagt', beispiele, firma, karten)}
      ${block('Dahinter steckt', karte.bedeutung, firma, karten)}
      ${block('Du sagst', antwort, firma, karten, 'akq-kb-sag')}
      ${block('Danach fragen', karte.folgefrage, firma, karten)}
      ${block('Im Formular', karte.eintrag, firma, karten)}
      ${block('Warum', karte.warum, firma, karten)}
      ${block('Nicht sagen', karte.nicht_sagen, firma, karten, 'akq-kb-nicht')}
      <div class="akq-knoepfe">
        ${karte.status === 'vorschlag' ? `<button type="button" data-karten-status="aktiv" data-karte="${esc(karte.id)}">Freigeben</button>` : ''}
        ${karte.status !== 'archiv' ? `<button type="button" class="knopf-neutral" data-karten-status="archiv" data-karte="${esc(karte.id)}">Archivieren</button>` : ''}
      </div>
    </article>`;
}

export function kartenListeHtml(liste) {
  if (!liste.length) return '<p class="akq-klein">Keine passende Karte.</p>';
  return `<ul class="akq-kartenliste">${liste.map((k) => `
    <li><button type="button" data-karte="${esc(k.id)}">
      <span class="akq-kb-id">${esc(k.id)}</span><span>${esc(k.titel)}</span>
      ${k.status === 'vorschlag' ? '<span class="akq-kb-vorschlag">Vorschlag</span>' : ''}</button></li>`).join('')}</ul>`;
}

export function kartenPaneHtml({ karten, texte, fehler, suche, gruppe, status }) {
  if (!karten.length) {
    return `<p class="lade">Die Situationskarten sind nicht geladen${fehler ? ` (${esc(fehler)})` : ''}. Der Rest funktioniert wie gewohnt.</p>`;
  }
  const z = statusZaehlung(karten);
  const gChips = [{ id: '', label: 'Alle' }, ...GRUPPEN].map((g) => `
    <button type="button" class="chip${g.id === gruppe ? ' aktiv' : ''}" data-gruppe="${g.id}">${esc(g.label)}</button>`).join('');
  const sChips = [['', `Alle`], ['aktiv', `Freigegeben ${z.aktiv}`], ['vorschlag', `Vorschläge ${z.vorschlag}`]].map(([id, l]) => `
    <button type="button" class="chip${id === status ? ' aktiv' : ''}" data-kstatus="${id}">${esc(l)}</button>`).join('');
  const regel = (schluessel) => (texte[schluessel]
    ? `<details class="akq-kb-regel"><summary>${esc(texte[schluessel].titel || schluessel)}</summary>${zuHtml(texte[schluessel].inhalt)}</details>` : '');
  return `
    <input type="search" class="akq-ksuche" data-ksuche value="${esc(suche)}" placeholder="Was sagt er? Suchen (Taste /)" autocomplete="off" aria-label="Karte suchen">
    <div class="akq-wahl akq-kfilter">${sChips}</div>
    <div class="akq-wahl akq-kfilter">${gChips}</div>
    <div data-kliste></div>
    ${regel('nicht_sagen')}${regel('katalog_regeln')}`;
}
