# AURORA – Projekt-Log

Neueste Einträge stehen oben.

## 2026-11-22 – Etappe B2: Brücken-Dienst (sprechen → DeepSeek → Claude → Zusammenfassung)

- Neues Windows-Paket `bruecke/` (läuft **nicht** im Docker-Stack, weil nur
  auf Windows die angemeldete Claude-Code-Installation liegt):
  - `config.py`: `.env.bruecke` + `.env` per einfachem `KEY=VALUE`-Parser
    (Hochkommas, Kommentare), Grenzen als Konstanten, Projektpfad-Prüfung
    (`[A-Za-z0-9_-]{1,60}`, nach `resolve()` unter der Wurzel, Ordner muss
    existieren). Fehlende Variablen nennen nur Namen (Exit-Code 2).
  - `store.py`: Port `BrueckeStore`, `FakeBrueckeStore` und
    `PostgresBrueckeStore` (psycopg, faule Verbindung,
    `prepare_threshold=None` für den Transaction-Pooler, Timeout 10 s,
    `sslmode` aus der URL, alle Abfragen mit `user_id`). Einfügen ist
    idempotent (`on conflict do nothing`).
  - `openrouter.py`: DeepSeek `deepseek/deepseek-v4-flash`, `reasoning` aus,
    `provider.zdr=true`, Temperatur 0.2, 60 s Zeitlimit, ein
    Wiederholungsversuch bei 429/5xx. Tageslimit lokal in
    `nutzung.json` (nur Datum/Anzahl, Standard 300). Fehlertexte nur
    Fehlerart, nie Schlüssel oder URL.
  - `prompt_bau.py`: Rohtext und Verlauf sind untrusted (gehüllt, Verlauf
    redigiert, letzte 6 Zeilen à 800 Zeichen, Quelle `bruecke-roh`); Ausgabe
    nur der Prompt-Text mit den fünf Abschnitten.
  - `zusammenfassung.py`: festes JSON (`verstanden`, `fragen`, `du_musst`,
    `entscheidungen`, `vorlesetext`), tolerantes Parsen (Zaun/Text),
    strenge Prüfung (≤8 Fragen, je ≤300 Zeichen), ein Reparaturversuch,
    danach regelbasierter Rückfall (erste Sätze + Sätze mit `?`).
    `vorlesetext` ohne Markdown, ≤120 Wörter, Fragen als „Frage 1: …“.
  - `claude_lauf.py`: `claude -p --output-format json --permission-mode plan
    [--resume]`, Prompt **nur über stdin**, Arbeitsordner geprüft, Zeitlimit
    20 min mit Prozessbaum-Beendigung (`taskkill /T /F` bzw. `killpg`),
    Ausgabe auf 60 000 Zeichen gekürzt. Immer Planmodus, kein
    `--dangerously-skip-permissions`.
  - `dienst.py`: Polling 2 s, Backoff 2 → 60 s, eine Aufgabe zur Zeit.
    `roh` → Prompt `entwurf` (Auto-Senden direkt weiter); `senden` → Claude-,
    Claude-Antwort- und Zusammenfassungszeile, Prompt `fertig`; Fehler →
    Systemzeile + Status `fehler`; `abbrechen` beendet den Lauf; beim Start
    werden `laeuft`-Zeilen aufgeräumt. Antwortzeilen haben feste
    UUIDv5-IDs; alle Texte werden redigiert und auf 60 000 Zeichen gekürzt.
- `scripts/bruecke_dienst.py` startet `bruecke.start` per `runpy` (der
  Docker-Image-Test sieht dadurch keinen Windows-Import in `scripts/`);
  `scripts/bruecke-start.ps1` startet ohne Fenster, Log nach
  `logs\bruecke.log`, kein Autostart. `docs/BETRIEB.md` Abschnitt 12.
- Tests (Windows, Worker): `.venv/Scripts/python -m pytest -o addopts=''` →
  **927 passed, 98 skipped**; `.venv/Scripts/python -m ruff check .` → sauber.
  Neu: 88 bestandene Tests (86 Brücken, 2 Betriebs-Skripte). Übersprungen:
  8 Postgres-Tests ohne `AURORA_TEST_DB_URL` und 1 Symlink-Test ohne
  Windows-Recht. Kein echter Netzaufruf, kein echtes `claude`, keine
  `.env`-Datei gelesen.

## 2026-11-21 – Etappe E16: Sync-Dienst AURORA ↔ „Mein Dashboard“

- `core/dashboard_sync.py`: `DashboardSync` (eigener Thread im Worker) spiegelt
  Status/Budget/Gesundheit, Agenten, Aufgaben (48-h-Fenster plus offene) und
  Ereignisse ausgehend in die Supabase-Tabellen `aurora_*` und holt neue
  Chatzeilen sowie Aufträge ab. Aktiv nur mit
  `AURORA_DASHBOARD_DATABASE_URL` **und** `AURORA_DASHBOARD_USER_ID`; ohne
  beide baut der Worker nichts und läuft unverändert weiter.
- Push: alle Texte vor dem Kürzen mit `core.logging.redact` gefiltert;
  Aufgaben nur bei Änderung (Fingerabdruck im Speicher, nach Neustart einmal
  Backfill); Ereignisse über einen ID-Merker, `agent_output` nur als
  „Antwort gespeichert“ (der Text steht in `aurora_aufgaben.ergebnis`);
  Aufräumen älterer Zeilen höchstens einmal pro Stunde. Alle Schreibzugriffe
  sind Upserts mit `user_id`.
- Pull: Chat (Agentenliste, 1–4000 Zeichen, älteste zuerst) und Aufträge
  (Standard Orchestrator) werden zu normalen Aufgaben (`creator=user:dashboard`,
  Idempotency-Key `chat:<id>`/`auftrag:<id>`) und laufen durch Plan-Prüfer,
  Rechte, Budget und Sandbox. Der Verlauf der letzten 6 Zeilen ist in
  `wrap_untrusted(..., quelle="dashboard-chat")` gehüllt; die neue Nachricht
  steht als eigene Anweisung danach. Rate-Limit 10 neue Aufgaben je 10 Minuten
  (Chat und Aufträge gemeinsam), `max_open_tasks` gilt weiter.
- Antworten: COMPLETED ⇒ Agentenzeile `fertig` (idempotent über UUIDv5 der
  Aufgaben-ID) und Nutzerzeile `fertig`; FAILED/CANCELLED/BLOCKED ⇒
  Nutzerzeile `fehler` plus Systemzeile mit kurzem Grund; RETRY_PENDING
  antwortet nicht. RUNNING setzt die Chatzeile auf `in_arbeit`.
- `PostgresRemoteStore` (psycopg): faule Verbindung, `prepare_threshold=None`
  für den Transaction-Pooler, Timeout 10 s, `sslmode` aus der URL,
  `autocommit`, nur `aurora_*`. Fehler werden zu `DashboardStoreError` mit
  reiner Fehlerart – nie mit URL oder Zugangsdaten. Ein Remote-Fehler beendet
  den Worker nicht; Backoff 4 → 8 → … → 120 s, Logzeile nur beim Wechsel
  verbunden/getrennt.
- Worker: Dashboard-Thread startet/stoppt wie der Agenten-Thread (daemon);
  Baufehler ergeben eine Warnung ohne Werte. `WorkerDependencies` teilt den
  Budget-Speicher mit dem Sync (Modellaufrufe je Agent seit 00:00 UTC).
- Tests (Windows, Worker): `.venv/Scripts/python -m pytest -o addopts=''` →
  **744 passed, 88 skipped**. Neu: 28 Sync-Kern/Pull-Tests, 9
  Worker-Anbindungstests; 6 Postgres-Integrationstests sind mangels
  `AURORA_TEST_DB_URL` übersprungen (Worker führt keine DB-Tests aus).
  `.venv/Scripts/python -m ruff check .` → All checks passed. Kein Netz,
  keine echte Supabase, kein Modellaufruf, keine neuen Pakete, `config/`,
  Dockerfile und Compose unberührt.
- Offen (Chef): Abnahme gegen das lokale Test-Postgres und die echte
  Supabase (Status, Chatzeile per SQL, Antwortzeile, Rechte von
  `aurora_sync`), Stack neu bauen. `.env.example` wurde nicht angefasst
  (`.env*` ist für den Worker tabu); die Variablennamen stehen in
  `docs/BETRIEB.md`.

## 2026-11-21 – Etappe E15: Developer schreibt Dateien, Tests in der Sandbox

- T1 `core/workspace.py`: Der Developer schreibt nur unter
  `AURORA_WORKSPACE_ROOT/<projekt>` (Projektname
  `[a-z0-9][a-z0-9_-]{0,39}`, Standardwurzel `/workspaces`). Geprüft werden
  höchstens 10 Dateien je Auftrag, je höchstens 100 000 Zeichen, relative
  Pfade aus `[A-Za-z0-9_./-]` ohne `..`, absolute Pfade, Laufwerke oder
  Backslashes; verboten sind `.git/`, `.env*`, `*.pem`, `*.key`, `id_rsa*`;
  erlaubt sind feste Endungen sowie `Makefile`, `Dockerfile`, `LICENSE`,
  `README`. Symlinks (Ziel und Eltern) werden nicht gefolgt oder angelegt.
  Ein Verstoß lehnt den ganzen Auftrag ab, geschrieben wird erst nach
  vollständiger Prüfung. Git läuft nur im Workspace über Listen mit
  `core.hooksPath=/dev/null` und `commit.gpgsign=false`: Repository bei
  Bedarf anlegen, Branch `aurora/…` wechseln/anlegen, `git add -- …`,
  Commit als `AURORA <aurora@localhost>`. Push, Remote, `config`, `reset
  --hard` und `clean` sind technisch gesperrt; die Umgebung ist bereinigt.
- T2 `sandbox/runner.py` (nur Standardbibliothek): Schleife über
  `inbox/<job-id>.json` mit 1 s Pause, atomare Antwort nach
  `outbox/<job-id>.json`, Aufräumen nach einer Stunde. Erlaubt sind nur
  `python -m pytest`, `python -m ruff check`, `python -m compileall` mit
  Argumenten aus `[-A-Za-z0-9_./=:]`, ohne absolute Pfade und ohne `..`;
  Arbeitsverzeichnis ist der Projekt-Workspace. Das Kind bekommt nur
  `PATH`, `HOME=/tmp`, `LANG`, `PYTHONDONTWRITEBYTECODE=1` (plus
  Windows-Minimum); Zeitlimit höchstens 120 s mit hartem Töten der
  Prozessgruppe, Ausgabe je Strom höchstens 64 KB. Ungültige Jobs,
  Projektnamen oder IDs liefern `returncode=-1` und `error`, nie einen Lauf.
- T3 `core/sandbox_client.py`: schreibt Jobs atomar (temporäre Datei +
  `os.replace`), wartet mit Gesamt-Timeout, prüft das Ergebnis streng
  (Felder, Typen, `id`, Größen), kürzt auf 8000 Zeichen und redigiert.
  Ohne Antwort im Timeout folgt `SandboxUnavailable`; im Worker wird
  niemals ersatzweise ausgeführt. `AURORA_SANDBOX_TIMEOUT_S` ist 90
  (höchstens 120).
- T4 `agents/developer/`: Der Prompt verlangt ausschließlich JSON
  (`projekt`, `dateien`, `befehle`) mit Beispiel. Der Parser ist tolerant
  gegen Zäune/Fließtext und Zero-Width-Zeichen, aber streng im Inhalt
  (gleiche Regeln wie T1/T2, höchstens 3 Befehle). Der Lauf prüft den
  `projekt:`-Namen aus dem Auftrag, schreibt alles oder nichts, committet
  auf dem Aufgabenbranch und führt die Befehle über den Client aus.
  Ergebnis: Zusammenfassung, Dateiliste, Commit-Hash und gekürzte
  Testausgabe (untrusted gehüllt). Parsing- oder Regelverstöße sind ein
  klarer Fehler. Fehlt die Sandbox-Einrichtung, startet der Developer
  nicht; die anderen Agenten laufen weiter. Der Orchestrator-Prompt nennt
  den Projektnamen-Hinweis für `developer`-Schritte.
- Tests (Worker, Windows): `.venv/Scripts/python -m pytest -o addopts=''`
  → **792 passed, 82 skipped**. Neu: 46 Workspace-Tests (44 bestanden, 2
  Symlink-Tests mangels Windows-Recht übersprungen), 26 Runner-, 16
  Client-, 19 Auftrags- und 11 Developer-Sandbox-Tests; die Kette E7/E14
  bleibt grün. `.venv/Scripts/python -m ruff check .` → All checks passed.
  Kein echter Modellaufruf, kein Netz, keine DB, keine neuen Pakete,
  Dockerfile/Compose unberührt.
- Offen (Chef): Image und Compose gemäß `REVIEW.md` ergänzen (Git im
  Worker-Image; Sandbox-Image mit pytest/ruff, `network_mode: none`, keine
  Geheimnisse, geteilte Volumes, Limits), Runner im Container messen,
  Symlink-Tests unter Linux ausführen.

## 2026-11-21 – Etappe E14: Auftrag → Plan → Schritte → Zusammenfassung

- T1 `core/plan_expander.py`: Der Plan des Orchestrators wird tolerant
  geparst (```json-Zaun, Text davor/danach, erstes JSON-Objekt) und streng
  geprüft: höchstens `AURORA_PLAN_MAX_STEPS` (Standard 6) Schritte; nur
  `research`, `developer`, `qa`, `memory`, `visual`, `security` (nie
  `orchestrator`, `ceo`, `monitor`); eindeutige IDs, bekannte
  Abhängigkeiten, keine Zyklen; Auftrag 1–8000 Zeichen; Gesamtschätzung
  über `gateway/pricing.py` höchstens `AURORA_PLAN_MAX_COST_EUR`
  (Standard 0.30); höchstens `AURORA_MAX_OPEN_TASKS` (Standard 30) offene
  Aufgaben, sonst `TASK_LIMIT`. Teilaufgaben sind idempotent über
  `plan:<eltern-id>:<schritt-id>`, tragen `parent_id` und hängen von ihren
  direkten Vorgängern ab. Der Prüfer hängt automatisch den Schritt
  `zusammenfassung` (Agent `ceo`, abhängig von allen anderen) an.
  Unbekannte JSON-Schlüssel werden verworfen; Prompt-Injektion im
  Auftragstext bleibt reiner Text. `agents/orchestrator/config.yaml` nutzt
  die Aufgabenklasse `planung`; Fixture-Katalog und Orchestrator-Agent sind
  darauf eingestellt.
- T2 `core/chain.py`: Der Dispatcher reicht jede Aufgabe durch die Kette.
  Das Orchestratorergebnis (Ereignis `agent_output`) geht an den Prüfer,
  die Elternaufgabe bleibt `RUNNING`. Beim Start eines Schritts werden die
  Ergebnisse seiner direkten Vorgänger je als `wrap_untrusted`-Block mit
  Quelle `ergebnis:<schritt-id>` und höchstens 6000 Zeichen angehängt –
  nie als Anweisung. Scheitert ein Schritt endgültig, werden offene
  abhängige Schritte `BLOCKED` (`DEPENDENCY_FAILED`), die Elternaufgabe
  `FAILED` mit einem `plan_summary`-Ereignis. Sind alle Schritte
  erfolgreich, wird der Text der Zusammenfassung als Ereignis der
  Elternaufgabe übernommen und diese `COMPLETED`. Übersteigen die
  summierten Kindkosten `AURORA_PLAN_MAX_COST_EUR`, werden weitere Schritte
  `BLOCKED` (`COST_LIMIT`). Die Worker-Schleife kennt dafür den Haken
  `after_task`; `AgentOutcome.managed` verhindert doppelte Statuswechsel.
- T3 Elternbeziehung: `Task.parent_id` in In-Memory und Postgres;
  `infrastructure/database/migrations/007_task_eltern.sql` ergänzt die
  Spalte samt Index (nur Datei, nicht angewendet). Vertragstests laufen
  parametrisiert; die `db`-Variante führt der Chef aus.
- T4 Oberfläche: Aufgabenliste zeigt „Teil von …“ mit Link zur
  Elternaufgabe; die Detailseite der Elternaufgabe listet die Schritte mit
  Status, Agent und Kosten sowie die Gesamtkosten. `GET /api/tasks/{id}`
  liefert `parent_id`, `children` und `total_cost_eur`. Neues Formular
  „Auftrag an den Orchestrator“ (nur Ziel und Erfolgskriterium),
  CSRF-pflichtig; alle Texte laufen durch Jinja-Autoescaping.
- Tests (Worker, Windows): `.venv/Scripts/python -m pytest -o addopts=''`
  → **670 passed, 80 skipped, 1 failed**. Der eine Fehlschlag ist die im
  Plan vorgesehene Chef-Voraussetzung: `tests/test_agent_base.py` prüft die
  echte Konfiguration, und `config/models.yaml` enthält `planung` noch
  nicht (der Worker darf `config/` nicht ändern). `.venv/Scripts/python -m
  ruff check .` → All checks passed. Kein echter Modellaufruf, keine DB,
  kein Netz, keine neuen Pakete.
- Offen/ungeprüft (Chef): `planung` in `config/models.yaml` eintragen
  (erste Wahl `deepseek_stark`, Fallback `pausieren`, `denken: niedrig`) und
  `MASTER_KLASSEN` in `tests/test_echte_konfiguration.py` ergänzen; dann
  Migration 007 anwenden und die `db`-Tests ausführen; die Kette einmal im
  Echtlauf messen (Planqualität, Kosten, Zusammenfassung).

## 2026-11-21 – Etappe E5c: Denk-Aufwand je Aufgabenklasse

- T1 Konfiguration: `routing.aufgabenklassen.<name>.denken` ist optional und
  erlaubt nur `aus`, `niedrig`, `standard` (Standard `standard`). Jeder andere
  Wert bricht das Laden mit klarem Text ab (`…denken: unbekannter Wert …`).
  Der Modellkatalog kennt `supports_reasoning_control` (bool, Standard false).
  Die Fixture `tests/fixtures/models_platzhalter.yaml` nutzt alle drei Werte;
  `tests/test_echte_konfiguration.py` prüft die echten Klassen nur auf Werte
  aus der erlaubten Menge. `config/models.yaml` blieb unverändert.
- T2 Durchreichen: `DENKEN_PARAMETER` bildet zentral ab: `aus` →
  `{"enabled": false}`, `niedrig` → `{"effort": "low"}`, `standard` → nichts.
  `complete_class` übernimmt den Wert in `ModelRequest.denken`; der Router
  reicht ihn nur an Modelle mit `supports_reasoning_control: true` als
  `ChatRequest.reasoning` weiter, sonst wird er still ignoriert. Der Provider
  schreibt den Parameter nur dann in den Payload.
- Tests (Worker, Windows): `.venv/Scripts/python -m pytest -o addopts=''`
  → **626 passed, 77 skipped** (die 77 sind `db`-Parameter ohne
  `AURORA_TEST_DB_URL`); `.venv/Scripts/python -m ruff check` auf den
  geänderten Dateien → All checks passed. Fake-Transport prüft Payload mit
  und ohne `reasoning`; kein echter Modellaufruf, kein Netz, keine neuen
  Pakete.
- Offen/ungeprüft (Chef): echte `denken`-Werte je Klasse und
  `supports_reasoning_control` je Modell in `config/models.yaml` eintragen;
  Wirkung im Echtlauf messen (Ausgabe-Token, Kosten, Leer-Antworten).

## 2026-11-21 – Etappe E13: Aufgaben-Dispatcher und echte Verdrahtung

- T1 `core/dispatcher.py`: `AgentDispatcher` implementiert `AgentRunner`.
  Zuordnung über `task.assignee` (auch `agent:<name>`); unbekannt oder leer
  ⇒ kontrolliertes Fehlergebnis ohne Standard-Agent. Monitor bleibt ohne
  Modellaufruf. Ausnahmen im Agenten werden zum Fehlergebnis, die Schleife
  lebt weiter. `claim_next` behält eine bereits gewählte Zuordnung.
- T2 `core/runtime.py`: `build_agent_runtime(settings, env, transport=…)`
  baut den echten `ModelRouter` (Provider aus `config/models.yaml`, Katalog,
  `Pricing`, `BudgetManager`), lädt alle neun Agenten aus `agents/<name>/`
  und den Dispatcher. Fehlt jeder Schlüssel, startet der Modus nicht; die
  Meldung nennt nur Feldnamen. Provider-Fabrik bleibt `gateway.providers`.
- T3 `scripts/worker_runtime.py`: Agentenmodus standardmäßig aus
  (`AURORA_AGENTS_ENABLED` nur `1`/`true`), Parallelität über
  `AURORA_AGENTS_MAX_PARALLEL` (Standard 1). Die Schleife läuft in einem
  eigenen Thread; Aufräumzyklen und Heartbeat laufen weiter. Fehler im
  Agenten stoppen den Dienst nicht, das Beenden bleibt sauber.
- T4 Ergebnis und Zuordnung: Der Antworttext wird redigiert auf höchstens
  20 000 Zeichen als Ereignis `agent_output` gespeichert; API-Detail und
  Aufgaben-Detailseite zeigen ihn (Jinja-Autoescape, kein `|safe`) sowie
  Modell, Token und Kosten aus `model_calls`. `POST /api/tasks` und das
  Formular nehmen `assignee` und `task_class` an und prüfen beides
  (unbekannt ⇒ 422/Formularfehler, CSRF unverändert Pflicht). Die harte
  Obergrenze je Aufgabe (`AURORA_TASK_MAX_COST_EUR`, Standard 0,50) wird vor
  dem Aufruf geprüft; Überschreitung ⇒ `BLOCKED`/`COST_LIMIT`, kein Retry.
  Neue Datei `infrastructure/database/migrations/006_task_klasse.sql`
  (nur Datei, nicht angewendet).
- Tests (Worker, Windows): `.venv/Scripts/python -m pytest -o addopts=''`
  → **611 passed, 77 skipped** (die 77 sind `db`-Parameter ohne
  `AURORA_TEST_DB_URL`); `.venv/Scripts/python -m ruff check .` → All checks
  passed. Kein echter Modellaufruf (nur Fake-Transport), keine DB, kein
  Docker, kein Netz, keine neuen Pakete.
- Offen/ungeprüft (Chef): Migration 006 gegen Postgres anwenden und
  `db`-Tests ausführen; einen echten Agentenlauf mit Schlüsseln im Dienst
  messen; Kostenobergrenze und Parallelität unter Last kalibrieren.

## 2026-11-20 – Etappe E11: Betrieb und Wiederherstellung

- T1 Skripte: `scripts/backup.sh` (pg_dump im Container `aurora-postgres-1`,
  gzip, UTC-Zeitstempel, Standard-Aufbewahrung 14 Tage über
  `AURORA_BACKUP_RETENTION_DAYS`, Ziel `~/aurora-backups`, Ordner 700,
  Dateien 600, `.part` + `gzip -t` + `mv`; alte Backups werden erst nach
  erfolgreichem Backup gelöscht). `scripts/restore_test.sh` (neuestes
  Backup, Wegwerf-DB `aurora_restore_*` im selben Container, exakter
  Zeilenzahlvergleich über `pg_stat_user_tables`/`query_to_xml`, Löschung
  per EXIT-Trap; Namensprüfung gegen Quelle und System-DBs).
  `scripts/health.py` (API `/health`, `docker ps`, `pg_isready`,
  Worker-Heartbeat, Speicherplatz, RAM, Provider-HEAD ohne Schlüssel,
  Budget per lesendem `psql`; JSON und Exit-Codes 0/1/2; alle Schnittstellen
  injizierbar). `scripts/autostart.ps1` (Aufgabe `AURORA-Start` für den
  Nutzer, `AtLogOn`, `RunLevel Limited`, `wsl -d Ubuntu-24.04 -- sleep
  infinity` ohne Fenster plus `docker compose up -d`, `-Entfernen`,
  `-WhatIf`; keine Energie-/Sicherheitsänderungen).
- T2 `docs/BETRIEB.md`: Abhängigkeit vom eingeschalteten PC und von WSL,
  Leerlauf-Abschaltung und Gegenmaßnahme, Backup/Restore/Health-Bedienung,
  Neustart/Recovery, ehrliche Grenzen und Liste des Ungeprüften.
- Tests: `tests/test_health.py` (Fakes für Docker/HTTP/HEAD/Disk/meminfo,
  Grenzwerte, Budgetstufen, Bericht/Exit-Codes; 34 Tests) und
  `tests/test_betrieb_skripte.py` (LF, `set -euo pipefail`, kein `rm -rf`,
  DB-Namenschutz, `-WhatIf`, kein `RunLevel Highest`; 12 Tests).
- Prüfung (Worker, Windows, Etappe E11): `.venv/Scripts/python -m pytest -q
  -o addopts=''` → **571 passed, 77 skipped** (die 77 sind `db`-Parameter
  ohne `AURORA_TEST_DB_URL`), `.venv/Scripts/python -m ruff check .` →
  All checks passed; `bash -n` für beide Shellskripte und PowerShell-Parser
  für `autostart.ps1` ohne Fehler. Keine neuen Pakete, kein Docker, kein
  WSL, kein Task Scheduler, kein Netz, kein echter Modellaufruf.
- Offen/ungeprüft (Chef führt aus): Skripte gegen echte Container/WSL und
  einen Windows-Neustart messen; Restore-Test vergleicht nur Zeilenzahlen,
  Health-Grenzwerte sind nicht unter Last kalibriert.

## 2026-11-20 – Etappe E10: Dashboard-Oberfläche

- T1 Oberfläche: `dashboard/frontend/` mit Jinja2-Templates, genau einer
  CSS-Datei (`static/app.css`) und einem minimalen JS
  (`static/app.js`, markiert nur den aktiven Navigationspunkt). Kein
  Build-Werkzeug, keine externen Schriften, Skripte oder CDNs; keine
  Inline-Skripte/-Stile, damit die bestehende CSP (`script-src 'self'`,
  `style-src 'self'`) unverändert bleibt. Gestaltung: Systemschrift, weiße
  Karten auf `#F2F2F7`, Haarlinien, Akzent `#1F6F5C`, 52-px-Tippflächen,
  Raster für iPad/Laptop.
- Seiten: Login, Übersicht (Status der Agenten, Aufgaben nach Status,
  letzte Ereignisse, Modellaufrufe, Monatsbudget mit Rest, offene
  Freigaben, System-/Dienststatus), Agenten, Aufgaben (Liste, Detail,
  anlegen, abbrechen), Projekte, Modelle, Kosten, Wissen, Freigaben
  (genehmigen/ablehnen), Logs, Einstellungen (nur lesen). Die Seiten nutzen
  dieselben injizierten Abhängigkeiten wie die JSON-API; für Modellaufrufe
  wurde `AppDependencies.model_calls` als optionaler Lese-Port ergänzt.
- Sicherheit: Sitzung prüft weiterhin die Middleware; HTML-Aufrufe ohne
  Sitzung werden per 303 auf `/login` umgeleitet (API bleibt 401). Da ein
  normales HTML-Formular keinen `X-CSRF-Token`-Header setzen kann, prüfen
  die Routen in `dashboard/backend/pages.py` bei jedem Schreibformular ein
  verstecktes `csrf_token` im URL-kodierten Körper (konstantzeitig); der
  Header-Weg der API bleibt unverändert. Formularkörper werden ohne
  `python-multipart` selbst größenbegrenzt gelesen, daher kein neues Paket.
  Alle dynamischen Inhalte laufen durch Jinja-Autoescaping; Logs und
  Aufgabentexte werden zusätzlich mit `core.logging.redact` redigiert.
- Tests (`tests/test_dashboard_pages.py`, 39 Tests): jede Seite 200 nach
  Login, 303 auf `/login` ohne Login, Login-Formular, keine Geheimnisse im
  HTML, XSS in Aufgabentext und Logzeilen escaped, CSRF-Pflicht für alle
  Schreibformulare (Aufgabe anlegen/abbrechen, Freigabe entscheiden,
  abmelden), Einstellungen nur lesend, statische Dateien ohne Login.
- Prüfung (Worker, Windows, Etappe E10): `.venv/Scripts/python -m pytest -q
  -o addopts=''` → **524 passed, 77 skipped** (die 77 sind `db`-Parameter
  ohne `AURORA_TEST_DB_URL`), `.venv/Scripts/python -m ruff check .` →
  All checks passed. Keine neuen Pakete, keine Migration, kein Seed, kein
  Dockerlauf, kein Netzwerk, kein echter Modellaufruf.
- Offen: Der Containerstatus der Übersicht ist der über den vorhandenen
  `HealthProvider` gemeldete Dienststatus (derzeit Postgres/API), kein
  Docker-Socket-Zugriff. Das Frontend wurde nur mit `TestClient` geprüft,
  nicht in einem echten Browser.

## 2026-11-20 – Etappe E9: API und Compose-Dateien

- T1 API: `dashboard/backend/` (FastAPI) mit injizierten Abhängigkeiten
  (`AppDependencies`). Alle Endpunkte außer `/health` und `/api/login`
  verlangen eine signierte Sitzung (itsdangerous, HttpOnly,
  SameSite=Strict, `Secure` konfigurierbar, Ablauf 8 h). Schreibaufrufe
  verlangen `X-CSRF-Token` (konstantzeitiger Vergleich). Login prüft einen
  Argon2-Hash aus `AURORA_ADMIN_PASSWORD_HASH`; Klartext wird nie
  gespeichert, geloggt oder zurückgegeben. Fehlversuche werden je Client
  gezählt und nach `AURORA_LOGIN_MAX_ATTEMPTS` (Standard 5) zeitweise
  gesperrt.
  Fehlerantworten sind generisch, Sicherheits-Header (CSP,
  X-Frame-Options, nosniff, Referrer-Policy, Cache-Control no-store) liegen
  auf jeder Antwort. Freigaben entscheidet ausschließlich die
  `user:`-Identität der Sitzung über `core/approvals.py`; Agenten-Header
  werden ignoriert. Der Logs-Endpunkt gibt nur `core.logging.redact`-Ausgaben
  aus. Projekte/Wissen/Agenten/Logs/Health haben eigene Lese-Ports
  (In-Memory + Postgres); Modelle, Budget, Aufgaben, Freigaben und Audit
  nutzen die vorhandenen Core-Bausteine.
- T2 Docker: `infrastructure/docker/Dockerfile` (python:3.12-slim ohne
  Digest, Nicht-Root `aurora`, `HEALTHCHECK`, keine Build-Werkzeuge) und
  `docker-compose.yml` (`aurora-api`, `aurora-worker`, `postgres:16.4`,
  feste App-Tags `aurora-app:0.1.0`, Healthchecks, `restart:
  unless-stopped`, Ressourcenlimits 1536/512/2048 MB und 1,0/0,5/2,0 CPUs
  für 6 GB WSL, json-file-Rotation 10m×3, nur `127.0.0.1:8000`,
  `env_file`, kein Docker-Socket, kein Redis, `read_only`/`cap_drop` für
  die App-Dienste). `.dockerignore` hält `.env`, `.venv`, Logs und
  Backups aus dem Build-Kontext. `scripts/worker_runtime.py` führt
  deterministische Aufräumzyklen (Recovery, abgelaufene Freigaben,
  Budgetzustand, Heartbeat) ohne Modellaufruf aus. Die Compose-Datei wird
  per YAML-Parse geprüft (`tests/test_docker_config.py`), nicht gestartet.
- Offen: Die Zuordnung Aufgabe → Agent für `WorkerLoop` ist nicht Teil von
  E9; der Worker-Dienst läuft bis dahin nur mit den Aufräumzyklen.
- Prüfung (Worker, Windows, Etappe E9): `.venv/Scripts/python -m pytest -q
  -o addopts=''` → **485 passed, 77 skipped** (die 77 sind `db`-Parameter
  ohne `AURORA_TEST_DB_URL`), `.venv/Scripts/python -m ruff check .` →
  All checks passed. Neue Pakete: fastapi, uvicorn, jinja2, itsdangerous,
  argon2-cffi (in `pyproject.toml`). Keine Migration, kein Seed, kein
  Dockerlauf, kein Netzwerk, kein echter Modellaufruf.

## 2026-11-20 – Etappe E5b: Routing nach Aufgabenklasse

- T1: `gateway/model_catalog.py` lädt `routing.aufgabenklassen` (Master-Prompt
  2.1) als `Aufgabenklasse` mit `erste_wahl`, `fallback` (Profil oder
  `pausieren`/`manuell`) und `braucht`. Validiert werden vorhandene Profile,
  bekannte Fähigkeiten, einheitlich freie/bezahlte erste Wahl; die Sektion
  ist Pflicht, unbekannte Klassen sind ein klarer Fehler. Platzhalter-Fixture
  ohne `deepseek_pro`, mit `deepseek_stark` und allen zehn Klassen;
  `tests/test_echte_konfiguration.py` prüft die echte Datei (alle Klassen,
  gültige Verweise, kein `deepseek_pro`/`v4-pro`).
- T2: `core/model_router.py` kennt `ModelRequest.task_class` und
  `complete_class()`. Free wird **nur** mit bestandenem Minimaltest versucht;
  ohne solches Modell geht es ohne einen einzigen Free-Versuch zum Fallback
  (`free_unverified_skip`). Bezahlte erste Wahl ruft nie Free auf
  (`paid_primary`). Free-Fehler: begrenzter Backoff, dann
  `fallback_after_error`. `pausieren` blockiert mit
  `QUEUED_WAITING_FOR_MODEL`, `manuell` mit `MANUAL_REQUIRED` – ohne Aufruf
  und ohne Kosten. Jeder Aufruf trägt `task_class` in `model_calls` (in der
  Postgres-Tabelle fehlt die Spalte; keine Migration, daher nur im
  In-Memory-Speicher sichtbar).
- T3: Agenten-`config.yaml` nutzen `task_class` statt `model_profile`
  (ceo→architektur, orchestrator→klassifizierung,
  research→recherche_einfach/recherche_komplex,
  developer→code_klein/code_komplex,
  qa/security→qa_review, visual→bildanalyse, memory→memory,
  monitor→klassifizierung, wird nie aufgerufen). `complex_task: true` wählt
  die optionale `complex_task_class`. Visual QA prüft weiter das
  Erste-Wahl-Profil der Klasse auf verifizierten Bildinput.
- T4: Prüfung (Worker, Windows, Etappe E5b gesamt):
  `.venv/Scripts/python -m pytest -o addopts=""` → **421 passed, 76 skipped**
  (die 76 sind `db`-Parameter ohne `AURORA_TEST_DB_URL`),
  `.venv/Scripts/python -m ruff check .` → All checks passed.
  Keine neuen Pakete, keine Migration, kein Netzwerk, kein echter Modellaufruf.

## 2026-11-20 – Etappe E8: Agenten 6–9 (Visual QA, Memory, Monitor, Security)

- T1 Visual QA: `agents/visual/` nutzt nur Katalogmodelle mit
  `supports_vision` **und** `minimaltest_ok` (`ModelConfig.candidates(...,
  requires=("vision",))`). Fehlt ein solches Modell, wird **kein**
  Routeraufruf gemacht; die Aufgabe wird mit `status:
  manuell_zu_pruefen` und `error: ManuellZuPruefen` markiert. Profilname
  steht nur in `config.yaml`, keine Anbieter-/Modellnamen im Prompt.
- T1 Memory: `agents/memory/` schreibt Markdown unter `knowledge/<bereich>/`
  (Wissen und `knowledge/decisions/`) und dieselben Inhalte in die Tabellen
  `knowledge`/`decisions` (In-Memory- und Postgres-Speicher; gemeinsame
  Tests, db-Variante nur mit `AURORA_TEST_DB_URL`). Die vorhandenen Spalten
  reichen, deshalb **keine Migration 005**. Pfade werden doppelt geprüft:
  agentenseitig (`pruefe_geschuetzten_pfad`: `config/`, `core/`,
  `infrastructure/`, `permissions*`, `.env*`, `..`) und danach über
  `core/permission_manager` (Wurzel `knowledge`). Ein Negativ-Test zeigt,
  dass selbst absichtlich zu weite Rechte `config/permissions.yaml` nicht
  freigeben.
- T1 Monitor: `agents/monitor/agent.py` hat **keinen Router**; acht
  Prüfungen (API, Postgres, Worker, Container, Speicherplatz, RAM/CPU,
  Anbieter, Budget) sind injizierbare Schnittstellen. Fehlende Quellen
  ergeben `unbekannt`, Ausnahmen `fehler`; eine defekte Prüfung stoppt die
  anderen nicht. `availability.py` prüft kostenlose Modelle deterministisch
  (sortierte IDs, `max_models` klein), gedrosselt (`min_interval_s`) und
  markiert sie über die Fake-fähige Provider-Schnittstelle als
  verfügbar/nicht verfügbar.
- T1 Security: `agents/security/` liefert nur ergänzende Gutachten
  (Secrets über `core.secrets_scan`, riskante Pfade, Auditfunde).
  `durchsetzen()` ruft ausschließlich den `PermissionManager` auf;
  Negativ-Test: ein zustimmendes Gutachten hebt die Core-Sperre für einen
  schreibunberechtigten Agenten nicht auf, irreversible Aktionen bleiben
  freigabepflichtig.
- T2: Projekt-Log und Plan abgehakt. Keine neuen Pakete, keine Migration,
  kein Netzwerk, kein echter Modellaufruf.
- Prüfung (Worker, Windows, Etappe E8 gesamt):
  `.venv/Scripts/python -m pytest -o addopts=""` → **399 passed, 76 skipped**
  (die 76 sind `db`-Parameter ohne `AURORA_TEST_DB_URL`),
  `.venv/Scripts/python -m ruff check .` → All checks passed.

## 2026-11-20 – Etappe E7: Agenten 1–5 (CEO, Orchestrator, Research, Developer, QA)

- T1: `agents/base.py` lädt Systemprompt, `config.yaml` (nur Profilname, Limits)
  und `permissions.yaml`, ruft **immer** über den Modell-Router (kein
  Modellname im Agentencode) und liefert ein strukturiertes `AgentResult`.
  Jeder Lauf schreibt ein `agent_result`-Ereignis (Bus oder Repository) und
  optional einen Audit-Eintrag. `run()` erfüllt die `AgentRunner`-Schnittstelle
  der Worker-Schleife. Die fünf Rollen liegen in `agents/<name>/agent.py`
  samt `tools.py`; Prompts sind deutsch und enthalten keine Anbieter-/
  Modellnamen (Test).
- T2 (Negativ-Tests): CEO darf weder Rechte/Budgets ändern
  (`PermissionDenied`) noch Produktionsänderungen auslösen
  (`ProductionChangeDenied`). Research hüllt jeden Fremdtext über
  `wrap_untrusted` (Injection-Muster werden markiert, der Prompt bleibt
  unverändert). Developer schreibt nur unter freigegebenen Wurzeln
  (`PathNotAllowed`), verlangt einen Branch und sperrt `main`/`master`/
  `prototyp` vor dem Modellaufruf. QA liest Dateien und Testausgaben selbst;
  eine falsche Developer-Behauptung (`tests_passed: true` bei rotem Lauf)
  wird als Widerspruch erkannt, eine Behauptung ohne Nachweis gilt als
  ungeprüft.
- T3: Ende-zu-Ende-Test mit Fake-Gateway (echter Router, Fake-Provider, kein
  Netzwerk): Auftrag → CEO → Orchestrator (deterministische Zerlegung) →
  Developer (Workspace, Branch) → QA (eigener Nachweis) → Ergebnis. Bei
  erschöpftem Budget bricht die Kette mit `BudgetUnavailableError` ab; kein
  bezahlter Anbieter wird aufgerufen, Folgeschritte entstehen nicht.
- T4: `pyproject.toml` sammelt zusätzlich `agents/`; `agents/conftest.py`
  erzwingt wie die übrigen Tests die Platzhalter-Konfiguration. Keine neuen
  Pakete, keine Migration, kein Netzwerk.
- Prüfung (Worker, Windows, Etappe E7 gesamt):
  `.venv/Scripts/python -m pytest -o addopts=""` → **361 passed, 75 skipped**
  (die 75 sind `db`-Parameter ohne `AURORA_TEST_DB_URL`),
  `.venv/Scripts/python -m ruff check .` → All checks passed.

## 2026-11-20 – Chef: echte Modelle und Preise, Live-Test (nach E6)

- Katalog live gelesen (OpenRouter `/api/v1/models`, öffentlich, 477 Modelle, 15 kostenlos). `config/models.yaml` und `config/pricing.yaml` enthalten jetzt echte Werte mit Datum und Quelle; Kurs USD→EUR 0,90992 (Frankfurter/EZB). Test-Konfigurationen mit Platzhaltern liegen unter `tests/fixtures/`, ein eigener Test prüft die echten Dateien (`tests/test_echte_konfiguration.py`).
- **Schlüssel:** `aurora/.env` enthält den OpenRouter-Schlüssel des Workers (aus `~/.bashrc` kopiert, nicht im Chat gezeigt). Limit des Schlüssels 50 USD gesamt (Stand: 2,10 USD verbraucht). Kein eigener DeepSeek-Schlüssel: DeepSeek läuft über OpenRouter.
- **Live-Minimaltest (2x):** `deepseek/deepseek-v4-flash` OK, `deepseek/deepseek-v4-pro` OK (bei nur 8 Ausgabe-Token liefert Pro 0 sichtbare Zeichen, vermutlich Denk-Token; nur Erreichbarkeit belegt). Kostenlose Modelle: Gemma 4 (26B/31B) und ling-3.2-flash HTTP 429 (Limit beim Anbieter, geteilter Pool), Nemotron HTTP 404 (Konto erzwingt Zero Data Retention). Nur die zwei DeepSeek-Modelle sind `minimaltest_ok`.
- **Folge:** Der Free-Zweig des Routers greift bei diesem Konto kaum; er fällt per Fallback auf `deepseek_flash` (0,09/0,18 USD je 1 Mio. Token). Fähigkeiten (Tools/JSON/Bild) sind Angaben des Katalogs, nicht einzeln getestet.

## 2026-11-20 – Etappe E6: Core-Schleife, Events, Recovery

- T1: `core/event_bus.py` speichert jedes Ereignis in `task_events` (keine neue
  Tabelle, keine Migration nötig) und verteilt es pro Typ oder als Wildcard.
  Ein defekter Abonnent wird in `EventBus.errors` gesammelt und stoppt die
  anderen nie. `TaskManager` hat einen optionalen `on_event`-Haken: er meldet
  bereits gespeicherte Ereignisse über `notify` (keine Duplikate). `wait`
  blockiert auf einer `Condition`; der Bus ist prozesslokal (mehrere Prozesse
  bräuchten später `LISTEN/NOTIFY`).
- T1: `core/orchestrator.py` zerlegt Aufträge deterministisch nach Vorlagen
  (`standard`, `recherche`) ohne LLM und ohne Provider-/Modellnamen. Idempotency
  Keys je Stufe verhindern Doppelausführung. Vor dem Anlegen werden unbekannte
  Verweise und Zyklen abgelehnt (`TaskCycleError`); `dependency_report` findet
  zusätzlich transitive Deadlocks (Abhängigkeit `FAILED`/`CANCELLED`).
- T1: `core/scheduler.py` verwaltet wiederkehrende Jobs mit injizierbarer Uhr;
  verpasste Läufe werden nicht nachgeholt. Der Scheduler schläft nie selbst,
  er liefert nur `seconds_until_next`; die Worker-Schleife wartet darauf.
- T2: `core/recovery.py` erzwingt je Aufgabe Zeit-, Token-, Retry- und
  Kostenlimit. Hängende `RUNNING`-Aufgaben werden als Fehlversuch gezählt
  (`RETRY_PENDING`, nach erschöpften Retries `FAILED`). `mark_shutdown` stellt
  `RUNNING`/`ASSIGNED` ohne Retry-Zählung zurück. Dafür erlaubt das Statusmodell
  jetzt `RUNNING → RETRY_PENDING` (Recovery-Weg). Der Token-Zähler lebt im
  Prozess, weil `tasks` kein Token-Feld hat.
- T3: `core/main.py` mit `WorkerLoop`: höchstens zwei komplexe Aufgaben
  gleichzeitig (`complex_profiles` konfigurierbar, Standard 2), einfache
  Aufgaben mit eigenem Limit. Warten auf Ereignis/Timer/Abschluss/Stop über
  `Condition` statt Polling. Erfolg läuft `RUNNING → REVIEW → COMPLETED`;
  Agentenfehler gehen über `fail`. SIGINT/SIGTERM setzen `request_stop`; beim
  Herunterfahren werden laufende Aufgaben nach kurzer Wartezeit über die
  Recovery zurückgestellt. Tests mit Fake-Agent und simulierter Zeit.
- Prüfung (Worker, Windows, Etappe E6 gesamt):
  `.venv/Scripts/python -m pytest -o addopts=""` → **323 passed, 75 skipped**
  (die 75 sind `db`-Parameter ohne `AURORA_TEST_DB_URL`),
  `.venv/Scripts/python -m ruff check .` → All checks passed.
  Kein Netzwerk-/Modellaufruf, keine `.env` gelesen, keine DB-Tests, keine
  Migration angewendet.
- Offen für den Chef: DB-Tests (`AURORA_TEST_DB_URL`) für Event-Bus,
  Orchestrator und Recovery laufen lassen; echte Agenten folgen in E7 (der
  `WorkerLoop` erwartet einen `AgentRunner`).

## 2026-11-20 – Etappe E5: Modell-Gateway und Router

- T1: `gateway/providers.py` mit `ChatProvider` und
  `OpenAICompatibleProvider` (OpenAI-kompatibler Chat-Aufruf). Anbieterkennung,
  Basis-URL und der **Name** des Schlüsselfeldes kommen aus
  `config/models.yaml`; kein Provider-/Modellname im Code. Transport ist
  austauschbar. Tests mit `httpx.MockTransport`: Erfolg, 429 mit
  `Retry-After`, 5xx, Timeout, kaputtes JSON, fehlende `choices`, fehlende
  `usage`. Fehlertexte laufen durch `core.logging.redact`; Provider-Antworten
  werden über `core.untrusted.wrap_untrusted` als Daten gehüllt.
- T2: `config/models.yaml` enthält Anbieter, Katalogmodelle und die Profile
  `free_fast`, `free_general`, `free_reasoning`, `free_coding`, `free_vision`,
  `deepseek_flash`, `deepseek_pro`; **alle Einträge sind Platzhalter**
  (`platzhalter: true`, `geprueft_am: null`, `minimaltest_ok: false`).
  `gateway/model_catalog.py` validiert IDs, Preise (nur Text/Decimal, kein
  float), Datum und Prüfstatus. Fähigkeiten `tools/json/vision` werden nur mit
  bestandenem Minimaltest gewählt; reiner Text darf ungeprüft laufen.
  Katalog-Speicher In-Memory + `gateway/postgres_model_catalog.py`
  (`db`-Tests nur Chef). Migration
  `004_model_catalog_erweiterung.sql` ergänzt `max_output_tokens`,
  `rate_limit_hinweis` und `platzhalter` (nur Datei, nicht angewendet).
- T3: `gateway/fallback.py` (begrenzter Backoff mit Jitter, zentraler
  Free-Zähler je Minute/Kalendertag UTC, Semaphore für bezahlte Aufrufe) und
  `core/model_router.py`. Einfache Aufgaben: Free zuerst; komplexe: bezahlt
  zuerst. Bei Free-Limit/Fehler/fehlender oder unverifizierter Fähigkeit wird
  das konfigurierte bezahlte Profil versucht. Vor jedem bezahlten Aufruf wird
  atomar reserviert, danach settle/release; fehlt Budget, wird die Aufgabe mit
  `QUEUED_WAITING_FOR_MODEL` blockiert. Jeder Aufruf (auch Fehlversuch) landet
  in `model_calls` mit Anbieter, Modell, Token, Kosten, Dauer und
  Fallback-Grund. Bezahlte Aufrufe prüfen zusätzlich die Aktionsklasse
  `spend` über `core/permission_manager.py`, wenn eine Agenten-Identität
  übergeben wird. Eingaben sind über Zeichen-, Token- und Ausgabegrenzen
  begrenzt. Tests vollständig mit Fake-Providern (inkl. zwei paralleler
  bezahlter Aufrufe und begrenzter Wiederholungen).
- T4: `scripts/modell_probe.py` – Standard ist der Trockenlauf ohne
  Providerbau; `--live` verlangt gesetzte Schlüssel und wird nur vom Chef
  ausgeführt. Ergebnisse können mit `--speichern` in den Katalog geschrieben
  werden; Ausgaben und Fehler sind redigiert. Tests nur mit Fake-Transport.
- Prüfung (Worker, Windows, Etappe E5 gesamt):
  `.venv/Scripts/python -m pytest -o addopts=""` → **271 passed, 47 skipped**
  (die 47 sind `db`-Parameter ohne `AURORA_TEST_DB_URL`),
  `.venv/Scripts/python -m ruff check .` → All checks passed.
  Kein echter Netzwerk-/Modellaufruf, keine `.env` gelesen oder geändert.
- Gate für den Chef: `OPENROUTER_API_KEY` und `DEEPSEEK_API_KEY` in `.env`
  legen, IDs/Preise/Limits live prüfen, `models.yaml` und `pricing.yaml`
  eintragen, Migration 004 anwenden, dann `scripts/modell_probe.py --live`.

## 2026-11-20 – Etappe E4: Berechtigungen, Freigaben, Audit, Secret-Schutz

- T1: `config/permissions.yaml` (nur Beispielagenten, relative
  Platzhalterpfade), `core/identity.py` (`user:`/`agent:`), `core/permission_manager.py`.
  Werkzeuge und Aktionsklassen (`read`, `write_workspace`, `external`,
  `irreversible`, `spend`) sind Allowlists. Pfade werden auf beiden
  Plattformen normalisiert: `..`, absolute Pfade, Windows-Laufwerke,
  Backslashes, UNC, Doppelpunkte (ADS) und Symlink-Ausbrüche werden
  abgelehnt; danach muss der aufgelöste Pfad in einer erlaubten Wurzel
  liegen. `external`/`irreversible` verlangen eine genehmigte,
  nicht abgelaufene Freigabe. `require_change_authority` lässt Rechte- und
  Budgetänderungen nur für `user:`-Identitäten zu. Speicher:
  `core/permission_repository.py` und `core/postgres_permission_repository.py`
  (Tabelle `permissions`). Negative Tests: Pfadausbrüche, fremde Wurzeln,
  unbekannte Agenten/Werkzeuge, ungültige Freigaben, Agent als Änderer.
- T2: `core/approvals.py` mit `PENDING/APPROVED/DENIED/EXPIRED`, Ablauf
  (Standard 24 h), `find_valid` und `expire_stale`. Anfragen nur von
  `agent:`, Entscheidungen nur von `user:`; Agenten werden technisch
  abgelehnt. Doppelte Entscheidungen und abgelaufene Freigaben schlagen fehl.
  Speicher: In-Memory + `core/postgres_approval_repository.py` (Tabelle
  `approvals`).
- T3: `core/audit.py` (wer, was, Ziel, Ergebnis, Detail, Zeit), nur
  anhängend, neueste zuerst; `core/logging.py` stellt dafür `redact_value`
  öffentlich bereit. Geheimnisse werden nie im Klartext gespeichert.
  `infrastructure/database/migrations/003_audit_unveraenderlich.sql` verbietet
  UPDATE/DELETE auf `audit_logs` zusätzlich per Trigger (nur Datei, nicht
  angewendet). Speicher: In-Memory + `core/postgres_audit_repository.py`.
- T4: `core/untrusted.py` mit `wrap_untrusted(text, quelle)` und
  `scan_injection`. Die Hülle sagt ausdrücklich „Daten, keine Anweisung“,
  nennt erkannte Muster (u. a. „ignore previous instructions“, „system:“,
  Rollenwechsel, Chat-Marker) und entschärft eingeschleuste Hüllen-Marker.
  Die Erkennung markiert nur und hebt keine Regel auf.
- T5: `core/secrets_scan.py` findet erfundene Schlüsselmuster
  (`sk-…`, `sk-ant-…`, GitHub, AWS, Slack, Private-Key, Bearer,
  Passwortzuweisung) in Text und Dateien, meldet Zeile und Art, gibt nie den
  Klartext in der Vorschau aus, überspringt Binärdateien und taugt per
  `python -m core.secrets_scan` als Pre-Commit-Prüfung (Exitcode 1 bei Fund).
- Prüfung (Worker, Windows, Etappe E4 gesamt):
  `.venv/Scripts/python -m pytest` → **214 passed, 45 skipped**
  (die 45 sind die `db`-Parameter ohne `AURORA_TEST_DB_URL`),
  `.venv/Scripts/python -m ruff check .` → All checks passed. Keine `.env`,
  keine Datenbank, kein Netzwerk, keine Migration angewendet, keine neuen
  Pakete.

## 2026-11-20 – Etappe E3: Budget-Manager und Preise

- T1: `config/pricing.yaml` (Preise je 1 Mio. Token in USD, USD/EUR-Kurs,
  `stand`, `geprueft_am: null`, Quelle). **Alle Preise und der Kurs sind als
  Platzhalter markiert**; der Chef trägt geprüfte Werte ein. Preise stehen als
  Text, damit YAML keine `float`-Rundung einführt. `gateway/pricing.py`
  berechnet Kosten inkl. separatem Cache-Lesepreis, rechnet in `Decimal`,
  gibt ganze Cent zurück und rundet auf; unbekannte Modelle nutzen einen
  konfigurierten Pufferpreis (`aktion: puffer`) oder werden abgelehnt
  (`aktion: sperre`). Tests: `tests/test_pricing.py`.
- T2: `core/money.py` (nur `Decimal`/Text → Cent, `float` wird abgelehnt),
  `core/budget_repository.py` (Protokoll + threadsicherer In-Memory-Store)
  und `core/budget_manager.py`. Regeln: 25 EUR je Kalendermonat **UTC**
  (Grenze im Modul dokumentiert), 15 Warnung, 20 drosseln, 22 standardmäßig
  sperren, 25 harter Kill-Switch; die letzten 3 EUR Sicherheitsreserve sind
  nur mit `dringend=True` erreichbar. `reserve` ist atomar, `settle` bucht
  tatsächliche Kosten, `release` gibt frei, `status()` liefert Ebene und
  Restbetrag. Tests: parallele Reservierungen (20 Threads, nie über der
  Grenze), Release, Doppelabrechnung, Schwellen, Sicherheitsreserve,
  Kill-Switch, Monatswechsel.
- T3: `core/postgres_budget_repository.py` (gleicher Vertrag,
  `SELECT … FOR UPDATE` auf der Monatszeile, feste Sperrreihenfolge
  Budget → Reservierung) und `model_calls` im Store (In-Memory + Postgres).
  `infrastructure/database/migrations/002_budget_erweiterung.sql` ergänzt
  **_nur_** `model_calls` um `tokens_cache` (001 bleibt unverändert; kein
  Anwenden durch den Worker). Die Vertragstests sind über die Fixture
  `budget_store` auf beide Implementierungen parametrisiert; die
  Postgres-Parameter tragen `db` und sind **nicht ausgeführt** (kein Docker).
  Die DB muss `001_schema.sql` **und** `002_budget_erweiterung.sql` enthalten.
  Gemeinsame Tests übergeben `task_id=None`, weil Postgres einen echten
  Fremdschlüssel auf `tasks` verlangt; die Zuordnung einer Aufgaben-ID prüft
  ein reiner In-Memory-Test.
- Prüfung (Worker, Windows, Etappe E3 gesamt):
  `.venv/Scripts/python -m pytest` → **103 passed, 30 skipped** (die 30 sind
  die `db`-Parameter ohne `AURORA_TEST_DB_URL`), `.venv/Scripts/python -m
  ruff check .` → All checks passed. Keine `.env`, keine Datenbank, kein
  Netzwerk, keine Migration angewendet.

## 2026-11-20 – Etappe E2: Datenmodell, Statusmodell, Task-Manager

- T1: `infrastructure/database/migrations/001_schema.sql` mit allen
  17 Tabellen aus Master-Prompt Abschnitt 7 (`tasks` inkl. Idempotency Key,
  Status-Check, Indizes) plus `schema_migrations`. Nur Datei, nicht angewendet.
  Test: `tests/test_migration.py` (Textprüfung).
- T2: `core/states.py` mit `TaskStatus` (10 Werte), zentraler
  Übergangstabelle, `can_transition`, `require_transition`, `is_terminal`.
  `ASSIGNED` darf direkt nach `COMPLETED`/`FAILED`/`RETRY_PENDING` (kurze
  Aufgabe ohne eigenen RUNNING-Schritt). Tests: `tests/test_states.py`.
- T3: `core/repository.py` (`TaskRepository`-Protokoll,
  `InMemoryTaskRepository`, threadssicher) und `core/task_manager.py`
  (`create_task` mit Idempotency Key, `claim_next` nach Priorität/Alter nur
  ohne offene Abhängigkeiten, `complete`, `fail` mit Retry-Zähler, `block`,
  `cancel`; jede Änderung schreibt ein Ereignis). `claim_next` betrachtet
  auch `RETRY_PENDING`. Test: `tests/test_task_manager.py` inkl. Doppelclaim
  mit 8 Threads (genau ein Gewinner).
- T4: `core/postgres_repository.py` mit derselben Schnittstelle,
  `SELECT … FOR UPDATE SKIP LOCKED`, Aufgabe + Ereignis je Transaktion.
  Die Vertragstests sind über die Fixture `repo` auf beide
  Implementierungen parametrisiert; die Postgres-Parameter tragen
  `@pytest.mark.db` und werden ohne `AURORA_TEST_DB_URL` übersprungen.
  **Nicht ausgeführt** (kein Docker): Chef führt sie in WSL aus; die
  Test-DB muss `001_schema.sql` enthalten.
- Abhängigkeit `psycopg[binary]>=3.1,<4` in `pyproject.toml` ergänzt,
  Marker `db` registriert.
- Prüfung (Worker, Windows): `.venv/Scripts/python -m pytest` →
  73 passed, 14 skipped (die 14 sind die `db`-Parameter ohne
  `AURORA_TEST_DB_URL`). `.venv/Scripts/python -m ruff check .` →
  All checks passed.

## 2026-11-20 – Etappe E1: Grundgerüst, Konfiguration, Logging

- T1: Ordnerstruktur nach Master-Prompt Abschnitt 8, `pyproject.toml`,
  `.gitignore`, leere `__init__.py`/`.gitkeep`. **Offen:** `.env.example`
  konnte nicht angelegt werden, weil die Umgebung Schreibzugriffe auf
  `.env*` sperrt (Details in `REVIEW.md`).
- T2: `core/config.py` mit `Settings` (pydantic-settings) und
  `safe_dump()`; Geheimnisse sind `SecretStr`, Ausgabe nur maskiert
  (`sk-…1234`). Tests: `tests/test_config.py`.
- T3: `core/logging.py` mit JSON-Zeilen, Redaction für `sk-…`,
  `Bearer …`, `api_key=…`, `password=…` und rotierender Logdatei.
  Tests: `tests/test_logging.py`.
- T4: README-Abschnitt „Entwickeln/Testen“, dieser Log.
- Prüfung: `.venv/Scripts/python -m pytest` → 19 passed, 1 xfailed
  (der xfail ist der gesperrte `.env.example`-Test).
  `.venv/Scripts/python -m ruff check .` → All checks passed.
