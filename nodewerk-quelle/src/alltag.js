// Interaktive Alltagsbeispiele: Bereich wählen, Arbeitsschritte ansehen, Maus erklärt jeden Teil.
const DATEN = [
  { tab: 'E-Mail-Anfrage', titel: '✉ Neue Anfrage im Postfach',
    kacheln: [['Anfrage', 'eingeordnet', 'Thema erkannt'], ['Angaben', 'geprüft', 'Fehlendes markiert'], ['Antwort', 'vorbereitet', 'Entwurf zur Freigabe'], ['Sonderfall', 'bei dir', 'mit Zusammenfassung']],
    feed: [['ok', 'Anfrage nach Thema sortiert'], ['ok', 'Kontaktdaten im Vorgang ergänzt'], ['w', 'Eine Angabe fehlt noch'], ['ok', 'Antwortentwurf aus den Vorgaben erstellt'], ['w', 'Preisfrage wartet auf deine Entscheidung']],
    chart: ['Schritte im Ablauf', [34, 57, 78, 92, 64]], status: ['Beispielablauf', 'Antworten nach deinen Vorgaben', 'Freigabe bleibt bei dir'],
    info: { kacheln: ['Was vorbereitet wird', 'Der Agent sortiert die Anfrage, prüft die Angaben und legt einen Antwortentwurf vor.'], feed: ['Was gerade passiert', 'Jeder Schritt bleibt nachvollziehbar. Unklare Angaben und Preisfragen gehen an dich.'], chart: ['Ablauf', 'Vom Eingang über die Prüfung bis zur Antwort.'], status: ['Deine Kontrolle', 'Du legst fest, welche Antworten selbstständig rausgehen und was erst deine Freigabe braucht.'] } },
  { tab: 'Anruf & Termin', titel: '☏ Anruf während des Kundentermins',
    kacheln: [['Öffnungszeiten', 'beantwortet', 'nach deinen Angaben'], ['Terminwunsch', 'erfasst', 'mit Kontaktdaten'], ['Kalender', 'geprüft', 'freie Zeiten gesucht'], ['Rückruf', 'notiert', 'wenn etwas offen bleibt']],
    feed: [['ok', 'Öffnungszeiten genannt'], ['ok', 'Terminwunsch aufgenommen'], ['ok', 'Freie Zeiten im Kalender gesucht'], ['w', 'Sonderwunsch als Rückruf notiert'], ['ok', 'Gespräch kurz zusammengefasst']],
    chart: ['Schritte im Anruf', [30, 55, 82, 68, 96]], status: ['Beispielablauf', 'Kalender nach deinen Regeln', 'Rückruf bei Sonderfällen'],
    info: { kacheln: ['Was vorbereitet wird', 'Der Agent beantwortet geregelte Fragen und prüft, welche Termine möglich sind.'], feed: ['Gesprächsnotiz', 'Du siehst, was gefragt wurde und was schon geklärt ist. Sonderfälle bleiben offen für dich.'], chart: ['Ablauf', 'Vom Anruf über die Terminprüfung bis zur Rückrufnotiz.'], status: ['Deine Kontrolle', 'Der Agent hält sich an deine Regeln und erfindet keine freien Zeiten.'] } },
  { tab: 'Beleg & Angebot', titel: '▤ Beleg oder Angebotsanfrage',
    kacheln: [['Dokument', 'gelesen', 'Angaben erkannt'], ['Vorgang', 'zugeordnet', 'passende Ablage'], ['Entwurf', 'vorbereitet', 'Daten übernommen'], ['Abweichung', 'markiert', 'Prüfung durch dich']],
    feed: [['ok', 'Dokumententyp erkannt'], ['ok', 'Rechnungsdaten ausgelesen'], ['w', 'Betrag weicht von der Bestellung ab'], ['ok', 'Beleg dem Vorgang zugeordnet'], ['w', 'Angebot wartet auf deine Freigabe']],
    chart: ['Schritte im Ablauf', [42, 74, 61, 88, 52]], status: ['Beispielablauf', 'Ablage nach deinen Vorgaben', 'Abweichungen zur Prüfung'],
    info: { kacheln: ['Was vorbereitet wird', 'Angaben aus Dokumenten werden übernommen und dem passenden Vorgang zugeordnet.'], feed: ['Was auffällt', 'Wenn Angaben fehlen oder voneinander abweichen, wird der Vorgang zur Prüfung markiert.'], chart: ['Ablauf', 'Vom Dokument über die Zuordnung bis zum vorbereiteten nächsten Schritt.'], status: ['Deine Kontrolle', 'Du prüfst Ausnahmen und gibst wichtige Dokumente oder Angebote frei.'] } },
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
    kach.innerHTML = d.kacheln.map(([l, v, s]) => `<div class="dash-kachel"><small>${l}</small><b>${v}</b><i>${s}</i></div>`).join('');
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
