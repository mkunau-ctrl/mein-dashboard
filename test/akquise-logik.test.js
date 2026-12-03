import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  istFaellig, anrufListe, filtere, zaehleFilter, statusNachErgebnis, vorschlagWiedervorlage,
  vorschlagMitWem, aenderungNachAnruf, kennzahlen, telLink, alsDativ, fuelleVorlage, fragenListe,
  plusTage, werktag, statusText, kurz, aufwaermPlaetze, teileGespraech, naechsteFaellige,
  ERGEBNISSE, ergebnisLabel, versuchText, ersterSatz,
} from '../js/module/akquise/logik.js';

const HEUTE = '2026-12-01'; // ein Dienstag

const firma = (felder) => ({ id: felder.firma, rang: 10, status: 'offen', versuche: 0, wiedervorlage: null, ...felder });

test('istFaellig: offene Firmen sind dran, Wiedervorlage in der Zukunft nicht', () => {
  assert.equal(istFaellig(firma({ firma: 'A' }), HEUTE), true);
  assert.equal(istFaellig(firma({ firma: 'B', status: 'nicht_erreicht', wiedervorlage: '2026-12-03' }), HEUTE), false);
  assert.equal(istFaellig(firma({ firma: 'C', status: 'rueckruf', wiedervorlage: HEUTE }), HEUTE), true);
  assert.equal(istFaellig(firma({ firma: 'D', status: 'rueckruf', wiedervorlage: '2026-11-20' }), HEUTE), true);
});

test('istFaellig: gesperrt, Termin und Kunde nie; kein Interesse nur mit Wiedervorlage', () => {
  for (const status of ['gesperrt', 'termin', 'kunde']) {
    assert.equal(istFaellig(firma({ firma: status, status, wiedervorlage: '2026-11-01' }), HEUTE), false, status);
  }
  assert.equal(istFaellig(firma({ firma: 'K', status: 'kein_interesse' }), HEUTE), false);
  assert.equal(istFaellig(firma({ firma: 'K2', status: 'kein_interesse', wiedervorlage: '2026-11-30' }), HEUTE), true);
  assert.equal(istFaellig(firma({ firma: 'G', status: 'gespraech' }), HEUTE), false);
});

test('anrufListe: Rückrufe zuerst, dann neue Firmen nach Rang, dann nicht Erreichte', () => {
  const liste = anrufListe([
    firma({ firma: 'neu5', rang: 5 }),
    firma({ firma: 'nichtErreicht1', rang: 1, status: 'nicht_erreicht', wiedervorlage: '2026-11-30' }),
    firma({ firma: 'rueckruf9', rang: 9, status: 'rueckruf', wiedervorlage: HEUTE }),
    firma({ firma: 'neu2', rang: 2 }),
    firma({ firma: 'spaeter', rang: 3, status: 'nicht_erreicht', wiedervorlage: '2026-12-09' }),
    firma({ firma: 'gesperrt', rang: 4, status: 'gesperrt' }),
  ], HEUTE);
  assert.deepEqual(liste.map((f) => f.firma), ['rueckruf9', 'neu2', 'neu5', 'nichtErreicht1']);
});

test('aufwaermPlaetze: die letzten drei offenen Plätze, erst ab fünf offenen Firmen', () => {
  const firmen = [1, 2, 3, 4, 5, 6].map((r) => firma({ firma: `F${r}`, rang: r }));
  firmen[5].status = 'termin';
  assert.deepEqual(aufwaermPlaetze(firmen), { von: 3, bis: 5 });
  assert.equal(aufwaermPlaetze(firmen.slice(0, 3)), null);
  assert.equal(aufwaermPlaetze([...firmen.slice(0, 4), firma({ firma: 'ohne', rang: null })]), null);
});

test('filtere und zaehleFilter: jede Firma landet sinnvoll in einer Gruppe', () => {
  const firmen = [
    firma({ firma: 'neu' }),
    firma({ firma: 'spaeter', status: 'nicht_erreicht', wiedervorlage: '2026-12-09' }),
    firma({ firma: 'termin', status: 'termin', wiedervorlage: '2026-12-04' }),
    firma({ firma: 'kunde', status: 'kunde' }),
    firma({ firma: 'nein', status: 'kein_interesse' }),
    firma({ firma: 'nein-spaeter', status: 'kein_interesse', wiedervorlage: '2027-06-01' }),
    firma({ firma: 'gesperrt', status: 'gesperrt' }),
  ];
  assert.deepEqual(filtere(firmen, 'spaeter', HEUTE).map((f) => f.firma), ['spaeter', 'nein-spaeter']);
  assert.deepEqual(filtere(firmen, 'termine', HEUTE).map((f) => f.firma), ['termin', 'kunde']);
  assert.deepEqual(filtere(firmen, 'erledigt', HEUTE).map((f) => f.firma), ['nein', 'gesperrt']);
  assert.deepEqual(zaehleFilter(firmen, HEUTE), { jetzt: 1, spaeter: 2, termine: 2, erledigt: 2, alle: 7 });
});

test('statusNachErgebnis', () => {
  assert.equal(statusNachErgebnis('mailbox', '2026-12-03'), 'nicht_erreicht');
  assert.equal(statusNachErgebnis('vorzimmer', null), 'nicht_erreicht');
  assert.equal(statusNachErgebnis('rueckruf', '2026-12-02'), 'rueckruf');
  assert.equal(statusNachErgebnis('gespraech', null), 'gespraech');
  assert.equal(statusNachErgebnis('gespraech', '2026-12-15'), 'rueckruf');
  assert.equal(statusNachErgebnis('termin', '2026-12-04'), 'termin');
  assert.equal(statusNachErgebnis('kein_interesse', null), 'kein_interesse');
  assert.equal(statusNachErgebnis('gesperrt', null), 'gesperrt');
});

test('vorschlagWiedervorlage: zwei Tage, nach drei Versuchen vier Wochen, nie am Wochenende', () => {
  assert.equal(vorschlagWiedervorlage('mailbox', 1, HEUTE), '2026-12-03');
  assert.equal(vorschlagWiedervorlage('nicht_erreicht', 3, HEUTE), '2026-12-29');
  assert.equal(vorschlagWiedervorlage('vorzimmer', 1, '2026-12-04'), '2026-12-07'); // Freitag -> Montag
  assert.equal(vorschlagWiedervorlage('gespraech', 1, HEUTE), '2026-12-15');
  assert.equal(vorschlagWiedervorlage('termin', 1, HEUTE), '');
  assert.equal(vorschlagWiedervorlage('gesperrt', 1, HEUTE), '');
  assert.equal(werktag('2026-12-06'), '2026-12-07'); // Sonntag
  assert.equal(plusTage('2026-12-31', 1), '2027-01-01');
});

test('vorschlagMitWem', () => {
  assert.equal(vorschlagMitWem('mailbox'), 'niemand');
  assert.equal(vorschlagMitWem('vorzimmer'), 'vorzimmer');
  assert.equal(vorschlagMitWem('termin'), 'chef');
  assert.equal(vorschlagMitWem('rueckruf'), '');
});

test('aenderungNachAnruf: zählt Versuche hoch, behält Empfangsnamen, leert leere Felder', () => {
  const f = firma({ firma: 'X', versuche: 2, empfang_name: 'Frau Schmidt' });
  const neu = aenderungNachAnruf(f, { ergebnis: 'vorzimmer', wiedervorlage: '2026-12-02', naechster_schritt: '  ', empfang_name: '' }, '2026-12-01T09:00:00Z');
  assert.equal(neu.status, 'nicht_erreicht');
  assert.equal(neu.versuche, 3);
  assert.equal(neu.empfang_name, 'Frau Schmidt');
  assert.equal(neu.naechster_schritt, null);
  assert.equal(neu.wiedervorlage, '2026-12-02');
  assert.equal(neu.letzter_kontakt, '2026-12-01T09:00:00Z');
  const termin = aenderungNachAnruf(f, { ergebnis: 'termin', wiedervorlage: '2026-12-04', empfang_name: 'Herr Lange' }, '2026-12-01T10:00:00Z');
  assert.equal(termin.status, 'termin');
  assert.equal(termin.empfang_name, 'Herr Lange');
});

test('kennzahlen: Anrufe, Chef erreicht, Termine, Fortschritt zum Ziel 100', () => {
  const anrufe = [
    { ergebnis: 'mailbox', mit_wem: 'niemand', erstellt_am: '2026-12-01T08:00:00Z' },
    { ergebnis: 'gespraech', mit_wem: 'chef', erstellt_am: '2026-12-01T09:00:00Z' },
    { ergebnis: 'termin', mit_wem: 'chef', erstellt_am: '2026-11-28T09:00:00Z' },
  ];
  const k = kennzahlen(anrufe, HEUTE);
  assert.equal(k.anrufe, 3);
  assert.equal(k.heute, 2);
  assert.equal(k.chef, 2);
  assert.equal(k.termine, 1);
  assert.equal(k.fortschritt, 3);
  assert.equal(kennzahlen(new Array(150).fill(anrufe[0]), HEUTE).fortschritt, 100);
});

test('telLink: deutsche Nummern mit Bindestrich und Leerzeichen', () => {
  assert.equal(telLink('05261 9766-0'), 'tel:+49526197660');
  assert.equal(telLink('0151 52425142'), 'tel:+4915152425142');
  assert.equal(telLink('+49 5232 3369'), 'tel:+4952323369');
  assert.equal(telLink('0049 5232 3369'), 'tel:+4952323369');
  assert.equal(telLink(''), '');
});

test('alsDativ und fuelleVorlage', () => {
  assert.equal(alsDativ('Herr Muster'), 'Herrn Muster');
  assert.equal(alsDativ('Herr Dr. Beispiel'), 'Herrn Dr. Beispiel');
  assert.equal(alsDativ('Frau Muster'), 'Frau Muster');
  const text = fuelleVorlage('Spreche ich mit {anrede_dativ}? Ist {anrede} da? {einstieg} {unbekannt}', { anrede: 'Herr Beispiel', einstieg: 'Viele …' });
  assert.equal(text, 'Spreche ich mit Herrn Beispiel? Ist Herr Beispiel da? Viele … {unbekannt}');
  assert.equal(fuelleVorlage('{anrede_dativ}', {}), 'dem Chef');
});

test('fragenListe, statusText und kurz', () => {
  assert.deepEqual(fragenListe('Erste?\n\n  Zweite?  \r\nDritte?'), ['Erste?', 'Zweite?', 'Dritte?']);
  assert.equal(statusText(firma({ firma: 'A' }), HEUTE), 'Noch nicht angerufen');
  assert.match(statusText(firma({ firma: 'B', status: 'nicht_erreicht', versuche: 2, wiedervorlage: '2026-12-03' }), HEUTE), /^Nicht erreicht · 2 Versuche · wieder ab /);
  assert.equal(kurz('abc', 10), 'abc');
  assert.equal(kurz('abcdefghijkl', 6), 'abcde…');
});

test('fuelleVorlage: {fragen} wird zur Markdown-Liste, leer ohne Fragen', () => {
  assert.equal(fuelleVorlage('{fragen}', { fragen: 'A\nB' }), '- A\n- B');
  assert.equal(fuelleVorlage('x{fragen}', {}), 'x');
});

test('teileGespraech: erster Abschnitt in die Mitte, der Rest nach rechts', () => {
  const t = teileGespraech('x\n## Eins\na\n## Zwei\nb\n## Drei\nc');
  assert.equal(t.mitte, '## Eins\na');
  assert.ok(t.rechts.includes('## Zwei') && t.rechts.includes('## Drei'));
  assert.ok(!t.rechts.includes('## Eins'));
  assert.deepEqual(teileGespraech('nur Text'), { mitte: 'nur Text', rechts: '' });
});

test('naechsteFaellige: überspringt die aktuelle Firma, null wenn keiner dran ist', () => {
  const firmen = [firma({ firma: 'a', rang: 1 }), firma({ firma: 'b', rang: 2 }), firma({ firma: 'c', rang: 3, status: 'gesperrt' })];
  assert.equal(naechsteFaellige(firmen, 'a', HEUTE).id, 'b');
  assert.equal(naechsteFaellige([firmen[0], firmen[2]], 'a', HEUTE), null);
});

// ---------- Formular v2: neue Ergebnisse, Uhrzeit, Anlass-Platzhalter ----------
test('ERGEBNISSE: elf Ergebnisse, auch Unterlagen, Später und Ungültig', () => {
  assert.deepEqual(ERGEBNISSE.map((e) => e.id), [
    'nicht_erreicht', 'mailbox', 'vorzimmer', 'rueckruf', 'unterlagen', 'gespraech', 'termin', 'spaeter',
    'kein_interesse', 'gesperrt', 'ungueltig',
  ]);
  assert.equal(ergebnisLabel('unterlagen'), 'Unterlagen per Mail');
  assert.equal(ergebnisLabel('spaeter'), 'Später melden');
  assert.equal(ergebnisLabel('ungueltig'), 'Nummer oder Firma falsch');
});

test('statusNachErgebnis: Unterlagen und Später bleiben im Rückruf, Ungültig sperrt die Firma', () => {
  assert.equal(statusNachErgebnis('unterlagen', '2026-12-03'), 'rueckruf');
  assert.equal(statusNachErgebnis('spaeter', '2027-01-05'), 'rueckruf');
  assert.equal(statusNachErgebnis('ungueltig', null), 'gesperrt');
});

test('vorschlagWiedervorlage: Unterlagen in zwei Tagen, Später in vier Wochen, Ungültig keine', () => {
  assert.equal(vorschlagWiedervorlage('unterlagen', 1, HEUTE), '2026-12-03');
  assert.equal(vorschlagWiedervorlage('spaeter', 1, HEUTE), '2026-12-29');
  assert.equal(vorschlagWiedervorlage('ungueltig', 1, HEUTE), '');
});

test('vorschlagMitWem: Ungültig heißt niemand, Unterlagen bleibt offen', () => {
  assert.equal(vorschlagMitWem('ungueltig'), 'niemand');
  assert.equal(vorschlagMitWem('unterlagen'), '');
  assert.equal(vorschlagMitWem('spaeter'), '');
});

test('aenderungNachAnruf: Rückruf mit Uhrzeit, Kontakt und Standard-Datum für Später und Unterlagen', () => {
  const f = firma({ firma: 'X', versuche: 0, kontakt_mail: 'alt@beispiel.test' });
  const jetzt = '2026-12-01T09:00:00Z';
  const neu = aenderungNachAnruf(f, {
    ergebnis: 'rueckruf', wiedervorlage: '2026-12-04', rueckruf_um: '2026-12-04T15:00:00.000Z',
    kontakt_mail: ' chef@beispiel.test ', durchwahl: ' 12 ',
  }, jetzt);
  assert.equal(neu.rueckruf_um, '2026-12-04T15:00:00.000Z');
  assert.equal(neu.kontakt_mail, 'chef@beispiel.test');
  assert.equal(neu.durchwahl, '12');
  const ohne = aenderungNachAnruf(f, { ergebnis: 'mailbox', wiedervorlage: '2026-12-03' }, jetzt);
  assert.equal(ohne.rueckruf_um, null);
  assert.equal(ohne.kontakt_mail, 'alt@beispiel.test');
  assert.equal(ohne.durchwahl, null);
  assert.equal(aenderungNachAnruf(f, { ergebnis: 'spaeter' }, jetzt).wiedervorlage, '2026-12-29');
  assert.equal(aenderungNachAnruf(f, { ergebnis: 'unterlagen' }, jetzt).wiedervorlage, '2026-12-03');
  const ungueltig = aenderungNachAnruf(f, { ergebnis: 'ungueltig' }, jetzt);
  assert.equal(ungueltig.status, 'gesperrt');
  assert.equal(ungueltig.wiedervorlage, null);
});

test('statusText: nennt bei einem Rückruf die Uhrzeit', () => {
  const f = firma({ firma: 'U', status: 'rueckruf', versuche: 1, wiedervorlage: '2026-12-04', rueckruf_um: '2026-12-04T15:00:00.000Z' });
  assert.match(statusText(f, HEUTE), /wieder ab .*04\.12\. 16:00$/);
  const ohneUhr = firma({ firma: 'V', status: 'rueckruf', versuche: 1, wiedervorlage: '2026-12-04' });
  assert.doesNotMatch(statusText(ohneUhr, HEUTE), /\d\d:\d\d$/);
});

test('ersterSatz: schneidet am Satzende, nicht bei Abkürzungen', () => {
  assert.equal(ersterSatz('Stellenanzeige Bürokraft. Drei Nummern auf der Website.'), 'Stellenanzeige Bürokraft.');
  assert.equal(ersterSatz('Elektrobetrieb, z. B. mit Notdienst. Weitere Details.'), 'Elektrobetrieb, z. B. mit Notdienst.');
  assert.equal(ersterSatz('Nur ein Satz ohne Punkt'), 'Nur ein Satz ohne Punkt');
  assert.equal(ersterSatz(''), '');
  assert.equal(ersterSatz(`${'a'.repeat(300)}.`, 50).length <= 50, true);
});

test('fuelleVorlage: Anlass, Beispiel, erste Frage und Einstiegsfrage', () => {
  const f = {
    anlass: 'Auf Ihrer Website steht, dass Sie Büropersonal suchen.',
    loesung: 'Ein Assistent sortiert Anfragen. Danach schreibt er Entwürfe.',
    fragen: 'Wie kommen Anfragen rein?\nWer macht Angebote?',
  };
  assert.equal(
    fuelleVorlage('Anlass: {anlass}. Beispiel: {beispiel}. Frage: {frage1} / {einstieg_frage}', f),
    'Anlass: Auf Ihrer Website steht, dass Sie Büropersonal suchen. Beispiel: Ein Assistent sortiert Anfragen. '
      + 'Frage: Wie kommen Anfragen rein? / Wie kommen Anfragen rein?',
  );
});

test('fuelleVorlage: Rückfälle für fehlenden Anlass, Beispiel und Fragen', () => {
  assert.equal(fuelleVorlage('{anlass}', { befund: 'Stellenanzeige Bürokraft. Drei Nummern auf der Website.' }), 'Stellenanzeige Bürokraft');
  assert.equal(fuelleVorlage('{anlass}', {}), '[Anlass fehlt]');
  assert.equal(fuelleVorlage('{einstieg_frage}', { einstieg_frage: 'Wie läuft das bei Ihnen?', fragen: 'Andere?' }), 'Wie läuft das bei Ihnen?');
  assert.equal(fuelleVorlage('{frage1}', {}), '');
  assert.equal(fuelleVorlage('[{beispiel}]', {}), '[]');
  assert.equal(fuelleVorlage('{Name} {Uhrzeit}', {}), '{Name} {Uhrzeit}');
});

test('versuchText: zählt Versuche, ab dem dritten kommt die Pause', () => {
  assert.equal(versuchText(0), 'Versuch 1 von höchstens 3');
  assert.equal(versuchText(1), 'Versuch 2 von höchstens 3');
  assert.equal(versuchText(2), 'Versuch 3 von höchstens 3: danach vier Wochen Pause');
  assert.equal(versuchText(4), 'Versuch 5: mehr als drei Versuche, besser vier Wochen warten');
});

import { rueckrufTreffer } from '../js/module/akquise/rueckruf-logik.js';

test('rueckrufTreffer: leer = Rueckrufe zuerst, Suche nach Name, Ort und Nummer', () => {
  const f = [
    { id: 'a', firma: 'Alpha GmbH', ort: 'Lemgo', telefon: '05261 123456', status: 'offen', rang: 1 },
    { id: 'b', firma: 'Beta KG', chef: 'Frau Meier', ort: 'Detmold', telefon: '+49 5231 99887', status: 'rueckruf', rang: 2 },
  ];
  assert.equal(rueckrufTreffer(f, '', HEUTE)[0].id, 'b');
  assert.deepEqual(rueckrufTreffer(f, 'meier', HEUTE).map((x) => x.id), ['b']);
  assert.deepEqual(rueckrufTreffer(f, 'lemgo', HEUTE).map((x) => x.id), ['a']);
  assert.deepEqual(rueckrufTreffer(f, '05231 998', HEUTE).map((x) => x.id), ['b']);
  assert.deepEqual(rueckrufTreffer(f, '+49 5261 12', HEUTE).map((x) => x.id), ['a']);
  assert.deepEqual(rueckrufTreffer(null, 'x', HEUTE), []);
});
