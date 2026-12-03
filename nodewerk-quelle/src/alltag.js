// Interaktives Beispiel-Dashboard: Bereich wählen, Werte zählen hoch, Aktivität läuft ein, Maus erklärt jeden Teil.
const DATEN = [
  { tab: 'E-Mail', titel: '✉ E-Mail-Agent',
    kacheln: [['Bearbeitet heute', 128, '+12 % zu gestern'], ['Automatisch erledigt', 118, '92 % der Fälle'], ['Zur Freigabe', 4, 'warten auf dich'], ['An Mensch übergeben', 6, 'mit Zusammenfassung']],
    feed: [['ok', 'Kundenanfrage beantwortet'], ['ok', 'Rechnung erkannt und abgelegt'], ['w', 'Antwort wartet auf Freigabe'], ['ok', 'Terminvorschlag gesendet'], ['ok', 'Newsletter-Abmeldung verarbeitet']],
    chart: ['Aufgaben nach Art', [46, 78, 58, 92, 40]], status: ['Agent läuft', 'Letzter Lauf vor 2 Minuten', 'Freigaben aktiv'],
    info: { kacheln: ['Kennzahlen', 'Auf einen Blick, wie viel der Agent heute geschafft hat und wo er dich braucht.'], feed: ['Aktivität', 'Jede Aktion des Agenten wird protokolliert. Gelb heißt: Er wartet auf deine Freigabe.'], chart: ['Aufgabenarten', 'Zeigt, wofür der Agent am meisten eingesetzt wird, damit du ihn gezielt erweiterst.'], status: ['Status & Kontrolle', 'Du siehst, ob der Agent läuft, und kannst ihn jederzeit pausieren. Wichtige Schritte gibt er dir zur Freigabe.'] } },
  { tab: 'Telefon', titel: '☏ Telefon-Agent',
    kacheln: [['Anrufe angenommen', 64, 'diese Woche'], ['Direkt beantwortet', 41, '64 %'], ['Termine gebucht', 17, 'im Kalender'], ['Rückrufbitten', 6, 'mit Notiz']],
    feed: [['ok', 'Anruf angenommen, Öffnungszeiten genannt'], ['ok', 'Termin für Donnerstag gebucht'], ['w', 'Sonderfall: Rückruf vereinbart'], ['ok', 'Notiz im CRM angelegt'], ['ok', 'Bestätigung per SMS gesendet']],
    chart: ['Anrufe pro Tag', [40, 72, 55, 90, 48]], status: ['Agent läuft', 'Erreichbar rund um die Uhr', 'Kalender verbunden'],
    info: { kacheln: ['Kennzahlen', 'Wie viele Anrufe angenommen wurden und wie viele direkt gelöst werden konnten.'], feed: ['Gesprächsprotokoll', 'Zu jedem Anruf gibt es eine kurze Zusammenfassung. Sonderfälle gehen als Rückrufbitte an dich.'], chart: ['Verlauf', 'Zeigt, wann viele Anrufe kommen, auch außerhalb deiner Öffnungszeiten.'], status: ['Erreichbarkeit', 'Der Agent nimmt Anrufe an, wenn niemand Zeit hat, und bucht direkt in deinen Kalender.'] } },
  { tab: 'Chat & Messenger', titel: '💬 Chat-Agent',
    kacheln: [['Gespräche', 96, 'diese Woche'], ['Ohne Mensch gelöst', 78, '81 %'], ['An Team übergeben', 18, 'mit Verlauf'], ['Antwortzeit', 4, 'Sekunden']],
    feed: [['ok', 'Frage zu Preisen beantwortet'], ['ok', 'Öffnungszeiten per WhatsApp gesendet'], ['w', 'Beschwerde an Team übergeben'], ['ok', 'Terminlink verschickt'], ['ok', 'Antwort aus Handbuch gefunden']],
    chart: ['Gespräche pro Tag', [52, 66, 48, 84, 70]], status: ['Agent läuft', 'Website & WhatsApp verbunden', 'Wissensquelle aktuell'],
    info: { kacheln: ['Kennzahlen', 'Wie viele Chats der Agent selbst beantwortet hat und wie schnell.'], feed: ['Gespräche', 'Antworten stammen aus deinen eigenen Dokumenten. Schwierige Fälle übernimmt ein Mensch mit dem ganzen Verlauf.'], chart: ['Verlauf', 'Zeigt die Stoßzeiten, damit du dein Team besser planst.'], status: ['Kanäle', 'Website, WhatsApp und Team-Chat laufen über denselben Agenten.'] } },
  { tab: 'Kontakte & CRM', titel: '◎ CRM-Agent',
    kacheln: [['Neue Anfragen', 37, 'diese Woche'], ['Qualifiziert', 24, '65 % der Anfragen'], ['Termine vorgeschlagen', 15, 'automatisch'], ['Wiedervorlagen', 9, 'heute fällig']],
    feed: [['ok', 'Anfrage aus Formular erfasst'], ['ok', 'Firmendaten ergänzt'], ['ok', 'Termin im Kalender vorgeschlagen'], ['w', 'Rückfrage zum Budget offen'], ['ok', 'Erinnerung an Interessenten gesendet']],
    chart: ['Anfragen pro Tag', [30, 55, 44, 80, 62]], status: ['Agent läuft', 'CRM verbunden', 'Kalender verbunden'],
    info: { kacheln: ['Kennzahlen', 'Wie viele Interessenten eingegangen sind und wie viele schon sauber eingeordnet wurden.'], feed: ['Aktivität', 'Vom Formular bis zum Terminvorschlag: Jeder Schritt steht hier, auch offene Rückfragen.'], chart: ['Verlauf', 'Zeigt, an welchen Tagen viele Anfragen kommen, damit du planen kannst.'], status: ['Verbindungen', 'Der Agent arbeitet direkt in deinem CRM und Kalender. Du musst nichts doppelt pflegen.'] } },
  { tab: 'Workflows & Dokumente', titel: '▤ Workflow-Agent',
    kacheln: [['Belege gelesen', 212, 'diese Woche'], ['Automatisch abgelegt', 197, '93 %'], ['Prüfen', 11, 'Abweichungen'], ['Fehler', 0, 'seit 14 Tagen']],
    feed: [['ok', 'Rechnung gelesen und zugeordnet'], ['ok', 'Betrag mit Bestellung abgeglichen'], ['w', 'Betrag weicht ab, bitte prüfen'], ['ok', 'Angebot aus Anfrage vorbereitet'], ['ok', 'Beleg im Archiv abgelegt']],
    chart: ['Durchläufe pro Tag', [60, 72, 50, 88, 66]], status: ['Agent läuft', 'Archiv verbunden', 'Protokoll aktiv'],
    info: { kacheln: ['Kennzahlen', 'Wie viele Belege und Vorgänge der Agent bearbeitet hat und was du prüfen sollst.'], feed: ['Aktivität', 'Wenn in System A etwas passiert, geschieht in System B das Richtige. Bei Abweichungen fragt der Agent nach.'], chart: ['Verlauf', 'Das Aufkommen über die Woche. So erkennst du Spitzen früh.'], status: ['Status & Protokoll', 'Jeder Durchlauf wird protokolliert, damit du alles nachvollziehen kannst.'] } },
  { tab: 'Beratung', titel: '◐ Prozess-Check',
    kacheln: [['Abläufe angesehen', 14, 'im Gespräch'], ['Großer Hebel', 3, 'lohnen sich sofort'], ['Lieber lassen', 4, 'ehrliche Einschätzung'], ['Zeitersparnis', 12, 'Std. pro Woche, geschätzt']],
    feed: [['ok', 'Ablauf Posteingang aufgenommen'], ['ok', 'Aufwand und Nutzen abgeschätzt'], ['w', 'Ablauf Reklamation: besser nicht automatisieren'], ['ok', 'Fahrplan für den Start erstellt'], ['ok', 'Erster Prozess ausgewählt']],
    chart: ['Nutzen je Ablauf', [90, 70, 35, 60, 20]], status: ['Check läuft', 'Kostenloses Erstgespräch', 'Fahrplan folgt'],
    info: { kacheln: ['Ergebnis', 'Im Gespräch gehen wir deine Abläufe durch und zeigen, wo der größte Hebel liegt.'], feed: ['Vorgehen', 'Wir sagen auch, wenn sich etwas nicht lohnt. Das spart dir Geld.'], chart: ['Nutzen', 'Je höher der Balken, desto mehr bringt die Automatisierung dieses Ablaufs.'], status: ['Nächster Schritt', 'Aus dem Check entsteht ein klarer Fahrplan für den Start.'] } },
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
