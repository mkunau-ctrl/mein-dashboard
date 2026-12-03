# AURORA

Lokales Multi-Agenten-System. Grundlage ist der Master-Prompt in
`docs/AURORA_Master_Prompt_Claude.md`, die Etappen stehen in `docs/PLAN-GESAMT.md`.

## Entwickeln/Testen

Voraussetzungen: Python 3.12 unter Windows, Git. Docker wird nur in WSL genutzt
und ist für Tests nicht erforderlich.

```bash
# Einmalig: virtuelle Umgebung und Pakete
python -m venv .venv
.venv/Scripts/python -m pip install pydantic pydantic-settings pyyaml pytest ruff

# Tests (nur In-Memory, keine Datenbank nötig)
.venv/Scripts/python -m pytest -q

# Lint
.venv/Scripts/python -m ruff check .
```

Optional lassen sich die Datenbanktests mit `AURORA_TEST_DB_URL` gegen ein
echtes Postgres ausführen (markiert `@pytest.mark.db`); sie laufen nicht
standardmäßig und werden vom Chef in WSL gestartet.

## Konfiguration

Einstellungen kommen aus Umgebungsvariablen oder einer lokalen `.env`
(git-ignoriert). Vorlage: `.env.example`.

| Variable | Zweck |
| --- | --- |
| `DATABASE_URL` | Postgres-Verbindung |
| `OPENROUTER_API_KEY` | OpenRouter-Zugang |
| `DEEPSEEK_API_KEY` | DeepSeek-Zugang |
| `AURORA_API_TOKEN` | Zugang zur AURORA-API |
| `AURORA_BUDGET_EUR` | Monatsbudget in EUR (Standard 25) |
| `AURORA_SESSION_SECRET` | Signatur der Sitzungscookies (zufällig, lang) |
| `AURORA_ADMIN_PASSWORD_HASH` | Argon2-Hash des Dashboard-Passworts |
| `AURORA_API_HOST` | Bindeadresse der API (Standard `127.0.0.1`) |
| `AURORA_API_PORT` | API-Port (Standard `8000`) |
| `AURORA_COOKIE_SECURE` | `Secure`-Flag der Cookies (`1`/`0`) |
| `AURORA_API_CONTAINER` | erlaubt `0.0.0.0` **nur** im Container |
| `AURORA_LOGIN_MAX_ATTEMPTS` | Fehlversuche bis zur Sperre (Standard 5) |
| `AURORA_LOGIN_WINDOW` / `AURORA_LOGIN_LOCKOUT` | Zeitfenster/Sperre in Sekunden |

Geheime Werte werden in `Settings.safe_dump()` und in den Logs maskiert.

## Dashboard-API (Etappe E9)

Passwort-Hash erzeugen (das Passwort wird nur interaktiv gelesen und nie
gespeichert):

```bash
.venv/Scripts/python -c "import getpass, argon2; print(argon2.PasswordHasher().hash(getpass.getpass()))"
```

Sitzungsgeheimnis erzeugen:

```bash
.venv/Scripts/python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Beide Werte in die lokale `.env` legen, dann starten:

```bash
.venv/Scripts/python -m dashboard.backend.bootstrap
```

Standardmäßig lauscht die API nur auf `127.0.0.1:8000`. Ohne gültige Sitzung
antworten alle Endpunkte außer `/health` und `/api/login` mit `401`; jeder
Schreibaufruf braucht zusätzlich den Header `X-CSRF-Token` (Wert aus der
Login-Antwort). Freigaben entscheidet ausschließlich die Nutzer-Sitzung,
niemals ein Agenten-Token. Der Logs-Endpunkt liefert nur redigierte Zeilen.

### Docker (nur Dateien, Start durch den Chef in WSL)

`infrastructure/docker/Dockerfile` und `docker-compose.yml` beschreiben
`aurora-api`, `aurora-worker` und `postgres:16.4`. Es gibt keinen
Docker-Socket, kein Redis und keine veröffentlichte Portbindung außer
`127.0.0.1:8000`. Geheimnisse kommen über die git-ignorierte `.env` im
Projektwurzelverzeichnis (`env_file`); die Compose-Datei enthält keine Werte.

Im Container lauscht die API auf `0.0.0.0`, weil Docker den veröffentlichten
Loopback-Port sonst nicht erreicht. Erreichbar bleibt sie ausschließlich über
`127.0.0.1:8000` des Hosts; `ApiSettings` lässt `0.0.0.0` nur mit
`AURORA_API_CONTAINER=1` zu.

Der `aurora-worker` führt in E9 deterministische Aufräumzyklen aus
(hängende Aufgaben via Recovery, abgelaufene Freigaben, Budgetzustand,
Heartbeat) und ruft kein Modell auf. Die Zuordnung Aufgabe → Agent für die
Agentenausführung ist noch offen (siehe Projekt-Log).
