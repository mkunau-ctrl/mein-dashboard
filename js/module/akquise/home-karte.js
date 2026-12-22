// Akquise-Karte ganz oben auf Home: wer noch anzurufen ist, was dabei herauskam, Zahlen zum Ziel "1 von 100".
import { anrufListe, aufwaermPlaetze, kennzahlen, heuteIso, telLink, ergebnisLabel, zeitpunktText, kurz, statusText, datumKurz } from './logik.js';
import { esc } from './markdown.js';
import { zahlenHtml, TEL_ICON } from './teile.js';
import { neuesterBericht, dauerKurz, berichtHinweis, skriptNoteText } from './bericht.js';
import { pruefeBerichtImDienst } from './bericht-dienst.js';
import { ladeBerichte } from './daten.js';
import { gespeichertesToken } from './aufnahme.js';

const SICHTBAR = 5;

const WARTE_MS = 5000;
const WARTE_MAX_MS = 180000;

// Der neueste Recap ganz oben: Zusammenfassung, Skript-Treue, eingetragener Termin, was gut lief, was besser geht, nächster Schritt.
// Skript-Treue als kleine Zeile mit Note und kurzen Listen; ohne Skript-Auswertung bleibt sie weg.
function skriptHtml(sk) {
  if (!sk || typeof sk !== 'object') return '';
  const liste = (label, w) => (Array.isArray(w) && w.length ? `<li><span>${label}</span> ${w.map(esc).join('; ')}</li>` : '');
  const kopf = sk.note ? `<strong>${Number(sk.note)} von 5</strong> · ${esc(skriptNoteText(sk.note))}` : 'Skript-Treue';
  return `<div class="akq-skript"><p class="akq-skript-kopf"><span>Skript:</span> ${kopf}</p>
    <ul>${liste('Gehalten:', sk.gehalten)}${liste('Abgewichen:', sk.abgewichen)}${liste('Fehlte:', sk.fehlte)}</ul></div>`;
}

// Ein vom Recap vereinbarter Termin; sagt dazu, ob er schon in den Terminen steht.
function terminHtml(t) {
  if (!t || typeof t !== 'object' || !t.datum) return '';
  const wann = `${datumKurz(t.datum)}${t.zeit ? ` um ${esc(t.zeit)} Uhr` : ''}${t.ort ? ` · ${esc(t.ort)}` : ''}`;
  return `<p class="akq-termin-neu"><span>Termin:</span> ${wann} · ${t.eingetragen ? 'automatisch eingetragen' : 'bitte selbst eintragen'}</p>`;
}

function berichtHtml(b, namen, hinweis) {
  if (!b && !hinweis) return '';
  if (!b) return `<div class="akq-bericht"><p class="akq-klein">${esc(hinweis)}</p></div>`;
  const firma = b.firma_id && namen.get(b.firma_id) ? namen.get(b.firma_id) : 'Letzter Anruf';
  const neue = Array.isArray(b.neue_karten) ? b.neue_karten.length : 0;
  const genutzt = Array.isArray(b.karten_genutzt) ? b.karten_genutzt.length : 0;
  const zeile = (label, wert) => (wert ? `<p><span>${label}</span> ${esc(wert)}</p>` : '');
  return `
    <div class="section-head"><h2>Recap vom letzten Anruf</h2><a href="${b.firma_id ? `#/akquise/firma/${esc(b.firma_id)}` : '#/akquise'}" class="link-muted">Öffnen</a></div>
    <div class="akq-karte akq-bericht">
      <p class="akq-bericht-kopf"><strong>${esc(firma)}</strong><small>${esc(zeitpunktText(b.erstellt_am))}${b.dauer_s ? ` · ${esc(dauerKurz(b.dauer_s))}` : ''}${b.ergebnis ? ` · ${esc(ergebnisLabel(b.ergebnis))}` : ''}</small></p>
      <p class="akq-bericht-text">${esc(b.zusammenfassung)}</p>
      ${terminHtml(b.termin)}${skriptHtml(b.skript)}
      ${zeile('Gut:', b.gut)}${zeile('Besser:', b.besser)}${zeile('Als Nächstes:', b.naechster_schritt)}
      <p class="akq-klein">${genutzt ? `${genutzt} Karte${genutzt === 1 ? '' : 'n'} genutzt` : 'Keine Karte genutzt'}${neue ? ` · ${neue} neue Karte${neue === 1 ? '' : 'n'} als Vorschlag gelernt` : ''}</p>
      ${hinweis ? `<p class="akq-klein">${esc(hinweis)}</p>` : ''}
    </div>`;
}

// Zeigt den neuesten Bericht und holt, falls der Assistent gerade einen Recap geschrieben hat oder noch schreibt, ihn selbst ab.
function beobachteBericht(el, daten, namen) {
  const ziel = el.querySelector('[data-bericht]');
  if (!ziel) return;
  let berichte = Array.isArray(daten.berichte) ? daten.berichte : [];
  const zeige = (hinweis = '') => { ziel.innerHTML = berichtHtml(neuesterBericht(berichte), namen, hinweis); };
  zeige();
  if (!gespeichertesToken()) return;  // ohne Kürzel (z. B. am Handy) gibt es keinen Dienst zum Fragen
  const start = Date.now();
  const pruefe = async () => {
    if (!el.isConnected) return;
    const { status, ergebnis } = await pruefeBerichtImDienst();
    if (!el.isConnected) return;
    if (ergebnis && ergebnis.gespeichert) {
      berichte = await ladeBerichte();
      daten.berichte = berichte;
      zeige();
      return;
    }
    const stand = status ? status.berichtStand : 'keiner';
    zeige(stand === 'schreibt' || stand === 'zu_kurz' || stand === 'fehler' ? berichtHinweis(stand) : '');
    if (stand === 'schreibt' && Date.now() - start < WARTE_MAX_MS) setTimeout(pruefe, WARTE_MS);
  };
  pruefe();
}

export function zeigeAkquiseKarte(el, daten) {
  if (!el) return;
  if (!daten || daten.fehler) {
    el.innerHTML = '<div class="section-head"><h2>Akquise</h2><a href="#/akquise" class="link-muted">Öffnen</a></div><p class="lade"></p>';
    el.querySelector('.lade').textContent = `Akquise konnte nicht geladen werden${daten?.fehler ? `: ${daten.fehler}` : '.'}`;
    return;
  }
  const heute = heuteIso();
  const dran = anrufListe(daten.firmen, heute);
  const termine = daten.firmen
    .filter((f) => f.status === 'termin' && f.wiedervorlage && f.wiedervorlage >= heute)
    .sort((a, b) => a.wiedervorlage.localeCompare(b.wiedervorlage));
  const namen = new Map(daten.firmen.map((f) => [f.id, f.firma]));
  const zuletzt = daten.anrufe.slice(0, 3);
  const warm = aufwaermPlaetze(daten.firmen);
  const warmText = warm ? ` Zum Warmwerden: Platz ${Number(warm.von)} bis ${Number(warm.bis)} (ganz unten in der Liste).` : '';

  el.innerHTML = `
    <div data-bericht></div>
    <div class="section-head"><h2>Akquise: noch anrufen <span class="akq-anzahl">${dran.length}</span></h2><a href="#/akquise" class="link-muted">Alle anzeigen</a></div>
    <div class="akq-karte akq-home">
      ${zahlenHtml(kennzahlen(daten.anrufe, heute))}
      ${termine.length ? `<p class="akq-home-termin">Nächster Termin: <strong>${esc(termine[0].firma)}</strong> am ${esc(datumKurz(termine[0].wiedervorlage))}</p>` : ''}
      <div class="akq-home-liste">${dran.slice(0, SICHTBAR).map((f) => `
        <div class="akq-home-zeile" data-id="${esc(f.id)}" role="link" tabindex="0">
          <span class="akq-rang">${Number(f.rang) || ''}</span>
          <span class="akq-zeile-text"><strong>${esc(f.firma)}</strong><small>${esc(f.ort || '')} · ${esc(f.anrede || f.chef || '')} · ${esc(statusText(f, heute))}</small></span>
          ${telLink(f.telefon) ? `<a class="akq-tel-mini" href="${telLink(f.telefon)}" data-waehlen="${esc(f.id)}" aria-label="${esc(f.firma)} anrufen" title="${esc(f.telefon)}">${TEL_ICON}</a>` : ''}
        </div>`).join('') || '<p class="lade">Für heute ist niemand mehr dran.</p>'}
      </div>
      ${dran.length > SICHTBAR ? `<a class="link-muted akq-mehr" href="#/akquise">und ${dran.length - SICHTBAR} weitere</a>` : ''}
    </div>
    <div class="section-head"><h2>Was dabei herauskam</h2></div>
    <div class="punkt-liste akq-ergebnisse">${zuletzt.length ? zuletzt.map((a) => `
      <div class="punkt-zeile" data-id="${esc(a.firma_id)}" role="link" tabindex="0">
        <div class="punkt-info"><strong>${esc(namen.get(a.firma_id) || 'Firma')}: ${esc(ergebnisLabel(a.ergebnis))}</strong>
          <small>${esc(zeitpunktText(a.erstellt_am))}${a.notiz ? ` · ${esc(kurz(a.notiz, 90))}` : ''}</small></div>
      </div>`).join('') : `<p class="lade">Noch keine Anrufe eingetragen.${warmText}</p>`}
    </div>`;

  beobachteBericht(el, daten, namen);
  el.querySelectorAll('[data-id]').forEach((zeile) => {
    const oeffne = () => { location.hash = `#/akquise/firma/${zeile.dataset.id}`; };
    zeile.addEventListener('click', oeffne);
    zeile.addEventListener('keydown', (e) => { if (e.key === 'Enter') oeffne(); });
  });
  el.querySelectorAll('.akq-tel-mini').forEach((a) => a.addEventListener('click', (e) => e.stopPropagation()));
}
