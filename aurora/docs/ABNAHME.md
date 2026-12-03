# AURORA – Abnahme (Stand 2026-11-20, Etappen E1–E11)

Maßstab: Master-Prompt Abschnitt 14. **Gemessen** = auf diesem PC ausgeführt, Ergebnis gesehen. **Nur getestet** = automatischer Test (Fake/Testdatenbank), nicht im Dauerbetrieb. **Offen** = nicht gebaut oder nicht geprüft.

## Infrastruktur

| Punkt | Stand | Beleg |
|---|---|---|
| WSL2 Ubuntu 24.04, systemd, Speichergrenze 6 GB | gemessen | `docs/INITIAL_SYSTEM_AUDIT.md` |
| Docker Engine, Compose | gemessen | Version 29.10.0 / v5.8.0, `hello-world` |
| Postgres 16.4, API, Worker als Container, healthy | gemessen | `docker ps`, Health-Check, alle 3 „healthy“ |
| API nur an `127.0.0.1:8000`, kein Docker-Socket, kein Root, feste Image-Tags | gemessen (Ports/Healthcheck), per Test (Compose-Eigenschaften) | `tests/test_docker_config.py` |
| Ressourcen | gemessen | alle drei Container zusammen etwa 140 MB RAM im Leerlauf |
| Migrationen 001–005, 17 Tabellen | gemessen | im Container angewendet |
| Backup + Wiederherstellungstest | gemessen | 17 Tabellen identisch; Abweichung und ungültiger DB-Name werden abgelehnt |
| Autostart nach Anmeldung, hält WSL wach | gemessen mit `Start-ScheduledTask` nach `wsl --shutdown` | **nicht** mit echtem Windows-Neustart getestet |
| Redis | bewusst nicht gebaut | Entscheidung in `PLAN-GESAMT.md` |
| LiteLLM | bewusst nicht gebaut, eigenes Gateway | Entscheidung in `PLAN-GESAMT.md` |

## Agenten

| Punkt | Stand |
|---|---|
| 9 Rollen mit Systemprompt, Konfiguration, Berechtigungen, Werkzeugen, Tests | nur getestet (Fake-Gateway); Prompts ohne Provider-/Modellnamen geprüft |
| Ende-zu-Ende CEO → Orchestrator → Developer → QA | nur getestet (Fake-Gateway, kein echter Modellaufruf) |
| QA übernimmt keine falschen Behauptungen | nur getestet |
| Monitor ohne LLM | nur getestet; `scripts/health.py` real ausgeführt, 8 Prüfungen ok |
| Agenten mit echtem Modell an einer echten Aufgabe | **gemessen (2026-11-21)**: CEO priorisierte die offenen Punkte dieses Berichts (V4.1 Flash, Klasse `architektur`, 1 Aufruf, 0,01 EUR); QA prüfte die CEO-Antwort gegen den Bericht (alle 5 Punkte mit Fundstelle, Urteil „bestanden“, fand eine Überzeichnung). Zuordnung per `assignee`, Ergebnis im Dashboard sichtbar |
| Fund aus dem Echtlauf: Denk-Modell verbrauchte das ganze Ausgabelimit ohne sichtbaren Text | behoben: leere Antwort ist ein Fehler (`leer`-Kennzeichen im Router), Limit 4096; QA-Aufgabe brauchte danach 3 Aufrufe (2 leer bei 4096 Token, 1 erfolgreich), Gesamtkosten 3 Cent. Ursache (Denk-Token) nicht weiter eingedämmt; offen: Denk-Aufwand des Modells begrenzen |
| Fund: Kostenberechnung rundet je Aufruf auf 1 Cent auf | tatsächlicher Preis eines Aufrufs ca. 0,2 Cent; das Budget ist dadurch konservativ (zu hoch gerechnet). Bewusst so, aber bei vielen Kleinaufrufen ungenau |

## Modell-Routing

| Punkt | Stand |
|---|---|
| Katalog und Preise aus öffentlichem OpenRouter-Katalog, Datum und Quelle in `config/` | gemessen (abgefragt 2026-11-20) |
| DeepSeek V4 Flash und V4.1 Flash antworten korrekt, über Anbieter mit Zero Data Retention | gemessen (echte Aufrufe, Kosten je etwa 0,002 Cent) |
| Kostenlose Modelle | **nicht nutzbar**: Gemma 4 und ling mehrfach HTTP 429 (Anbieter-Limit), Nemotron durch ZDR des Kontos ausgeschlossen |
| Routing nach Aufgabenklasse (Master-Prompt-Tabelle), Free nur bei verifiziertem Modell, „pausieren“/„manuell“ ohne Aufruf | nur getestet (Fake-Transport) |
| V4 Pro | entfernt (zu teuer, Nutzerentscheidung) |
| Fähigkeiten Tools/JSON/Bild einzeln geprüft | **offen** (nur Katalogangaben) |
| Claude nur über Abo, keine Anthropic-API | eingehalten: kein Anthropic-Schlüssel gesetzt; Fallback „manuell“ ruft nichts auf |

## Budget

| Punkt | Stand |
|---|---|
| Schwellen 15/20/22/25 EUR, Kill-Switch, Reserve 3 EUR, atomare Reservierung | nur getestet, inkl. parallelen Threads gegen echtes Postgres |
| Dashboard zeigt 22,00 EUR verbleibende Freigabe | gemessen |
| **Kill-Switch im Echtbetrieb mit echten Aufrufen bis zur Grenze** | **offen** (bewusst nicht mit echtem Geld getestet) |
| Provider-seitiges Limit | OpenRouter-Schlüssel hat 50 USD Gesamtlimit (geteilt mit dem Worker der Monteur-App) |

## Sicherheit

| Punkt | Stand |
|---|---|
| Login Argon2, Sitzungscookie HttpOnly/SameSite=Strict, CSRF, Sperre nach 5 Fehlversuchen, Sicherheits-Header | gemessen (echte Anfragen gegen den Container) |
| Alle `/api/*` ohne Login = 401; Einstellungen/Logs ohne Geheimnisse | gemessen |
| Pfad-Allowlist, Freigabepflicht, Rechte-Schutz, Audit nur anhängend (DB-Trigger) | nur getestet (inkl. Postgres) |
| Secret-Redaction im Log: Muster, URL-Passwörter, ReDoS-Zeitgrenze, Kürzung an Wortgrenze | nur getestet; Laufzeit gemessen (100 000 Zeichen ≈ 0 s) |
| QA-Werkzeuge: Programm-Allowlist, bereinigte Umgebung, redigierte Ausgabe | nur getestet |
| Symlink-Ausbruch in der Pfadprüfung | **offen** (Test läuft unter Windows ohne Administratorrechte nicht; in WSL nicht nachgeholt) |
| Cookie `Secure`-Flag | aus (Loopback ohne TLS); bei Zugriff über TLS-Proxy einschalten |
| Postgres-Container bekommt nur sein Passwort, nicht die API-Schlüssel | per Test und Compose |

## Wiederherstellung

| Punkt | Stand |
|---|---|
| Container starten nach WSL-Neustart von selbst | gemessen (alle drei „Up 15 seconds“ nach Wiederaufwachen) |
| Aufgaben-Wiederaufnahme nach Absturz (hängende RUNNING → RETRY_PENDING) | nur getestet |
| Backup/Restore | gemessen (siehe oben) |
| Echter Windows-Neustart, Deckel zu, Netzausfall | **offen** |

## Bekannte Grenzen

- 24/7 gilt nur bei eingeschaltetem, angemeldetem PC mit Netz; WSL fährt ohne Autostart im Leerlauf herunter.
- Die Dashboard-Oberfläche ist für iPad/Laptop gedacht, nicht für das Handy.
- Agentenausführung ist nur mit `AURORA_AGENTS_ENABLED=1` aktiv (derzeit in der lokalen `.env` gesetzt); Agenten erzeugen keine Folgeaufgaben, es gibt noch keine automatische Kette CEO → Orchestrator → Developer → QA im Echtbetrieb. Der Developer kann noch keine Dateien schreiben.

## Offene Etappe

**E12 OpenHands-Adapter** (Master-Prompt Abschnitt 10): nicht begonnen. Erfordert aktuelle OpenHands-Dokumentation, ein Wegwerfprojekt und einen gekapselten Ausführungsdienst ohne Docker-Socket in normalen Agentencontainern.

## Nachtrag 2026-11-21 (nach E5c und E14)

| Punkt | Stand |
|---|---|
| Denk-Aufwand je Aufgabenklasse (`aus`/`niedrig`/`standard`), V4.1 Flash steuerbar | gemessen: QA-Aufgabe 1 Aufruf statt 3, 12 s statt 40 s, 1194 statt 4096 Ausgabe-Token |
| Symlink-Ausbruch in der Pfadprüfung | gemessen unter Linux (WSL): 38 Tests, 0 übersprungen |
| Kette Orchestrator → Research → QA → CEO im Echtbetrieb | gemessen: Elternaufgabe `COMPLETED`, 3 Schritte, Gesamtkosten 0,03 EUR, ca. 80–105 s |
| Fund: Orchestrator lieferte Fließtext statt JSON-Plan (Prompt verlangte kein Format, Worker-Tests nutzten einen vorgefertigten Plan) | behoben: Prompt mit Schema und Beispiel; Konsistenztest gegen den Plan-Prüfer. Der Prüfer lehnte den Fließtext korrekt ab (Elternaufgabe `FAILED`, keine Teilaufgaben) |
| Fund: Vorgänger-Ergebnisse wurden bei 6000 Zeichen still abgeschnitten, QA meldete „abgeschnittene Dokumente“ | behoben: 12000 Zeichen und sichtbarer Kürzungsvermerk; Eingabelimits CEO/QA/Security angehoben |
| QA widerspricht dem CEO bei veralteter Aussage | beobachtet (Urteil „nicht bestanden“, weil der Bericht inzwischen Punkt 1 als gemessen führte) |
| Plan-Prüfer: höchstens 6 Schritte, nur erlaubte Agenten, Zyklen, Kostenobergrenze 0,30 EUR, höchstens 30 offene Aufgaben, Idempotenz | nur getestet (inkl. Postgres) |
| Developer schreibt Dateien, Tests laufen in Sandbox | **offen** (E15) |
| OpenHands | **offen** (E12) |

## Nachtrag 2026-11-21 (E15 Sandbox, Developer)

| Punkt | Stand |
|---|---|
| Developer-Agent schreibt Dateien, committet auf eigenem Branch, Tests laufen in der Sandbox | **gemessen**: Aufgabe „rabatt.py + Tests“ → `COMPLETED`, 1 Modellaufruf (1 Cent, 10 s), Commit `f8e1026` auf Branch `aurora/f340b941`, `pytest` in der Sandbox: 8 passed |
| Sandbox: `network_mode: none`, Root-FS schreibgeschützt, Workspace nur lesend gemountet, Wegwerfkopie ohne `.git`, Testcode als UID 10001 | **gemessen** (`docker inspect`; Linux-Angriffstest in WSL: Testcode kann weder Jobs-Verzeichnis noch `.git/config` beschreiben); `.git/config` des echten Workspace unverändert |
| Runner-Capabilities | `SETUID`, `SETGID`, `CHOWN`, `KILL`, `DAC_OVERRIDE` nur im Runner-Prozess (root); der Testcode hat nach `setuid` keine |
| Fund: Sicherheitsreview – Testcode hätte `.git/config` beschreiben und damit spätere Git-Aufrufe des Workers manipulieren können | behoben (Workspace `:ro`, Kopie ohne `.git`, Git des Workers zusätzlich gehärtet: `core.fsmonitor=false`, keine System-/Nutzerkonfiguration) |
| Fund: Sicherheitsreview – gemeinsame UID, offene Rechte im Arbeitsbaum, Hintergrundprozesse | behoben (Kind-UID 10001, Arbeitsbaum 0700 + chown, nach jedem Job alle Prozesse der Kind-UID beendet) |
| Fund: Runner scheiterte im Container mit `PermissionError` (root ohne `DAC_OVERRIDE`) | behoben; im Test (Windows) nicht auffindbar, erst im Containerlauf sichtbar |
| Fund: `ModuleNotFoundError: sandbox` im Worker-Image (COPY fehlte) | behoben; Test prüft jetzt, dass jedes importierte eigene Paket im Dockerfile kopiert wird |
| Fund: Developer wiederholte bei nicht erreichbarer Sandbox die Aufgabe 3× (3 bezahlte Aufrufe) | behoben: Herzschlag-Prüfung **vor** dem Modellaufruf, `SANDBOX_UNAVAILABLE` ist eine Sperre ohne Retry |
| Grenzen der Sandbox | Alle Projekte liegen in einem gemeinsamen Volume (lesbar); Testcode kann innerhalb von Zeit/Speicher/Prozesslimits beliebig rechnen; keine Netzfilterung nötig (kein Netz). Der Runner läuft als root mit fünf Capabilities, das ist die Vertrauensgrenze |
| Tests | 876 passed, 5 skipped (Symlink unter Windows, In-Memory-only) gegen echtes Postgres |
| OpenHands (E12) | **offen**, nicht begonnen |
