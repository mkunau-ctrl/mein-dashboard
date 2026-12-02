// Situationskarten: sortieren, filtern, suchen, Tasten. Reine Logik, getestet in test/akquise-karten-logik.test.js.
// Die Karten selbst stehen nur in Supabase (akquise_situationen), nie im Repo.

export const GRUPPEN = [
  { id: 'VB', label: 'Vorab' },
  { id: 'LT', label: 'Leitung' },
  { id: 'WE', label: 'Wer ist dran' },
  { id: 'VZ', label: 'Vorzimmer' },
  { id: 'ST', label: 'Start' },
  { id: 'EW', label: 'Einwände' },
  { id: 'FR', label: 'Fragen' },
  { id: 'ER', label: 'Erzählen' },
  { id: 'TE', label: 'Termin' },
  { id: 'RE', label: 'Recht' },
  { id: 'NA', label: 'Danach' },
  { id: 'RZ', label: 'Unsicher' },
];

export const PHASEN = [
  { id: 'wer', label: 'Wer ist dran' },
  { id: 'start', label: 'Start' },
  { id: 'problem', label: 'Problem' },
  { id: 'erzaehlen', label: 'Erzählen' },
  { id: 'termin', label: 'Termin' },
  { id: 'ende', label: 'Ende' },
];

// Weiche "Wer ist dran?": Buchstabentaste → Karte und wer am Telefon ist.
export const WEICHE = [
  { taste: 'c', label: 'Chef', karte: 'WE-01', mit_wem: 'chef' },
  { taste: 'b', label: 'Büro / Empfang', karte: 'WE-02', mit_wem: 'vorzimmer' },
  { taste: 'k', label: 'Kollege', karte: 'WE-03', mit_wem: 'mitarbeiter' },
  { taste: 'm', label: 'Mailbox', karte: 'LT-03', mit_wem: 'niemand' },
  { taste: 'w', label: 'Warteschleife', karte: 'LT-05', mit_wem: 'niemand' },
  { taste: 'n', label: 'Niemand', karte: 'LT-01', mit_wem: 'niemand' },
];

const TASTEN_REIHE = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '0', 'F1', 'F2'];

export function normalisiere(text) {
  return String(text ?? '')
    .toLowerCase()
    .replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

const gruppenRang = (id) => {
  const i = GRUPPEN.findIndex((g) => g.id === id);
  return i < 0 ? 99 : i;
};

export function sortiereKarten(karten) {
  return [...karten].sort((a, b) => gruppenRang(a.gruppe) - gruppenRang(b.gruppe) || (a.nr ?? 0) - (b.nr ?? 0));
}

export const aktiveKarten = (karten) => karten.filter((k) => k.status !== 'archiv');

// status: 'aktiv' | 'vorschlag' | '' (= alle außer Archiv)
export function filtereKarten(karten, { gruppe = '', status = '' } = {}) {
  return sortiereKarten(aktiveKarten(karten))
    .filter((k) => !gruppe || k.gruppe === gruppe)
    .filter((k) => !status || k.status === status);
}

export const kartePerId = (karten, id) => karten.find((k) => k.id === id) ?? null;

export function kartePerTaste(karten, taste) {
  return aktiveKarten(karten).find((k) => k.taste === taste) ?? null;
}

export function schnellwahl(karten) {
  return aktiveKarten(karten)
    .filter((k) => k.taste)
    .sort((a, b) => TASTEN_REIHE.indexOf(a.taste) - TASTEN_REIHE.indexOf(b.taste));
}

// Treffer nach Gewicht: Karten-ID > Trigger-Wort > Titel > Beispielsatz > Rest.
export function sucheKarten(karten, suchtext) {
  const q = normalisiere(suchtext);
  if (!q) return [];
  const bewertet = [];
  for (const k of aktiveKarten(karten)) {
    let punkte = 0;
    if (normalisiere(k.id) === q) punkte = 100;
    else if (normalisiere(k.id).includes(q)) punkte = 60;
    if ((k.trigger_woerter || []).some((w) => normalisiere(w).includes(q))) punkte = Math.max(punkte, 50);
    if (normalisiere(k.titel).includes(q)) punkte = Math.max(punkte, 40);
    if ((k.trigger_beispiele || []).some((w) => normalisiere(w).includes(q))) punkte = Math.max(punkte, 30);
    if (normalisiere([k.kurz, k.bedeutung, k.antwort].join(' ')).includes(q)) punkte = Math.max(punkte, 10);
    if (punkte) bewertet.push({ k, punkte });
  }
  return sortiereKarten(bewertet.sort((a, b) => b.punkte - a.punkte).map((x) => x.k))
    .sort((a, b) => bewertet.find((x) => x.k === b).punkte - bewertet.find((x) => x.k === a).punkte);
}

// Manche Karten legen ein Ergebnis nahe ("Chef ist nicht da" → Vorzimmer). Nur ein Vorschlag, nie ein Zwang.
export function kartenVorschlag(karte) {
  return { ergebnis: karte?.ergebnis_code || '', mit_wem: karte?.mit_wem_code || '' };
}

export function weicheAusTaste(taste) {
  return WEICHE.find((w) => w.taste === String(taste).toLowerCase()) ?? null;
}

// Tastendruck → Kürzel. Bei gedrücktem Strg/Alt/Cmd oder im Eingabefeld: null,
// außer Escape und Strg+Enter, die immer gelten.
export function tasteAusEvent(e) {
  const ziel = e.target || {};
  const imFeld = ['INPUT', 'TEXTAREA', 'SELECT'].includes(ziel.tagName) || ziel.isContentEditable === true;
  if (e.key === 'Escape') return 'Escape';
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) return 'Strg+Enter';
  if (imFeld || e.ctrlKey || e.metaKey || e.altKey) return null;
  if (/^F([1-9]|1[0-2])$/.test(e.key)) return e.key;
  if (e.key === '/') return '/';
  if (/^[0-9a-z]$/i.test(e.key)) return e.key.toLowerCase();
  return null;
}

export function statusZaehlung(karten) {
  const z = { aktiv: 0, vorschlag: 0, archiv: 0, gesamt: karten.length };
  for (const k of karten) if (k.status in z) z[k.status] += 1;
  return z;
}

export function naechstePhase(phase) {
  const i = PHASEN.findIndex((p) => p.id === phase);
  if (i < 0) return PHASEN[0].id;
  return PHASEN[Math.min(i + 1, PHASEN.length - 1)].id;
}
