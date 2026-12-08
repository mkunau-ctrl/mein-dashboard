# Übergabe: Nodework Agent-Website (für ChatGPT, Claude oder dich selbst)

Stand: 2026-12-05. Dieses Dokument reicht, um ohne Vorwissen weiterzumachen. Den Verlauf mit Begründungen findest du in `docs/PROJEKT-LOG.md`, die Dateikarte in `CLAUDE.md`.

## Was das ist
Deutsche Website für die Marke Nodework Agent. Anbieter laut Impressum ist Kolesweb. Look: schwarz, orange/blaue Lichtsäulen, Planeten-Horizont, Inter-Schrift. Mehrseitig, mit 3D-Erde (three.js), die beim Scrollen herauszoomt.

## Live
- Hauptadresse: https://nodework-agent.com/ (bei Vercel gekauft und dem Projekt zugeordnet)
- Dashboard: https://nodework-agent.com/dashboard/ (Login erforderlich, `noindex`)
- Vorschau/alte Adresse: https://portal-start.vercel.app/nodewerk/ (bleibt `noindex`)
- Gehostet über das öffentliche Repo `mkunau-ctrl/mein-dashboard` (Ordner `nodewerk/` = gebautes Ergebnis, `nodewerk-quelle/` = Quellkopie). Vercel baut bei jedem Merge auf `main` automatisch.
- `vercel.json` leitet die Homepage der gekauften Domain auf `nodewerk/index.html`; Vite baut dessen Assets unter `/nodewerk/`. Öffentliche Seiten haben Canonicals auf die sauberen Domain-Pfade. Vercel verwaltet die DNS-Zone und richtet Standard-Einträge automatisch ein.

## Starten und bauen
```
npm install
npx vite --port 5174     # Entwicklung: http://localhost:5174/
npm run build            # erzeugt dist/ (relative Pfade, base './')
```
Technik: Vite, three.js, lenis (nur Maus, nicht Touch), @fontsource-variable/inter. Dev-Abhängigkeiten world-atlas und topojson-client erzeugen `src/land.js` (Skript `scripts/land-erzeugen.mjs`).

## Aufbau
- Seiten: `index.html` (Hero, Erde, Prisma, Laufbänder, Alltagsszenen, Vorteile), `leistungen.html` (Dashboard), `ablauf.html`, `sicherheit.html`, `faq.html`, `kontakt.html`, `impressum.html`.
- Gemeinsame Teile: `partials/` (head, nav, cta, footer). Ein kleines Vite-Plugin in `vite.config.js` ersetzt `<!--@nav-->` usw. Neue Seite = Name in der Liste `seiten` in `vite.config.js` ergänzen.
- `src/main.js`: Navigation/Menü, Scroll-Ausschuss der Hero-Wörter, Vorteile-Bild, Prisma, 3D-Start, lädt `baender.js`, `alltag.js`, `bot.js`.
- `src/netz.js`: Erde mit Netz, 24 Städte, anfassbare Chips mit Erklärkarte, Maus-Drehen und Zoom.
- `src/baender.js`: drei Laufbänder (Mitte links, oben/unten rechts, Scroll beschleunigt, Maus hält Zeile an).
- `src/alltag.js`: interaktives Beispiel-Dashboard, drei Reiter (Demodaten).
- `src/bot.js`: Roboter unten, läuft und tippt.
- `src/style.css`: ein großes Stylesheet; spätere Abschnitte überschreiben frühere (Reihenfolge beachten).
- `src/assets/hero.webp`: Hintergrundgrafik vom Nutzer (Lizenz ungeklärt).

## Veröffentlichen (Ablauf, den wir benutzt haben)
1. `npm run build` im Projekt.
2. Dashboard-Repo klonen, neuen Branch von `origin/main`, Ordner `nodewerk/` durch `dist/` ersetzen, `nodewerk-quelle/` durch die Quelldateien (ohne dist und package-lock).
3. Commit, Push, Pull Request, Merge (`gh pr create`, `gh pr merge --merge`). Vercel liefert danach aus.

## Entscheidungen, die man kennen muss
- Laufbänder zeigen Namen mit Buchstaben-Badge, keine Markenlogos.
- Seite heißt "Sicherheit", nicht "Datenschutz" (die rechtliche Datenschutzerklärung ist etwas anderes).
- Beispiel-Dashboard ist ein HTML-Mock mit Demodaten, so beschriftet.
- Mobil: Hero entspricht dem COSMOQ-Handybild; Dashboard-Fenster im Hero entfällt.

## Nicht erledigt / offen
- Impressum und Kontakt-E-Mail liegen im lokalen Entwurf vor. Vor einer Veröffentlichung die ausdrückliche Freigabe für Adresse, Telefonnummer und USt-IdNr. einholen. Die Datenschutzerklärung bleibt offen, bis die tatsächlichen Einbindungen der Seite bekannt sind.
- Aussage "Server in Europa" muss pro Anbieter belegt werden.
- Lizenz der Hero-Grafik klären.
- Nur am Desktop und im Handy-Vorschaufenster geprüft; echtes iPad/iPhone und Bildraten nicht gemessen (Vorschaufenster: 30 fps bei der Erde).
- Mail-Entwurf für den ersten Kunden: `docs/mail-entwurf.md`; Name und Adresse des Kunden fehlen, der Nutzer versendet selbst.
- Wunschliste noch nicht umgesetzt: echte Logos (falls gewünscht), Horizont noch kurviger nach Geschmack.

## Hinweis für ChatGPT
Gib dem Assistenten dieses Dokument und `CLAUDE.md`, dann den Ordner `src/`. Vor Änderungen am Hero zuerst `docs/PROJEKT-LOG.md` lesen: Viele Werte (Abstände, Schriftgrößen) wurden bewusst nach dem Vorbild-Screenshot gesetzt.
