// Interaktives Beispiel-Dashboard: Bereich wählen, Werte zählen hoch, Aktivität läuft ein, Maus erklärt jeden Teil.
const DATEN = [
  { id: 'post', tab: 'Postfach & Support', titel: '✦ Postfach-Agent',
    kacheln: [['Bearbeitet heute', 128, '+12 % zu gestern'], ['Automatisch erledigt', 118, '92 % der Fälle'], ['Zur Freigabe', 4, 'warten auf dich'], ['An Mensch übergeben', 6, 'mit Zusammenfassung']],
    feed: [['ok', 'Kundenanfrage beantwortet'], ['ok', 'Rechnung erkannt und abgelegt'], ['w', 'Antwort wartet auf Freigabe'], ['ok', 'Terminvorschlag gesendet'], ['ok', 'Newsletter-Abmeldung verarbeitet']],
    chart: ['Aufgaben nach Art', [46, 78, 58, 92, 40]], status: ['Agent läuft', 'Letzter Lauf vor 2 Minuten', 'Freigaben aktiv'],
    info: { kacheln: ['Kennzahlen', 'Auf einen Blick, wie viel der Agent heute geschafft hat und wo er dich braucht.'], feed: ['Aktivität', 'Jede Aktion des Agenten wird protokolliert. Gelb heißt: Er wartet auf deine Freigabe.'], chart: ['Aufgabenarten', 'Zeigt, wofür der Agent am meisten eingesetzt wird, damit du ihn gezielt erweiterst.'], status: ['Status & Kontrolle', 'Du siehst, ob der Agent läuft, und kannst ihn jederzeit pausieren. Wichtige Schritte gibt er dir zur Freigabe.'] } },
  { id: 'vertrieb', tab: 'Vertrieb & Anfragen', titel: '◎ Anfragen-Agent',
    kacheln: [['Neue Anfragen', 37, 'diese Woche'], ['Qualifiziert', 24, '65 % der Anfragen'], ['Termine vorgeschlagen', 15, 'automatisch'], ['Wiedervorlagen', 9, 'heute fällig']],
    feed: [['ok', 'Anfrage aus Formular erfasst'], ['ok', 'Firmendaten ergänzt'], ['ok', 'Termin im Kalender vorgeschlagen'], ['w', 'Rückfrage zum Budget offen'], ['ok', 'Erinnerung an Interessenten gesendet']],
    chart: ['Anfragen pro Tag', [30, 55, 44, 80, 62]], status: ['Agent läuft', 'CRM verbunden', 'Kalender verbunden'],
    info: { kacheln: ['Kennzahlen', 'Wie viele Interessenten eingegangen sind und wie viele schon sauber eingeordnet wurden.'], feed: ['Aktivität', 'Vom Formular bis zum Terminvorschlag: Jeder Schritt steht hier, auch offene Rückfragen.'], chart: ['Verlauf', 'Zeigt, an welchen Tagen viele Anfragen kommen, damit du planen kannst.'], status: ['Verbindungen', 'Der Agent arbeitet direkt in deinem CRM und Kalender. Du musst nichts doppelt pflegen.'] } },
  { id: 'verwaltung', tab: 'Verwaltung & Daten', titel: '▤ Daten-Agent',
    kacheln: [['Belege gelesen', 212, 'diese Woche'], ['Automatisch abgelegt', 197, '93 %'], ['Prüfen', 11, 'Abweichungen'], ['Fehler', 0, 'seit 14 Tagen']],
    feed: [['ok', 'Rechnung gelesen und zugeordnet'], ['ok', 'Betrag mit Bestellung abgeglichen'], ['w', 'Betrag weicht ab, bitte prüfen'], ['ok', 'Formular in Tabelle übertragen'], ['ok', 'Beleg im Archiv abgelegt']],
    chart: ['Belege pro Tag', [60, 72, 50, 88, 66]], status: ['Agent läuft', 'Archiv verbunden', 'Protokoll aktiv'],
    info: { kacheln: ['Kennzahlen', 'Wie viele Belege der Agent gelesen und richtig abgelegt hat, und was du prüfen sollst.'], feed: ['Aktivität', 'Bei Abweichungen legt der Agent dir den Fall vor, statt zu raten.'], chart: ['Verlauf', 'Das Belegaufkommen über die Woche. So erkennst du Spitzen früh.'], status: ['Status & Protokoll', 'Jeder Durchlauf wird protokolliert, damit du alles nachvollziehen kannst.'] } },
  { id: 'berichte', tab: 'Inhalte & Berichte', titel: '✎ Berichts-Agent',
    kacheln: [['Berichte erstellt', 18, 'diesen Monat'], ['Entwürfe', 42, 'Texte & Mails'], ['Freigegeben', 39, '93 %'], ['Gesparte Stunden', 31, 'geschätzt']],
    feed: [['ok', 'Wochenbericht zusammengestellt'], ['ok', 'Zahlen aus dem Shop gezogen'], ['w', 'Text wartet auf Freigabe'], ['ok', 'Bericht per Mail versendet'], ['ok', 'Zusammenfassung des Meetings erstellt']],
    chart: ['Berichte pro Woche', [35, 50, 62, 70, 85]], status: ['Agent läuft', 'Nächster Bericht: Montag 8:00', 'Freigabe aktiv'],
    info: { kacheln: ['Kennzahlen', 'Was der Agent geschrieben und zusammengefasst hat und wie viel Zeit das spart (Schätzung).'], feed: ['Aktivität', 'Entwürfe laufen zur Freigabe zu dir, erst danach wird verschickt.'], chart: ['Verlauf', 'Zeigt, wie viele Berichte pro Woche entstehen.'], status: ['Zeitplan', 'Berichte kommen automatisch zur festgelegten Zeit, ohne dass du daran denken musst.'] } },
];

export function starteDashboard(root) {
  const tabs = root.querySelector('#dashTabs'), titel = root.querySelector('#dashTitel');
  const kach = root.querySelector('#dashKacheln'), feed = root.querySelector('#dashFeed'), bars = root.querySelector('#dashBars');
  const chartT = root.querySelector('#dashChartTitel'), status = root.querySelector('#dashStatus'), info = root.querySelector('#dashInfo');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let aktiv = -1, timers = [];

  tabs.innerHTML = DATEN.map((d, i) => `<button role="tab" type="button" aria-selected="false" data-i="${i}">${d.tab}</button>`).join('');
  const zeigeInfo = (d, key) => { const [t, p] = d.info[key]; info.querySelector('b').textContent = t; info.querySelector('p').textContent = p; info.classList.add('an'); };

  function waehle(i) {
    if (i === aktiv) return; aktiv = i;
    timers.forEach(clearTimeout); timers = [];
    const d = DATEN[i];
    tabs.querySelectorAll('button').forEach((b, k) => { b.setAttribute('aria-selected', k === i); });
    titel.textContent = d.titel;
    kach.setAttribute('data-info', 'kacheln'); kach.tabIndex = 0;
    kach.innerHTML = d.kacheln.map(([l, v, s]) => `<div class="dash-kachel"><small>${l}</small><b data-ziel="${v}">0</b><i>${s}</i></div>`).join('');
    kach.querySelectorAll('b').forEach((b) => {
      const ziel = +b.dataset.ziel; if (reduce || !ziel) { b.textContent = ziel; return; }
      const t0 = performance.now();
      (function s(now) { const f = Math.min(1, (now - t0) / 900); b.textContent = Math.round(ziel * (1 - Math.pow(1 - f, 3))); if (f < 1) requestAnimationFrame(s); })(t0);
    });
    feed.innerHTML = '';
    d.feed.forEach(([typ, text], k) => timers.push(setTimeout(() => {
      const li = document.createElement('li'); li.innerHTML = `<u class="${typ === 'w' ? 'w' : ''}"></u>${text}`; feed.prepend(li);
      requestAnimationFrame(() => li.classList.add('da'));
    }, reduce ? 0 : 350 + k * 520)));
    chartT.textContent = d.chart[0];
    bars.innerHTML = d.chart[1].map((h) => `<i style="--h:${h}%"></i>`).join('');
    status.innerHTML = d.status.map((t, k) => `<div class="${k ? 'ruhig' : 'lebt'}"><u></u>${t}</div>`).join('');
    zeigeInfo(d, 'kacheln');
  }
  tabs.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) waehle(+b.dataset.i); });
  const hover = (e) => { const f = e.target.closest('[data-info]'); if (f && aktiv >= 0) zeigeInfo(DATEN[aktiv], f.dataset.info); };
  root.querySelector('#dashFenster').addEventListener('mouseover', hover);
  root.querySelector('#dashFenster').addEventListener('focusin', hover);
  waehle(0);
}
