# Obsidian-System für KI-Automationen: Entwurf (2026-12-02)

Status: **Entwurf, wartet auf Marks Freigabe.** Nichts davon ist gebaut.

## Zweck
Mark baut jetzt KI-Automationen für Betriebe (Akquise per Telefon), keine Websites mehr. Der Obsidian-Vault soll sein
dauerhaftes Gedächtnis sein: Kunden, Gespräche und Automationswissen. Alles läuft von selbst, und Mark steuert vom Handy
aus per Nachricht. Erinnerungen kommen ungefragt, Freigaben bestätigt er mit einem Tipp.

## Ziele
1. Vault auf KI-Automationen umgestellt, token-sparsam (kurze Einstiegsseiten mit „Wann laden“, Details verlinkt).
2. Pro Firma eine Kundennotiz mit Steckbrief, Anrufverlauf, Problem, Termin und Erinnerungen.
3. Sync läuft automatisch (alle 15 Minuten), ohne dass Mark etwas startet.
4. Der AURORA-Kern lädt Profile und Wissen selbst (Aufgabenliste `docs/AURORA-AGENTEN-UEBERGABE.md`).
5. Nach einem Gespräch entstehen Kurzfassung, Kundennotiz und Erinnerungen automatisch.
6. Telegram-Bot: Mark fragt „was steht an“, bekommt Erinnerungen und bestätigt Freigaben per Knopf.

## Nicht-Ziele und Anti-Ziele
- Kein WhatsApp in dieser Runde (Meta-Business-Schnittstelle zu aufwendig). Der Kanal ist austauschbar gebaut.
- Der Live-Assistent wird **nicht scharf geschaltet**: Aufnahme und Mithören bei echten Anrufen bleiben aus, bis Mark
  die offenen Punkte E1/E4 aus `ANALYSE-AKQUISEBOGEN-2026-12-02.md` (Einwilligung, Recht) entschieden hat.
- Nichts löschen, keine Schlüssel im Vault oder Repo, kein Senden an Dritte ohne Freigabe.
- Kein Umbau von `kaltakquise/` (privat, nur lesen).

## Ansätze
- **A, Dashboard als Quelle (gewählt):** Supabase bleibt Wahrheit für Firmen und Anrufe. Der Vault bekommt `Kunden/` und
  `Gespräche/` einseitig aus Supabase (nur ein markierter Block wird überschrieben, Marks eigene Zeilen darunter bleiben).
  `Agenten/` gleicht weiter beidseitig ab. Vorteil: nichts doppelt gepflegt, Dashboard und Telegram sehen dasselbe.
- B, Vault als Quelle: Obsidian wäre Wahrheit, Dashboard liest daraus. Verworfen: Anruf-Ergebnisse entstehen im Dashboard,
  Konfliktrisiko steigt.
- C, nur Dateien ohne Datenbank: verworfen, Dashboard und Push brauchen Supabase ohnehin.

## Aufbau
1. **Vault umbauen:** neue Ordner `Kunden/`, `Gespräche/`, `KI-Automationen/`, `Inbox/`. `Startseite.md` als kurzer Index.
   Die 39 Kopien in `Projekte/` bleiben (nichts löschen), bekommen aber `Projekte/_Index.md` mit je einer Zeile und
   „Wann laden“; aktive Projekte (`kaltakquise`, `mein-dashboard-aurora`, `gespraechs-rekorder`) bekommen einen Steckbrief.
   Alte Web-Entwicklungs-Seiten werden als „ruhend“ markiert.
2. **Kunden-Export:** `automatisierung/obsidian-kunden.mjs` schreibt je Firma `Kunden/<Firma>.md` aus `akquise_firmen`
   und `akquise_anrufe` (Steckbrief, Verlauf, nächster Schritt) und je Gespräch `Gespräche/<Datum> <Firma>.md`.
3. **Automatik:** `automatisierung/aufgaben-registrieren.ps1` legt Windows-Aufgaben an (Sync alle 15 Minuten, Telegram-Brücke
   beim Anmelden), nur Benutzerebene.
4. **Telegram-Brücke:** `automatisierung/telegram-bruecke/` (Node, Long Polling, kein offener Port). Bot-Token in `.env`,
   nur Marks Chat-ID wird bedient, alles andere ignoriert. Befehle: `/status` (heute Termine, fällige Anrufe, offene
   To-dos), `/erinnere <Text>` (legt `termine` oder `todos` an), `/firma <Name>` (Kurzsteckbrief). Ungefragt kommen die
   bestehenden `meldungen` (Push-Quelle) auch als Telegram-Nachricht.
5. **Freigaben:** neue Tabelle `freigaben` (`agent`, `aktion`, `text`, `status` offen/ja/nein, Zeitstempel). Agenten legen
   dort Aktionen aus ihrer `freigabe_noetig`-Liste ab. Die Brücke schickt sie mit Ja/Nein-Knöpfen. Das Ergebnis steht in
   der Tabelle und im Dashboard. Ohne „Ja“ passiert nichts.
6. **Nach dem Gespräch:** der Assistent bekommt ein Ende-Hook: Kurzfassung (`claude -p`) in `akquise_anrufe`, daraus
   Notiz und Erinnerung. Nur aktiv, wenn Mark das Mithören freigibt.
7. **AURORA-Kern:** Umsetzung der Aufgaben 1–7 aus `AURORA-AGENTEN-UEBERGABE.md` in einer Session im Ordner
   `Projekte/aurora` (aus diesem Ordner nicht erreichbar, wird als eigene Session vorbereitet).

## Meine Entscheidungen (Mark kann sie ändern)
- Telegram statt WhatsApp zuerst; Brücke läuft lokal auf Marks PC, nicht in der Cloud.
- Freie Texte an den Bot werden in v1 nicht von der KI ausgewertet, nur feste Befehle (billig, vorhersagbar).
- Kunden-Export einseitig, Marks Ergänzungen unterhalb des Markierungsblocks bleiben erhalten.
- Tests: Logik in reinen Funktionen mit `node --test`, wie im übrigen Projekt.

## Offen für den Bauenden
Bot bei Telegram anlegen (nur Mark kann das, Token kommt in `.env`), Chat-ID ermitteln, Vault-Pfad aus
`Obsidian-Einrichtung.md` übernehmen.
