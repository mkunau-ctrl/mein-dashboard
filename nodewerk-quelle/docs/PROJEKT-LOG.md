# Projekt-Log: nodewerk-website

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
