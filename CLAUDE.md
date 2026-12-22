# Mein Dashboard

> **ZUERST LESEN (jeder neue Chat):** Kompakter Arbeitsstand liegt in der Supabase-Tabelle
> `projekt_notizen` (Projekt `vogztxoaqbnuciboughd`, per MCP `execute_sql`). Zuerst ausführen:
> `select art, titel, inhalt from projekt_notizen where art in ('regel','stand','offen') and not erledigt order by art, titel;`
> und `select titel, inhalt, erstellt_am from projekt_notizen where art='log' order by erstellt_am desc limit 10;`
> **Neue Videos prüfen (Dauerregel):** `select id, name, pfad, dauer_s, notiz from videos where angesehen_am is null;`
> Vorgehen: `regel`-Notiz „0c Neue Videos ansehen + Wissen speichern“.
> **Nach JEDER Änderung** (Code oder Daten) dort einen `log`-Eintrag anhängen, betroffene `stand`-Zeilen
> aktualisieren, `offen`-Punkte pflegen.

## Wo Wissen liegt (seit 2026-12-07)

**Notizen, Wissen, Projekt- und Kundenstände gehören in den Obsidian-Vault, nicht ins GitHub-Repo.** Das Repo ist
öffentlich und enthält nur Code, Tests, Migrationen und knappe Technik-Doku. Diese Datei bleibt bewusst kurz.

- **Vault:** `C:\Users\PC\Documents\Obsidian\Wissen` (nur auf Marks PC; stündlich gesichert ins private Repo
  `mkunau-ctrl/obsidian-wissen`). Start: `Startseite.md`, Regeln: `Regeln/`, Analyse und Ordnerplan:
  `KI-Automationen/Analyse Obsidian-Agenten-System 2026-12-03.md`.
- **Langfassung dieser Datei** (alle Module, Etappen A–S, Aufbau, Tabellen im Detail): Vault
  `Projekte/mein-dashboard.md`. Neue Details dort ergänzen, nicht hier.
- **Arbeitsstand:** `projekt_notizen` (s. o.) – auch für Cloud-Sessions, die den Vault nicht sehen.
- **Verlauf / Warum:** `docs/PROJEKT-LOG.md` (neueste oben), Specs in `docs/superpowers/specs/` und `docs/specs/`.
- **Nie ins Repo:** Kundendaten, Abschriften, Namen/Telefonnummern von Firmen, `.env`, Logs, Schlüssel. Nie
  Schlüssel/Passwörter in den Vault.
- **Vault-Ordner mit Maschinen-Abgleich, nicht umsortieren:** `Agenten/` (Abgleich mit `agent_wissen` über den
  Pfad), `Akquise/Firmen/` und `Akquise/Gespräche/` (aus Supabase erzeugt, `automatisierung/obsidian-kunden.mjs`).

## Zweck und Aufbau

Private Web-App für Mark (Handy: „Zum Home-Bildschirm“), Vanilla HTML/CSS/JS ohne Build, Daten in Supabase.
- `index.html`, `app.css` (Design-Tokens, Liquid Glass: `docs/DESIGN-SYSTEM.md`, keine Ampelfarben), `sw.js`.
- `js/app.js` (Start, Routing, untere Leiste), `js/router.js` (`#/modul/unterseite/detail`), `js/registry.js`,
  `js/auth.js` (Magic-Link + Passkey), `js/supabase.js` (öffentlicher Publishable-Key, unkritisch).
- **Module** unter `js/module/<name>/`, Muster: `index.js` (Registrierung/Ansicht), `daten.js` (einziger
  Supabase-Zugriff), `berechnung.js`/`logik.js` (reine, getestete Logik). Neues Modul: in `js/icons.js`
  (`ICONS` + `NAV_GRUPPEN`) eintragen, dann erscheint es im Profil und in der Befehlsleiste.
- **Untere Leiste:** `NAV_MODULE = ['ki','finanzen','home','akquise']` + „Profil“ rechts. Alles andere per Profil,
  Suche oder Befehlsleiste.

| Modul | Kurz |
|---|---|
| `akquise/` | Marks Hauptplatz: Anrufliste, Steckbrief, Gesprächsmodus (nimmt von allein auf, danach Recap mit Skript-Treue und automatischem Termin), Berichte. Tabellen `akquise_*`. Firmen/Texte ändern nur in `C:\Users\PC\Projekte\kaltakquise\_technik\dashboard\` + `nach_supabase.py`. |
| `home/` | Akquise-Karte, Bericht vom letzten Anruf, alle offenen To-dos, Kontostand, Wetter. |
| `finanzen/` | Konten, Ausgaben (`expenses`, `konto_id` Pflicht), Einnahmen, Schulden, Teile, Paper-Trading-Kachel. |
| `ki/` | AURORA-Spiegel (`aurora_*`), Chat und Aufträge. |
| `agenten/` | Profile `agent_profile` + Wissen `agent_wissen`, Abgleich mit Vault `Agenten/`. |
| weitere | `todos`, `flipping`, `projekte`, `rechnungen`, `handyreparatur`, `sendungen`, `berichtsheft` (Ausbildung), `ernaehrung`, `kalender`, `notizen`, `dateien`, `videos`, `webseiten`, `pc-hub`, `woche`, `suche`, `profil`, `einstellungen`. |

Eigenständig, kein Modul: `vertrag/` (Kundenseite zum Unterschreiben, ohne Login, nur über die Funktionen `vertrag_lesen`/`vertrag_unterschreiben`), `ranglisten/` (neutrale Seite, ohne Login lesbar; Rollen über `rl_rollen`, Policy
`kein_ranglisten_konto` muss bei jeder neuen Tabelle selbst angelegt werden). `zeigen/` (Vorführung ohne Login).

## AURORA

`aurora/` ist ein **Spiegel** des AURORA-Kerns (`git subtree --squash`). Gearbeitet wird in
`C:\Users\PC\Projekte\aurora`; danach hier: `git subtree pull --prefix=aurora C:/Users/PC/Projekte/aurora master --squash`.
`aurora/` hier nie direkt ändern. Vor jedem Nachziehen prüfen, dass nur Code, Tests und Doku dazukommen.

## Automatisierung (lokal, `automatisierung/`)

Postfach-Scan, Obsidian-Abgleich (`obsidian-sync.mjs`, `obsidian-kunden.mjs`), Telegram-Brücke, Gesprächs-Assistent,
Rekorder-Link. Geheimnisse nur in `automatisierung/.env` (nie committen, nie in den Chat). Windows-Aufgaben:
`aufgaben-registrieren.ps1`.

**Für andere Sessions / geplante Aufgaben:** Push-Meldungen entstehen automatisch (alle 15 Min), wenn Ergebnisse in
die Tabellen kommen: `flipping_funde` (status `neu`), `verkaufs_nachrichten`, `termine`. Wichtige Mails: Zeile in
`meldungen` mit `art='email'`, `schluessel='mail:<Message-ID>'`, kurzem `titel`/`text` (ohne sensible Details),
`url` und explizitem `user_id`.

## Starten / Testen / Deploy

- Lokal: `python -m http.server 8000` im Repo, dann `http://localhost:8000`. Oberflächen ohne Login:
  `test/akquise-harness.html`, `test/ki-harness.html`.
- Tests: `npm test` (alle grün halten). Python-Tests des Assistenten: `automatisierung/gespraechs-assistent/test_assistent.py`.
- Deploy: Merge auf `main` → Vercel-Projekt `portal-start` (`/dashboard/`) und GitHub Pages
  (`https://mkunau-ctrl.github.io/mein-dashboard/`).
- Arbeitsweise: Skill `projekt-workflow` (erst planen, dann bauen). In geteilten Ordnern in eigenem Worktree
  ab `origin/main` arbeiten, per PR mergen. Antworten und Doku auf Deutsch.

## Daten per Chat (Supabase-MCP)

- `user_id` immer explizit: `df0b24a6-6a74-4830-995c-84015161dcc3`. Alle Tabellen haben RLS `user_id = auth.uid()`.
- Kassenbon-Foto → `expenses` mit `quelle:'foto'` und `konto_id` (meist Hauptkonto aus `konten`).
- Erinnerungen: mit Datum → `termine`, ohne → `todos`. Berichtsheft: ein Eintrag pro Tag in
  `berichtsheft_eintraege` (fehlende Pflichtfelder nachfragen).
- Migrationen ohne `drop`/`revoke` schreiben (sonst hängt der Supabase-Connector an einer Rückfrage).
- Nie kaufen, überweisen oder Nachrichten an Dritte senden ohne Marks ausdrückliches OK.

## Bestellagent im Dashboard (2026-12-07, Demo-Anbindung)

Modul `js/module/bestellagent/` (`#/bestellagent`): nur Lesen. Tabelle `bestellagent_anfragen` (Migration `2026-12-07-bestellagent.sql`), Meldungen über `meldungen` (art `bestellagent`). Befüllt vom lokalen Agenten (`Projekte/motoren-bestellagent/sync_dashboard.py`, Umgebungsvariablen SUPABASE_URL/SUPABASE_SERVICE_KEY/DASHBOARD_USER_ID, `--trocken`). Keine Demo-Daten in der echten Datenbank. Tests: `test/bestellagent-berechnung.test.js`.
