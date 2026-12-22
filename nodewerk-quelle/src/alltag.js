// Interaktive Alltagsbeispiele: Bereich wählen, Arbeitsschritte ansehen, Maus erklärt jeden Teil.
const DATEN = [
  { tab: 'Mandanten-Mail', titel: '✉ Neue Mail eines Mandanten',
    kacheln: [['Mandant', 'erkannt', 'am Absender'], ['Anliegen', 'eingeordnet', 'Unterlagen nachgereicht'], ['Antwort', 'vorbereitet', 'Entwurf zur Freigabe'], ['Sonderfall', 'bei Ihnen', 'mit Zusammenfassung']],
    feed: [['ok', 'Mail dem Mandanten zugeordnet'], ['ok', 'Anhänge erkannt und benannt'], ['w', 'Ein Kontoauszug fehlt noch'], ['ok', 'Antwortentwurf aus Vorlage erstellt'], ['w', 'Steuerliche Frage wartet auf Ihr Team']],
    chart: ['Schritte im Ablauf', [34, 57, 78, 92, 64]], status: ['Beispielablauf', 'Antworten nach Ihren Vorlagen', 'Freigabe bleibt bei Ihnen'],
    info: { kacheln: ['Was vorbereitet wird', 'Der Agent erkennt den Mandanten, ordnet das Anliegen ein und legt einen Antwortentwurf vor.'], feed: ['Was gerade passiert', 'Jeder Schritt bleibt nachvollziehbar. Steuerliche Fragen und Unklares gehen an Ihr Team.'], chart: ['Ablauf', 'Vom Eingang über die Zuordnung bis zur vorbereiteten Antwort.'], status: ['Ihre Kontrolle', 'Sie legen fest, welche Antworten welche Freigabe brauchen.'] } },
  { tab: 'Fehlende Unterlagen', titel: '▣ Unterlagen für den Monatsabschluss',
    kacheln: [['Checkliste', 'geprüft', 'je Mandant'], ['Fehlend', 'markiert', 'Kontoauszug, Belege'], ['Erinnerung', 'vorbereitet', 'in Ihrem Ton'], ['Frist', 'sichtbar', 'für die Zuständigen']],
    feed: [['ok', 'Eingänge mit Checkliste abgeglichen'], ['w', 'Zwei Belege fehlen noch'], ['ok', 'Erinnerung an den Mandanten entworfen'], ['w', 'Erinnerung wartet auf Freigabe'], ['ok', 'Frist für die Zuständige vorgemerkt']],
    chart: ['Offene Unterlagen', [80, 66, 52, 38, 20]], status: ['Beispielablauf', 'Erinnerungen nach Ihren Regeln', 'Nichts geht ohne Freigabe raus'],
    info: { kacheln: ['Was vorbereitet wird', 'Der Agent gleicht Eingänge mit der Checkliste ab und zeigt, was je Mandant noch fehlt.'], feed: ['Was gerade passiert', 'Fehlende Unterlagen werden markiert und Erinnerungen vorbereitet.'], chart: ['Verlauf', 'Die offenen Unterlagen werden über die Woche weniger.'], status: ['Ihre Kontrolle', 'Erinnerungen gehen erst raus, wenn Ihr Team sie freigibt.'] } },
  { tab: 'Beleg & Bescheid', titel: '▤ Eingehender Beleg oder Bescheid',
    kacheln: [['Dokument', 'erkannt', 'Art und Angaben'], ['Mandant', 'zugeordnet', 'richtiger Vorgang'], ['Ablage', 'vorbereitet', 'sauber benannt'], ['Abweichung', 'markiert', 'Prüfung durch Sie']],
    feed: [['ok', 'Dokumentart erkannt'], ['ok', 'Angaben ausgelesen'], ['w', 'Beleg möglicherweise doppelt'], ['ok', 'Dokument dem Mandanten zugeordnet'], ['w', 'Bescheid wartet auf Prüfung']],
    chart: ['Schritte im Ablauf', [42, 74, 61, 88, 52]], status: ['Beispielablauf', 'Ablage nach Ihren Vorgaben', 'Abweichungen zur Prüfung'],
    info: { kacheln: ['Was vorbereitet wird', 'Dokumente werden erkannt, ausgelesen und dem richtigen Mandanten und Vorgang zugeordnet.'], feed: ['Was auffällt', 'Doppelte oder unvollständige Dokumente werden zur Prüfung markiert.'], chart: ['Ablauf', 'Vom Dokument über die Zuordnung bis zur vorbereiteten Ablage.'], status: ['Ihre Kontrolle', 'Buchungen und steuerliche Bewertung bleiben bei Ihren Fachleuten.'] } },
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
