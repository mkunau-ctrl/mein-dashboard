import { test } from 'node:test';
import assert from 'node:assert/strict';
import { datumLang, terminZeile, bestaetigung, mailtoLink } from '../js/module/akquise/termin-logik.js';
import { baueEingabe, pruefeEingabe, anrufZeile } from '../js/module/akquise/formular-logik.js';

const FIRMA = { id: 'f1', firma: 'Muster GmbH', anrede: 'Herr Beispiel', kontakt_mail: 'info@beispiel.test' };
const TERMIN = { datum: '2026-12-11', zeit: '10:30', ort: 'Video' };
const VORLAGE = 'Betreff: Unser Termin am {termin_datum}\n\nGuten Tag {anrede},\n\n{termin_datum}, {termin_uhrzeit} Uhr, {termin_ort}\n\nViele Grüße\nMark';

test('datumLang: Wochentag, Tag, Monat, Jahr', () => {
  assert.equal(datumLang('2026-12-11'), 'Freitag, 11. Dezember 2026');
  assert.equal(datumLang(''), '');
});

test('terminZeile: Eintrag für die Tabelle termine', () => {
  assert.deepEqual(terminZeile(FIRMA, TERMIN), {
    titel: 'Gespräch mit Muster GmbH', faellig_am: '2026-12-11', uhrzeit: '10:30', ort: 'Video',
    notiz: 'Akquise-Gespräch, 15 Minuten', quelle: 'manuell',
  });
});

test('bestaetigung: Platzhalter gefüllt, Betreff abgetrennt', () => {
  const b = bestaetigung(VORLAGE, FIRMA, TERMIN);
  assert.equal(b.betreff, 'Unser Termin am Freitag, 11. Dezember 2026');
  assert.match(b.text, /^Guten Tag Herr Beispiel,/);
  assert.match(b.text, /Freitag, 11\. Dezember 2026, 10:30 Uhr, Video/);
  assert.doesNotMatch(b.text, /Betreff:/);
  assert.doesNotMatch(b.text, /\{/);
});

test('bestaetigung: ohne Betreff-Zeile bleibt der Betreff leer', () => {
  const b = bestaetigung('Hallo {anrede}', FIRMA, TERMIN);
  assert.equal(b.betreff, '');
  assert.equal(b.text, 'Hallo Herr Beispiel');
  assert.deepEqual(bestaetigung('', FIRMA, TERMIN), { betreff: '', text: '' });
});

test('mailtoLink: Empfänger, Betreff und Text sicher kodiert', () => {
  const l = mailtoLink('info@beispiel.test', 'Termin & mehr', 'Zeile 1\nZeile 2');
  assert.equal(l, 'mailto:info@beispiel.test?subject=Termin%20%26%20mehr&body=Zeile%201%0AZeile%202');
  assert.equal(mailtoLink('', 'A', 'B'), 'mailto:?subject=A&body=B');
});

test('baueEingabe: Uhrzeit der Wiedervorlage wird zur deutschen Zeit', () => {
  const e = baueEingabe({ ergebnis: 'rueckruf', wiedervorlage: '2026-12-04', uhrzeit: '16:00', notiz: ' Freitag ' });
  assert.equal(e.rueckruf_um, '2026-12-04T15:00:00.000Z');
  assert.equal(e.wiedervorlage, '2026-12-04');
  assert.equal(e.notiz, 'Freitag');
});

test('baueEingabe: ohne Uhrzeit kein rueckruf_um, ohne Datum auch nicht', () => {
  assert.equal(baueEingabe({ ergebnis: 'rueckruf', wiedervorlage: '2026-12-04' }).rueckruf_um, null);
  assert.equal(baueEingabe({ ergebnis: 'rueckruf', uhrzeit: '16:00' }).rueckruf_um, null);
});

test('baueEingabe: Termin übernimmt Datum und Uhrzeit als Wiedervorlage', () => {
  const e = baueEingabe({ ergebnis: 'termin', termin_datum: '2026-12-11', termin_uhrzeit: '10:30', termin_ort: ' Video ' });
  assert.equal(e.wiedervorlage, '2026-12-11');
  assert.equal(e.rueckruf_um, '2026-12-11T09:30:00.000Z');
  assert.deepEqual(e.termin, { datum: '2026-12-11', zeit: '10:30', ort: 'Video' });
});

test('baueEingabe: Zahlen, Listen und leere Felder', () => {
  const e = baueEingabe({ ergebnis: 'gespraech', interesse: '2', dauer_s: '185', einwaende: ['EW-02', 'EW-02', 'ST-01', ''], variante: 'B', phase_ende: 'problem', kontakt_mail: ' a@b.test ' });
  assert.equal(e.interesse, 2);
  assert.equal(e.dauer_s, 185);
  assert.deepEqual(e.einwaende, ['EW-02', 'ST-01']);
  assert.equal(e.variante, 'B');
  assert.equal(e.phase_ende, 'problem');
  assert.equal(e.kontakt_mail, 'a@b.test');
  const leer = baueEingabe({ ergebnis: 'mailbox' });
  assert.equal(leer.interesse, null);
  assert.equal(leer.dauer_s, null);
  assert.deepEqual(leer.einwaende, []);
  assert.equal(leer.variante, null);
  assert.equal(leer.termin, null);
});

test('pruefeEingabe: Ergebnis ist Pflicht', () => {
  assert.deepEqual(pruefeEingabe(baueEingabe({})), ['Bitte ein Ergebnis wählen.']);
  assert.deepEqual(pruefeEingabe(baueEingabe({ ergebnis: 'mailbox' })), []);
});

test('pruefeEingabe: Datum Pflicht bei Rückruf, Unterlagen, Später', () => {
  for (const ergebnis of ['rueckruf', 'unterlagen', 'spaeter']) {
    assert.deepEqual(pruefeEingabe(baueEingabe({ ergebnis })), ['Bitte ein Datum für die Wiedervorlage wählen.']);
    assert.deepEqual(pruefeEingabe(baueEingabe({ ergebnis, wiedervorlage: '2026-12-04' })), []);
  }
});

test('pruefeEingabe: Termin braucht Datum, Uhrzeit und Ort', () => {
  assert.deepEqual(pruefeEingabe(baueEingabe({ ergebnis: 'termin' })), ['Bitte Datum, Uhrzeit und Ort des Termins eintragen.']);
  assert.deepEqual(pruefeEingabe(baueEingabe({ ergebnis: 'termin', termin_datum: '2026-12-11', termin_uhrzeit: '10:30' })), ['Bitte Datum, Uhrzeit und Ort des Termins eintragen.']);
  assert.deepEqual(pruefeEingabe(baueEingabe({ ergebnis: 'termin', termin_datum: '2026-12-11', termin_uhrzeit: '10:30', termin_ort: 'Video' })), []);
});

test('pruefeEingabe: ungültige Mailadresse wird gemeldet', () => {
  assert.deepEqual(pruefeEingabe(baueEingabe({ ergebnis: 'mailbox', kontakt_mail: 'keine mail' })), ['Die Mailadresse sieht nicht richtig aus.']);
  assert.deepEqual(pruefeEingabe(baueEingabe({ ergebnis: 'mailbox', kontakt_mail: 'a@b.de' })), []);
});

test('anrufZeile: alle neuen Spalten, leere Werte als null', () => {
  const e = baueEingabe({ ergebnis: 'termin', mit_wem: 'chef', notiz: 'läuft', termin_datum: '2026-12-11', termin_uhrzeit: '10:30', termin_ort: 'Video', interesse: '3', einwaende: ['EW-02'], dauer_s: '120', variante: 'A', phase_ende: 'termin', kontakt_mail: 'x@y.de' });
  assert.deepEqual(anrufZeile(FIRMA, e), {
    firma_id: 'f1', ergebnis: 'termin', mit_wem: 'chef', notiz: 'läuft', naechster_schritt: null,
    wiedervorlage: '2026-12-11', einwaende: ['EW-02'], phase_ende: 'termin', variante: 'A', dauer_s: 120,
    interesse: 3, rueckruf_um: '2026-12-11T09:30:00.000Z', kontakt_mail: 'x@y.de',
  });
  const leer = anrufZeile(FIRMA, baueEingabe({ ergebnis: 'mailbox' }));
  assert.equal(leer.mit_wem, null);
  assert.equal(leer.wiedervorlage, null);
  assert.equal(leer.interesse, null);
  assert.equal(leer.rueckruf_um, null);
});
