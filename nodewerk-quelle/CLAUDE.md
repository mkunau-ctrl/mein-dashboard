# nodewerk-website

Mehrseitige Website für die Marke **Nodework Agent**. Anbieter laut Impressum ist Kolesweb; Aufträge werden im Auftrag von Kolesweb erstellt. Die Startseite beginnt mit vertrauten Situationen aus dem Arbeitstag und zeigt drei konkrete Abläufe. Look wie die Framer-Vorlage „COSMOQ“ (schwarz, Stahlblau-Grau, Bento-Karten, Inter) mit eigenem 3D-Hero und Erde. Sprache der Seite: Deutsch.

## Wo weiterlesen
- `docs/PROJEKT-LOG.md` – Verlauf, Entscheidungen, offene Punkte (oberster Abschnitt = Stand)
- `docs/mail-entwurf.md` – Mail-Text an den ersten Kunden (Platzhalter für Link und Name)

## Aufbau
- `index.html` – Startseite mit 3D-Hero, Alltagsbeispielen, drei Prozessbeispielen, Laufbändern und Vorteilen.
- `leistungen.html` – interaktive Demo der drei Alltagsbeispiele. Weitere Seiten: `agenten.html` (drei Agenten im Detail + Über Mark), `ablauf.html` (Schritte + Google-Terminbuchung, Kalender lädt erst nach Klick), `datenschutz.html` (Datenwege, EU-Modelle, Website-Datenflüsse), `checkliste.html` (7-Routinen-Check, nur im Browser), `faq.html`, `kontakt.html`, `impressum.html`; `sicherheit.html` leitet nur auf `datenschutz.html` weiter. Neue Seiten immer in `seiten` in `vite.config.js` eintragen.
- `partials/pilot.html` – Block „Pilotkanzlei gesucht“ (`<!--@pilot-->`). `src/extras.js` – Termin-Klick-Laden und Checkliste.
- `server/api/nodework-chat.js` – Website-Chat über Mistral (EU), braucht Umgebungsvariable `MISTRAL_API_KEY` in Vercel; ohne Schlüssel antwortet der Chat nur mit festen Antworten.
- `partials/` – gemeinsamer Kopf, Navigation, CTA und Footer; per Plugin in vite.config.js eingesetzt.
- `src/baender.js` (Laufbänder), `src/alltag.js` (Beispiel-Dashboard), `src/netz.js` (Erde).
- `src/main.js` – Navigation, Tabs, Einblenden, Scroll-Steuerung der Bühne (eine `requestAnimationFrame`-Schleife für Lenis und 3D), Rückfall `.ruhig`
- `src/netz.js` – Three.js-Szene in einer Gruppe `welt`: Knoten in einer Kugelschale, Linien wachsen per Shader (`uProg` = Scroll-Fortschritt), wandernde Datenpunkte, Erde (Land-Punkte, Rand-Glühen, Bögen zwischen Städten, Linien, die auf die Erde zulaufen). Kamera: `dist` wächst mit dem Fortschritt (Rückzug)
- `src/land.js` – ERZEUGT (`node scripts/land-erzeugen.mjs`, Quelle Natural Earth über das Dev-Paket `world-atlas`): Land/Wasser-Raster der Erde
- `src/style.css` – alle Farben/Größen oben in `:root`; Bühne `.stage{height:520vh}`.
- Hero: `.hero-top` (Polarlicht `.aurora`, Nutzenbotschaft, Alltagsbeispiel-CTA) + `.mock` (Dashboard-Fenster mit Demodaten) scrollen 1:1 weg; die echte 3D-Erde ragt von Anfang an unten ins Bild und zoomt beim Scrollen heraus.
- `#tags .tag`: Beschriftungs-Chips an Städten (`data-city` = Index in `STAEDTE`), in `netz.js` projiziert
- `#leistungen` (`.dienst`, sticky): scrollgesteuertes 3D-Prisma mit drei alltagsnahen Abläufen; Steuerung in `main.js`.
- `#tags .tag`: Beschriftungs-Chips an Städten (`data-city` = Index in `STAEDTE`), in `netz.js` projiziert
- Stationstexte: `.station` im HTML, Zeitfenster per `data-from`/`data-to` (Anteil des Scroll-Fortschritts); Erde ist von Anfang an da, Details werden mit `uClar` klarer

## Befehle
- `npm install` · `npm run dev` (Vite, Port 5174 per `npx vite --port 5174`) · `npm run build` → `dist/`

## Arbeitsweise
Dieses Projekt folgt dem Skill `projekt-workflow`: erst planen, dann bauen, danach `docs/PROJEKT-LOG.md` und diese Datei aktualisieren. Antworten und Doku auf Deutsch. Datenschutz beachten. 3D-Fehler gehören in den Skill `3d-fehlerkatalog`.

## Fallstricke
- Die Kontaktadresse und Anbieterangaben sind vom Nutzer für einen lokalen Website-Entwurf bereitgestellt; vor einer Veröffentlichung die Freigabe einholen. Die Datenschutzerklärung ist noch offen und wird ergänzt, wenn die Einbindungen der Seite feststehen. Keine erfundenen Kunden, Zahlen oder Preise einbauen (Faktenregel).
- Die Website ist seit Nutzerfreigabe indexierbar; das Dashboard bleibt über den Vercel-Header `X-Robots-Tag: noindex` ausgeschlossen.
- 3D läuft nur mit WebGL und ohne `prefers-reduced-motion`; sonst `.ruhig` (Standbild-Ansicht). Lenis (weiches Scrollen) nur auf Maus-Geräten, Touch scrollt natürlich.
- Three.js wird dynamisch geladen (eigener Chunk ~135 kB gzip).
- Vite 8 erlaubt nur einen Dev-Server je Projekt (`command-lock`); läuft schon einer, schlägt ein zweiter fehl.
- Auf echtem iPad/Handy noch nicht gemessen (nur Browser-Emulation).
