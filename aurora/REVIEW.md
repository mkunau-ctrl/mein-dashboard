# REVIEW B2 – Brücken-Dienst (Worker-Bericht)

Stand: 2026-11-22, Branch `worker/bruecke-b2-dienst`. Gebaut wurde der Plan
`docs/PLAN-B2-bruecke-dienst.md` (T1–T5), Vorbild
`docs/DASHBOARD-ANBINDUNG.md`/`core/dashboard_sync.py`. Kein Push, kein Merge,
kein Deploy; keine echten Netzaufrufe (OpenRouter/Supabase), kein echtes
`claude`, keine `.env*`-Datei gelesen, keine neuen Pakete, Docker/Compose/
`config/` unberührt.

## Commits

- `b6c0206` B2: Kern
- `adfd4bd` B2: DeepSeek-Teil
- `4597a46` B2: Claude-Lauf
- `b2c0f01` B2: Dienst
- (dieser Commit) B2: Start und Doku

## Gemessen (Windows, Worker)

- `.venv/Scripts/python -m pytest -o addopts=''` → **927 passed, 98 skipped**
  in 39 s (vorher 839/89; +88 bestanden, +9 übersprungen).
- `.venv/Scripts/python -m ruff check .` → **All checks passed.**
- Neue Tests: 88 bestanden – 86 in acht `tests/test_bruecke_*.py`-Dateien
  plus 2 in `tests/test_betrieb_skripte.py`. Übersprungen: 8 Postgres-Tests
  (kein `AURORA_TEST_DB_URL` im Worker) und 1 Symlink-Test (Windows-Recht
  fehlt in der Testumgebung).
- Die Postgres-Integrationstests (`tests/test_bruecke_store_pg.py`,
  Schema `tests/fixtures/bruecke_schema.sql`) wurden **nicht ausgeführt**;
  das ist laut Auftrag Sache des Chefs.

## Was gebaut ist

- `bruecke/config.py`: Parser für `.env.bruecke`/`.env` (Hochkommas,
  Kommentare, `export`, CRLF), Pflichtvariablen mit Meldung nur über Namen,
  `TALKME_OPENROUTER_KEY` als Alternative, Tageslimit/Projektwurzel/
  Datenordner optional; `arbeitsverzeichnis()` prüft
  `[A-Za-z0-9_-]{1,60}`, `..`/absolute Pfade/Backslashes, `resolve()` unter
  der Wurzel (Symlink-Ausbruch), Existenz und leeres Projekt.
- `bruecke/store.py`: `BrueckeStore`-Protocol, `FakeBrueckeStore`,
  `PostgresBrueckeStore` (faule Verbindung, `prepare_threshold=None`,
  Timeout 10 s, `autocommit`, `sslmode` aus der URL, alle Abfragen mit
  `user_id`, `on conflict do nothing`, Fehler nur als Fehlerart).
- `bruecke/openrouter.py`: Request wie geplant (Modell, `reasoning` aus,
  `provider.zdr`, Temperatur 0.2, max_tokens je Aufgabe), 60 s, ein
  Wiederholungsversuch bei 429/5xx, Tageslimit in `nutzung.json` (nur
  Datum/Anzahl; kaputte Datei blockiert nicht).
- `bruecke/prompt_bau.py`: deutscher Systemprompt (untrusted-Regel),
  Rohtext `wrap_untrusted("bruecke-roh")`, Verlauf redigiert/gekürzt
  (6 × 800), Ausgabe ohne Vorrede/Zaun, nur Prompt-Text.
- `bruecke/zusammenfassung.py`: festes JSON, tolerantes Parsen
  (Zaun/Text drumherum), strenge Typprüfung, ≤8 Fragen, je ≤300 Zeichen,
  `vorlesetext` ohne Markdown, ≤120 Wörter, Fragen nummeriert; ein
  Reparaturversuch, danach Regel-Rückfall (erste Sätze + Sätze mit `?`);
  Claude-Antwort und Modellausgabe werden redigiert.
- `bruecke/claude_lauf.py`: `claude -p --output-format json
  --permission-mode plan [--resume]`, Prompt ausschließlich über stdin,
  Arbeitsordner geprüft, Zeitlimit 20 min mit Prozessbaum-Beendigung,
  Ausgabe auf 60 000 Zeichen, `FakeClaudeLauf`.
- `bruecke/dienst.py`: Polling 2 s, Backoff 2 → 60 s, zehn Zeilen je Zyklus,
  eine Aufgabe zur Zeit; Regeln 1–6 einschließlich Auto-Senden,
  Steuerzeilen-Prüfung (gleiche Sitzung, Status `entwurf`/`bereit`),
  Abbrechen (auch **während** eines Laufs: der Claude-Aufruf läuft in einem
  Thread, die Schleife prüft alle 2 s auf `abbrechen`), Neustart-Aufräumen,
  feste UUIDv5-IDs, Redaction aller geschriebenen Texte.
- `bruecke/start.py` + `scripts/bruecke_dienst.py` (runpy-Starter) und
  `scripts/bruecke-start.ps1` (Hintergrund, Log, kein Autostart);
  `docs/BETRIEB.md` Abschnitt 12, `docs/PROJEKT-LOG.md`, Plan-Checkboxen.

## Abweichungen / Entscheidungen

1. **Starter per `runpy`:** `tests/test_docker_config.py` verlangt für jedes
   Paket, das `scripts/*.py` statisch importiert, ein `COPY` im Dockerfile.
   `bruecke` gehört laut Plan **nicht** ins Image (Windows-Dienst), und
   Docker durfte nicht angefasst werden. Darum liegt die Startlogik in
   `bruecke/start.py`; `scripts/bruecke_dienst.py` ruft sie per
   `runpy.run_module` auf. Der geforderte Startbefehl
   (`python -m scripts.bruecke_dienst`) bleibt gleich.
2. **Abbrechen während eines Laufs:** zusätzlich zum Plan-Pfad (Steuerzeile
   wird im nächsten Zyklus verarbeitet) pollt `_sende` während des
   Claude-Laufs alle 2 s nach einer `abbrechen`-Zeile derselben Sitzung und
   beendet den Prozess. Ein Test mit blockierendem Fake deckt das ab.
3. **Systemzeilen-IDs:** „Dienst neu gestartet“ und „abgebrochen“ haben
   feste UUIDv5-IDs (kein Duplikat bei Wiederholung); Fehlerzeilen bekommen
   die Fehlerart im ID-Schlüssel.
4. **Leere Claude-Ausgabe** (`result` leer) gilt als Fehler, damit die
   Datenbank-Check `char_length(text) >= 1` nicht verletzt wird.

## Offen (Chef)

- Postgres-Tests mit `AURORA_TEST_DB_URL` ausführen.
- Abnahme gegen echte Supabase (Rolle `bruecke_sync`), echtes DeepSeek und
  echtes `claude -p` im Planmodus; Zugriffstest, dass `bruecke_sync` nur
  `bruecke_*` sieht.
- Autostart bewusst nicht eingerichtet (laut Plan Sache des Chefs).
