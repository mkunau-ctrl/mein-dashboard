// Zeit-Hilfen für Wiedervorlage und Termin: alles in deutscher Zeit, ohne Bibliothek.
// Reine Funktionen, getestet in test/akquise-zeit.test.js.
import { plusTage, werktag } from './logik.js';

const TAGE_KURZ = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];
const WOCHENTAGE = { sonntag: 0, montag: 1, dienstag: 2, mittwoch: 3, donnerstag: 4, freitag: 5, samstag: 6 };
const ZAHLWORTE = {
  ein: 1, einem: 1, einer: 1, eine: 1, zwei: 2, drei: 3, vier: 4, fuenf: 5, fünf: 5,
  sechs: 6, sieben: 7, acht: 8, neun: 9, zehn: 10,
};

const p2 = (n) => String(n).padStart(2, '0');

function wochentag(iso) {
  return new Date(`${iso}T12:00:00Z`).getUTCDay();
}

export function wochentagKurz(iso) {
  return TAGE_KURZ[wochentag(iso)];
}

export function plusMonate(iso, monate) {
  const [j, m, t] = iso.split('-').map(Number);
  const ziel = new Date(Date.UTC(j, m - 1 + monate, 1, 12));
  const letzter = new Date(Date.UTC(ziel.getUTCFullYear(), ziel.getUTCMonth() + 1, 0, 12)).getUTCDate();
  ziel.setUTCDate(Math.min(t, letzter));
  return ziel.toISOString().slice(0, 10);
}

// ---------- Deutsche Zeit ----------
const BERLIN = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Europe/Berlin', hourCycle: 'h23',
  year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
});

function berlinTeile(ms) {
  const t = {};
  for (const p of BERLIN.formatToParts(new Date(ms))) t[p.type] = Number(p.value);
  return t;
}

function berlinVersatzMs(ms) {
  const t = berlinTeile(ms);
  const lokal = Date.UTC(t.year, t.month - 1, t.day, t.hour, t.minute);
  return lokal - Math.floor(ms / 60_000) * 60_000;
}

export function minutenBerlin(datum = new Date()) {
  const t = berlinTeile(datum.getTime());
  return t.hour * 60 + t.minute;
}

// '2026-12-04' + '16:00' (deutsche Uhrzeit) → UTC-Zeitstempel für die Datenbank.
export function berlinZuIso(datum, zeit) {
  if (!datum || !zeit) return null;
  const [j, m, t] = datum.split('-').map(Number);
  const [h, min] = zeit.split(':').map(Number);
  if ([j, m, t, h, min].some((n) => !Number.isFinite(n))) return null;
  const roh = Date.UTC(j, m - 1, t, h, min);
  let ms = roh - berlinVersatzMs(roh);
  const korrigiert = roh - berlinVersatzMs(ms);
  if (korrigiert !== ms) ms = korrigiert;
  return new Date(ms).toISOString();
}

// ---------- Zeit aus einer Notiz lesen ----------
function gueltigesDatum(j, m, t) {
  if (m < 1 || m > 12 || t < 1 || t > 31) return null;
  const d = new Date(Date.UTC(j, m - 1, t, 12));
  if (d.getUTCMonth() !== m - 1) return null;
  return d.toISOString().slice(0, 10);
}

function naechsterWochentag(heute, ziel) {
  const abstand = ((ziel - wochentag(heute) + 7) % 7) || 7;
  return plusTage(heute, abstand);
}

const WOCHENTAG_MUSTER = '(montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag)';

// Liefert den zuerst genannten Tag und die erste Uhrzeit. Fehlendes bleibt null.
export function zeitAusText(text, heute) {
  const leer = { datum: null, zeit: null };
  if (!text || typeof text !== 'string') return leer;
  let s = ` ${text.toLowerCase()} `;

  const treffer = []; // { index, datum }
  const merke = (re, f) => {
    for (const m of s.matchAll(re)) {
      const datum = f(m);
      if (datum) { treffer.push({ index: m.index, datum }); break; }
    }
  };

  // Kalenderdaten zuerst, damit ihre Ziffern später nicht als Uhrzeit zählen.
  s = s.replace(/(?<!\d)(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})?(?!\d)/g, (voll, t, m, j, index) => {
    let jahr = j ? Number(j) : Number(heute.slice(0, 4));
    if (j && j.length === 2) jahr += 2000;
    let datum = gueltigesDatum(jahr, Number(m), Number(t));
    if (!datum) return voll;
    if (!j && datum < heute) datum = gueltigesDatum(jahr + 1, Number(m), Number(t));
    if (datum) treffer.push({ index, datum });
    return ' '.repeat(voll.length);
  });

  merke(/(?<![a-zäöü])heute(?![a-zäöü])/g, () => heute);
  merke(/(?<![a-zäöü])übermorgen(?![a-zäöü])/g, () => plusTage(heute, 2));
  merke(/(?<![a-zäöü])morgen(?![a-zäöü])/g, () => plusTage(heute, 1));
  merke(new RegExp(`(?<![a-zäöü])${WOCHENTAG_MUSTER}(?![a-zäöü])`, 'g'), (m) => naechsterWochentag(heute, WOCHENTAGE[m[1]]));
  merke(new RegExp(`n(?:ä|ae)chste[rn]?\\s+woche(?:\\s+${WOCHENTAG_MUSTER})?`, 'g'), (m) => {
    const montag = plusTage(heute, -((wochentag(heute) + 6) % 7) + 7);
    return m[1] ? plusTage(montag, (WOCHENTAGE[m[1]] + 6) % 7) : montag;
  });
  merke(/(?<![a-zäöü])in\s+(\d{1,3}|[a-zäöü]+)\s+(tag|tagen|woche|wochen|monat|monaten)(?![a-zäöü])/g, (m) => {
    const n = /^\d+$/.test(m[1]) ? Number(m[1]) : ZAHLWORTE[m[1]];
    if (!n) return null;
    if (m[2].startsWith('tag')) return plusTage(heute, n);
    if (m[2].startsWith('woche')) return plusTage(heute, n * 7);
    return plusMonate(heute, n);
  });

  treffer.sort((a, b) => a.index - b.index);
  const datum = treffer[0]?.datum ?? null;

  // Uhrzeit: "16 Uhr", "14.30 Uhr", "9:05", sonst Tageszeit-Wort.
  let zeit = null;
  const muster = [
    [/(?<!\d)(\d{1,2})[.:](\d{2})\s*uhr(?![a-zäöü])/, (m) => [m[1], m[2]]],
    [/(?<!\d)(\d{1,2})\s*uhr(?![a-zäöü])/, (m) => [m[1], '0']],
    [/(?<!\d)(\d{1,2}):(\d{2})(?!\d)/, (m) => [m[1], m[2]]],
  ];
  for (const [re, f] of muster) {
    const m = s.match(re);
    if (!m) continue;
    const [h, min] = f(m).map(Number);
    if (h <= 23 && min <= 59) { zeit = `${p2(h)}:${p2(min)}`; break; }
  }
  if (!zeit) {
    if (/(?<![a-zäöü])früh(?![a-zäöü])/.test(s)) zeit = '08:00';
    else if (/vormittag/.test(s)) zeit = '10:00';
    else if (/nachmittag/.test(s)) zeit = '15:00';
    else if (/(?<![a-zäöü])mittags?(?![a-zäöü])/.test(s)) zeit = '12:00';
    else if (/abend/.test(s)) zeit = '17:30';
  }
  return { datum, zeit };
}

// ---------- Schnellwahl im Formular ----------
// minuten = Minuten seit Mitternacht (deutsche Zeit), damit "Heute" nie in der Vergangenheit liegt.
export function schnellzeiten(heute, minuten) {
  const liste = [];
  const heuteWerktag = wochentag(heute) >= 1 && wochentag(heute) <= 5;
  if (heuteWerktag && minuten < 16 * 60) liste.push({ id: 'heute', label: 'Heute 16:00', datum: heute, zeit: '16:00' });
  else if (heuteWerktag && minuten < 18 * 60) liste.push({ id: 'heute', label: 'Heute 18:00', datum: heute, zeit: '18:00' });

  const morgenRoh = plusTage(heute, 1);
  const morgen = werktag(morgenRoh);
  liste.push({
    id: 'morgen',
    label: morgen === morgenRoh ? 'Morgen 8:00' : `${wochentagKurz(morgen)} 8:00`,
    datum: morgen,
    zeit: '08:00',
  });

  const freitag = naechsterWochentag(heute, 5);
  if (freitag !== morgen) liste.push({ id: 'freitag', label: 'Fr 16:00', datum: freitag, zeit: '16:00' });

  liste.push({ id: 'zwei_wochen', label: 'In 2 Wochen', datum: werktag(plusTage(heute, 14)), zeit: null });
  liste.push({ id: 'sechs_monate', label: 'In 6 Monaten', datum: werktag(plusMonate(heute, 6)), zeit: null });
  return liste;
}
