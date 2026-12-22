// Nur für test/akquise-harness.html: ersetzt js/supabase.js per Import-Map, ohne Netz zu Supabase.
// Liegt neben dieser Datei eine akquise-daten.local (per .gitignore nie im Repo), werden diese Daten
// angezeigt, sonst die erfundenen Demo-Firmen unten. Schreiben passiert nur im Speicher.

const DEMO_FIRMEN = [
  { rang: 1, prio: 'A', firma: 'Musterbetrieb Dach GmbH', ort: 'Lemgo', branche: 'Dachdecker mit Notdienst', chef: 'Max Muster', chef_rolle: 'Geschäftsführer', anrede: 'Herr Muster', telefon: '05261 000000', telefon_hinweis: 'Zentrale', website: 'https://example.org/', groesse: '15 Mitarbeiter', befund: 'Erfundener Befund für die Demo.', problem: 'Das Telefon klingelt, wenn alle auf dem Dach stehen.', loesung: 'KI-Telefonassistent nimmt Anrufe an und sortiert sie.', nutzen: 'Kein Auftrag geht verloren.', einstieg: 'Viele Dachdecker erzählen mir, dass das Telefon genau dann klingelt, wenn alle auf dem Dach stehen.', fragen: 'Wer geht bei Ihnen ans Telefon?\nWie war das beim letzten Sturm?', vorsicht: 'Demo: nichts Echtes.', quelle: 'Demo' },
  { rang: 2, prio: 'B', firma: 'Beispiel Hausverwaltung', ort: 'Detmold', branche: 'Hausverwaltung', chef: 'Erika Beispiel', chef_rolle: 'Inhaberin', anrede: 'Frau Beispiel', telefon: '05231 000000', befund: 'Demo.', problem: 'Viele gleiche Mieteranfragen.', loesung: 'Postfach-Assistent.', nutzen: 'Abende frei.', einstieg: 'Viele Hausverwalter erzählen mir …', fragen: 'Wie viele Mails kommen am Tag?', vorsicht: '', quelle: 'Demo' },
].map((f, i) => ({ id: `00000000-0000-4000-8000-00000000000${i + 1}`, status: 'offen', versuche: 0, wiedervorlage: null, empfang_name: null, naechster_schritt: null, ...f }));

const DEMO_TEXTE = [
  { schluessel: 'spickzettel', titel: 'Spickzettel', inhalt: '## Dein Anruf\n### 1. Einstieg\n> Spreche ich mit {anrede_dativ}?\n### 2. Problem\n> {einstieg} Wie ist das bei Ihnen?', aktualisiert_am: '2026-12-01T10:00:00Z' },
  { schluessel: 'skript', titel: 'Gesprächsskript', inhalt: '## Ablauf\n> Demo-Satz.\n## Einwände\n| Er sagt | Du sagst |\n|---|---|\n| „Kein Interesse.“ | „Verstanden.“ |', aktualisiert_am: '2026-12-01T10:00:00Z' },
  { schluessel: 'bestaetigung', titel: 'Terminbestätigung', inhalt: 'Betreff: Unser Termin am {termin_datum}\n\nGuten Tag {anrede},\n\n{termin_datum}, {termin_uhrzeit} Uhr, {termin_ort}\n\nViele Grüße\nMark', aktualisiert_am: '2026-12-01T10:00:00Z' },
  { schluessel: 'nicht_sagen', titel: 'Nicht sagen', inhalt: '| Nicht sagen | Besser |\n|---|---|\n| „Ich will Ihnen etwas verkaufen.“ | „Ich habe eine Frage.“ |', aktualisiert_am: '2026-12-01T10:00:00Z' },
  { schluessel: 'mail_1_kurz', titel: 'E-Mail: kurz vorab', inhalt: 'Betreff: Wie besprochen, {firma}\n\nGuten Tag {anrede},\n\nDemo-Text.\n{zusammenfassung}\n\nViele Grüße', aktualisiert_am: '2026-12-14T10:00:00Z' },
  { schluessel: 'mail_2_termin', titel: 'E-Mail: Termin mit Meet-Link', inhalt: 'Betreff: Unser Termin am {termin_datum}\nTermin: ja\n\nGuten Tag {anrede},\n\n{termin_datum}, {termin_uhrzeit} Uhr\nVideo: {meet}\n\nViele Grüße', aktualisiert_am: '2026-12-14T10:00:00Z' },
  { schluessel: 'vertrag_1', titel: 'Vertrag: KI-Assistent', inhalt: 'Demo-Vertrag zwischen {anbieter_anschrift} und {firma}, {ansprechperson}\n\n{leistungen}\n\n{preise}\n\nLaufzeit {laufzeit} Monate, Kündigung {kuendigung} Monate, Start {start}, Stand {datum}.', aktualisiert_am: '2026-12-22T10:00:00Z' },
  { schluessel: 'angebot', titel: 'Mein Angebot', inhalt: '## Was ich verkaufe\nDemo-Text.\n## Bevor du loslegst\n- [ ] Preise festlegen', aktualisiert_am: '2026-12-01T10:00:00Z' },
];

// Erfundene Demo-Karten (die echten stehen nur in Supabase bzw. in akquise-daten.local).
const karte = (id, titel, extra = {}) => ({
  id, gruppe: id.slice(0, 2), nr: Number(id.slice(3)), titel, kurz: '', phase: null, taste: null, status: 'aktiv',
  trigger_woerter: [], trigger_beispiele: [], bedeutung: '', antwort: '', folgefrage: '', eintrag: '', warum: '', nicht_sagen: '',
  ergebnis_code: null, mit_wem_code: null, ...extra,
});
const DEMO_KARTEN = [
  karte('WE-01', 'Der Chef selbst', { phase: 'wer', mit_wem_code: 'chef', antwort: 'Guten Tag {anrede}, ich bin Mark. Haben Sie eine Minute?' }),
  karte('WE-02', 'Empfang meldet sich', { phase: 'wer', taste: '1', ergebnis_code: 'vorzimmer', mit_wem_code: 'vorzimmer', trigger_beispiele: ['Firma Muster, guten Tag.'], antwort: 'Guten Tag, ich möchte {anrede_dativ} kurz sprechen. Ist er da?', folgefrage: 'Wann erreiche ich ihn am besten?', eintrag: 'Name am Empfang notieren.' }),
  karte('WE-03', 'Ein Kollege geht ran', { phase: 'wer', mit_wem_code: 'mitarbeiter' }),
  karte('LT-01', 'Es geht niemand ran', { phase: 'wer', mit_wem_code: 'niemand', ergebnis_code: 'nicht_erreicht' }),
  karte('LT-03', 'Mailbox', { phase: 'wer', mit_wem_code: 'niemand', ergebnis_code: 'mailbox', antwort: 'Keine Nachricht hinterlassen, später noch einmal versuchen. Siehe auch ST-01.' }),
  karte('LT-05', 'Warteschleife', { phase: 'wer', mit_wem_code: 'niemand' }),
  karte('ST-01', 'Einstieg mit Problem', { phase: 'start', antwort: '{anlass}. Wie ist das bei Ihnen?' }),
  karte('VZ-06', 'Bitte schriftlich', { taste: '2', status: 'vorschlag', trigger_woerter: ['schriftlich', 'per post'], trigger_beispiele: ['Schicken Sie uns das schriftlich.'], antwort: 'Gern. Darf ich fragen, an wen genau?', nicht_sagen: 'Nicht sofort eine Mail anbieten.' }),
  karte('EW-02', 'Bei uns läuft alles', { taste: '8', trigger_woerter: ['läuft alles', 'zufrieden'], trigger_beispiele: ['Bei uns läuft alles.'], bedeutung: 'Kein Leidensdruck sichtbar.', antwort: 'Das freut mich. Wie ist es, wenn alle auf der Baustelle sind?', warum: 'Erst Bild, dann Frage.' }),
];
const DEMO_BEHAUPTUNGEN = [{ nr: 1, satz: 'Demo-Behauptung', wo: 'Demo', stand: 'ungeprueft', stand_text: '', empfehlung: '' }];

const heute = new Date().toISOString().slice(0, 10);
const DEMO_TODOS = [
  { id: 't1', text: 'Steuerunterlagen sortieren', erledigt: false, faellig: heute, erstellt_am: '2026-11-30T08:00:00Z' },
  { id: 't2', text: 'Reifen wechseln lassen', erledigt: false, faellig: null, erstellt_am: '2026-11-29T08:00:00Z' },
  { id: 't3', text: 'Bewerbung abschicken', erledigt: false, faellig: '2026-11-28', erstellt_am: '2026-11-27T08:00:00Z' },
];

let lokal = null;
try {
  const antwort = await fetch(new URL('./akquise-daten.local', import.meta.url));
  if (antwort.ok) lokal = await antwort.json();
} catch { /* keine lokalen Daten: Demo */ }

const tabellen = {
  akquise_firmen: lokal?.firmen ?? DEMO_FIRMEN,
  akquise_anrufe: lokal?.anrufe ?? [],
  akquise_texte: lokal?.texte ?? DEMO_TEXTE,
  akquise_situationen: lokal?.situationen ?? DEMO_KARTEN,
  akquise_behauptungen: lokal?.behauptungen ?? DEMO_BEHAUPTUNGEN,
  termine: [],
  todos: DEMO_TODOS,
};

function abfrage(tabelle) {
  const z = { filter: [], art: 'select', werte: null, sortierung: null, grenze: null, einzeln: false };
  const ausfuehren = () => {
    const zeilen = tabellen[tabelle] || (tabellen[tabelle] = []);
    const passt = (zeile) => z.filter.every((f) => f(zeile));
    if (z.art === 'insert') {
      const neu = (Array.isArray(z.werte) ? z.werte : [z.werte]).map((w) => ({
        id: crypto.randomUUID(), erstellt_am: new Date().toISOString(), ...w,
      }));
      zeilen.push(...neu);
      return { data: z.einzeln ? neu[0] : neu, error: null };
    }
    if (z.art === 'update') { const treffer = zeilen.filter(passt); treffer.forEach((zeile) => Object.assign(zeile, z.werte)); return { data: z.einzeln ? ({ ...treffer[0] }) : null, error: null }; }
    if (z.art === 'delete') { tabellen[tabelle] = zeilen.filter((zeile) => !passt(zeile)); return { data: null, error: null }; }
    let daten = zeilen.filter(passt).map((zeile) => ({ ...zeile }));
    if (z.sortierung) {
      const [spalte, auf] = z.sortierung;
      daten.sort((a, b) => (String(a[spalte] ?? '') < String(b[spalte] ?? '') ? -1 : String(a[spalte] ?? '') > String(b[spalte] ?? '') ? 1 : 0) * (auf ? 1 : -1));
      if (spalte === 'rang') daten.sort((a, b) => ((a.rang ?? 0) - (b.rang ?? 0)) * (auf ? 1 : -1));
    }
    if (z.grenze) daten = daten.slice(0, z.grenze);
    return { data: z.einzeln ? (daten[0] ?? null) : daten, error: null };
  };
  const b = {
    select() { return p; },
    order(spalte, opt = {}) { z.sortierung = [spalte, opt.ascending !== false]; return p; },
    limit(n) { z.grenze = n; return p; },
    eq(spalte, wert) { z.filter.push((zeile) => zeile[spalte] === wert); return p; },
    neq(spalte, wert) { z.filter.push((zeile) => zeile[spalte] !== wert); return p; },
    gte(spalte, wert) { z.filter.push((zeile) => zeile[spalte] != null && zeile[spalte] >= wert); return p; },
    lte(spalte, wert) { z.filter.push((zeile) => zeile[spalte] != null && zeile[spalte] <= wert); return p; },
    insert(werte) { z.art = 'insert'; z.werte = werte; return p; },
    upsert(werte) { z.art = 'insert'; z.werte = werte; return p; },
    update(werte) { z.art = 'update'; z.werte = werte; return p; },
    delete() { z.art = 'delete'; return p; },
    single() { z.einzeln = true; return p; },
    maybeSingle() { z.einzeln = true; return p; },
    then(ok, fehler) { return Promise.resolve(ausfuehren()).then(ok, fehler); },
  };
  const p = new Proxy(b, { get: (ziel, name) => (name in ziel ? ziel[name] : () => p) });
  return p;
}

export const supabase = {
  from: (tabelle) => abfrage(tabelle),
  auth: { getSession: async () => ({ data: { session: null }, error: null }), onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }) },
  channel: () => ({ on() { return this; }, subscribe() { return this; } }),
  removeChannel: () => {},
  storage: { from: () => ({ list: async () => ({ data: [], error: null }) }) },
};
