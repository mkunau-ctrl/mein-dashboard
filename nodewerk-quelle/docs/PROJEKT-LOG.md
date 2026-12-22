# Projekt-Log: nodewerk-website

## 2026-12-22 – SEO/GEO-Technik verbessert (lokal, noch nicht live)

**Was:** Titel und Beschreibungen gekürzt. Vorschau-Daten (Open Graph, Bild `public/teilen.png`), Breadcrumb-, WebSite- und FAQ-Daten erzeugt `seo()` in `vite.config.js` aus dem Seiteninhalt. Kontaktseite hat eine H1. Layoutsprung auf der Agenten-Seite (Touch) behoben: Leisten schließen schon beim Einlesen. Dashboard-Überschriften h3 statt h4, Tooltip mit Namen.

**Domain-Dateien:** `server/wurzel/` (sitemap.xml, llms.txt, 404.html) gehört beim Livegang ins Wurzelverzeichnis von mein-dashboard. `sicherheit.html` ist aus der Sitemap raus, weil sie noindex ist. In `vercel.json` ergänzen: auf nodework-agent.com `/nodewerk/`, `/nodewerk/index.html` und `/nodewerk/<seite>.html` dauerhaft auf die kurze Adresse leiten (nicht `/nodewerk/assets`, nicht andere Hosts).

**Gemessen (Lighthouse mobil, lokaler Testserver):** SEO 100 auf Start, Agenten, FAQ, Kontakt. Agenten-Seite: Leistung 85 → 94, Layoutsprung 0,194 → 0. Barrierefreiheit Start 94 → 100. Leistung Start 80 (3D-Szene bremst). KI-Crawler bekommen auf der Live-Seite 200.

**Entwürfe:** Die drei Suchseiten liegen im lokalen Branch `entwurf-suchseiten` und sind aus der Quelle entfernt. Die Warnung vor toten Links im Pause-Eintrag ist damit erledigt.

**Grenzen:** Sichtbare Texte blieben wegen der Pause unverändert. llms.txt ist ein freiwilliges Extra ohne belegte Wirkung auf Google. Offen außerhalb der Seite: Unternehmensprofil, Verzeichniseinträge, Verweise.

## 2026-12-22 – PAUSE: Umbau für alle Betriebe (später)

**Entscheidung (Nutzer):** Die Live-Seite bleibt vorerst so. Die drei Suchseiten wirken alle gleich und gehen so nicht live. Arbeit pausiert, der Nutzer baut später weiter.

**Wunsch für den nächsten Umbau:**
- Alle Betriebe ansprechen, nicht mehr „Ihre Kanzlei“.
- Die Kanzlei-Beispiele trotzdem nennen, als Beispiele dafür, was möglich ist.
- Das Handwerker-Projekt des Nutzers ebenso als Beispiel aufnehmen.
- Falls die Angebotsseiten wiederkommen: jede muss sich klar unterscheiden.

**Achtung vor dem nächsten Livegang:** Die Quelle enthält die drei nicht freigegebenen Seiten samt Fußzeilen-Links (Commit f30752b, auch in der Vorschau). Vorher herausnehmen oder überarbeiten, sonst entstehen auf der Domain tote Links.

## 2026-12-22 – Drei Suchseiten (lokal, noch nicht live)

**Was:** Neue Seiten `ki-agenten.html`, `service-as-a-software.html`, `ki-crm.html`, verlinkt in der Fußzeile; Chat-Wissen ergänzt. Fußzeilentext und zugeklappte Antworten blenden nicht mehr ein (der Copyright-Text blieb sonst unsichtbar).

**Entscheidung (Nutzer):** Angebot: KI-Agenten, Service as a Software, KI-gestütztes CRM. Zielgruppe alle Betriebe, freundlich für Steuerkanzleien. Keine Preise, Referenzen oder fertigen Produktfunktionen behauptet.

**Geprüft lokal:** 375 und 1280 px, keine Konsolenfehler, keine Verbreiterung.

**Vor dem Livegang:** Im Repo mein-dashboard Rewrites und Weiterleitungen in `vercel.json` und die Sitemap um die drei Seiten ergänzen.

## 2026-12-22 – „Wer dahintersteht“ entfernt (live)

**Was:** Der Abschnitt steht auf Wunsch nicht mehr auf der Agenten-Seite und nicht im Chat-Wissen (PR #108, live geprüft). Archiv: `docs/archiv/ueber-mich.md`, kommt später wieder.

**Offen:** Eigene Seiten für Themen- und Ortssuchen (noch nicht beauftragt); vorher klären, ob auch CRM oder Websites angeboten werden.

## 2026-12-22 – Google Search Console verbunden, Kontaktadresse geändert (live)

**Was:** Die Domain ist in der Search Console als Domain-Property bestätigt (TXT-Eintrag in Vercel DNS, stehen lassen). Die Sitemap ist eingereicht; die Startseite ist indexiert. Auf Wunsch des Nutzers steht überall auf der Website eine neue Kontakt-E-Mail (PR #105, live geprüft).

**Entscheidung:** Außenauftritt als „Nodework Agent“.

**Offen:** Sitemap-Status in ein paar Tagen prüfen. Google-Unternehmensprofil anlegen. Anbietername im Impressum prüfen (dort noch Kolesweb).

## 2026-12-22 – Runde 29b: „Page not found“, graue Streifen, Wortbruch (live)

**Was:** Auf nodework-agent.com führten „Agenten“, „Datenschutz“ und der 2-Minuten-Check ins Leere (404), weil in `vercel.json` (Repo mein-dashboard) die Rewrites für die drei neuen Seiten fehlten. Ergänzt, dazu dauerhafte Weiterleitungen von Pfaden ohne `.html` und drei Einträge in der Sitemap. Am breiten Bildschirm (>1360 px) hatte der Agenten-Abschnitt graue Seitenstreifen, und „Kanzleiprogramme“ brach mitten im Wort um. Beides per CSS behoben. Die Korrektur am Chat-Log (nur Statuscode) ist ebenfalls live. PRs #100, #101, #102.

**Lehre:** Jede neue Seite braucht drei Einträge: `seiten` in `vite.config.js`, Rewrite in `vercel.json`, Sitemap. Nach einem Livegang immer alle Menü-Links auf der echten Domain klicken, nicht nur die Vorschau (dort gibt es die Rewrites nicht).

**Geprüft live:** Start, Agenten, Datenschutz, Check und Dashboard liefern 200. Menüklicks funktionieren. Überschrift lokal bei 375, 820, 1280 und 1888 px ohne Wortbruch.

**Offen:** Google Search Console (Sitemap einreichen; Google zeigt noch den alten Titel) und Unternehmensprofil, echtes iPhone, Datenschutzerklärung/AVV, `MISTRAL_API_KEY`.

## 2026-12-22 – Steuerkanzlei-Version live auf nodework-agent.com

**Was:** Auf ausdrückliches OK des Nutzers („Ja, live schalten“) ging der Stand von Runde 29 auf die Hauptadresse. Im Repo mein-dashboard wurde dafür der Branch `live-steuerberater-r29` von `main` abgezweigt. Übernommen wurden nur die Website-Dateien aus `vorschau-steuerberater`: `nodewerk/`, `nodewerk-quelle/`, `api/nodework-chat.js`, `api/nodework-wissen.js` und der Cache-Header für `/nodewerk/assets` in `vercel.json`. Danach PR #99 erstellt und gemergt (Merge e2e0e332).

**Warum so:** `main` hatte inzwischen andere Dashboard-Arbeit, die in der Vorschau fehlt (Bestellagent, Mail-Termin). Ein Merge des ganzen Vorschau-Branches hätte diese Arbeit gelöscht. Seit dem Abzweig hat `main` nichts an den Website-Dateien geändert, deshalb gab es keinen Konflikt.

**Geprüft live:** Start-, Leistungs- und Kontaktseite liefern HTTP 200 und den Steuerkanzlei-Titel. Die CSS-Datei ist dieselbe wie im lokalen Build. Assets werden mit `immutable` ausgeliefert, und `/dashboard/` antwortet weiter. Im Testbrowser (Handybreite) gab es keine Konsolenfehler und keine Verbreiterung. Nach dem Durchscrollen lief nur noch eine Endlos-Animation.

**Sicherheitsnachtrag:** Die automatische Prüfung fand im Chat-Server, dass bei Fehlern bis zu 300 Zeichen der Mistral-Antwort protokolliert wurden. Das widerspricht der Regel „keine Inhalte protokollieren“. In der Quelle loggt der Server jetzt nur noch den Statuscode. Live ist diese Korrektur noch nicht. Solange `MISTRAL_API_KEY` fehlt, wird Mistral ohnehin nicht aufgerufen.

**Offen:** Die Log-Korrektur mit dem nächsten Livegang übernehmen. Die Datenschutzerklärung/AVV fehlt, ebenso `MISTRAL_API_KEY` (setzt der Nutzer). Der Text „Wer dahintersteht“ und die Kalenderzeiten sind noch offen. Ebenso offen ist die Prüfung auf dem echten iPhone.

## 2026-12-22 – Runde 29: Animationen passen zum Inhalt

**Was:** Das Einblenden kennt nur noch eine Art: sanft von unten, eine Kurve (`--ruhe`), Geschwister leicht gestaffelt. Vorher wechselten sechs Arten plus Wischen ohne Bezug zum Inhalt.
- Das Dashboard spielt seinen Ablauf einmal vor, sobald es ins Bild kommt: Feed, Schalter, Tonfall, Entwurf mit Freigabe, Apps, Linie. Danach bleibt das Ergebnis stehen. Vorher liefen dort rund 30 Schleifen.
- Der Hero-Bot atmet nur noch leicht. Ring, schwebende Chips, Antenne und Lämpchen laufen nicht mehr dauernd, die Chips blenden einmal ein.
- An der Erde pulsieren die Beschriftungen nicht mehr, und die Sterne funkeln langsamer.
- Die Ablauf-Schritte der Fokus-Karte leuchten einmal nacheinander auf. Der letzte Schritt bleibt an.
- Hover ist einheitlich: Karten heben sich langsam an, Pfeile rutschen, und Knöpfe geben beim Drücken nach. Primärknöpfe tragen einen Pfeil.
- Die einzige Dauerschleife mit Ziel ist der Pfeil am Termin-Knopf unten: Er stupst alle 5 s kurz an.

**Warum:** Wunsch des Nutzers. Er nannte eine Referenzseite, deren Animationen zum Inhalt passen. Seine eigene Seite hatte einfach viele. Übernommen wurden nur Prinzipien, kein Code und kein Design.

**Gemessen (Testbrowser, emuliert):** Gleichzeitig laufende Endlos-Animationen auf der Startseite: früher bis 40, jetzt höchstens 4 (Bot atmet, Augen blinzeln, Cursor in der Sprechblase, Live-Punkt, Termin-Pfeil). Es gibt nur noch eine Einblendart. Keine Konsolenfehler, keine Verbreiterung. Alle 8 Unterseiten wurden geprüft.

**Entscheidungen:** Erde, Prisma und Laufbänder bleiben, weil sie Inhalt zeigen: wohin die Daten gehen, die drei Agenten, die Anbindungen. Der Live-Punkt bleibt, weil er „live“ bedeutet. Bei „weniger Bewegung“ zeigt das Dashboard sofort das Endbild.

**Offen:** Prüfung auf dem echten iPhone. (Live gegangen am selben Tag, siehe oben.)

## 2026-12-19 – Runde 28: Leistungs-Durchgang (gemessen, alt gegen neu)

**Was:** Messung mit Playwright (Chromium, Handy 390×844, CPU vierfach gedrosselt, CDP-Metriken und Trace mit Invalidierungs-Gründen) gegen den Stand vor der Runde. Dann diese Änderungen:
- Die 24 Erd-Beschriftungen pulsierten per `box-shadow`. Jetzt pulsiert ein Ring mit transform/opacity, und nur bei sichtbaren Beschriftungen (Klasse `sicht`).
- Die Schritt-Punkte im Fokus-Kasten, die Dashboard-Schalter und der Live-Punkt laufen jetzt über eine Ebene mit opacity statt über Farbe/Hintergrund/Schatten.
- Der Bot im Hero hält an, sobald der Vorhang weg ist (`data-ruhe`). Der geschlossene Chat animiert nicht mehr unsichtbar.
- Der Vorhang setzt die opacity direkt an zwei leeren Nebel-Elementen (`.nebel-a/b`) und an der Zeichenfläche. Vorher hing die geerbte Variable `--vorhang` an der ganzen Bühne.
- Bild-Kacheln, Prisma, Kartenstapel und Ablauf-Linie rechnen nur noch, wenn sie im Bild sind, und höchstens einmal pro Bild. Lesen und Schreiben sind getrennt (vorher Layout-Thrashing beim Stapel, der Linie und den Wende-Karten).
- Der Lesebalken misst die Seitenhöhe nur noch bei Größenänderung (ResizeObserver).
- Die Laufbänder konnten zwei Schleifen gleichzeitig starten. Das ist behoben.
- Die Erde zeichnet im Stillstand (1,5 s ohne Scrollen und Maus) nur jedes zweite Bild. Die Hauptschleife ruht auf dem Handy, wenn die Bühne nicht im Bild ist.
- Pixeldichte auf Touch: 1,5 → 1,25.
- three.js wird erst nach dem Seitenstart geladen (erstes Scrollen/Tippen oder Leerlauf). Der Vorhang läuft auch ohne geladene Erde.
- Die drei Schriften der ersten Ansicht werden vorgeladen (`partials/head.html`).
- In der Vorschau-Kopie (`vercel.json` im Dashboard-Repo, Branch vorschau-steuerberater) gilt jetzt für `/nodewerk/assets/*` „immutable“.

**Warum:** Nutzer wünscht „so flüssig wie noch nie“ und eine Stunde Dauer-Optimierung.

**Messwerte (Emulation, kein echtes Gerät):**
- Stil-Arbeit im Stillstand am Seitenanfang: 335 → 66 ms pro 2 s.
- Scrollen über die ganze Startseite: Layout-Durchläufe 184 → 46, Layout-Zeit 360 → 107 ms, Bildzeit-Median 50 → 33 ms.
- Hero-Abschnitt: Bilder 44 → 85.
- Seitenstart (langsames Netz): Hauptthread blockiert 3,4–4,0 → 2,75 s, LCP im Mittel 4,1 → 3,4 s.

**Nachtrag 28c:**
- Erde und Prisma schreiben Stile nur noch bei Änderung (Himmel, Hinweis, Beschriftungen, Fortschrittsbalken, Hero-Verschiebung).
- Die Lichtpunkte auf den Bögen werden nur gerechnet und hochgeladen, wenn sie sichtbar sind.
- Die Prisma-Abschattung ist ein leeres Element `.kk-dunkel` mit direkter opacity statt der geerbten Variable `--d`.
- Hero-Abschnitt beim Scrollen danach: 97–109 Bilder statt 36–48 je 3 s, Median 17–33 ms statt 50 ms.
- Die Selektor-Statistik zeigt: Das Abgleichen der CSS-Selektoren kostet nur etwa 1 ms. Ein CSS-Aufräumen bringt für die Flüssigkeit also nichts.

**Entscheidungen:** Kein `content-visibility:auto`, weil das Risiko von Scroll-Sprüngen mit Sticky-Bereichen zu hoch ist. Kein Umbau der SVG-Bot-Animationen (kleine Flächen, laufen nur sichtbar).

**Stand danach:** Handy und Desktop per Screenshot geprüft (Hero, Vorhang, Erde, Prisma, Dashboard), keine Konsolenfehler, keine Verbreiterung, alle 8 Unterseiten ohne Fehler. Echtes iPhone nicht geprüft. Fehlerkatalog ergänzt: „Attribut-Selektor auf style“, „Animierter box-shadow/Hintergrund in Dauerschleife“.

## 2026-12-19 – Runde 27: Prisma-Fehler behoben, flüssiger

**Was:** Das Einblend-System aus Runde 26 hatte die Prisma-Karten (`.kk`) erfasst. Es überschrieb ihre 3D-Drehung mit `transform:none`, und seine Verzögerungs-Variable `--d` kollidierte mit der Abschattungs-Variable des Prismas. Ergebnis: Die Karten lagen flach übereinander, das Dreieck war kaputt. Jetzt sind `.kk` und `.kar` ausgenommen, und die Verzögerung heißt `--rd`. Nach dem Einblenden entfernt main.js alle Einblend-Regeln wieder (Klasse, data-art, will-change). Damit gelten wieder die eigenen Hover-Bewegungen der Karten, und die Grafikkarten-Ebenen werden freigegeben. Gewischt wird nur noch bei h1/h2 (clip-path läuft nicht auf der Grafikkarte). Der Weichzeichner (backdrop-filter) ist aus der Navigation, aus allen Bühnen-Elementen und aus dem Menü-Hintergrund entfernt. Dauer-Animationen in Abschnitten außerhalb des Bildes werden per `data-ruhe` angehalten.

**Warum:** Nutzer meldet einen Fehler am Dreieck und wünscht „so flüssig wie noch nie“.

**Stand danach:** Build grün. Prisma-Karten haben wieder ihre Winkel 0/120/240° (gemessen), der Screenshot zeigt das Prisma mit Deckfläche. Einblendungen und Pausen ließen sich im ausgeblendeten Browser-Pane nicht live prüfen. Echtes iPhone nicht geprüft. Fehlerkatalog ergänzt: „Einblend-System erfasst 3D-Flächen“.

**Offene Punkte:** Prüfung auf dem iPhone durch den Nutzer.

## 2026-12-17 – Runde 26: Alles blendet ein, langsamer, weniger Ruckeln

**Was:** Wirklich alles in Inhalt und Fußzeile blendet jetzt beim Scrollen ein: Bausteine (Karten, Schritte, Bänder, FAQ, Kalender) als Ganzes, sonst jede Überschrift, jeder Absatz, Listenpunkt, Knopf und jedes Bild einzeln, mit sieben Arten (links, rechts, hoch, Zoom, Wischen, Kippen, Drehen) und 140 ms Staffelung. Dauer etwa 1,3–1,5 s statt 0,9 s. Gegen Ruckeln: --vorhang wird nur noch an der Bühne gesetzt (nicht an <html>), backdrop-filter im Nebel und Unschärfe-Einblendung entfernt, Erde wird nicht mehr skaliert. Wisch-Elemente lösen über ihren Elternblock aus. main und Fußzeile schneiden seitliches Überstehen ab.

**Warum:** Mark: langsamer, wirklich alles mit Effekt, vieles ruckelte.

**Stand danach:** Build grün; auf allen 9 Seiten bei 375 px keine Verbreiterung, Einblendungen vorhanden. Optischer Test diesmal nur eingeschränkt (Browser-Pane war ausgeblendet). Echtes iPhone nicht geprüft. Fehlerkatalog ergänzt: „CSS-Variable pro Bild an <html>“, „Einblendung mit clip-path startet nie“.

## 2026-12-17 – Runde 25: Vorhang-Hero und abwechslungsreiche Einblendungen

**Was:** (1) Startseite: Der Hero (Überschrift, Roboter) ist jetzt ein Vorhang mit Seitenhintergrund, der 1:1 mit dem Scrollen hochfährt. An seiner Unterkante liegt ein grauer, weichgezeichneter Nebelrand (Verlauf + backdrop-filter), darunter erscheint die Erde, die dabei von leicht verkleinert/blass auf voll wächst (CSS-Variable --vorhang aus main.js). Das alte Wegfliegen der Wörter ist aus. (2) Einblendungen: main.js gibt Köpfen, Schritten, Karten, Listenpunkten, FAQ usw. auf allen Seiten je eine eigene Art (von links, von rechts, Zoom, unscharf, Wischen, Kippen, hoch) und staffelt Geschwister um 90 ms. Bühne, Kartenspiel, Stapel, Agenten-Leisten und Dashboard sind ausgenommen.

**Warum:** Mark wollte den Aufdeck-Effekt einer Agentur-Seite (nur die Animation, nicht das Design), am liebsten so, dass die Erde daraus erscheint, und dass nicht alles gleich einblendet.

**Entscheidungen:** Nur das Prinzip nachgebaut (eigener Code, kein fremder Code/Design übernommen). Reduzierte Bewegung: alles sofort sichtbar, kein Nebel.

**Stand danach:** Build grün, 375 und 1280 angesehen, keine Seitenverbreiterung. Risiko: backdrop-filter über der WebGL-Erde kann auf älteren iPhones ruckeln, nicht auf echtem Gerät gemessen; Abhilfe wäre, den Weichzeichner zu entfernen und nur den Verlauf zu behalten.

## 2026-12-17 – Runde 24: Wende-Karten neu gestaltet

**Was:** Die Grundsatz-Karten auf datenschutz.html sind jetzt hell (weiß, feiner Rand, Schatten) mit Nummer in Lime-Pille und rundem Dreh-Symbol; die Rückseite ist dunkelblau mit Lime-Titel und weißem Text. Auf dem Handy flache Zeilen (128 px) statt großer schwarzer Blöcke; am Rechner 3×2-Raster. Nur CSS (Block „Runde 24“ am Ende von src/style.css).

**Warum:** Mark: Design der Karten (große schwarze Flächen, grelle Lime-Rückseite) gefiel nicht.

**Stand danach:** Build grün, bei 375 und 1280 angesehen, längste Rückseite passt. Nicht auf echtem iPhone geprüft.

## 2026-12-17 – Runde 23: Ablauf zuerst, Termin am Ende

**Was:** Auf ablauf.html stehen die drei Schritte wieder direkt unter dem Kopf, der Buchungsbereich kommt danach mit der schlichten Überschrift „Termin buchen“. Der Link im Kopf heißt „Direkt zum Termin ↓“. Zeitangabe auf „Termine zwischen 15 und 21 Uhr“ geändert, auch im Wissen des Chat-Assistenten (server/api/nodework-wissen.js).

**Warum:** Mark: erst der Ablauf, am Ende „Termin buchen“; er hat nur von 15 bis 21 Uhr Zeit.

**Entscheidungen:** Wochentage weggelassen, weil nur die Uhrzeit genannt wurde. Die buchbaren Zeiten im Google-Terminplan selbst muss Mark in Google Kalender umstellen, die Website zeigt nur, was dort eingestellt ist.

**Stand danach:** Build grün, bei 375 px angesehen. Nicht auf echtem iPhone geprüft.

## 2026-12-15 – Runde 22: Erde in Markenfarben

**Was:** Erde und Netz auf der Startseite (src/netz.js) einfarbig in Dunkelblau/Grau statt Orange: Netzlinien, Knoten, Stadt-Lichter, Bögen, Rand und Schein der Kugel. Schilder als dunkelblaue Pillen mit weißem Punkt statt weiß mit grünem Punkt. Schilder überdecken sich nicht mehr (Abstand nach echter Schildbreite, auch bei halb eingeblendeten).

**Warum:** Mark: die Erde sah mit dem Grün (und Orange) schlecht aus; Schilder lagen übereinander.

**Stand danach:** Build grün, bei 375 und 1280 angesehen. Nur Farben/Schilder geändert, keine Leistungsänderung. Nicht auf echtem iPhone geprüft.

## 2026-12-15 – Runde 21: Kartenspiel am Handy volle Breite

**Was:** Am Handy ist die oberste Karte so breit wie der Bildschirm (14 px Rand), Höhe passt zum Platz. Abgelegte Karten liegen nicht mehr auf einem Haufen, sondern unten nebeneinander in einer Reihe über die ganze Breite (4 Plätze, leicht gedreht), wie in der ersten Fassung.

**Warum:** Mark: Karten sollen nebeneinander liegen wie am Anfang, größer und volle Handybreite; die schmale Karte schnitt Text ab.

**Stand danach:** Build grün, bei 375 geprüft (Mitte und Ende, kein seitliches Scrollen). Nicht auf echtem iPhone geprüft.

## 2026-12-15 – Runde 20: Kartenspiel auch am Handy

**Was:** Der Handy-Stapel aus Runde 16 ist zurückgenommen. Das Zusammenspiel läuft auch unter 900 px als Kartenspiel: Die oberste Karte liegt in der Mitte, beim Scrollen fliegt sie in einem flachen Bogen auf einen Ablagestapel unten in der Mitte (verkleinert, leicht versetzt und gedreht). Die letzte Karte bleibt liegen.

**Warum:** Mark wollte am Handy ausdrücklich das Ablegen der Karten, keinen Scroll-Stapel.

**Stand danach:** Build grün, bei 375 am Anfang, in der Mitte und am Ende geprüft, kein seitliches Scrollen. Nicht auf echtem iPhone geprüft.

## 2026-12-15 – Runde 19: Texte gekürzt, Wendekarten iOS-sicher

**Was:** Fließtext auf Start, Agenten, Datenschutz, Ablauf, Leistungen, Checkliste, Pilot und CTA etwa halbiert (Bau-Agent Sonnet, 1 Start; Struktur, Klassen und Datenschutz-Kernaussagen unverändert; gestrichen u. a. Nennung des Cloud-Anbieters beim KI-Modell). Wendekarten: Seiten wieder absolut positioniert (die Grid-Variante aus Runde 17 zeigte auf dem iPhone leere schwarze Vorderseiten), Höhe per JS nach dem längeren Text, Umdrehen mit Rückfeder-Kurve, immer nur eine Karte umgedreht.

**Warum:** Mark: weniger Text; auf dem iPhone waren die Wendekarten „weg“; beim Öffnen einer zweiten soll die erste zurückfedern.

**Stand danach:** Build grün, bei 375 geprüft. Nicht gekürzt: Tooltip-Texte in data-Attributen der Startseite. Nicht auf echtem iPhone nachgeprüft.

## 2026-12-15 – Runde 18: Lesebalken und Dashboard am Handy

**Was:** Lesebalken: 4 px hoher grüner Balken ganz oben, füllt sich mit dem Scrollfortschritt (alle Seiten, main.js, nur bei Scroll per rAF). Dashboard-Grafik der Startseite am Handy (bis 820 px): volle Höhe statt abgeschnitten, Erklärung steht direkt im jeweiligen Bereich (dv.js kopiert sie aus dem Popup), Popup und Maus-Hinweis am Handy ausgeblendet, Pillen nicht mehr über dem Inhalt.

**Warum:** Marks iPhone-Test: Dashboard zeigte kaum etwas, Hinweis „Maus“ passt am Handy nicht; Wunsch nach Fortschrittsbalken.

**Stand danach:** Build grün, bei 375 geprüft (alles sichtbar, kein seitliches Scrollen). Desktop-Dashboard unverändert. Nicht auf echtem iPhone nachgeprüft.

## 2026-12-15 – Runde 17: Wendekarten und abgeschnittene Texte

**Was:** Datenschutz-Wendekarten: immer nur eine umgedreht (Antippen einer zweiten dreht die erste zurück), Kartenhöhe richtet sich nach dem längeren Text (Vorder- und Rückseite liegen per Grid in derselben Zelle statt absolut). Überall Silbentrennung und Umbruch langer Wörter, Knöpfe dürfen umbrechen. Startseite: Erklärtext der 3D-Karte am Handy nicht mehr auf 3 Zeilen gekürzt, Dashboard-Popup nicht mehr abgeschnitten.

**Warum:** Marks iPhone-Test: Text passte nicht auf Karten und Knöpfe, Wendekarten blieben alle umgedreht.

**Stand danach:** Build grün. Prüfskript (alle 9 Seiten bei 375 px in iframes) findet keine abgeschnittenen Texte mehr außer Kleinkram in der Dashboard-Attrappe und kursivem Überhang der Hero-Zeile (sichtbar ok). Nicht auf echtem iPhone nachgeprüft.

## 2026-12-15 – Runde 16: Handy-Feinschliff nach iPhone-Test

**Was:** FAQ-Antworten gleiten weich auf und zu, immer nur eine offen. Alle Links „Erstgespräch/Termin buchen“ gehen auf ablauf.html ohne Sprungmarke, der Terminblock steht dort direkt unter dem Seitenkopf. Sprungziele haben Abstand zur Kopfleiste. Datenschutz-Kartenstapel: alle Karten gleich hoch (JS), kleiner Versatz, keine durchscheinende Vorkarte mehr. Zusammenspiel-Kartenspiel nur ab 900 px; darunter derselbe saubere Stapel. Agenten am Handy: starten zugeklappt, Antippen öffnet und scrollt die Leiste an den oberen Rand, erneutes Antippen schließt; kompaktere Abstände.

**Warum:** Mark hat auf dem iPhone getestet: Karten lagen nicht sauber übereinander, Agenten-Seite am Handy unübersichtlich, Sprünge landeten an unpassenden Stellen.

**Stand danach:** Build grün. Bei 375 geprüft: Agenten öffnen und landen oben, Stapelkarten 5× gleiche Höhe, FAQ nur eine offen, Ablauf mit Termin oben. Desktop unverändert (Kartenspiel aktiv). Nicht auf echtem iPhone nachgeprüft. Fehlerkatalog ergänzt: Sticky-Kartenstapel.

## 2026-12-15 – Runde 15: Überschriften-Schrift und Handy-Feinschliff

**Was:** Überschriften (h1, h2, Karten-, Agenten- und Kartentitel, FAQ-Fragen) in Fraunces (Serifenschrift, lokal über @fontsource, opsz + kursiv), Fließtext bleibt Red Hat Display. Zweite Hero-Zeile kursiv. Zu kleine Beschriftungen (10–12 px) auf mindestens 13 px, Fußzeilen-Links und kleine Textlinks mit größerer Tippfläche, Überschriftengrößen am Handy angepasst.

**Warum:** Mark fand die Schriften langweilig und wollte alles handyoptimiert.

**Stand danach:** Build grün. Prüfskript bei 375 auf Start, Agenten, Ablauf, Datenschutz: kein seitliches Scrollen. Sichtprüfung Start und Agenten (Handy) und Start und Datenschutz (Desktop). Nicht auf echtem Gerät geprüft. Vorschau-Branch aktualisiert, nicht live.

## 2026-12-14 – Runde 14 (WIP): Agenten untereinander, Zusammenspiel als Kartenspiel

**Was:** Agenten öffnen jetzt von oben nach unten (Höhe weich animiert über grid-template-rows, Absichtsverzögerung 140 ms, Sperre 720 ms während der Bewegung gegen Flackern), Schriften an die übrige Seite angeglichen. Zusammenspiel neu als 5 Spielkarten (Mantel, liest die Post, sortiert, erinnert, Team sagt Ja), die beim Scrollen nacheinander vom Stapel abgelegt werden (sticky Bühne, weich nachgeführt). Einfache Sprache.

**Stand danach:** Build grün. Agenten bei 1280 geprüft (Öffnen per Klick sauber). Kartenspiel noch NICHT im Browser geprüft (Nutzungslimit), Handy nicht geprüft. Nur lokal.

**Vorschau (2026-12-15):** Kartenspiel bei 1280 und 375 kurz geprüft (läuft). Auf Marks Wunsch als Vercel-Vorschau hochgeladen: Branch `vorschau-steuerberater` im Repo mein-dashboard (nicht gemergt, nodework-agent.com unverändert). Vorschau ist durch Vercel-Anmeldung geschützt.

**Offene Punkte / Nächste Schritte:** Feinschliff Kartenspiel; Hover-Wechsel der Agenten mit echter Maus testen.

## 2026-12-14 – Runde 13: Animationen auf Agenten, Ablauf, Datenschutz (Branch steuerberater, nur lokal)

**Was:** Agenten-Seite: die drei Agenten als bildschirmhohe Streifen; mit der Maus (110 ms Absichtsverzögerung, damit nichts flackert) wird ein Agent fast bildschirmbreit, die anderen werden dunkle Leisten mit Nummer; ein grüner Balken nur am offenen Agenten; Hinweis mit Pfeil nach unten. Tastatur, Tippen und Sprunglinks öffnen ebenfalls; auf dem Handy und ohne Maus ein Akkordeon. Zusammenspiel als Scroll-Geschichte: eine Demo-Mail (Mandant M-1042) verändert sich in vier Schritten bis zum Freigabe-Stempel. Ablauf: Linie füllt sich beim Scrollen, erreichte Schritte werden markiert. Datenschutz: Weg einer Mandanten-Mail als gestapelte, farbige Karten (sticky), Text blendet wortweise ein, verdeckte Karten treten zurück; Grundsätze als schwarze Wendekarten mit grüner Schrift (Maus dreht, Tippen schaltet um); Website-Teil auf drei kurze Bausteine plus aufklappbare technische Hinweise reduziert (keine Tabelle mehr, Fokus auf die Agenten).

**Warum:** Mark wollte mehr und sauberere Bewegung und beim Datenschutz den Fokus auf die KI-Agenten statt auf die Website.

**Entscheidungen:** Variante A (Hover-Streifen) statt Scroll-Vollbild. Hosting der Website bleibt unverändert; Vercel steht nur noch in den aufklappbaren technischen Hinweisen. Keine Dauer-Animationen: Scroll-Rechnungen nur per requestAnimationFrame und nur solange sichtbar; prefers-reduced-motion zeigt Endzustände.

**Stand danach:** Build grün; lokal geprüft bei 1280 (Wechsel zwischen den drei Agenten per Maus, Zusammenspiel-Schritte, Linie, Stapel, Wendekarten) und 375 (Akkordeon, kein seitliches Scrollen). Nicht auf echtem iPhone/iPad geprüft. Nicht veröffentlicht.

**Offene Punkte / Nächste Schritte:** Test auf echten Geräten (Safari); Livegang nur nach OK; weiter offen wie in Runde 12.

## 2026-12-14 – Runde 12: echte Unterseiten, Terminbuchung, Datenschutz, Chat auf EU-Modell (Branch steuerberater, nur lokal)

**Was:** Neue Seiten `agenten.html` (drei Agenten ausführlich: was er tut, Beispiel, was bei der Kanzlei bleibt, welcher Zugriff nötig ist; Zusammenspiel; „Wer dahintersteht“ mit Mark), `datenschutz.html` (Weg einer Mandanten-Mail in fünf Schritten, Grundsätze, Tabelle der Datenflüsse der Website) und `checkliste.html` (7 Routinen zum Abhaken, Auswertung nur im Browser). `ablauf.html` mit Google-Terminbuchung (Buchungsseite in Marks Google-Kalender, 30 Min., Mo–Fr 9–17, Google Meet); der Kalender lädt erst nach Klick. Block „Pilotkanzlei gesucht“ als Partial auf Start, Agenten, Ablauf, Checkliste. Menü: Start, Agenten, Ablauf, Datenschutz, FAQ; alle CTAs führen zur Terminbuchung. `sicherheit.html` leitet auf `datenschutz.html` weiter. Website-Chat von DeepSeek/OpenRouter/AI Gateway auf Mistral (direkte API, EU) umgestellt; Chat-Wissen um Termin, Pilot, Datenweg ergänzt.

**Warum:** Mark wollte keine One-Page-Wirkung, sondern echte Seiten, eine direkte Buchung mit Einsicht im eigenen Kalender und eine ehrliche Datenschutzseite statt „Sicherheit“. Entscheidung „EU-Variante“: Agenten und Chat nur mit KI-Modellen mit Verarbeitung in der EU.

**Entscheidungen:** Über-uns nur mit Mark, mit Foto von Mark (`src/assets/mark.webp`, quadratisch, 480 px, ohne Metadaten); keine erfundenen Lebenslauf-Angaben. Aussagen zu Training/Speicherung bewusst vorsichtig formuliert („vertraglich zusichern“, „wo der Anbieter es anbietet“). Google-Kalender nicht automatisch eingebettet (keine Anfrage an Google ohne Klick). Keine Kanzleinamen aus der Akquise-Datenbank.

**Stand danach:** Build grün, lokal geprüft bei 1280 und 375 (kein seitliches Scrollen, Kalender lädt nach Klick, Checkliste wertet aus). Nicht veröffentlicht.

**Offene Punkte / Nächste Schritte:** Eigener kurzer Text von Mark für „Wer dahintersteht“ (jetzt Entwurf); `MISTRAL_API_KEY` in Vercel anlegen (Mark selbst, mit Ausgabenlimit); rechtlich geprüfte Datenschutzerklärung (die Seite ersetzt sie nicht) und AVV-Vorlage; Pilot-Konditionen festlegen; danach Livegang nur nach OK.

## 2026-12-14 – Runde 11: Ausrichtung auf Steuerkanzleien, helles Design, Sie-Form (Branch steuerberater)

**Was:** Die ganze Website richtet sich jetzt an Steuerkanzleien in Ostwestfalen-Lippe. Hero „Weniger Postfach. Mehr Zeit für Mandanten.“, 24 Kanzlei-Beispiele auf der Erde, drei Stationen (liest mit / arbeitet mit Ihren Programmen, Mantel-Satz mit DATEV, Lexware, Outlook / Kanzlei behält das letzte Wort), drei Alltagsmomente, das Prisma zeigt die drei Agenten aus dem Akquise-Plan (E-Mail und Mandanten, Belege und Dokumente, Workflow), Laufbänder mit Kanzleiprogrammen vorn, Kanzlei-Dashboard. Unterseiten (Ablauf, FAQ mit DATEV/Berufsgeheimnis/steuerliche Entscheidungen, Sicherheit, Beispiele), Menü, CTA, Chat-Wissen, Systemtext und Ersatzantworten umgestellt. Durchgehend „Sie“. Design komplett hell (Off-White, weiße Flächen, Lime nur als Fläche, Akzent-Text dunkles Oliv); Erde mit normalem statt additivem Blending, damit sie auf hellem Grund sichtbar ist.

**Warum:** Marks Plan in Obsidian (`Nodework-Agent/Akquise/Steuerkanzleien-Kaltakquise.md`): Kaltakquise bei Steuerkanzleien in OWL, Ziel Erstgespräch von 15 bis 20 Minuten. Mark wünschte das helle Design.

**Entscheidungen:** Sie-Form, komplett hell, nur Steuerkanzleien (Mark, 2026-12-14). Keine Kanzleinamen, Ansprechpartner oder Telefonnummern aus der Akquise-Datenbank auf die Seite oder ins Chat-Wissen. Keine Versprechen fertiger DATEV-/Lexware-Schnittstellen, keine Aussagen zu Berufsrecht; Chat gibt keine Steuerberatung. Design-Umbau von einem Bau-Agenten (Sonnet) in `src/style.css`/`src/netz.js`, Texte parallel in den übrigen Dateien.

**Stand danach:** Lokal auf Branch `steuerberater` committet, Build grün. Noch nicht live.

**Offene Punkte / Nächste Schritte:** Live stellen nach OK; Handy und Laptop prüfen; Chat braucht weiterhin `OPENROUTER_API_KEY` oder Karte im AI Gateway; Obsidian-Projektseite aktualisieren; Datenschutzerklärung fehlt weiterhin (für Kanzleien besonders wichtig).

## 2026-12-09 – Runde 10: Logos, Erde mit Standorten, KI-Chat (live seit PR 92/93)

**Was:** Laufbänder mit echten Logos (Simple Icons, lokal gebündelt; Marken ohne freies Logo behalten ein Buchstaben-Abzeichen, z. B. Microsoft, Slack, Salesforce). Prisma steht auf dem Handy fest mittig und dreht nur beim Scrollen. Die drei Stationskarten erklären jetzt „So funktioniert ein KI-Agent“; Karte 2 enthält den Mantel-Satz. Roboter-Sternbild entfernt, seine Stichworte plus neun weitere Einsätze sind Standorte auf der Erde (24 insgesamt). Die Erde bleibt am Ende größer, steht auf dem Handy über der Karte, Chips weichen einander aus, Antippen der Erde erklärt den nächsten Standort, mit Hinweis „Jede Lösung bauen wir individuell“. Der Chat fährt von rechts herein (max. 420 px, Handy 88 % Breite) und fragt die Serverfunktion `/api/nodework-chat` (Quelle `server/api/`, wird beim Veröffentlichen nach `mein-dashboard/api/` kopiert). Diese ruft OpenRouter mit dem Modell `deepseek/deepseek-chat` auf.

**Sicherheit/Datenschutz:** Schlüssel nur als Vercel-Umgebungsvariable `OPENROUTER_API_KEY`, nie im Code. Nur Aufrufe von nodework-agent.com, Längen- und Mengenbegrenzung, Drosselung 20 Fragen je 10 Minuten und IP, `data_collection: deny`, keine Protokollierung von Inhalten. Der Agent kennt nur `server/api/nodework-wissen.js` (öffentliche Website-Inhalte) und hat keinen Zugriff auf Obsidian; feste Regel: keine Kunden, Projekte oder Preise nennen. Ohne Schlüssel antwortet der Chat aus der lokalen Ersatzliste.

**Entscheidungen:** Schlüssel legt Mark selbst an und trägt ihn ein (Claude gibt keine Schlüssel in Formulare ein); bei OpenRouter ein Ausgabenlimit setzen.

**Stand danach:** Lokal gebaut, Handy 375 px im Browser-Pane geprüft (Erde, Karten, Chat, Prisma, Logos). Serverfunktion nur lokal geladen, nicht gegen OpenRouter getestet.

**Nachtrag:** Standard ist jetzt Vercel AI Gateway (Modell `deepseek/deepseek-v3.2`), Anmeldung über das OIDC-Token der Funktion, also ohne gespeicherten Schlüssel; OpenRouter nur, falls `OPENROUTER_API_KEY` gesetzt ist. Claude legt keine API-Schlüssel an und trägt keine ein. Live-Test: Gateway antwortet 403 `customer_verification_required`, weil im Vercel-Team (mkunau-ctrls-projects → AI Gateway) noch keine Kreditkarte hinterlegt ist. Bis dahin antwortet der Chat aus der lokalen Ersatzliste.

**Offene Punkte:** Mark hinterlegt die Karte im Vercel-Dashboard (AI Gateway), danach Chat live testen; Laptop-Ansicht der neuen Erde prüfen; Protokollzeile für Gateway-Fehler kann bleiben (enthält keine Nutzereingaben).

## 2026-12-09 – Runde 9: Roboter ins Hero-Bild, Handy-Lücke gefüllt (live seit PR 91)

**Was:** Der laufende Roboter unten am Bildschirmrand ist entfernt. Der Roboter steht jetzt als Bild im Hero unter dem Knopf „Alltagsbeispiele ansehen“, schwebt auf einem leuchtenden Ring, tippt Statusmeldungen in eine Sprechblase und hat schwebende Chips (E-Mail, Termin, Beleg). Antippen öffnet den Chat. Animiert wird nur, solange der Hero sichtbar ist. Außerdem: Stationstitel erschienen auf dem iPhone als bunter Balken, weil die background-Kurzform background-clip zurücksetzte; jetzt background-image. Der Hinweis „Tippe ein Stichwort an“ ist auf dem Handy ausgeblendet, er lag über der Stationskarte.

**Warum:** Wunsch von Mark nach Handy-Screenshots: Roboter weg, leere Fläche unten im Hero sah schlecht aus, dort soll ein Bild hin.

**Stand danach:** Lokal gebaut und auf 375 px im Browser-Pane geprüft. Nicht auf einem echten iPhone geprüft (Titel-Fix besonders).

**Offene Punkte:** Live schalten nach OK; Text für „Welcher Schritt bleibt bei dir liegen?“; Erde dauerhaft drehen; Sternbild.

## 2026-12-08 – Runde 8 (live seit PR 86)

**Was:** Prisma dreht fließend (Scroll 1:1, kein Sprung), Fortschrittskreis füllt sich mit, Kamera mittig leicht von oben mit limettenfarbener Dreieckskante, Schritt-Nummer dreht sich bei Hover einmal und wird zum Haken. Dashboard (#vorteile) ist jetzt EIN bewegtes Bild (src/dv.css, dv.js, Markup in index.html): vier Bereiche mit Dauerschleife, Ring umkreist den Bereich von beiden Seiten, Erklärung steht in fester Leiste darunter.

**Offen:** Handy-Ansicht prüfen, Erde dreht dauerhaft, Sternbild neu, Veröffentlichung nach OK.

## 2026-12-07 – Runde 7 (WIP, Limit erreicht)

**Fertig (lokal, nicht live):** scharfe CSS-Lichtstrahlen im Hero, Erde (Canvas) als Horizont ab Start sichtbar (Reveal=1, CSS-Bogen entfernt), Akzent in der Weltraum-Buehne wieder Orange/Blau (Limette nur in Buttons), vier Karten als ein Dashboard-Bild (src/assets/dashboard.svg, Ausschnitte per JS, Popup beim Daraufzeigen/Antippen).

**Offen:** Opus-Agent baut Prisma neu (src/prisma.css, Bereich #leistungen) - Stand pruefen, nicht geprueft; Erde soll sich dauernd drehen (noch nicht); Sternbild neu gestalten (noch nicht); Horizont-Look/Bogen am Start feinjustieren; Bento nicht visuell geprueft; nichts veroeffentlicht.

## 2026-12-07 – Runde 6: Weltraum-Buehne zurueck, scharf, mutige Schrift

**Was:** Hero und Erde wieder dunkel wie COSMOQ (Lichtsaeulen jetzt per CSS statt hero.webp-Rasterbild, deshalb auf grossen Bildschirmen scharf), Erde mit Originalfarben und 2000 Knoten, Limette als Akzent. Unterhalb des Heros bleibt das warme Tabela-Design. Ueberschriften deutlich groesser und fett (700).

**Offen:** Dashboard im ersten Bildschirm am Laptop (Versuch verworfen), Pixel-Schaerfe nur lokal geprueft, hero.webp wird nicht mehr genutzt.

## 2026-12-07 – Runde 3: Navigation, Button, Prisma-Dreieck, Sternbild, Chat

**Was:** Nav-Links auf ./ (auf der Domain zeigte /index.html auf das Dashboard). Navigation deutlich (dunkel, solide), Logo links, Button rechts mit heller Farbverlauf-Fläche und dunkler Schrift. Erde-Auflösung bis Pixelverhältnis 2 (vorher 1,25, wirkte auf Laptops unscharf). Prisma als sichtbares Dreieck mit Deckfläche, Hover-Erklärung auf den Karten-Stichworten. Welt: 4 weitere Stichwörter, Sternbild (Agent aus Sternen) mit 6 Stichwörtern, Hinweis "Tippe ein Stichwort an". Bot schneller, anklickbar, Chat antwortet aus festen Website-Inhalten (keine KI im Hintergrund, kein Schlüssel nötig).

**Runde 5:** Design auf Referenz tabella-phenomenon umgestellt (Off-White, helle Flaechen, dunkle Karten, Limette #d9f43b, Red Hat Display, Kringel um Woerter). Erde: dunkle Kugel, Limetten-Punkte. Offen: Google-Indexierung (Search Console), echter KI-Chat braucht Server und Schluessel.

## 2026-12-05 – Domain, Indexierung und lokale Auffindbarkeit vorbereitet

**Was:** Der Nutzer hat `nodework-agent.com` über Vercel gekauft und als Hauptadresse freigegeben. Die Website erhält Canonical-URLs, eine lokale Beschreibung für Bad Salzuflen/Lippe und Organisationsdaten. Die `noindex`-Sperre wird aus der Website entfernt; das Dashboard bleibt separat per Vercel-Header auf `noindex`.

**Stand:** Vercel-Projekt bleibt gemeinsam, die Domain-Wurzel wird per Host-Regel auf `nodewerk/index.html` geroutet. Vercel verwaltet Domain und DNS. Google Search Console und Unternehmensprofil werden noch separat verbunden; der Nutzer bestätigt persönliche Termine vor Ort.

## 2026-12-05 – Marke Nodework Agent

**Was:** Die vom Nutzer gewünschte Marke `Nodework Agent` in Navigation, Seitentiteln, Demo und Footer eingesetzt. Schlichtes ND-Monogramm aus dem vorigen Auftrag beibehalten. Die Startseite wurde auf Slogan, klare KI-Agenten-Erklärung, drei kurze Alltagssituationen und wenige Nutzenpunkte reduziert.

**Stand:** `npm run build` erfolgreich. Der Nutzer möchte später eine Domain über Vercel kaufen; bis dahin bleibt die bestehende Adresse `portal-start.vercel.app/nodewerk/`. Die Domain-Verfügbarkeit wurde nicht bestätigt. Kolesweb bleibt Anbieter im Impressum. Die separate Datenschutzerklärung ist noch offen.
## 2026-12-05 – Nodework-Markenentwurf

**Was:** Die sichtbare Marke lokal von Nodewerk auf Nodework geändert. Header, Footer, Browser-Titel, Dashboard-Demo und Favicon tragen ein schlichtes ND-Monogramm. Kolesweb bleibt als Anbieter im Impressum stehen.

**Stand:** `npm run build` erfolgreich. Noch nicht auf die Produktionsseite übertragen: `nodework.de` ist bereits die Website eines IT-Anbieters, der unter anderem Prozessautomatisierung und Webentwicklung anbietet. Erst Marken-/Namenskonflikt klären, bevor Nodework öffentlich als Marke verwendet oder eine ähnliche Domain gekauft wird.
## 2026-12-04 – Impressum und Kontakt lokal ergänzt

**Was:** Eine eigene Impressum-Seite mit den vom Nutzer gelieferten Anbieter-, Kontakt- und Verantwortlichkeitsangaben ergänzt. Die Gesetzesverweise und der Hinweis „Websites werden von Mark Kunau im Auftrag von Kolesweb erstellt“ folgen nun dem nachgereichten Wortlaut. Der Footer verlinkt auf die Seite und die Anfrage-Schaltfläche verwendet die bereitgestellte E-Mail-Adresse. Die Datenschutzerklärung bleibt als offener Punkt gekennzeichnet.

**Warum:** Der Nutzer hat die Angaben für die Website nachgereicht.

**Entscheidungen:** Die Angaben stehen zunächst nur im lokalen Entwurf, weil sie Adresse, Telefonnummer und USt-IdNr. enthalten. Nicht veröffentlicht, bis der Nutzer die öffentliche Freigabe erteilt. Eine Datenschutzerklärung wird nicht erfunden; sie hängt von den tatsächlichen Einbindungen ab. Die Zeile zu § 18 Abs. 2 MStV wurde wie geliefert übernommen. Amtlich bezieht sich diese Vorschrift auf journalistisch-redaktionell gestaltete Angebote; vor Livegang prüfen lassen, ob sie für diese Seite passt.

**Stand danach:** Lokale Änderungen im Projektzweig `codex/nodewerk-alltagsbeispiele`; der Wortlaut wurde mit den amtlichen Gesetzesseiten abgeglichen, `npm run build` läuft durch und die Impressum-Seite wurde im lokalen Browser geprüft. Die Live-Seite wurde nicht geändert.

**Offene Punkte / Nächste Schritte:** Vor der Übernahme in das Vercel-Repo die öffentliche Veröffentlichung der Impressums- und Kontaktdaten ausdrücklich freigeben lassen. Kolesweb die § 18 Abs. 2 MStV-Zeile prüfen lassen. Datenschutzerklärung gemeinsam ergänzen, sobald die konkreten Einbindungen feststehen.

## 2026-12-04 – Nutzen im Arbeitsalltag zeigen

**Was:** Die Startseite beginnt jetzt mit der Situation „Du bist beim Kunden. Die Anfrage wartet nicht.“ Fünf Themen-Chips ersetzen die lange Liste einzelner Agenten. Direkt nach der 3D-Bühne stehen drei konkrete Alltagsszenen: Anfrage im Postfach, Anruf während eines Gesprächs sowie Beleg oder Angebotsanfrage. Das Prisma und die interaktive Demo wurden von sechs Leistungsarten auf drei Abläufe reduziert. Die Demo zeigt nachvollziehbare Prozessschritte statt erfundener Mengen- und Zeitersparnis-Kennzahlen. Navigation und Kontaktaufruf führen ebenfalls über Alltagssituationen. Die Scrollstrecke der 3D-Bühne wurde von 820 auf 520 Viewport-Höhen verkürzt.

**Warum:** Rückmeldung von Lucian: Der konkrete Nutzen war beim Besuch unklar, die Seite zeigte zu viele Leistungen und „Zeitgewinnung“ wirkte austauschbar. Gewünscht waren Beispiele, mit denen sich Menschen aus dem Arbeitsalltag wiedererkennen.

**Entscheidungen:** Die bestehende 3D-Optik bleibt erhalten. Der Einstieg benennt eine Situation und erklärt direkt, was der Agent vorbereitet und wann ein Mensch entscheidet. Die drei Beispiele sind als mögliche Abläufe gekennzeichnet, nicht als echte Kundenfälle. Die Demo enthält keine behaupteten Volumen, Erfolgsquoten oder eingesparten Stunden.

**Stand danach:** Änderungen liegen lokal auf `codex/nodewerk-alltagsbeispiele`. `npm run build` läuft durch. Die Startseite und die drei Beispielkarten wurden im Browser am Desktop und bei 390 px Breite angesehen; die Demo zeigt drei Tabs und das Prisma drei passende Navigationspunkte. Vite meldet weiterhin den großen 3D-Netz-Chunk (553 kB) als Hinweis. Die Seite wurde nicht veröffentlicht.

**Offene Punkte / Nächste Schritte:** Den gebauten Stand bei gewünschter Veröffentlichung in das Vercel-Repo `mein-dashboard-akquise-vercel/nodewerk/` übernehmen. Vor einer Veröffentlichung Platzhalter für Kontakt, Impressum und Datenschutz ersetzen.

## 2026-12-03 – Nachbesserung: Horizontbogen, Dashboard auf Startseite, Ablauf-Animation

**Was:** Hero hat einen echten Planetenbogen (CSS, .aurora::after) über der Grafik. Das Beispiel-Dashboard steht jetzt auch auf der Startseite unter den Laufbändern und hat sechs Reiter passend zu den sechs Leistungen (E-Mail, Telefon, Chat, CRM, Workflows, Beratung). Die Erklärkarte der Erde zeigt einen laufenden Mini-Ablauf Erfassen, Verstehen, Handeln. Laufband-Namen zoomen stärker (1,5). Erde: dpr-Grenze 1,25, 1300 Knoten (Handy 600) für mehr Tempo.

**Gemessen:** Im Vorschaufenster (Software-Rendering) 30 fps bei Erde, längster Frame 50 ms. Echte Geräte nicht gemessen. Handy (375 px) angesehen: kein seitliches Scrollen.

**Offen:** iPad und echtes Handy prüfen; Impressum, Datenschutzerklärung, Kontaktadresse, Serverstandorte, Lizenz der Hero-Grafik.

## 2026-12-03 – Mehrseitig, Erde interaktiv, drei Laufbänder, Dashboard

**Was:** Die Seite besteht jetzt aus sechs HTML-Seiten (Start, Leistungen, Ablauf, Sicherheit, FAQ, Kontakt). Kopf, Navigation, Fußzeile und Kontaktkasten liegen in partials/ und werden per kleinem Vite-Plugin (vite.config.js) eingesetzt. Start: Hero mit Horizont, Erde (mehr Knoten und Linien, 24 Städte, 13 anfassbare Chips mit Erklärkarte, Maus dreht und zoomt), Prisma, drei Laufbänder (src/baender.js), "Klüger als eine Vorlage" mit einem gemeinsamen Bild über vier Kästen. Leistungen: interaktives Beispiel-Dashboard (src/alltag.js, Demodaten). Ablauf: kostenloses Erst- und Zweitgespräch, danach Umsetzung. Sicherheit: DSGVO, Server in Europa. Kontaktkasten in den Hero-Farben.

**Warum:** Wunschliste des Nutzers (Sprachnachricht): Horizont sichtbar, Erde lebendiger und anfassbar, Schritte im Vordergrund, Logo-Bänder, Dashboard weiter unten, klarerer Ablauf, mehrere Seiten.

**Entscheidungen:** Bänder zeigen Namen mit Buchstaben-Badge statt echter Markenlogos (Markenrechte, Aufwand). Das Dashboard ist ein HTML-Mock, kein Bild. Die Seite "Sicherheit" heißt nicht "Datenschutz", damit sie nicht mit der rechtlichen Datenschutzerklärung verwechselt wird. Die Aussage "Server in Europa" stammt vom Nutzer und ist je Projekt und Anbieter noch zu belegen.

**Stand danach:** Nur am Desktop (1440) geprüft. Keine Messung der Bildraten, Handy und iPad nicht geprüft.

**Offen:** Impressum, Datenschutzerklärung und Kontaktadresse sind Platzhalter; Serverstandorte belegen; Handy und iPad prüfen; Lizenz der Hero-Grafik klären.

## 2026-12-03 – Hero am Laptop: füllt den Bildschirm, Horizont sichtbar

**Was:** Am Laptop war die untere Hälfte des Hero leer (feste Mindesthöhe 560 px, Grafik auf "cover"). Jetzt: ab 700 px Breite Hero = ganzer Bildschirm, Grafik an der Breite ausgerichtet (Höhe mindestens 128,5 vw) und so nach unten verschoben, dass der Horizont bei ca. 75 % der Höhe unter dem Button liegt; leicht mehr Sättigung/Helligkeit. Handy-Ansicht unverändert.

## 2026-12-03 – Hero-Hintergrund: Grafik vom Nutzer

**Was:** Nutzer lieferte eine Grafik (Lichtsäulen Orange/Blau, Erdhorizont, Sterne). Sie ersetzt die selbst gebauten CSS-Lichter: `src/assets/hero.webp` (aus PNG umgewandelt, 111 kB) als Hintergrund von `.aurora`, unten ausgeblendet. Die 3D-Erde blendet beim ersten Scrollen (0 bis 10 %) ein, während die Grafik wegscrollt, damit es keine zwei Horizonte gibt.

**Hinweis:** Die Grafik stammt vom Nutzer; Herkunft/Lizenz wurde nicht geprüft (vor einem öffentlichen Start klären).

## 2026-12-03 – Hero maßgenau nach COSMOQ-Handybild

**Was:** Abstände und Größen des Hero nach dem Referenzbild (375 px Breite) gemessen und nachgebaut: Menü ohne Kasten (wird beim Scrollen fest), graue Pille ohne Rand, Überschrift 3 Zeilen in Inter 500, Text 3 Zeilen, kleiner Button. Polarlicht als zwei senkrechte Lichtsäulen (Orange, Blau) mit hellem Horizontband auf Höhe des Buttons. Erdrand: Kamera startet nah über der Erde (Abstand 12), damit der Horizont flach wirkt; Erdrand-Glühen am Anfang schwächer.

**Entscheidung:** Texte bleiben eigene Inhalte (kürzere Überschrift, damit sie wie in der Vorlage in 3 Zeilen steht). Pixelgenau gleich ist wegen anderer Schrift/Texte nicht möglich.

## 2026-12-03 – Hero 1:1 wie COSMOQ-Bild, Dienstleistungen als scrollgesteuertes Prisma

**Was:** (1) Hero nur noch wie das COSMOQ-Handybild: Pille, Überschrift, Text, Button, Polarlicht und leuchtendes Horizontband am unteren Rand (`.horizon`); Dashboard-Fenster entfernt. Der Erdrand sitzt in der 3D-Szene unter diesem Horizont und zoomt beim Scrollen aus dem Bild heraus. (2) Dienstleistungen: statt Karussell ein drehendes Prisma aus 6 Hochformat-Flächen wie das Stil-Prisma bei visiomedia (Commit c97e7a9, `src/wuerfel.js`): Abschnitt klebt (sticky), Scrollen dreht das Prisma, Pfeile/Punkte springen, darunter Zähler, Titel, Text.

**Hinweis:** Der Vorschau-Link von visiomedia ist durch Vercel-Login geschützt; nachgebaut wurde nach dem Quelltext der Branch `variante-f-wuerfel`.

**Offene Punkte:** Mail-Entwurf braucht Kundenname und Adresse; Platzhalter in Impressum/Datenschutz/Kontakt; echtes Gerät nicht gemessen.

## 2026-12-03 – Korrektur: Dienstleistungen als 3D-Karussell statt drehendem Rahmen

**Was:** Nutzer schickte Screenshots der visiomedia-Stile-Ansicht: Hochformat-Karten im Kreis (Mitte groß, Nachbarn gekippt und dunkler), Zähler, Titel, Text, Pfeile und Punkte. Der scrollgesteuerte Rahmen wurde dadurch ersetzt: Karussell mit 6 Karten (E-Mail, Telefon, Chat, CRM, Workflow, Beratung), Wischen, Pfeile, Punkte, Tastatur. Reines CSS-3D, ohne Pin-Scroll.

**Entscheidung:** Karten zeigen gestaltete Mini-Oberflächen statt Fotos (keine erfundenen Bilder/Referenzen).

## 2026-12-03 – Erde schon im ersten Bild, Kontinent-Chips, Dienstleistungen im schräg drehenden Rahmen

**Was:** (1) Der CSS-Planet im Hero ist weg: Der obere Rand der echten 3D-Erde ragt von Anfang an unten ins Bild (Horizont wie in der Vorlage). Beim Scrollen zoomt die Kamera heraus, die Erde rutscht in die Mitte, Land-Punkte und Städte werden heller und klarer, Netzlinien und Bögen verbinden sich, am Ende steht die ganze Erde und pendelt leicht, damit alle Kontinente vorkommen. (2) Beschriftungs-Chips (E-Mail, Telefon, Kalender, CRM, Kontakte, Messenger, Rechnungen) hängen an Städten auf verschiedenen Kontinenten, werden aus 3D-Punkten projiziert und nur gezeigt, wenn die Stadt der Kamera zugewandt ist. (3) Neuer Abschnitt Dienstleistungen direkt nach der Erde: ein großer Glas-Rahmen, der beim Scrollen schräg dreht (rotateY/X/Z mit Perspektive), und sechs Folien wischen durch: E-Mail-Agenten, Telefonagenten, Chat- und Messenger-Agenten, Kontakte und CRM, Workflows und Dokumente, Beratung. Der alte Tab-Abschnitt Leistungen ist ersetzt.

**Warum:** Nutzerwunsch (Sprachnachricht): Erde direkt im ersten Bild, herauszoomen, klarer werden, Kontinente mit E-Mail/Telefon/Kontakte verknüpfen, danach Dienstleistungen "in diesem Viereck wie bei visiomedia, das durchscrollt, wischt und schräg dreht".

**Entscheidungen:**
- visiomedia nutzt schwebende, leicht gekippte Rahmen mit Perspektive. Hier als reines CSS-3D mit Scroll-Steuerung gebaut: kostet kaum Leistung, läuft auch auf dem Handy; der Rahmen bleibt kurz auf jeder Folie stehen.
- Land-Punkte haben feste Pixelgröße statt Entfernungsskalierung (sonst riesig bei der nahen Kamera am Anfang).
- Zeitplan: Land 0 bis 0.3, Städte ab 0.1, Bögen ab 0.2, Chips ab 0.34, Anker-Linien 0.5 bis 0.72. Stationstexte neu getaktet (0.12/0.38/0.66).
- Bühne bleibt 820vh, Dienstleistungs-Abschnitt 620vh.

**Stand danach:** Desktop und 375 px in der Browser-Emulation geprüft, kein seitliches Scrollen. Rückfall `.ruhig` stapelt die Folien. Echtes iPad/iPhone nicht gemessen.

**Offene Punkte:** Mail-Entwurf braucht Kundenname und Adresse; Impressum/Datenschutz/Kontaktadresse sind Platzhalter.

## 2026-12-03 – Hero 1:1 wie Vorlage, 3D neu: wachsendes Netz, Rückzug, Erde

**Was:** (1) Hero-Aufbau wie COSMOQ: Pille, große Überschrift, Text, ein Glas-Button auf dem Horizont des Planeten, darunter ragt das Dashboard-Fenster ins Bild; Polarlicht und Planet scrollen mit dem Text weg. (2) 3D komplett neu: statt Tunnelflug wächst beim Scrollen ein Netz aus ca. 780 Knoten (Desktop) in einer Kugelschale. Linien werden vom früheren zum späteren Knoten gezeichnet, die Kamera zieht dauernd zurück. Ab ca. 66 % erscheint die Erde: Land aus einem echten Land/Wasser-Raster (Punkte), Rand-Glühen in Orange/Blau wie der Planet im Hero, Bögen zwischen Städten mit wandernden Lichtern, und Linien aus dem Netz laufen auf die Erde zu. Am Ende steht Europa in der Mitte.

**Warum:** Nutzer (am Handy): „1 zu 1 wie auf der Referenzseite … die Linien verbinden sich immer weiter … permanent raus gescrollt … am Ende eine Erde in passendem Design mit den ganzen Linien.“

**Entscheidungen:**
- Erde aus echten Daten statt Zufall: Natural Earth (gemeinfrei) über npm-Paket `world-atlas` (nur Dev-Paket), `scripts/land-erzeugen.mjs` rastert zu 240x120 Bit (4,8 kB als Text in `src/land.js`). Land-Punkte an den Polen ausgedünnt (sonst Klumpen).
- Kein zweiter Button und kein Scroll-Hinweis im Hero (wie Vorlage). Hero läuft 1:1 mit dem Scrollen weg, keine Ausblendung.
- Wachstum rein im Shader (`uProg`), JS rechnet nur Kamera und wenige Lichtpunkte. Bühne 820vh.
- Mobil: weniger Knoten (420), nur halbe Land-Punkte, Pixeldichte 1,0, im Hochformat größeres Sichtfeld, damit die Erde ins Bild passt.
- Demo-Dashboard bleibt als „Beispielansicht · Demodaten“ beschriftet. Standort-Markierung bewusst auf Deutschland allgemein, nicht auf einen Ort.
- Fehlerkatalog ergänzt: Quadrat durch Standard-Punkte; transparenter Canvas mit additiven Lichtern.

**Stand danach:** Desktop und 375 px in der Browser-Emulation geprüft (Hero, Mitte des Netzes, Erde), kein seitliches Scrollen. Erde, Land und Rand sehen auch im Hochformat korrekt aus. **Nicht geprüft:** echtes iPad/iPhone, Safari, Bildraten (viele Linien und transparente Ebenen am Ende; falls es ruckelt zuerst Knotenzahl `N` und Anker-Linien senken).

**Offene Punkte:** Kunde und Mail-Adresse für den Gmail-Entwurf; Impressum/Datenschutz; Leistung auf echtem Gerät prüfen.

## 2026-12-03 – Hero mit cosmoq-Stimmung verbunden

**Was:** Der Hero übernimmt jetzt die Farbwelt der Vorlage COSMOQ: Polarlicht in Orange/Blau/Violett, schwarzer Planet mit leuchtendem Rand am unteren Rand, Sterne, Körnung, Hinweis-Pille oben, Glas-Button mit Leuchtrand. Darunter schiebt sich beim Scrollen ein Dashboard-Fenster („Beispielansicht · Demodaten“) ins Bild. Der 3D-Agenten-Netz-Tunnel liegt darüber (Canvas jetzt transparent) und läuft danach wie bisher durch die drei Stationen.

**Warum:** Nutzer (am Handy): „Verbinde mal die beiden Heros, meiner ist zu leer.“

**Entscheidungen:** Farbwelt nur per CSS (Verläufe, ein Planeten-Kreis mit Schatten), keine Bilder; Polarlicht blendet beim Scrollen aus (bis ca. 12 % Resthelligkeit), damit der Tunnel danach dunkel und ruhig bleibt. Hero-Text und Dashboard-Fenster scrollen 1:1 wie normale Seite, danach blendet alles aus (Zeit bis Station 1). Das Dashboard-Fenster ist eigene Zeichnung (HTML/CSS), klar als Beispielansicht mit Demodaten beschriftet; Zahlen sind keine echten Ergebnisse. Pille ohne Preis-/Frist-Versprechen. Nichts von cosmoq kopiert (kein Bild, kein Text).

**Stand danach:** Desktop und 375 px in der Browser-Emulation geprüft (kein seitliches Scrollen, Konsole leer). Nicht auf echtem Gerät gemessen: Blur-Ebenen und transparenter Canvas können auf älteren iPads mehr kosten; falls es ruckelt, zuerst `.beams{filter:blur}` und `mix-blend-mode` der `.grain` entfernen.
## 2026-12-03 – Veröffentlicht im Dashboard-Repo (Vercel)

**Was:** Auf Wunsch des Nutzers (am Handy, „alles in mein Dashboard-Repo, direkt ein Vercel-Link“) liegt die fertig gebaute Seite jetzt in `mkunau-ctrl/mein-dashboard` unter `nodewerk/` (Quelltext unter `nodewerk-quelle/`), PR 48, in `main` gemergt. Live: https://portal-start.vercel.app/nodewerk/ (Vercel-Projekt `portal-start`, Auto-Deploy von `main`).

**Entscheidungen:** Build mit `base: './'` (`vite.config.js`), damit die Seite im Unterordner läuft. Eigener frischer Klon statt der lokalen Dashboard-Ordner (dort liegen unfertige Änderungen). Das Dashboard-Repo ist **öffentlich**, also ist auch der Quelltext öffentlich (keine Geheimnisse darin). `X-Robots-Tag: noindex` kommt aus der `vercel.json` des Dashboards; die Seite bleibt zusätzlich `noindex` im HTML.

**Stand danach:** Link live geprüft (200, 3D läuft, Konsole leer). Updates: in diesem Projekt ändern, `npm run build`, `dist/` nach `nodewerk/` im Dashboard-Repo kopieren (Quelltext nach `nodewerk-quelle/`), per PR nach `main`.

**Offene Punkte:** Mail-Entwurf enthält jetzt den Link, Name des Kunden fehlt. Eintrag in der Webseiten-Liste des Dashboards (`js/module/webseiten/daten.js`) nicht gemacht.

## 2026-12-03 – Erste Version der Website mit 3D-Agenten-Netz

**Was:** Einseitige Website gebaut (Vite, Three.js, Lenis). Hero-Bühne mit 3D-Netz aus ca. 540 Knoten, Verbindungen und wandernden Datenpunkten; die Kamera fliegt beim Scrollen durch den Tunnel, drei Stationen (Erfassen, Verbinden, Handeln) blenden Text ein, am Ende leuchtet ein Kern auf. Darunter: Laufband mit Werkzeugen, Vorteile als Bento-Karten, Leistungen mit Tabs, Einsatzbereiche, Ablauf in 3 Schritten, Datenschutz, FAQ, Kontakt-Kasten, Footer.

**Warum:** Der Nutzer startet mit KI-Automatisierung, hat seinen ersten Kunden und braucht eine vorzeigbare Seite samt Mail. Vorbild fürs Design: Framer-Vorlage COSMOQ (nur Farben, Struktur, Stimmung, nichts kopiert); 3D-Technik vom eigenen Projekt visiomedia-website.

**Entscheidungen:**
- Marke „Nodewerk“ vom Assistenten ausgedacht (Nutzer: „denk dir was Gutes aus“); leicht austauschbar (Logo-Text im HTML, Titel, Footer).
- Hero-Variante: **Daten-Tunnel / Agenten-Netz** (Nutzerwahl) statt „Schwebende Szenen“ der visiomedia-Seite, weil es zum Thema Automatisierung passt und ohne Fotos/Videos auskommt.
- Keine Videos, keine großen Texturen: nur drei Shader-Teile (Punkte, Linien, Datenpunkte) plus einfacher Kern. Pixeldichte auf Touch 1,0, sonst höchstens 1,5; weniger Knoten auf Touch. Gründe: Lehren aus `web-tempo-und-projekte/fluessig.md`.
- Stationstexte als normales HTML (nicht als 3D-Buchstaben): zugänglich, scharf, billiger.
- Bewusst **nicht** gebaut: Preise, Kundenstimmen, Zahlen (nichts belegt, Faktenregel), eigene Unterseiten, Formular mit Backend (Kontakt per `mailto:`).
- Zeichnen nur, solange die Bühne sichtbar ist; Rückfall `.ruhig` bei reduzierter Bewegung, ohne WebGL oder bei Kontextverlust.

**Stand danach:** Läuft lokal (`npx vite --port 5174`), Build ok. Geprüft in Chromium-Emulation: Desktop und 375 px, kein seitliches Scrollen, Konsole ohne Fehler, Menü am Handy, Tabs. **Nicht geprüft:** echtes iPad/iPhone, Safari/WebKit, Bildraten-Messung, Reduced-Motion-Pfad im echten Ablauf (nur die CSS-Ruhe-Ansicht von Hand erzwungen), Tastaturbedienung der Tabs. Noch kein Remote, nichts veröffentlicht.

**Offene Punkte / Nächste Schritte:**
- Echten Namen, Leistungen und Kontakt-E-Mail vom Nutzer einsetzen; Impressum und Datenschutz ergänzen (rechtlich prüfen lassen).
- Leistung auf echtem Handy/iPad prüfen (Anleitung: Seite öffnen, Hero langsam und schnell scrollen, auf Ruckeln achten).
- Veröffentlichen nur nach Nutzer-OK (Vorschau nicht indexiert, Hosting z. B. Vercel).
- Mail an den Kunden: Entwurf in `docs/mail-entwurf.md`; Link und Name fehlen noch.
- Optional: Auto-Weiter bei Nutzungslimit wurde nicht angeboten, da kein längerer Mehrteiler.
- Agenten gestartet: 0 (alles direkt gebaut).
## 2026-12-04 – Impressum an den Seiteninhalt angepasst

**Was:** Die Anbieterangaben aus der Kolesweb-Vorlage übernommen. Die Überschrift zur inhaltlich verantwortlichen Person nennt § 18 Abs. 2 MStV nicht mehr, da diese Vorschrift journalistisch-redaktionelle Angebote betrifft und Nodewerk eine Angebotsseite für KI-Automatisierung ist. Joshua Lucien Kolesnitschenko bleibt als inhaltlich verantwortliche Person genannt.

**Freigabe:** Kontaktdaten, Anschrift und USt-IdNr. stammen aus den vom Nutzer bereitgestellten Angaben. Vor einer erneuten Veröffentlichung der Seite ist die ausdrückliche Freigabe zur öffentlichen Anzeige dieser personenbezogenen Angaben einzuholen. Die Datenschutzerklärung ist weiterhin offen, bis die eingesetzten Dienste und Funktionen endgültig feststehen.

