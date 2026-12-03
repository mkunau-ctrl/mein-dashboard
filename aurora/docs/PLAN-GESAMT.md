# AURORA – Gesamtplan (Chef)

Grundlage: `docs/AURORA_Master_Prompt_Claude.md` (Version 2.0), `docs/INITIAL_SYSTEM_AUDIT.md` (Phase 0 + 1 erledigt).
Autor: Chef (Claude). **Der Worker (DeepSeek) baut jeweils genau eine Etappe**, ich prüfe sie selbst (Tests, Ruff, Diff), erst dann beginnt die nächste. Der Worker ändert diesen Plan nur durch Abhaken.

## Globale Entscheidungen (Chef, begründet)

1. **Sprache/Stack:** Python 3.12, FastAPI, psycopg 3 (Postgres), httpx, pytest, ruff, pydantic. Code und Kommentare Deutsch/Englisch gemischt wie im Master-Prompt: Bezeichner Englisch, Kommentare und Doku Deutsch.
2. **Kein LiteLLM zunächst.** Ein eigenes dünnes Gateway (`gateway/`) mit OpenAI-kompatiblem Chat-Aufruf für OpenRouter und DeepSeek reicht und spart einen Dienst/RAM. LiteLLM bleibt austauschbar hinter derselben Schnittstelle (Master-Prompt erlaubt „oder nachweislich geeignete Alternative“).
3. **Kein Redis zunächst.** Queue, Locks und Events laufen über PostgreSQL (`FOR UPDATE SKIP LOCKED`, Advisory Locks, `LISTEN/NOTIFY` später). Redis erst bei nachgewiesenem Bedarf (Master-Prompt 2, Zeile „Aufgabenwarteschlange“).
4. **Testbarkeit ohne Docker:** Jede Kernlogik hängt an einer Schnittstelle (Repository/Port). Tests laufen gegen eine **In-Memory-Implementierung**; dieselben Tests laufen zusätzlich gegen **echtes Postgres**, wenn die Umgebungsvariable `AURORA_TEST_DB_URL` gesetzt ist (markiert `@pytest.mark.db`). Der Worker führt nur die In-Memory-Tests aus. **Die DB-Tests führt der Chef in WSL aus.**
5. **Aktiver Code liegt in `C:\Users\PC\Projekte\aurora`** (Windows, Git). Für Docker wird er nach `~/aurora` in WSL gespiegelt (Git-Klon). Abweichung vom Master-Prompt (dort `~/aurora` als Arbeitsordner) bewusst: Worker und Chef arbeiten unter Windows, Daten und Container laufen in WSL.
6. **Keine echten Schlüssel im Chat oder im Repo.** `.env` ist git-ignoriert. Live-Tests gegen OpenRouter/DeepSeek erst nach Etappe 5, wenn der Nutzer die Schlüssel in die `.env` gelegt hat (Gate).
7. **Sicherheitsgrenzen technisch im Core**, nicht nur in Prompts (Etappe 4).
8. **Budget:** 25 EUR/Monat für bezahlte API-Aufrufe, Schwellen 15/20/22/25 EUR, nur Claude-Abo für Claude (keine Anthropic-API). Preise nie fest im Code, nur in einer Konfigurationsdatei mit Datum.

## Globale harte Grenzen für den Worker (gelten in jeder Etappe)

- Branch `worker/aurora-eN-<name>` (vom Chef angelegt). Nie auf `main`/`master`. Kein Push, Merge, Deploy.
- **Kein Docker, kein `wsl`, keine Windows-Systemänderung, kein Netzwerkzugriff außer `pip install` der in der Etappe genannten Pakete** in die Projekt-venv `.venv`. Keine Modell-/API-Aufrufe.
- `.env*`, Schlüssel, Tokens nie öffnen, ausgeben oder committen. In Tests nur erfundene Werte (`sk-test-…` o. ä.).
- Bestehende Tests nicht löschen oder abschwächen. Jede Etappe: `.venv\Scripts\python -m pytest -q` und `.venv\Scripts\python -m ruff check .` grün; Zahlen im Abschlussbericht aus echter Ausgabe.
- Pro Task erst Test (rot), dann Code (grün), dann kleiner Commit `AURORA E<n>: …`.
- Nach 2 erfolglosen Versuchen an einem Punkt: `REVIEW.md` schreiben, nächsten unabhängigen Task machen.
- Keine Modell- oder Providernamen, Preise oder Limits fest in Code oder Agenten-Prompts (nur in `config/*.yaml`, mit Datum und Quelle als Kommentar, Werte als Platzhalter markiert, wenn nicht geprüft).

## Etappen

### E1 – Grundgerüst, Konfiguration, Logging (Phase 2a)
Pakete: `pydantic`, `pydantic-settings`, `pyyaml`, `pytest`, `ruff`.
- [x] T1 `pyproject.toml`, `.gitignore` (`.env`, `.venv`, `logs/`, `backups/`, `__pycache__`), `.env.example` (nur Namen: `DATABASE_URL`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`, `AURORA_API_TOKEN`, `AURORA_BUDGET_EUR=25`), Ordnerstruktur nach Master-Prompt Abschnitt 8 (mit `__init__.py`/`.gitkeep`).
- [x] T2 `core/config.py`: lädt Einstellungen aus Umgebung/`.env`; `Settings.safe_dump()` gibt Schlüsselwerte nur maskiert aus (`sk-…abcd`); Test: kein Klartext im `repr`/`str`/`safe_dump`.
- [x] T3 `core/logging.py`: JSON-Logs mit **Secret-Redaction** (Regex für `sk-…`, `Bearer …`, `api_key=…`, `password=…`); Test mit mehreren Mustern; Rotation per `RotatingFileHandler` (Größe konfigurierbar).
- [x] T4 README-Abschnitt „Entwickeln/Testen“, `docs/PROJEKT-LOG.md` (neuester Eintrag oben). Abschluss: pytest + ruff grün.

### E2 – Datenmodell, Statusmodell, Task-Manager (Phase 2b)
Pakete: `psycopg[binary]`.
- [x] T1 `infrastructure/database/migrations/001_schema.sql`: alle Tabellen aus Master-Prompt Abschnitt 7 (`agents, projects, tasks, task_dependencies, task_events, agent_runs, model_catalog, model_calls, budgets, budget_reservations, approvals, permissions, knowledge, decisions, system_health, audit_logs`) mit Fremdschlüsseln, Indizes, `created_at/updated_at`, Task-Feldern laut Master-Prompt und `idempotency_key UNIQUE`. Zusätzlich `schema_migrations`. Kein Anwenden (nur Datei); Test prüft per SQL-Parser-freiem Mittel, dass jede erforderliche Tabelle im Text vorkommt.
- [x] T2 `core/states.py`: Statusmodell `CREATED, QUEUED, ASSIGNED, RUNNING, REVIEW, COMPLETED, FAILED, RETRY_PENDING, BLOCKED, CANCELLED`; Tabelle erlaubter Übergänge; `can_transition(a, b)`; Test: alle erlaubten und eine Auswahl verbotener Übergänge, Endzustände haben keine Ausgänge außer ausdrücklich definiert (`FAILED → RETRY_PENDING`).
- [x] T3 `core/repository.py`: `TaskRepository` (Protokoll) + `InMemoryTaskRepository`; `core/task_manager.py`: `create_task` (mit Idempotency Key: zweiter Aufruf liefert dieselbe Aufgabe), `claim_next(agent, now)` (exklusiv, Priorität dann Alter, nur abhängigkeitsfreie Aufgaben), `complete`, `fail` (Retry-Zähler, max Retries, dann `FAILED`), `block`, `cancel`; jede Zustandsänderung schreibt ein Ereignis (`task_events`). Tests inkl. Doppelclaim mit Threads (genau ein Gewinner) und Abhängigkeiten (Aufgabe B erst nach A).
- [x] T4 `core/postgres_repository.py`: gleiche Schnittstelle gegen Postgres (`SELECT … FOR UPDATE SKIP LOCKED`, Transaktionen). Tests mit `@pytest.mark.db`, **nicht** vom Worker ausgeführt (überspringen ohne `AURORA_TEST_DB_URL`); die Gleichheit des Verhaltens prüft ein gemeinsamer Test-Satz, der auf beide Implementierungen parametrisiert ist.
- [x] T5 Log + Abschluss.

### E3 – Budget-Manager und Preise (Phase 2c)
- [x] T1 `config/pricing.yaml` (Preise pro 1M Token je Modell-ID, USD/EUR-Kurs, `geprueft_am`, Quelle; **Platzhalter markiert**, da nicht geprüft), `gateway/pricing.py`: Kostenberechnung inkl. Cache-Preis, unbekanntes Modell ⇒ konservativer Pufferpreis (konfigurierbar) oder Sperre.
- [x] T2 `core/budget_manager.py`: `reserve(task_id, max_cost_eur) -> Reservation`, `settle(reservation, actual_cost)`, `release(reservation)`; Monatsbudget 25 EUR (Kalendermonat, UTC-Grenze dokumentiert); Schwellen 15 (Warnung), 20 (nicht dringende drosseln), 22 (neue bezahlte Aufrufe standardmäßig sperren), 25 (harter Kill-Switch); Reserve 3 EUR wird nicht automatisch verbraucht; **atomar** (Lock); Zustandsabfrage `status()`. Tests: parallele Reservierungen (Threads) überschreiten nie die Grenze, Release gibt Budget frei, Kill-Switch sperrt, Schwellenwerte, Monatswechsel.
- [x] T3 In-Memory- und Postgres-Variante (`budgets`, `budget_reservations`, `model_calls`), gemeinsame Tests (db-Variante nur Chef).
- [x] T4 Log + Abschluss.

### E4 – Berechtigungen, Freigaben, Audit, Secret-Schutz (Phase 2d)
- [x] T1 `core/permission_manager.py`: Regelwerk aus `config/permissions.yaml` je Agent: erlaubte Werkzeuge, erlaubte Pfad-Wurzeln (Allowlist, Pfad-Normalisierung gegen `..`/Symlink-Tricks), Aktionsklassen `read`, `write_workspace`, `external`, `irreversible`, `spend`; `external`/`irreversible` ⇒ nur mit genehmigter Freigabe. Kein Agent darf eigene Rechte oder Budgetgrenzen ändern (eigene Prüfung + Test).
- [x] T2 `core/approvals.py`: Freigabeanfragen (`PENDING/APPROVED/DENIED/EXPIRED`), Ablauf, nur Nutzer-Identität darf entscheiden (Agent-Identität wird abgelehnt). Tests.
- [x] T3 `core/audit.py`: Audit-Ereignisse (wer, was, Ziel, Ergebnis, Zeit), unveränderlich (nur anhängen), Redaction aus E1.
- [x] T4 `core/untrusted.py`: Hüllen für nicht vertrauenswürdige Inhalte (Web, Dateien): `wrap_untrusted(text, quelle)`; Erkennung typischer Injection-Muster („ignore previous instructions“, „system:“ …) markiert nur und hebt nie Regeln auf; Tests mit Beispielen.
- [x] T5 `core/secrets_scan.py`: Fund von Schlüsselmustern in Text/Dateien (für Security-Agent und Pre-Commit-Skript); Test mit erfundenen Mustern.
- [x] T6 Log + Abschluss.

### E5 – Modell-Gateway und Router (Phase 3)
Pakete: `httpx`.
**Ergänzt durch [E5b – Routing nach Aufgabenklasse](PLAN-E5b-routing.md)** (Stand 2026-11-20): statt „free zuerst bis es scheitert“ entscheidet die Aufgabenklasse aus `routing.aufgabenklassen`; Free nur mit bestandenem Minimaltest, `pausieren`/`manuell` rufen nie ein Modell auf.
- [x] T1 `gateway/providers.py`: `ChatProvider`-Schnittstelle + `OpenAICompatibleProvider` (Basis-URL und Schlüsselname aus Konfiguration; OpenRouter und DeepSeek sind nur zwei Konfigurationen); Transport austauschbar, Tests mit `httpx.MockTransport` (Erfolg, 429, 5xx, Timeout, kaputtes JSON). Kein Provider-/Modellname im Code.
- [x] T2 `gateway/model_catalog.py`: Katalog-Einträge (ID, Provider, Free-Status, Preis, Kontext, Tools/JSON/Bild/Streaming, `geprueft_am`, `minimaltest_ok`) in `config/models.yaml` plus Tabelle `model_catalog`; Profile `free_fast, free_general, free_reasoning, free_coding, free_vision, deepseek_flash, deepseek_stark` verweisen **per Konfiguration** auf Katalog-IDs; ein Modell ohne `minimaltest_ok` wird für Fähigkeiten (Vision/Tools/JSON), die nicht verifiziert sind, nicht gewählt.
- [x] T3 `gateway/fallback.py` + `core/model_router.py`: Regeln aus Master-Prompt 6.4 (Free zuerst für einfache Aufgaben; bei Limit/Fehler/fehlender Fähigkeit DeepSeek, wenn Budget reicht, sonst Task `BLOCKED` mit Grund `QUEUED_WAITING_FOR_MODEL`; max. 2 parallele bezahlte Aufrufe; zentraler Free-Zähler pro Minute/Tag; Backoff mit Jitter und Obergrenze; kein Endlos-Retry). Jeder Aufruf: Budget reservieren → Aufruf → settle/release → `model_calls` schreiben (Provider, Modell, Tokens, Kosten, Dauer, Fallback-Grund). Tests komplett mit Fake-Transport.
- [x] T4 `scripts/modell_probe.py`: Minimaltest je Katalogmodell (nur mit Schlüsseln, **Worker führt ihn nicht aus**, nur Trockenlauf-Test mit Fake). Chef führt später live aus.
- [x] T5 Log + Abschluss. **Gate:** Nutzer legt `OPENROUTER_API_KEY` und `DEEPSEEK_API_KEY` in `.env`; Chef prüft Preise/IDs live und trägt sie ein.

### E6 – Core-Schleife: Orchestrator, Scheduler, Events, Recovery (Phase 4a)
- [x] T1 `core/event_bus.py` (persistierte Ereignisse, Abonnenten pro Typ, kein Direktchat zwischen Agenten), `core/orchestrator.py` (deterministische Zerlegung nach Vorlagen, Abhängigkeiten, Deadlock-/Zyklus-Erkennung, Doppelausführung verhindern), `core/scheduler.py` (zeitgesteuerte Jobs, kein Polling im Leerlauf: Warten auf Ereignis/Timer).
- [x] T2 `core/recovery.py`: hängende `RUNNING`-Aufgaben nach Zeitlimit ⇒ `RETRY_PENDING`; Shutdown-Haken markiert laufende Aufgaben sicher; pro Aufgabe Zeit-, Token-, Retry-, Kostenlimit erzwingen.
- [x] T3 `core/main.py`: Worker-Schleife (max. 2 parallele komplexe Aufgaben), saubere Beendigung per Signal. Tests mit Fake-Agent und simulierter Zeit.
- [x] T4 Log + Abschluss.

### E7 – Agenten 1–5 (Phase 4b): CEO, Orchestrator, Research, Developer, QA
- [x] T1 `agents/<name>/` je: `system_prompt.md` (kein Provider-/Modellname, Regeln aus Master-Prompt Abschnitt 5), `config.yaml` (Modellprofil, Limits), `permissions.yaml`, `tools.py`, `tests/`. Gemeinsame Basis `agents/base.py` (führt eine Aufgabe über Router aus, liefert strukturiertes Ergebnis, schreibt Ereignisse).
- [x] T2 Prüfpunkte je Agent als Tests: CEO darf nichts verändern/keine Rechte erhöhen; Research behandelt Fremdtext über `wrap_untrusted`; Developer nur in freigegebenen Workspaces, Git-Branch-Pflicht; QA prüft Dateien und Testausgaben selbst (kein Übernehmen von Behauptungen: Test mit absichtlich falscher Developer-Behauptung).
- [x] T3 Ende-zu-Ende-Test mit Fake-Gateway: Auftrag → CEO → Orchestrator → Developer → QA → Ergebnis; Abbruch bei Budgetsperre.
- [x] T4 Log + Abschluss.

### E8 – Agenten 6–9 (Phase 5): Visual QA, Memory, Monitor, Security
- [x] T1 Wie E7 für die vier Agenten. Visual QA nutzt nur Modelle mit verifiziertem Bildinput, sonst Task `manuell zu prüfen`. Memory schreibt nach `knowledge/` (Markdown) und `knowledge`/`decisions` (Tabelle), darf Sicherheits-/Systemkonfiguration nicht überschreiben (Test). Monitor: **ohne LLM** (Healthchecks, Speicherplatz, RAM, Container-Status über Schnittstelle; Fake in Tests). Security: ergänzt, ersetzt nie die Core-Prüfungen (Test: Core blockt auch bei „zustimmendem“ Security-Agent).
- [x] T2 Log + Abschluss.

### E9 – API und Compose-Dateien (Phase 2e/8a)
Pakete: `fastapi`, `uvicorn`, `jinja2`, `itsdangerous`, `argon2-cffi`.
- [x] T1 `dashboard/backend/`: FastAPI, bindet laut Konfiguration an `127.0.0.1`; Endpunkte für Übersicht, Agenten, Aufgaben (anlegen/ansehen/abbrechen), Projekte, Modelle, Kosten, Wissen, Freigaben (genehmigen/ablehnen), Logs (nur Lesen, redigiert), Einstellungen (nur Lesen). **Login** (Argon2-Passwort-Hash aus Umgebungsvariable, kein Klartext), signierte Sitzungscookies (HttpOnly, SameSite=Strict), CSRF-Token für alle Schreibaufrufe, Rate-Limit am Login. Tests mit `TestClient` (ohne Login 401, ohne CSRF 403, Freigabe nur durch Nutzer-Sitzung).
- [x] T2 `infrastructure/docker/`: `Dockerfile` (schlanker Basis-Tag fest, Nicht-Root-Nutzer), `docker-compose.yml` (`aurora-api`, `aurora-worker`, `postgres` mit festem Tag, Volumes, Healthchecks, `restart: unless-stopped`, Ressourcenlimits passend zu 6 GB WSL, Log-Rotation, nur `127.0.0.1`-Portfreigabe, **kein Docker-Socket**, Secrets über `.env`/Secret-Dateien). Nur Dateien; **Chef startet sie in WSL und prüft.**
- [x] T3 Log + Abschluss.

### E10 – Dashboard-Oberfläche (Phase 7)
- [x] T1 Schlichte, serverseitig gerenderte Seiten (Jinja2, eine CSS-Datei, kein Build-Werkzeug): Overview (9 Agenten, Aufgaben nach Status, letzte Ereignisse, Modellaufrufe, Budget und Rest, offene Freigaben, System-/Containerstatus), Agents, Tasks, Projects, Models, Costs, Knowledge, Approvals, Logs, Settings. Gestaltung nach Etappe-9-Tokens der Monteur-App (Systemschrift, weiße Karten auf `#F2F2F7`), aber ohne Designaufwand vor stabilem Backend. Tests: jede Seite 200 nach Login, 302/401 ohne Login, keine Geheimnisse im HTML.
- [x] T2 Log + Abschluss.

### E11 – Betrieb und Wiederherstellung (Phase 8)
- [x] T1 `scripts/backup.sh` (pg_dump, Aufbewahrung konfigurierbar), `scripts/restore_test.sh` (Wiederherstellung in Wegwerf-DB und Zählvergleich), `scripts/health.py` (deterministische Prüfungen laut Master-Prompt 13), `scripts/autostart.ps1` (Aufgabe für den **Nutzer**, startet WSL und Compose beim Anmelden; keine Änderung an Energie-/Sicherheitsoptionen, nur dokumentiert). Chef führt aus und misst.
- [x] T2 `docs/BETRIEB.md`: Abhängigkeit vom eingeschalteten PC, Grenzen, Recovery, Backup-Test.

### E12 – OpenHands-Adapter (Phase 6, später, durch Chef)
Erst nach E1–E11: aktuelle OpenHands-Dokumentation lesen, Wegwerfprojekt testen, Adapter (`openhands/`) mit Workspace-Auswahl, Branch, Tests, Ergebnis an QA. Kein Docker-Socket in normalen Agentencontainern; ein kapselnder Ausführungsdienst, Sicherheitsfolgen dokumentieren. Echte Projekte erst nach erfolgreichem Test im Wegwerfprojekt.

## Abnahme (Master-Prompt Abschnitt 14, am Ende durch Chef)
Infrastruktur, 9 Agenten, Routing, Budget (Kill-Switch real getestet), Sicherheit, Recovery: jeweils mit gemessenem Nachweis in `docs/ABNAHME.md`; Ungeprüftes ausdrücklich als ungeprüft.
