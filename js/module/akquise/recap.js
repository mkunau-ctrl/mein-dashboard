// Aufnahme- und Recap-Block im Gesprächsmodus. Keine Live-Anzeige: er zeigt nur, ob die Aufnahme läuft, und danach,
// was der Recap gemacht hat (gespeichert, Anruf und Termin eingetragen). Er gibt dem lokalen Assistenten außerdem
// Firma, Skript und Karten (nur 127.0.0.1, nur mit dem Rekorder-Kürzel) und holt den fertigen Recap ab.
// Gesprächstext kommt hier nie an: der Dienst schickt die Abschrift nur zur Auswertung an Claude (Anthropic);
// der Gesprächspartner muss mit der Aufnahme einverstanden sein.
import { esc } from './markdown.js';
import { gespeichertesToken } from './aufnahme.js';
import { bereinigeStatus, kontextFuerDienst, kartenFuerDienst, skriptFuerDienst, aufnahmeAnzeige } from './dienst-logik.js';
import { hole } from './dienst.js';
import { berichtHinweis } from './bericht.js';
import { uebernimmBericht } from './bericht-dienst.js';
import { datumKurz, ergebnisLabel } from './logik.js';

const TAKT_MS = 2000;

// Gibt dem Dienst Firma, Skript und Karten, bevor die Aufnahme startet (sonst läuft sie ohne Firma).
export async function bereiteDienstVor(firma, karten, skript) {
  const token = gespeichertesToken();
  if (!token) return false;
  const arbeit = [hole('/kontext', token, kontextFuerDienst(firma))];
  if (skript) arbeit.push(hole('/skript', token, skriptFuerDienst(skript)));
  if (karten && karten.length) arbeit.push(hole('/karten', token, kartenFuerDienst(karten)));
  const antworten = await Promise.all(arbeit);
  return antworten.every(Boolean);
}

// Was der Recap getan hat, als kurzer Text.
export function eintragText(ergebnis) {
  const b = ergebnis && ergebnis.bericht;
  const teile = ['Recap gespeichert, du findest ihn auf der Startseite.'];
  if (b && b.skript && b.skript.note) teile.push(`Skript: ${b.skript.note} von 5.`);
  if (ergebnis && ergebnis.termin && b && b.termin) {
    teile.push(`Termin eingetragen: ${datumKurz(b.termin.datum)}${b.termin.zeit ? ` um ${b.termin.zeit} Uhr` : ''}.`);
  } else if (ergebnis && ergebnis.anruf && b && b.ergebnis) {
    teile.push(`Anruf eingetragen: ${ergebnisLabel(b.ergebnis)}.`);
  }
  if (ergebnis && ergebnis.neueKarten) teile.push(`${ergebnis.neueKarten} neue Karte${ergebnis.neueKarten === 1 ? '' : 'n'} als Vorschlag gelernt.`);
  if (ergebnis && ergebnis.eintragFehler) teile.push(`Eintragen ging nicht ganz: ${ergebnis.eintragFehler}`);
  return teile.join(' ');
}

// wurzel: Element [data-recap]. holeFirma/holeKarten/holeSkript liefern die aktuellen Werte, beiEintrag(ergebnis) wird
// gerufen, wenn der Recap Anruf oder Termin eingetragen hat (damit die Liste neu laden kann). Gibt eine Stopp-Funktion zurück.
export function starteRecap(wurzel, { holeFirma, holeKarten, holeSkript, beiEintrag = () => {} }) {
  let aus = false;
  let timer = null;
  let kontextFuer = null;
  let kartenGesendet = -1;
  let skriptGesendet = null;
  let meldung = '';
  let letzteAnzeige = '';

  function zeige(status, erreichbar, token) {
    const a = aufnahmeAnzeige(status, erreichbar, Boolean(token));
    const html = `<p class="akq-recap-titel"><span class="akq-recap-punkt akq-recap-${a.art}" aria-hidden="true"></span>${esc(a.titel)}</p>
      <p class="akq-klein">${esc(a.text)}</p>${meldung ? `<p class="akq-recap-meldung">${esc(meldung)}</p>` : ''}`;
    if (html !== letzteAnzeige) { letzteAnzeige = html; wurzel.innerHTML = html; }
  }

  async function takt() {
    if (aus) return;
    const token = gespeichertesToken();
    const roh = token ? await hole('/status', token) : null;
    if (aus || !wurzel.isConnected) return;
    const status = roh ? bereinigeStatus(roh) : null;
    if (status && token) {
      const karten = holeKarten();
      if (karten.length && (status.kartenAnzahl === 0 || kartenGesendet !== karten.length)) {
        kartenGesendet = karten.length;
        hole('/karten', token, kartenFuerDienst(karten));
      }
      const skript = holeSkript();
      if (skript && (!status.skriptGesetzt || skript !== skriptGesendet)) {
        skriptGesendet = skript;
        hole('/skript', token, skriptFuerDienst(skript));
      }
      const firma = holeFirma();
      const id = firma && (firma.id || firma.firma);
      if (id && (id !== kontextFuer || !status.kontextGesetzt)) {
        kontextFuer = id;
        hole('/kontext', token, kontextFuerDienst(firma));
      }
      const ergebnis = await uebernimmBericht(status, token);
      if (ergebnis && ergebnis.gespeichert) {
        meldung = eintragText(ergebnis);
        if (ergebnis.anruf || ergebnis.termin) beiEintrag(ergebnis);
      } else if (ergebnis && ergebnis.fehler) {
        meldung = `Recap konnte nicht gespeichert werden: ${ergebnis.fehler}`;
      } else if (status.berichtStand === 'zu_kurz' || status.berichtStand === 'fehler') {
        meldung = berichtHinweis(status.berichtStand);
      }
    }
    if (aus) return;
    zeige(status, Boolean(status), token);
    timer = setTimeout(takt, TAKT_MS);
  }

  takt();
  return () => { aus = true; clearTimeout(timer); };
}

// Nach dem Schließen des Modus (Aufnahme gestoppt) weiter auf den Recap warten, bis er abgeholt, gespeichert und eingetragen ist
// (höchstens maxMs). Ohne diese Hilfe bliebe er im Dienst liegen, bis jemand die Startseite öffnet.
export function warteAufRecap(beiEintrag = () => {}, maxMs = 300000) {
  const start = Date.now();
  const pruefe = async () => {
    const token = gespeichertesToken();
    if (!token || Date.now() - start > maxMs) return;
    const roh = await hole('/status', token);
    const status = roh ? bereinigeStatus(roh) : null;
    if (!status) return;
    if (status.berichtStand === 'fertig') {
      const ergebnis = await uebernimmBericht(status, token);
      if (ergebnis && (ergebnis.anruf || ergebnis.termin)) beiEintrag(ergebnis);
      if (!ergebnis || !ergebnis.gespeichert) setTimeout(pruefe, 3000 * 2);
      return;
    }
    if (status.aktiv || status.berichtStand === 'schreibt') setTimeout(pruefe, 3000);
  };
  setTimeout(pruefe, 3000);
}
