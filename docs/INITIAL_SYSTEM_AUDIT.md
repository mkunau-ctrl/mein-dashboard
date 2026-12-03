# AURORA – Initiales Systemaudit (Phase 0)

Stand: 2026-11-20. Nur gelesen, nichts installiert oder verändert. Keine Schlüsselwerte ausgelesen.

## Messwerte

| Punkt | Wert |
|---|---|
| Gerät | Lenovo 83FS (Laptop, Akku vorhanden) |
| Windows | 11 Pro, Build 26200 |
| CPU | Intel Core i5-12500H, 12 Kerne / 16 Threads |
| RAM | 15,7 GB gesamt, zum Messzeitpunkt 6,2 GB frei |
| GPU | Intel Iris Xe (integriert, 2 GB geteilt), keine dedizierte GPU |
| Speicher | 1-TB-SSD, C: 618 GB frei |
| Virtualisierung | Hypervisor aktiv (`HypervisorPresent = True`); die Firmware-Abfrage meldet `False`, was bei aktivem Hypervisor meist nur die Abfrage ist, nicht der Zustand |
| WSL | WSL 2.6.3.0 (Kernel 6.6.87.2) **installiert, aber keine Linux-Distribution** |
| Docker | **nicht installiert** |
| Git | 2.55.0 vorhanden |
| Python | 3.12 vorhanden (`C:\Users\PC\AppData\Local\Programs\Python\Python312`) |
| Node | v24.15.0 vorhanden |
| Ollama | nicht installiert (nicht gefordert) |
| Zugänge als Umgebungsvariable | `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`: jeweils **nicht gesetzt** (gut für `SUBSCRIPTION`; OpenRouter/DeepSeek-Schlüssel müssen später in eine `.env` im AURORA-Ordner) |
| Kollision mit anderen Projekten | `Projekte\aurora` enthält nur `README.md` und `docs/`. Keine Kollision. |

Nicht geprüft: Windows-Feature-Abfrage (`Get-WindowsOptionalFeature`) schlug mit einem Parameterfehler fehl, weil ich sie falsch aufgerufen habe. Das ist für den Start nicht nötig, weil `wsl --version` bereits ein funktionierendes WSL 2 zeigt.

## Bewertung

1. **Machbar, aber knapp bei Dauerbetrieb.** 16 GB RAM, davon im Alltag nur etwa 6 GB frei. Docker + Postgres + OpenHands + Core brauchen im Leerlauf etwa 3–5 GB. Ohne Begrenzung der WSL-Speichergröße geht das zu Lasten des Windows-Betriebs (Chrome, Claude Code).
2. **Laptop ist kein Server.** „24/7“ heißt: Netzteil, Energieeinstellungen (kein Standby) und Neustart-Verhalten müssen bewusst gesetzt werden. Der vorhandene „Durchhalte-Modus“ (energiesparer-modus) lässt Jobs bei zugeklapptem Deckel weiterlaufen und passt dazu.
3. **Keine GPU nötig.** Alle Modelle laufen über APIs (OpenRouter, DeepSeek). Lokale Modelle sind ausdrücklich nicht Teil des Plans.
4. **Docker-Weg:** Empfehlung **Docker Engine direkt in WSL-Ubuntu** statt Docker Desktop. Gründe: weniger RAM, kein zusätzlicher Windows-Dienst, kein Docker-Socket auf Windows-Seite (passt zur Sicherheitsregel „kein Agent am Docker-Socket“). Nachteil: etwas mehr Handarbeit. Docker Desktop bleibt als Rückfall.
5. **Speicherbegrenzung:** In `%UserProfile%\.wslconfig` setzen: `memory=6GB`, `processors=6`, `swap=4GB`. Das ist eine Änderung an der Windows-Seite und wird erst mit Zustimmung gemacht.

## Was für Phase 1 nötig ist und von mir allein nicht geht

- `wsl --install -d Ubuntu-24.04` und das Aktivieren von Features braucht **Administratorrechte** (UAC-Abfrage am Laptop) und kann einen Neustart verlangen. Du sitzt über Fernzugriff am iPad; die UAC-Abfrage erscheint nur am Laptop.
- Dasselbe gilt für Docker Desktop, falls wir doch diesen Weg nehmen.

## Offene Entscheidungen (mit meiner Empfehlung)

| Frage | Empfehlung |
|---|---|
| Docker Desktop oder Docker Engine in WSL? | Docker Engine in WSL (siehe oben) |
| Wann installieren? | Erledigt, ohne Admin nötig |
| Wer baut den Core? | Worker (DeepSeek) nach meinem Plan; ich prüfe. Kein eigener Claude-Subagent |
| OpenRouter-/DeepSeek-Schlüssel | eigener Schlüssel nur für AURORA mit Ausgabenlimit, in `.env` (nie im Chat) |

## Nächster Schritt

Phase 1 ist erledigt (siehe unten). Weiter mit Phase 2 (Backend-Grundlage): Core, Budgetmanager und Queue als Plan, danach baut der Worker.

---

## Phase 1 – Basisumgebung (umgesetzt 2026-11-20, ohne Administratorrechte)

Die Sitzung hatte keine Admin-Rechte. Es war auch keine nötig: WSL 2 war schon da, die Distribution lässt sich als normaler Nutzer installieren.

| Schritt | Ergebnis (gemessen) |
|---|---|
| `wsl --install -d Ubuntu-24.04 --no-launch` | Ubuntu 24.04.5 LTS, WSL-Version 2 |
| Nutzer `aurora` (Standardnutzer in WSL, sudo ohne Passwort nur innerhalb der WSL-VM) | angelegt, `scripts/wsl-basis.sh` |
| systemd | aktiv (`systemctl is-system-running` = running) |
| `%UserProfile%\.wslconfig` | neu: `memory=6GB`, `processors=6`, `swap=4GB`; WSL meldet 5,9 GB |
| Docker Engine (offizielles Docker-Repository) | 29.10.0, Compose v5.8.0, Dienst aktiviert, `hello-world` läuft; `scripts/wsl-docker.sh` |

Entscheidungen:
- Kein Docker Desktop (siehe Bewertung). Der Docker-Socket liegt nur in der WSL-VM; Nutzer `aurora` ist **nicht** in der Gruppe `docker`, Zugriff nur über `sudo` (Sicherheitsregel „kein normaler Agent am Docker-Socket“).
- Windows-Sicherheitsfunktionen, Firewall und Defender wurden nicht angefasst.
- Das Ubuntu läuft nur, solange WSL aktiv ist; für Dauerbetrieb braucht Phase 8 einen Autostart (geplante Aufgabe), der noch nicht eingerichtet ist.
