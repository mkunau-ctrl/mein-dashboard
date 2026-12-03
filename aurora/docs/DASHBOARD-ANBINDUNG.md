# AURORA im „Mein Dashboard“ – Stand und Plan (2026-11-21)

**Wunsch des Nutzers (wörtlich sinngemäß):** Im normalen Dashboard (Handy) soll es einen Bereich mit den einzelnen KIs geben, die man anklicken kann. Dort sieht man den Status, die Aufgaben, kann mit ihnen chatten und sieht live, wie die Aufgaben verteilt werden. Entscheidung: **in sein Dashboard einbauen** (nicht Tailscale).

## Architektur (nur ausgehende Verbindungen, keine offenen Ports am Laptop)

```
Handy -> Mein Dashboard (GitHub Pages, supabase-js, Login per Magic-Link)
              | liest per RLS; legt NUR neue Chatnachrichten/Aufträge an
          Supabase "mein-dashboard" (vogztxoaqbnuciboughd), Tabellen aurora_*
              ^ schreibt/liest als DB-Rolle aurora_sync (nur aurora_*)
AURORA-Worker (Laptop, Docker) -- Sync-Schleife alle ~4 s (E16)
```

## Erledigt (2026-11-21)

- Migration `mein-dashboard/supabase/migrations/2026-11-21-aurora.sql` (Worktree `C:\Users\PC\Projekte\mein-dashboard-aurora`, Branch `aurora-modul`, von `main`; **noch nicht committet/gepusht**) ist **auf Supabase angewendet**:
  - Tabellen `aurora_agenten`, `aurora_aufgaben`, `aurora_ereignisse`, `aurora_status`, `aurora_chat`, `aurora_auftraege` (alle mit `user_id`, RLS an).
  - Nutzer darf lesen; Chat (`rolle='nutzer'`, `status='neu'`) und Aufträge (`status='neu'`) nur NEU anlegen, Agent nur aus der Liste ceo/orchestrator/research/developer/qa/visual/memory/security. Antworten/Status schreibt nur AURORA.
  - DB-Rolle `aurora_sync` (nosuper, nobypassrls) mit Zugriff **nur** auf `aurora_*`; gemessen: `expenses`, `notizen`, `todos`, `projekt_notizen` -> `InsufficientPrivilege`.
  - Realtime-Publikation enthält agenten, aufgaben, ereignisse, status, chat.
- Verbindung in `aurora/.env`: `AURORA_DASHBOARD_DATABASE_URL` (Pooler `aws-1-eu-west-1.pooler.supabase.com:6543`, Transaction-Mode -> psycopg mit `prepare_threshold=None`) und `AURORA_DASHBOARD_USER_ID=df0b24a6-6a74-4830-995c-84015161dcc3`. Verbindungstest ok (Lesen/Schreiben `aurora_status`).

## Erledigt – E16 Sync-Dienst in AURORA (2026-11-21)

`core/dashboard_sync.py` läuft als eigener daemon-Thread im Worker und ist nur
aktiv, wenn `AURORA_DASHBOARD_DATABASE_URL` **und** `AURORA_DASHBOARD_USER_ID`
gesetzt sind (`AURORA_DASHBOARD_SYNC_S`, Standard 4 s, 2–60). Plan und
Teststand: `docs/PLAN-E16-dashboard-sync.md`, `docs/PROJEKT-LOG.md`,
`docs/BETRIEB.md` Abschnitt 11.

- Push: Agentenstatus (aus lokalen Aufgaben und `model_calls`), Aufgaben
  (Eltern/Kind, gekürzt, redigiert), Ereignisse, Budget/Gesundheit; alle
  Schreibzugriffe sind Upserts mit `user_id`. Antworttexte werden nicht
  doppelt als Ereignis übertragen.
- Pull: `aurora_chat` (status `neu`) wird zur Aufgabe für den Agenten
  (Verlauf als untrusted-Daten, `creator=user:dashboard`, Idempotency-Key
  `chat:<id>`), Antworten als Zeile `rolle='agent'` mit fester UUIDv5 je
  Aufgabe; `aurora_auftraege` (status `neu`) wird zur Aufgabe (Standard
  Orchestrator, Idempotency-Key `auftrag:<id>`).
- Grenzen: Nachricht 1–4000 Zeichen, höchstens 10 neue Aufgaben (Chat und
  Aufträge gemeinsam) je 10 Minuten, `max_open_tasks` wird beachtet,
  Netzfehler sind nie fatal (Backoff 4–120 s), Logs und Fehlertexte ohne
  Zugangsdaten.

Noch offen ist die Abnahme gegen das lokale Test-Postgres und die echte
Supabase (Status sichtbar, Chatzeile per SQL → Aufgabe → Antwortzeile,
Rechte von `aurora_sync`).

## Offen

1. **F1 – Frontend-Modul `ki`** im Dashboard (Worker baut im Worktree, ich prüfe mit Mock-Harness + echten Daten):
   - `#/ki` Übersicht (Budget, Gesundheit, 8 Agentenkarten mit Status/aktueller Aufgabe/Kosten), `#/ki/agent/<name>` (Chat + Aufgabenliste), `#/ki/verteilung` (Aufgabenbäume Eltern -> Schritte, Ereigniszeitleiste, Ergebnis je Aufgabe).
   - Daten live per Realtime, Fallback Polling 10 s. Alles escaped (`textContent`), keine Inline-Skripte.
   - Navigation: 6. Tab „KI“ oder Ersatz eines Tabs (am Handy-Layout prüfen); Registrierung `js/app.js`.
   - Reine Logik in eigenen Dateien mit `node:test` (Baumbau, Chat-Zustände, Status-Farben).
2. Nach Prüfung: **auf `main` mergen und pushen** (Arbeitsweise dieses Projekts: direkt `main`, Push durch den Controller; schlägt der Push fehl, pusht der Nutzer mit `!git push`). Der unfertige Branch `redesign` bleibt unberührt, das Modul ist so gebaut, dass es später mit wenig Aufwand auch dort funktioniert (nur `js/module/ki/`, `css`-Datei, eine Registrierungszeile, ein Nav-Eintrag).
3. Pflichten laut Dashboard-`CLAUDE.md`: nach jeder Änderung Log-Eintrag in `projekt_notizen` (Projekt `vogztxoaqbnuciboughd`, `user_id` explizit), `docs/PROJEKT-LOG.md` und `CLAUDE.md` des Dashboards aktualisieren.

## Sicherheitsüberlegungen

- Wer Zugriff auf das Supabase-Login (Magic-Link der Mail) hat, kann den Agenten Aufgaben geben. Das ist dasselbe Vertrauensniveau wie das Dashboard selbst. Begrenzt durch Budgetsperre (25 EUR), Plan-Prüfer, Sandbox, Rechte-Manager. Zusätzlich Chat-Rate-Limit.
- Antworten/Ergebnisse landen in der Cloud-Datenbank (eigenes Supabase des Nutzers). Vor dem Hochladen mit `core.logging.redact` filtern und kürzen; keine Zugangsdaten.
- Der Passwortwert der Rolle `aurora_sync` steht nur in `aurora/.env` (git-ignoriert).

## Dateien/Pfade zum Weiterarbeiten

- AURORA-Repo: `C:\Users\PC\Projekte\aurora` (master, lokal). Stack-Skript `scripts/wsl-stack-up.sh`. Dashboard-Login von AURORA: `.admin-passwort.txt`.
- Dashboard-Worktree: `C:\Users\PC\Projekte\mein-dashboard-aurora` (Branch `aurora-modul`). Hauptrepo `C:\Users\PC\Projekte\mein-dashboard` steht auf `redesign` (nicht anfassen).
- Supabase-Abfragen: `node C:\Users\PC\sbq2.mjs "<sql>"` mit `SB_REF=vogztxoaqbnuciboughd` (Token in `~/.supabase-token`).
