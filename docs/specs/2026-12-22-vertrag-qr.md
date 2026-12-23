# Spec: Vertrag per QR-Code, live im Call bearbeiten, Kunde unterschreibt am Handy

Stand: Entwurf zur Freigabe (2026-12-22). Entscheidungen von Mark: Unterschrift mit dem Finger zeichnen, Kunde sieht Änderungen sofort, Vertragstext wird als Entwurf geschrieben.

## Ziel
Mark sitzt im Call, legt im Dashboard Preis und Parameter fest, zeigt dem Kunden einen QR-Code (oder schickt den Link per Chat/Mail). Der Kunde sieht den Vertrag auf dem Handy, Änderungen erscheinen sofort. Wenn Mark freigibt, unterschreibt der Kunde mit dem Finger. Beide bekommen das Ergebnis.

## Ablauf
1. Mark öffnet in der Firma „Vertrag“, wählt die Vorlage, füllt Felder (Preis, Laufzeit, Leistungen, Startdatum, Ansprechperson). Das Dashboard legt einen Vertrag mit zufälligem Token an (`status = entwurf`).
2. Dashboard zeigt QR-Code und Link (`…/vertrag/#<token>`). Kunde scannt, sieht den Vertrag ohne Login, Hinweis „Entwurf, noch nicht unterschreibbar“.
3. Mark ändert Felder, die Kundenseite aktualisiert sich im 2-Sekunden-Takt (Polling) und zeigt „aktualisiert“.
4. Mark gibt frei (`status = freigegeben`, Version eingefroren). Erst jetzt erscheint beim Kunden die Unterschrift: Name tippen, Häkchen „Ich habe gelesen“, mit dem Finger unterschreiben.
5. Nach dem Absenden: `status = unterschrieben`, Zeitpunkt, Name, Unterschrift als Bild und SHA-256-Prüfsumme des Vertragstexts werden gespeichert. Jede spätere Änderung ist gesperrt.
6. Mark bekommt eine Meldung im Dashboard und eine Mail (Blindkopie-Adresse); der Kunde sieht eine Bestätigungsseite mit druckbarem Vertrag (PDF über „Drucken“).

## Technik (ohne Build, Vanilla wie der Rest)
- Tabelle `vertraege`: `id`, `user_id`, `firma_id`, `token` (32 Byte zufällig, nur gehasht gespeichert), `status`, `version`, `felder` (jsonb), `text_final`, `pruefsumme`, `unterschrift_name`, `unterschrift_bild`, `unterschrieben_am`, `laeuft_ab_am` (z. B. 7 Tage). RLS `user_id = auth.uid()`.
- Der Kunde hat kein Konto. Zugriff nur über zwei Funktionen (security definer) mit Token: `vertrag_lesen(token)` und `vertrag_unterschreiben(token, version, name, bild)`. Die Tabelle selbst bleibt für anonyme Nutzer gesperrt. Unterschreiben geht nur bei `freigegeben` und passender Version, genau einmal.
- Kundenseite `vertrag/` als eigenständige Seite (wie `zeigen/`), keine Dashboard-Navigation, Handy zuerst, kein Zoom-Problem.
- QR-Code im Browser erzeugt, kleine MIT-Bibliothek lokal eingebunden, kein Aufruf an Fremddienste.
- Reine Logik (Felder zusammenführen, Text bauen, Prüfsumme, Statusübergänge) in `logik.js` mit Tests.
- Vertragstext: Vorlage mit Platzhaltern in `akquise_texte` (privat, nicht im Repo).

## Rechtliches (wichtig)
- Der Entwurf ist keine Rechtsberatung. Vor dem ersten echten Einsatz muss ihn Mark oder eine Fachperson prüfen.
- Gezeichnete Unterschrift plus Name, Zeitpunkt und Prüfsumme ist eine einfache elektronische Signatur. Für einen B2B-Dienstleistungsvertrag meist ausreichend, im Streitfall aber schwächer als eine qualifizierte Signatur.
- Der Vertrag richtet sich an Unternehmer (B2B), daher kein Widerrufsrecht. Bei Verbrauchern wäre das anders und der Ablauf müsste angepasst werden.
- Datenschutz: Unterschrift und Name sind personenbezogen. Speicherung in Supabase (EU), Hinweis auf der Kundenseite, Aufbewahrung und Löschung festlegen.

## Nicht Teil dieser Etappe
Qualifizierte Signatur über Anbieter, Zahlungsabwicklung, mehrere Unterzeichner, automatische Verlängerung.

## Offene Punkte für die Freigabe
1. Inhalte des Vertrags: Leistungsumfang, Preismodell (einmalig, monatlich oder beides), Laufzeit und Kündigung, Haftung, Datenschutz/AV-Vertrag. Ich schreibe einen Entwurf, Mark prüft.
2. Welche Felder sollen live änderbar sein, außer Preis und Laufzeit?
3. Wie lange gilt ein Link (Vorschlag: 7 Tage, nach Unterschrift nur noch lesen)?

## Nachtrag 2026-12-23: Mail mit PDF

Nach jeder Unterschrift legt `vertrag_unterschreiben` immer einen Mail-Auftrag mit `vertrag_id` an. Der Versand-Dienst
baut daraus das PDF (Vertragstext, Unterschrift, Name, Zeitpunkt, Prüfsumme; `automatisierung/vertrag-pdf.mjs`) und
schickt es an `MAIL_KOPIE_AN`. Diese Mail wird nie wegen Alters verworfen. Der Kunde bekommt nichts automatisch.
