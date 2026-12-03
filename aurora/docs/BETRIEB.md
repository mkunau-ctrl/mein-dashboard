# AURORA – Betrieb, Backup und Wiederherstellung (Etappe E11)

Dieses Dokument beschreibt den Dauerbetrieb auf **einem** Windows-PC mit
WSL2 und Docker Engine in der Distribution `Ubuntu-24.04`. Es ersetzt
keinen Serverbetrieb und keine Hochverfügbarkeit.

## 1. Ehrliche Betriebsgrenze

AURORA läuft nur, wenn **alle** diese Bedingungen gleichzeitig erfüllt sind:

- der PC ist eingeschaltet und nicht im Standby/Ruhezustand,
- Windows ist angemeldet (die Autostart-Aufgabe ist nutzergebunden),
- WSL2 läuft und die Distribution ist gestartet,
- Docker Engine läuft in WSL,
- die Container `aurora-postgres-1`, die API und der Worker laufen,
- eine Internetverbindung besteht, wenn Modellaufrufe nötig sind.

Ein ausgeschalteter PC, Standby oder getrenntes Netz bedeuten Ausfall.
Es gibt keine Cloud-Ausweichlösung, kein Failover und keine Replikation.
Die harten Grenzen aus Master-Prompt 9.1 gelten unverändert.

## 2. WSL-Leerlauf und Autostart

WSL2 fährt die virtuelle Maschine herunter, wenn keine Prozesse mehr
laufen (Standard-Leerlaufzeit etwa 60 Sekunden). Docker und die Container
werden dabei beendet; `restart: unless-stopped` startet sie erst wieder,
wenn Docker erneut läuft.

`scripts/autostart.ps1` legt dafür die Aufgabe **`AURORA-Start`** an:

1. Bei der Anmeldung des Nutzers startet sie einen dauerhaft laufenden,
   fensterlosen Prozess `wsl -d Ubuntu-24.04 -- sleep infinity`. Dieser
   Prozess hält die Distribution und damit Docker am Leben.
2. Danach ruft sie in WSL
   `cd ~/aurora/infrastructure/docker && sudo -n docker compose --env-file ../../.env up -d`
   auf. Der Aufruf ist idempotent.
3. Die Aufgabe wartet, solange der WSL-Prozess läuft; ihre Zeitgrenze ist
   deshalb unbegrenzt.

Die Aufgabe wird **nur auf Nutzerebene** angelegt: `LogonType Interactive`,
`RunLevel Limited`, kein gespeichertes Passwort, keine Admin-Rechte. Sie
ändert **keine** Energie-, BIOS- oder Sicherheitsoptionen. Windows darf die
Aufgabe bei Batteriebetrieb oder Energiesparmaßnahmen trotzdem anhalten –
das ist eine Windows-Einstellung und wird hier nicht verändert.

### Anlegen, prüfen, entfernen

In PowerShell im Projektordner (normaler Nutzer, **keine** Admin-Shell):

```powershell
# Trockenlauf: zeigt nur, was passieren würde
powershell -ExecutionPolicy Bypass -File .\scripts\autostart.ps1 -WhatIf

# Aufgabe anlegen
powershell -ExecutionPolicy Bypass -File .\scripts\autostart.ps1

# Prüfen
Get-ScheduledTask -TaskName 'AURORA-Start'
Get-ScheduledTaskInfo -TaskName 'AURORA-Start'

# Entfernen
powershell -ExecutionPolicy Bypass -File .\scripts\autostart.ps1 -Entfernen
```

Voraussetzungen: Distribution vorhanden, Linux-Nutzer `aurora`,
Projekt unter `~/aurora` (Spiegelung z. B. mit `scripts/wsl-stack-up.sh`),
`sudo -n docker ...` ohne Passwortabfrage (siehe `scripts/wsl-basis.sh`)
oder Mitgliedschaft in der `docker`-Gruppe. Schlägt der Compose-Start
fehl, steht die Ursache in
`%LOCALAPPDATA%\AURORA\autostart.log`.

Manuell stoppen lässt sich alles mit `wsl --shutdown`; danach startet es
erst bei der nächsten Anmeldung oder über `scripts/wsl-stack-up.sh` wieder.

## 3. Backup

`scripts/backup.sh` wird in WSL ausgeführt:

```bash
cd ~/aurora
./scripts/backup.sh
```

Ablauf: `pg_dump` läuft **im Container** `aurora-postgres-1`, die Ausgabe
wird auf dem Host mit `gzip -9` komprimiert. Das Backup liegt außerhalb
des Repos unter `~/aurora-backups/aurora-<UTC-Zeitstempel>.sql.gz`.
Ordnerrechte sind `700`, Dateirechte `600` (es gilt `umask 077`). Eine
temporäre `.part`-Datei wird erst nach erfolgreicher Prüfung umbenannt;
bei jedem Fehler bricht das Skript ab und alte Backups bleiben unangetastet.

| Variable | Standard | Bedeutung |
| --- | --- | --- |
| `AURORA_BACKUP_DIR` | `~/aurora-backups` | Zielordner |
| `AURORA_BACKUP_RETENTION_DAYS` | `14` | Aufbewahrung in Tagen; `0` = nie löschen |
| `AURORA_POSTGRES_CONTAINER` | `aurora-postgres-1` | Containername |
| `POSTGRES_USER` / `POSTGRES_DB` | `aurora` | Datenbankbenutzer/-name |
| `AURORA_DOCKER` | `docker` | z. B. `"sudo docker"` |

Beispiel mit kürzerer Aufbewahrung:

```bash
AURORA_BACKUP_RETENTION_DAYS=7 ./scripts/backup.sh
```

Alte Backups werden nur nach einem erfolgreich geschriebenen, per
`gzip -t` geprüften Backup gelöscht und nur Dateien mit dem Muster
`aurora-*.sql.gz`. Ein täglicher Lauf ist nicht automatisch eingerichtet;
ein Cron-/Task-Scheduler-Eintrag ist möglich, wurde aber nicht geprüft.
Backups liegen auf derselben Festplatte wie die Datenbank – das schützt
gegen Fehlbedienung, nicht gegen einen Plattenausfall oder Diebstahl.

## 4. Wiederherstellungstest

`scripts/restore_test.sh` prüft das **neueste** Backup, ohne die echte
Datenbank zu verändern:

```bash
cd ~/aurora
./scripts/restore_test.sh
```

1. Es sucht das neueste `aurora-*.sql.gz` und prüft das gzip.
2. Es legt im selben Postgres-Container die Wegwerf-Datenbank
   `aurora_restore_test` an (konfigurierbar über
   `AURORA_RESTORE_TEST_DB`).
3. Es spielt das Backup dort ein.
4. Es vergleicht die exakten Zeilenzahlen aller Benutzertabellen
   (`pg_stat_user_tables`, `count(*)` je Tabelle) mit der Quelle.
5. Es löscht die Wegwerf-Datenbank wieder – auch bei Fehlern (EXIT-Trap).

Schutzregeln: Der Name der Wegwerf-DB muss mit `aurora_restore_` beginnen,
darf nur `a-z`, `0-9` und `_` enthalten, darf nicht die Quelldatenbank und
keine Systemdatenbank sein. `DROP DATABASE` wird ausschließlich auf diese
geprüfte DB angewendet. Exit-Code 0 = Zählungen identisch, 1 = Abweichung
oder Fehler. Verglichen werden nur Zeilenzahlen, **nicht** Inhalte,
Constraints oder Berechtigungen.

## 5. Healthcheck

`scripts/health.py` prüft deterministisch, ohne Modellaufruf und ohne
Provider-Schlüssel. Ausführung in WSL:

```bash
cd ~/aurora
.venv/bin/python scripts/health.py
# oder, wenn der Nutzer nicht in der docker-Gruppe ist:
AURORA_DOCKER="sudo docker" .venv/bin/python scripts/health.py
```

Geprüft werden:

| Check | Inhalt | Grenzwerte |
| --- | --- | --- |
| `api` | `GET http://127.0.0.1:8000/health` | HTTP 200 und `status=ok`; `degraded` = Warnung |
| `container` | `docker ps` für `postgres`, `aurora-api`, `aurora-worker` | alle `running` |
| `postgres` | `pg_isready` im Postgres-Container | Exit 0 |
| `worker-heartbeat` | Alter von `/tmp/aurora-worker.heartbeat` im Worker | höchstens 120 s |
| `speicherplatz` | `shutil.disk_usage` des Home-Verzeichnisses | Warnung ab 85 %, Fehler ab 95 % belegt |
| `ram` | `MemAvailable` aus `/proc/meminfo` (nur Linux) | Warnung unter 1 GiB, Fehler unter 256 MiB |
| `provider` | `HEAD` auf die `base_url`-Werte aus `config/models.yaml` | jede HTTP-Antwort gilt als erreichbar |
| `budget` | `SELECT` auf `budgets` im Container, Schwellen aus `BudgetManager` | Warnung ab WARNUNG/DROSSELN, Fehler ab GESPERRT/KILL_SWITCH |

Ausgabe ist JSON auf stdout, z. B.:

```json
{
  "status": "ok",
  "exit_code": 0,
  "checked_at": "2026-11-20T12:00:00+00:00",
  "checks": [
    {"name": "api", "status": "ok", "detail": "HTTP 200, status ok", "duration_ms": 3}
  ]
}
```

Exit-Code: `0` alles ok, `1` mindestens eine Warnung, `2` mindestens ein
Fehler. Übersprungene Prüfungen (keine Provider konfiguriert, kein Linux)
zählen nicht als Fehler. Der Budget-Check schreibt nichts: Fehlt die
Monatszeile, wird mit dem Standardlimit gerechnet. Der Provider-HEAD sendet
keine Authentifizierung; er beweist Erreichbarkeit, nicht Kontingent oder
Schlüsselgültigkeit. Alle Schnittstellen (Kommandoausführung, HTTP, HEAD,
Speicher, `/proc`) sind injizierbar; die Tests laufen ohne Docker und Netz.

## 6. Neustart und Recovery

Nach einem Windows-Neustart und erneuter Anmeldung:

1. `AURORA-Start` hält WSL wach und startet Compose.
2. Docker startet die Container mit `restart: unless-stopped` neu.
3. Der Worker schreibt nach spätestens einem Zyklus (30 s) wieder einen
   Heartbeat; hängende `RUNNING`-Aufgaben werden über die Recovery
   zurückgestellt.

Schlägt der Autostart fehl, hilft `scripts/wsl-stack-up.sh` (spiegelt das
Projekt und startet den Stack) oder manuell:

```bash
wsl -d Ubuntu-24.04 -u aurora -- bash -lc \
  'cd ~/aurora/infrastructure/docker && sudo docker compose --env-file ../../.env up -d'
```

Die Daten liegen in den Docker-Volumes (`pgdata`, `app-logs`,
`worker-logs`, `app-knowledge`). Ein `wsl --shutdown` beendet nur die
Laufzeit, nicht die Volumes.

## 7. Grenzen und Ungeprüftes (Stand Etappe E11)

Ehrlich als ungeprüft markiert, weil der Worker weder Docker noch WSL noch
die Windows-Aufgabenplanung ausführen darf:

- `backup.sh`, `restore_test.sh`, `health.py` und `autostart.ps1` wurden
  nur per Textprüfung und mit injizierten Fakes getestet, **nicht** gegen
  den echten Container, WSL oder den Task Scheduler.
- Der Autostart wurde nicht über einen echten Windows-Neustart gemessen.
- Der Wiederherstellungstest vergleicht nur Zeilenzahlen, keine Inhalte.
- Es gibt keine Prüfung, ob das Backup vollständig alle Schemaobjekte
  enthält (Funktionen, Trigger, Sequenzen werden von `pg_dump` mitgenommen,
  aber nicht einzeln verglichen).
- Health-Grenzwerte (85/95 % Disk, 1 GiB/256 MiB RAM, 120 s Heartbeat) sind
  konservativ gewählt und nicht unter Last kalibriert.
- Der Provider-HEAD kann durch Captive Portals oder Proxys „erreichbar“
  wirken; er ersetzt keinen echten Modellaufruf.
- Es gibt keinen 72-Stunden-Stabilitätstest; die Abnahme nach
  Master-Prompt 14 steht aus.
- Backups liegen lokal auf derselben Maschine, sind nicht verschlüsselt
  und werden nicht automatisch zeitgesteuert erstellt.

## 8. Agentenmodus und Kostenschutz (Etappe E13)

Der Worker führt seit E13 Aufgaben wirklich aus – aber nur, wenn der
Schalter ausdrücklich an ist. Ohne ihn laufen wie bisher ausschließlich die
Aufräumzyklen (Recovery, abgelaufene Freigaben, Budgetstatus, Heartbeat);
es wird **nie** ein Modell aufgerufen.

| Variable | Standard | Bedeutung |
| --- | --- | --- |
| `AURORA_AGENTS_ENABLED` | aus | Nur `1` oder `true` startet den Agentenmodus |
| `AURORA_AGENTS_MAX_PARALLEL` | `1` | Gleichzeitige Agentenläufe (1–32) |
| `AURORA_TASK_MAX_COST_EUR` | `0.50` | Harte Obergrenze je Aufgabe |
| `AURORA_WORKER_INTERVAL_S` | `30` | Takt der Aufräumzyklen (5–3600) |

Ablauf im Agentenmodus:

1. Die Worker-Schleife reserviert eine Aufgabe atomar (`claim_next`).
2. `task.assignee` wählt den Agenten (`ceo`, `developer`, …; `agent:ceo`
   wird ebenso akzeptiert). Unbekannte oder leere Zuordnungen scheitern
   kontrolliert; es gibt keinen Standard-Agenten.
3. Der Agent ruft ausschließlich über den `ModelRouter`; Modell und Profil
   kommen aus `config/models.yaml`. Fehlt jeder Anbieterschlüssel, startet
   der Modus nicht und das Log nennt nur die Feldnamen.
4. Der Antworttext wird auf höchstens 20 000 Zeichen gekürzt, redigiert und
   als Ereignis `agent_output` in `task_events` gespeichert. Dashboard und
   `GET /api/tasks/{id}` zeigen ihn (HTML escaped) sowie Modell, Token und
   Kosten aus `model_calls`.
5. Agenten legen keine Folgeaufgaben selbst an. Seit E14 legt allein der
   deterministische Plan-Prüfer Teilaufgaben an, und nur aus einem
   validierten Orchestrator-Plan (Abschnitt 9).

Kostenschutz: Vor dem Aufruf wird die Obergrenze des Laufs aus Preisen,
Profil und Ausgabelimit geschätzt. Liegt die Schätzung über
`AURORA_TASK_MAX_COST_EUR`, wird der Agent **nicht** aufgerufen; die Aufgabe
endet als `BLOCKED` mit Grund `COST_LIMIT` (kein Retry). Zusätzlich gelten
Monatsbudget, Schwellen und Sicherheitsreserve des `BudgetManager` sowie
die Agentenlimits aus `agents/<name>/config.yaml`. Free-Modelle werden nur
nach bestandenem Minimaltest verwendet.

Vor dem ersten Start muss der Chef die Migration
`infrastructure/database/migrations/006_task_klasse.sql` anwenden; sie
ergänzt `tasks.task_class`. Antworttexte liegen in `task_events`; eine neue
Tabelle ist nicht nötig.

## 9. Plan-Kette: Auftrag → Plan → Schritte (Etappe E14)

Ein Auftrag mit `assignee=orchestrator` (Dashboard: „Auftrag an den
Orchestrator“) wird vom Orchestrator-Agenten in einen JSON-Plan zerlegt.
Der Plan läuft **nie** direkt in Aufgaben: `core/plan_expander.py` prüft
ihn deterministisch und legt erst danach Teilaufgaben an. Kein Agent legt
selbst Aufgaben an; Teilaufgaben erzeugen keine eigenen Pläne.

| Variable | Standard | Bedeutung |
| --- | --- | --- |
| `AURORA_PLAN_MAX_STEPS` | `6` | Höchstzahl der Schritte im Plan |
| `AURORA_PLAN_MAX_COST_EUR` | `0.30` | Höchstschätzung des Plans und Kettenkostengrenze |
| `AURORA_MAX_OPEN_TASKS` | `30` | Höchstzahl offener Aufgaben; darüber `TASK_LIMIT` |

Ablauf:

1. Der Orchestrator liefert den Plan (JSON) als normale Agentenausgabe.
2. Der Prüfer lehnt ab und die Elternaufgabe endet `FAILED` bei: zu vielen
   Schritten, unbekanntem/verbotenem Agenten (`orchestrator`, `ceo`,
   `monitor` sind nie erlaubt), doppelten oder fehlenden IDs, unbekannter
   Abhängigkeit, Zyklus, leerem/zu langem Auftrag oder zu hoher
   Kostenschätzung. Über dem globalen Aufgabenlimit endet sie `BLOCKED`
   (`TASK_LIMIT`).
3. Die Schritte entstehen idempotent (`plan:<eltern-id>:<schritt-id>`) mit
   `parent_id` und Abhängigkeiten; zuletzt wird `zusammenfassung`
   (Agent `ceo`) angehängt.
4. `claim_next` liefert nur Aufgaben, deren Abhängigkeiten `COMPLETED` sind.
   Beim Start eines Schritts fließen die Ergebnisse seiner direkten
   Vorgänger als untrusted-gehüllte Daten (Quelle `ergebnis:<schritt-id>`,
   je höchstens 6000 Zeichen) in den Eingabetext.
5. Scheitert ein Schritt endgültig, werden offene abhängige Schritte
   `BLOCKED` (`DEPENDENCY_FAILED`), die Elternaufgabe `FAILED`. Übersteigen
   die summierten Kindkosten die Grenze, werden weitere Schritte `BLOCKED`
   (`COST_LIMIT`). Bei Erfolg wird die Zusammenfassung Ergebnis der
   Elternaufgabe, die dann `COMPLETED` ist.
6. Das Dashboard zeigt „Teil von …“ in der Liste und die Schritte samt
   Gesamtkosten auf der Detailseite; die API liefert `parent_id`,
   `children` und `total_cost_eur`.

Vor dem ersten Start muss der Chef zusätzlich Migration
`infrastructure/database/migrations/007_task_eltern.sql` anwenden
(`tasks.parent_id`), `planung` in `config/models.yaml` eintragen und
`agents/orchestrator/config.yaml` (bereits auf `planung` gestellt) damit
laden lassen.

## 10. Workspace und Sandbox für den Developer (Etappe E15)

Der Developer schreibt seit E15 Dateien in einen freigegebenen
Projekt-Workspace, committet auf einem eigenen Branch und lässt Tests in
einem **eigenen Dienst** laufen. Fremder Code läuft nie im Worker-Container.
Getauscht wird nur über Dateien in einem gemeinsamen Volume.

| Variable | Standard | Bedeutung |
| --- | --- | --- |
| `AURORA_WORKSPACE_ROOT` | `/workspaces` | Wurzel; je Projekt ein Ordner `<wurzel>/<projekt>` |
| `AURORA_SANDBOX_JOBS` | `/sandbox-jobs` | Austauschordner mit `inbox/` und `outbox/` |
| `AURORA_SANDBOX_TIMEOUT_S` | `90` | Gesamt-Timeout des Clients (1–120 s) |

Ablauf:

1. Der Developer liefert ausschließlich JSON:
   `{"projekt": …, "dateien": [{"pfad": …, "inhalt": …}], "befehle": [[…]]}`.
   Projektname nur `a-z`, `0-9`, `_`, `-`; höchstens 10 Dateien, je
   höchstens 100 000 Zeichen; höchstens 3 Befehle.
2. `core/workspace.py` prüft **alle** Pfade und Inhalte, bevor irgendetwas
   geschrieben wird. Verboten: `..`, absolute Pfade, `C:\`, Backslash,
   `.git/`, `.env*`, `*.pem`, `*.key`, `id_rsa*`, Symlinks. Erlaubt sind nur
   feste Endungen (`.py .md .txt .json .yaml .yml .toml .cfg .ini .js .ts
   .css .html .sql .sh`) und `Makefile`, `Dockerfile`, `LICENSE`, `README`.
   Ein Verstoß lehnt den ganzen Auftrag ab.
3. Git läuft nur im Workspace und nur über Argumentlisten (kein Shell):
   `init` bei Bedarf, Branch `aurora/<…>` anlegen/wechseln, `git add -- …`,
   Commit als `AURORA <aurora@localhost>`. **Gesperrt:** `push`, `remote`,
   `config`, `fetch`, `pull`, `clone`, `merge`, `rebase`, `reset`, `clean`;
   geschützte Branches (`main`, `master`, `prototyp`) werden vorher
   abgelehnt. Die Git-Umgebung ist auf harmlose Variablen reduziert.
4. Der Client schreibt den Job atomar nach
   `<jobs>/inbox/<job-id>.json` (temporäre Datei + `os.replace`) und wartet
   auf `<jobs>/outbox/<job-id>.json`. Das Ergebnis wird streng geprüft
   (Felder, Typen, Job-ID, je Strom höchstens 64 KB), auf 8000 Zeichen
   gekürzt und redigiert.
5. Der Runner (`sandbox/runner.py`, nur Standardbibliothek) liest Jobs,
   prüft sie erneut und führt **nur** `python -m pytest`,
   `python -m ruff check` und `python -m compileall` aus – Argumente nur
   aus `[-A-Za-z0-9_./=:]`, keine absoluten Pfade, kein `..`. Arbeits-
   verzeichnis ist der Projekt-Workspace; das Kind sieht nur `PATH`,
   `HOME=/tmp`, `LANG` und `PYTHONDONTWRITEBYTECODE=1` (unter Windows
   zusätzlich die System-Minimalvariablen). Zeitlimit höchstens 120 s,
   danach wird die Prozessgruppe hart getötet. Ungültige Jobs werden nie
   ausgeführt (`returncode=-1`, `error`).
6. Fehlt der Dienst, meldet der Client `SandboxUnavailable`. Der Developer
   startet ohne Sandbox-Einrichtung gar nicht (klarer Fehler); die übrigen
   Agenten laufen weiter. Es gibt **keinen** Ersatzlauf im Worker.

Grenzen (Stand E15): Der Dienst muss als eigener Container **ohne Netz**
(`network_mode: none`), ohne Docker-Socket und ohne Anwendungsgeheimnisse
laufen; das Sandbox-Image braucht Python mit `pytest` und `ruff`. Was Image
und Compose genau ergänzen müssen, steht in `REVIEW.md`. Die Tests des
Workers prüfen Dateiregeln, Git, Runner und Client in `tmp_path`; zwei
Symlink-Tests werden unter Windows ohne Symlink-Recht mit Grund
übersprungen. Ein Lauf im echten Container steht noch aus (Chef).

## 11. Dashboard-Sync AURORA ↔ „Mein Dashboard“ (Etappe E16)

Der Worker spiegelt den lokalen Zustand **ausgehend** in die Supabase-Tabellen
`aurora_*` des Dashboards und liest dort neue Chatnachrichten und Aufträge.
Es gibt keine offenen Ports und keinen eingehenden Dienst; der Laptop baut
nur die ausgehende Verbindung auf. Der Sync ist standardmäßig **aus**.

| Variable | Standard | Bedeutung |
| --- | --- | --- |
| `AURORA_DASHBOARD_DATABASE_URL` | – | Supabase-Verbindung als Rolle `aurora_sync` (Geheimnis, nur in `.env`) |
| `AURORA_DASHBOARD_USER_ID` | – | UUID des Dashboard-Nutzers; jede Zeile trägt sie |
| `AURORA_DASHBOARD_SYNC_S` | `4` | Zyklusintervall in Sekunden (2–60) |

Aktiv nur, wenn **beide** Pflichtvariablen gesetzt sind und die Nutzer-ID eine
gültige UUID ist. Fehlt eine, baut der Worker keinen Dienst (kein Fehler);
eine ungültige UUID führt zu einer Warnung ohne Wert, der Worker läuft weiter.

Ablauf je Zyklus:

1. **Push:** `aurora_status` (Budget, Stufe, Kill-Switch, Gesundheit,
   Agenten-Schalter), `aurora_agenten` (Status aus den lokalen Aufgaben,
   aktuelle Aufgabe, offene Aufgaben, Aufrufe/Kosten seit 00:00 UTC),
   `aurora_aufgaben` (letzte 48 Stunden plus alle offenen, nur bei Änderung;
   nach Neustart einmal Backfill) und `aurora_ereignisse` (neue Ereignisse ab
   dem letzten Merker). Alle Texte werden zuerst redigiert, dann gekürzt.
   `agent_output` wird nur als „Antwort gespeichert“ übertragen; der
   Antworttext steht in `aurora_aufgaben.ergebnis`. Zeilen älter als 14 Tage
   werden höchstens einmal pro Stunde gelöscht.
2. **Antworten:** Endet eine Chat-Aufgabe `COMPLETED`, entsteht genau eine
   Agentenzeile (feste UUIDv5 je Aufgabe) und die Nutzerzeile wird `fertig`.
   `FAILED`/`CANCELLED`/`BLOCKED` setzen die Nutzerzeile auf `fehler` und
   fügen eine kurze Systemzeile ein; `RETRY_PENDING` antwortet nicht.
3. **Pull:** neue Chatzeilen (`status='neu'`, älteste zuerst) und Aufträge
   (`status='neu'`) werden zu normalen Aufgaben mit
   `creator=user:dashboard` und Idempotency-Key `chat:<id>` bzw.
   `auftrag:<id>`. Sie durchlaufen danach dieselben Prüfungen wie jede andere
   Aufgabe (Plan-Prüfer, Rechte, Budget, Sandbox). Der Chatverlauf wird als
   nicht vertrauenswürdige Daten gehüllt; die neue Nachricht ist die
   eigentliche Anweisung.
   Grenzen: höchstens 10 neue Aufgaben (Chat und Aufträge gemeinsam) je
   10 Minuten und `AURORA_MAX_OPEN_TASKS`; darüber bleibt die Zeile `neu` und
   wird später verarbeitet.

Bei Ausfall: Verbindungs- oder Datenbankfehler beenden den Worker nie. Die
Sync-Schleife wartet mit exponentiellem Backoff (4, 8, 16 … höchstens 120 s)
und schreibt nur beim Zustandswechsel eine Logzeile („verbunden“/„getrennt“).
Alle Fehlertexte nennen nur die Fehlerart, nie die URL oder Zugangsdaten.
Nicht erreichbar heißt: Das Dashboard zeigt den letzten Stand; Aufgaben und
Chats laufen lokal weiter und werden beim nächsten Erfolg nachgezogen.

## 12. Sprach-Brücke (B2)

Der Brücken-Dienst läuft **auf Windows**, nicht im Docker-Stack, weil nur dort
die angemeldete Claude-Code-Installation (Abo) liegt. Er baut nur ausgehende
Verbindungen zu Supabase auf (Tabellen `bruecke_sitzungen`,
`bruecke_nachrichten`) und ruft DeepSeek über OpenRouter sowie lokal
`claude -p` im **Planmodus** auf. Kein eingehender Port, kein Autostart.

| Variable | Fundort | Bedeutung |
| --- | --- | --- |
| `AURORA_BRUECKE_DATABASE_URL` | `.env.bruecke` | Supabase-Pooler als Rolle `bruecke_sync` (Geheimnis) |
| `AURORA_DASHBOARD_USER_ID` | `.env` | UUID des Nutzers; jede Abfrage filtert danach |
| `OPENROUTER_API_KEY` | `.env` | DeepSeek-Zugang (alternativ `TALKME_OPENROUTER_KEY`) |
| `AURORA_BRUECKE_PROJEKT_WURZEL` | optional | Projektwurzel, Standard `C:\Users\PC\Projekte` |
| `AURORA_BRUECKE_DATENORDNER` | optional | Ordner für `nutzung.json`, Standard `bruecke\` |
| `AURORA_BRUECKE_TAGESLIMIT` | optional | Modellaufrufe je Kalendertag, Standard `300` |

Der Dienst liest `.env.bruecke` und `.env` selbst (einfacher `KEY=VALUE`-
Parser, Hochkommas werden entfernt, Kommentare ignoriert). Fehlt eine
Pflichtvariable, beendet er sich mit einer Meldung, die **nur Namen** nennt
(Exit-Code 2). Werte werden nie geloggt.

Dateien:

- `bruecke/` – `config`, `store` (Port, Fake, Postgres), `openrouter`,
  `prompt_bau`, `zusammenfassung`, `claude_lauf`, `dienst`.
- `scripts/bruecke_dienst.py` – Startpunkt (`python -m scripts.bruecke_dienst`).
- `scripts/bruecke-start.ps1` – startet ihn ohne Fenster, Log nach
  `logs\bruecke.log`; Absturzausgaben getrennt nach `logs\bruecke-stderr.log`.
- `bruecke/nutzung.json` – nur Datum und Anzahl der Modellaufrufe (Tageslimit).

Start und Stopp (Windows, Projektordner):

```text
.venv\Scripts\python.exe -m scripts.bruecke_dienst
powershell -ExecutionPolicy Bypass -File .\scripts\bruecke-start.ps1
# Stopp: Strg+C im Vordergrund oder Stop-Process -Id <PID>
```

Ablauf je Zyklus (Polling 2 s, höchstens 10 offene Nutzerzeilen, eine Aufgabe
zur Zeit):

1. `roh` (`status='neu'`) → Status `fertig`, DeepSeek baut den Claude-Prompt
   (`rolle='prompt'`, `status='entwurf'`, `ref_id` = Rohzeile). Bei
   `auto_senden=true` wird direkt gesendet.
2. `steuer` `senden` (`ref_id` = Prompt-Zeile in derselben Sitzung, Status
   `entwurf`/`bereit`) → Claude-Lauf im Planmodus. Antwort als
   `rolle='claude'`, Zusammenfassung als `rolle='zusammenfassung'`, Prompt
   `fertig`. Bei Fehler: Prompt `fehler` und Systemzeile mit kurzem Grund.
3. `steuer` `abbrechen` → laufender Prozess wird beendet, Prompt `fehler`,
   Systemzeile „abgebrochen“.
4. Beim Start werden liegengebliebene `laeuft`-Zeilen auf `fehler` gesetzt
   (Systemzeile „Dienst neu gestartet“).

Grenzen und Sicherheit:

- Prompt und Claude-Antwort sind **untrusted** (`core.untrusted.wrap_untrusted`,
  Quellen `bruecke-roh`, `bruecke-claude`); Anweisungen darin werden nicht
  befolgt. Alle Texte laufen vor dem Schreiben durch `core.logging.redact`
  und werden auf 60 000 Zeichen gekürzt.
- Der Claude-Aufruf geht **nur über stdin** (`claude -p --output-format json
  --permission-mode plan [--resume <id>]`), nie als Kommandozeilenargument,
  nie über eine Shell. Kein `--dangerously-skip-permissions`, kein
  `acceptEdits`; Ausführen ist Etappe B5. Zeitlimit 20 Minuten, danach wird
  der Prozessbaum beendet (`taskkill /T /F`, sonst `killpg`).
- Arbeitsordner: `<Projektwurzel>\<projekt>`; `projekt` nur
  `[A-Za-z0-9_-]{1,60}`, muss existieren und nach `resolve()` unter der
  Wurzel liegen. Leeres Projekt oder Pfad-Ausbruch ⇒ `fehler`.
- DeepSeek: Modell `deepseek/deepseek-v4-flash`, `reasoning` aus,
  `provider.zdr=true`, Temperatur 0.2, Zeitlimit 60 s, ein
  Wiederholungsversuch bei 429/5xx. Tageslimit lokal 300 Aufrufe; danach
  bricht der Dienst nur den einen Aufruf mit „Tageslimit erreicht“ ab.
- Idempotenz: Antwortzeilen haben feste UUIDv5-IDs (Quellzeile + Rolle);
  doppelte Verarbeitung nach Neustart legt nichts doppelt an.

Bei Ausfall: Verbindungs- und Netzfehler sind nie fatal. Die Schleife wartet
mit Backoff 2, 4, 8 … höchstens 60 s und loggt nur den Zustandswechsel
(„verbunden“/„getrennt“). Fehlertexte nennen nur die Fehlerart, nie URL,
Pfad oder Schlüssel. Ohne Netz bleibt die Rohzeile `neu` liegen und wird
später verarbeitet; ein abgebrochener Dienst hinterlässt höchstens
`laeuft`-Zeilen, die der nächste Start aufräumt.

## Gemessene Befunde (Chef, 2026-11-20)

- **WSL fährt im Leerlauf herunter** (hier nach etwa einer Minute ohne aktiven Prozess). Dabei halten auch alle Container an. Mit `restart: unless-stopped` starten sie beim nächsten WSL-Start von selbst wieder (beobachtet: alle drei Container „Up 15 seconds“ nach dem Wiederaufwachen).
- **Autostart:** Die geplante Aufgabe `AURORA-Start` (Nutzerebene, `RunLevel Limited`, auch im Akkubetrieb) startet bei der Anmeldung `conhost --headless wsl.exe …`. Der Prozess führt `docker compose up -d` aus und bleibt mit `exec sleep infinity` bestehen; das hält WSL wach. Gemessen: Nach `wsl --shutdown` und `Start-ScheduledTask` laufen WSL und API 150 Sekunden später ohne weitere Eingriffe, kein sichtbares Fenster. Der Compose-Start protokolliert nach `~/aurora-autostart.log` (in WSL).
- **Warum kein PowerShell in der Aufgabe:** Auf diesem System bleibt `powershell.exe` in einer geplanten Aufgabe schon beim Start hängen (eine einfache `-Command`-Aufgabe schrieb nichts; `cmd.exe` funktionierte sofort). Ursache nicht untersucht. Deshalb ruft die Aufgabe `wsl.exe` direkt.
- **Nicht getestet:** ein echter Windows-Neustart mit Anmeldung (nur `Start-ScheduledTask` nach `wsl --shutdown`), Verhalten bei zugeklapptem Deckel (dafür gibt es den Durchhalte-Modus des Nutzers), Verhalten ohne Netz.
- **Backup/Restore:** `scripts/backup.sh` und `scripts/restore_test.sh` wurden real ausgeführt (17 Tabellen, identische Zeilenzahlen); ein absichtlich abweichender Datensatz und ein ungültiger Datenbankname wurden korrekt abgelehnt. In WSL mit `AURORA_DOCKER="sudo docker"` aufrufen.
- **Health-Check:** `AURORA_DOCKER="sudo docker" python3 scripts/health.py` (alle acht Prüfungen ok). Ein Fehler im Skript (psql ohne `-U`/`-d`) wurde im echten Lauf gefunden und behoben.
