// Reiter "Statistik": was bei den Anrufen herauskommt. Rechnung in statistik-logik.js, hier nur die Darstellung.
import { berechneStatistik } from './statistik-logik.js';
import { esc } from './markdown.js';
import { datumKurz } from './logik.js';

const zahlen = (n) => Number(n) || 0;

function balken(wert, max) {
  const breite = max ? Math.max(2, Math.round((wert / max) * 100)) : 0;
  return `<span class="akq-balken"><span style="width:${wert ? breite : 0}%"></span></span>`;
}

function kachel(wert, text) {
  return `<div><strong>${esc(wert)}</strong><span>${esc(text)}</span></div>`;
}

function abschnitt(titel, inhalt) {
  return `<div class="section-head"><h2>${esc(titel)}</h2></div><div class="akq-karte">${inhalt}</div>`;
}

function zeilen(liste, text) {
  const max = Math.max(1, ...liste.map((z) => z.anrufe ?? z.n ?? 0));
  return liste.map((z) => `<div class="akq-stat-zeile"><span class="akq-stat-name">${esc(z.name ?? z.label ?? '')}</span>
    ${balken(z.anrufe ?? z.n ?? 0, max)}<span class="akq-stat-wert">${esc(text(z))}</span></div>`).join('');
}

export function zeigeStatistik(inhalt, zustand) {
  const s = berechneStatistik(zustand.anrufe, zustand.firmen);
  if (!s.gesamt) {
    inhalt.innerHTML = '<p class="akq-klein">Noch keine Anrufe. Sobald du das erste Ergebnis einträgst, füllt sich diese Seite.</p>';
    return;
  }
  const dauer = s.dauerSchnittS ? `${Math.floor(s.dauerSchnittS / 60)}:${String(s.dauerSchnittS % 60).padStart(2, '0')} min` : '–';
  const kopf = `<div class="akq-zahlen">
      ${kachel(s.gesamt, 'Anrufe gesamt')}${kachel(s.heute, 'heute')}${kachel(s.woche, 'letzte 7 Tage')}${kachel(`${s.quoteChef} %`, 'bei Chef gelandet')}
    </div>
    <div class="akq-zahlen akq-zahlen-zwei">
      ${kachel(`${s.quoteErreicht} %`, 'erreicht')}${kachel(s.termine, `Termine (${s.quoteTermin} % der Chef-Gespräche)`)}
      ${kachel(s.unterlagen, 'Unterlagen per Mail')}${kachel(dauer, 'Ø Gesprächsdauer')}
    </div>`;
  const verteilung = zeilen(s.verteilung.filter((e) => e.n), (e) => `${e.n} · ${e.anteil} %`);
  const tage = zeilen(s.tage.map((t) => ({ name: datumKurz(t.tag), anrufe: t.anrufe })), (t) => String(t.anrufe));
  const stunden = zeilen(s.nachStunde.map((h) => ({ name: `${h.stunde}–${h.stunde + 1} Uhr`, anrufe: h.anrufe, quote: h.quote })),
    (h) => `${h.anrufe} · ${h.quote} % erreicht`);
  const branchen = zeilen(s.nachBranche, (b) => `${b.anrufe} · ${b.chef} Chef · ${b.termine} Termin${b.termine === 1 ? '' : 'e'}`);
  const einwaende = s.einwaende.length ? zeilen(s.einwaende.map((e) => ({ name: e.name, anrufe: e.n })), (e) => `${e.anrufe}×`) : '';
  const varianten = s.varianten.length ? zeilen(s.varianten, (v) => `${v.anrufe} · ${v.chef} Chef · ${v.termine} Termin${v.termine === 1 ? '' : 'e'}`) : '';
  inhalt.innerHTML = `<div class="akq-karte">${kopf}</div>
    ${abschnitt('Was herauskommt', verteilung)}
    ${abschnitt('Letzte 7 Tage', tage)}
    ${abschnitt('Nach Tageszeit', stunden)}
    ${abschnitt('Nach Branche', branchen)}
    ${einwaende ? abschnitt('Häufigste Einwände', einwaende) : ''}
    ${varianten ? abschnitt('Einstiegs-Varianten', varianten) : ''}
    <p class="akq-klein">Rechnet nur mit deinen eingetragenen Ergebnissen. Ab etwa 20 Anrufen sagen die Quoten etwas aus, vorher nur Tendenzen.</p>`;
}
