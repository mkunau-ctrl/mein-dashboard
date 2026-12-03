# nodewerk-website

Einseitige Website für **Nodewerk** (Arbeitsname, Platzhalter): Einzelunternehmen für KI-Agenten und Automatisierung. Look wie die Framer-Vorlage „COSMOQ“ (schwarz, Stahlblau-Grau, Bento-Karten, Inter), aber mit eigenem 3D-Hero: ein Agenten-Netz-Tunnel, durch den man scrollend fliegt. Sprache der Seite: Deutsch.

## Wo weiterlesen
- `docs/PROJEKT-LOG.md` – Verlauf, Entscheidungen, offene Punkte (oberster Abschnitt = Stand)
- `docs/mail-entwurf.md` – Mail-Text an den ersten Kunden (Platzhalter für Link und Name)

## Aufbau
- index.html, leistungen.html, ablauf.html, sicherheit.html, faq.html, kontakt.html – sechs Seiten; gemeinsame Teile in partials/ (head, nav, cta, footer; per Plugin in vite.config.js eingesetzt). src/baender.js (Laufbänder), src/alltag.js (Beispiel-Dashboard), src/netz.js (Erde).
- `src/main.js` – Navigation, Tabs, Einblenden, Scroll-Steuerung der Bühne (eine `requestAnimationFrame`-Schleife für Lenis und 3D), Rückfall `.ruhig`
- `src/netz.js` – Three.js-Szene in einer Gruppe `welt`: Knoten in einer Kugelschale, Linien wachsen per Shader (`uProg` = Scroll-Fortschritt), wandernde Datenpunkte, Erde (Land-Punkte, Rand-Glühen, Bögen zwischen Städten, Linien, die auf die Erde zulaufen). Kamera: `dist` wächst mit dem Fortschritt (Rückzug)
- `src/land.js` – ERZEUGT (`node scripts/land-erzeugen.mjs`, Quelle Natural Earth über das Dev-Paket `world-atlas`): Land/Wasser-Raster der Erde
- `src/style.css` – alle Farben/Größen oben in `:root`; Bühnenhöhe `.stage{height:760vh}`
- Hero: `.hero-top` (Polarlicht `.aurora`, Text, ein Button) + `.mock` (Dashboard-Fenster, Demodaten) scrollen 1:1 weg; die echte 3D-Erde ragt von Anfang an unten ins Bild und zoomt beim Scrollen heraus. Bühne `.stage{height:820vh}`
- `#tags .tag`: Beschriftungs-Chips an Städten (`data-city` = Index in `STAEDTE`), in `netz.js` projiziert
- `#leistungen` (`.dienst`, sticky): scrollgesteuertes 3D-Prisma (6 Flächen) nach visiomedia-`wuerfel.js`, Steuerung in `main.js`
- `#tags .tag`: Beschriftungs-Chips an Städten (`data-city` = Index in `STAEDTE`), in `netz.js` projiziert
- `#leistungen` (`.dienst`, 620vh): Rahmen `#rahmen` dreht schräg, `#spur` wischt sechs Folien durch (Steuerung in `main.js`, reines CSS-3D)
- Stationstexte: `.station` im HTML, Zeitfenster per `data-from`/`data-to` (Anteil des Scroll-Fortschritts); Erde ist von Anfang an da, Details werden mit `uClar` klarer

## Befehle
- `npm install` · `npm run dev` (Vite, Port 5174 per `npx vite --port 5174`) · `npm run build` → `dist/`

## Arbeitsweise
Dieses Projekt folgt dem Skill `projekt-workflow`: erst planen, dann bauen, danach `docs/PROJEKT-LOG.md` und diese Datei aktualisieren. Antworten und Doku auf Deutsch. Datenschutz beachten. 3D-Fehler gehören in den Skill `3d-fehlerkatalog`.

## Fallstricke
- Alle Inhalte sind Entwurf: Marke „Nodewerk“, Leistungen, FAQ-Antworten, Kontaktadresse `hallo@nodewerk.example`, Impressum/Datenschutz sind Platzhalter. Keine erfundenen Kunden, Zahlen oder Preise einbauen (Faktenregel).
- `<meta name="robots" content="noindex">` bleibt, bis der Nutzer die Seite freigibt.
- 3D läuft nur mit WebGL und ohne `prefers-reduced-motion`; sonst `.ruhig` (Standbild-Ansicht). Lenis (weiches Scrollen) nur auf Maus-Geräten, Touch scrollt natürlich.
- Three.js wird dynamisch geladen (eigener Chunk ~135 kB gzip).
- Vite 8 erlaubt nur einen Dev-Server je Projekt (`command-lock`); läuft schon einer, schlägt ein zweiter fehl.
- Auf echtem iPad/Handy noch nicht gemessen (nur Browser-Emulation).
