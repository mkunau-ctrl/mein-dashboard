# Obsidian-KI-System Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (Mark hat "weiter machen" gesagt, Umsetzung inline in dieser Session).

**Goal:** Obsidian-Vault als Gedächtnis für KI-Automationen (Kunden, Gespräche), automatischer Abgleich mit Supabase und Telegram-Bot für Status, Erinnerungen und Freigaben.

**Architecture:** Reine Logik in `*-logik.js` (getestet mit `node --test`), dünne `.mjs`-Skripte für Supabase/Dateisystem/Telegram. Supabase bleibt Quelle für Firmen und Anrufe; der Vault bekommt `Kunden/` und `Gespräche/` einseitig (nur ein markierter Block wird überschrieben). Telegram per Long Polling, kein offener Port.

**Tech Stack:** Node (ESM), `@supabase/supabase-js`, `dotenv`, Windows-Aufgabenplanung (PowerShell).

**Spec:** `docs/superpowers/specs/2026-12-02-obsidian-ki-system-design.md`

## Global Constraints

- Alle Texte für Mark auf Deutsch.
- Keine Schlüssel/Token im Repo oder Vault; nur `automatisierung/.env` (git-ignoriert).
- Nichts löschen (weder Vault-Dateien noch Supabase-Zeilen).
- Live-Assistent und Mithören bei echten Anrufen bleiben ungeschaltet.
- `USER_ID = df0b24a6-6a74-4830-995c-84015161dcc3`, Projekt `vogztxoaqbnuciboughd`.
- Migrationen ohne `drop`/`revoke`.

## Review Focus

- Firmenname mit Sonderzeichen (`/`, `:`, `?`, `"`) → sicherer Dateiname.
- Marks Text unterhalb des Markierungsblocks bleibt beim erneuten Export erhalten.
- Fremde Chat-ID schreibt an den Bot → wird ignoriert, keine Antwort.
- `/erinnere` ohne Text oder ohne Datum → Hinweis statt Fehler/leerer Eintrag.
- Firma nicht gefunden / mehrere Treffer bei `/firma`.

## Dateien

- `automatisierung/obsidian-kunden-logik.js` (+ `test/obsidian-kunden.test.js`): Kundenblock, Gesprächsnotiz, Mischen.
- `automatisierung/obsidian-kunden.mjs`: Lauf (Supabase → Vault), `--trocken`.
- `automatisierung/aufgaben-registrieren.ps1`: Windows-Aufgaben.
- `supabase/migrations/2026-12-02-freigaben.sql`: Tabelle `freigaben`.
- `automatisierung/telegram-bruecke/logik.js` (+ `test/telegram-logik.test.js`): Befehle parsen, Texte formatieren.
- `automatisierung/telegram-bruecke/bruecke.mjs`: Polling, Senden, Freigabe-Knöpfe.
- Vault (außerhalb Repo): `Kunden/`, `Gespräche/`, `KI-Automationen/`, `Inbox/`, `Startseite.md`, `Projekte/_Index.md`.

### Task 1: Kunden-Logik

**Interfaces — Produces:** `kundenDateiName(firma: string): string`, `baueKundenBlock(firma, anrufe): string`, `mischeKundenNotiz(bestehend: string|null, block: string, firma): string`, `gespraechDateiName(anruf, firma): string`, `baueGespraechNotiz(anruf, firma): string`; Konstanten `BLOCK_START`, `BLOCK_ENDE`.

- [ ] Test schreiben (`test/obsidian-kunden.test.js`): `kundenDateiName('Müller/Söhne: GmbH?')` enthält keines von `/\:?"*<>|`; `mischeKundenNotiz` ersetzt nur den Block und behält Text davor/danach; ohne Bestand entsteht Kopfzeile + Block; Block enthält Telefon, Status, nächsten Schritt, Anrufe absteigend nach Datum; `baueGespraechNotiz` enthält `[[Kunden/<Firma>]]`-Link.
- [ ] Rot laufen lassen (`node --test test/obsidian-kunden.test.js`).
- [ ] Implementieren; Block zwischen `<!-- dashboard:start -->` und `<!-- dashboard:ende -->`.
- [ ] Grün, committen (nur auf Marks Wunsch pushen).

### Task 2: Kunden-Export-Skript

**Interfaces — Consumes:** Task 1. **Produces:** `node automatisierung/obsidian-kunden.mjs [--trocken]`.

- [ ] Skript liest `akquise_firmen` und `akquise_anrufe`, schreibt `Kunden/<Firma>.md` und `Gespräche/<Datum> <Firma>.md` (letzte erstellt; vorhandene Gespräche werden nicht überschrieben). `--trocken` zeigt nur an.
- [ ] Trockenlauf gegen Marks Vault, dann echter Lauf.

### Task 3: Vault umbauen

- [ ] Ordner `Kunden`, `Gespräche`, `KI-Automationen`, `Inbox` anlegen.
- [ ] `Startseite.md` als kurzer Index mit „Wann laden“; `Projekte/_Index.md` mit je einer Zeile pro Projekt (nur Datei-Liste, nichts löschen); Steckbriefe für `kaltakquise`, `mein-dashboard-aurora`, `gespraechs-rekorder`.

### Task 4: Automatik

- [ ] `aufgaben-registrieren.ps1`: Aufgabe „MeinDashboard-ObsidianSync“ alle 15 Min (`obsidian-sync.mjs`, dann `obsidian-kunden.mjs`), Aufgabe „MeinDashboard-Telegram“ bei Anmeldung (`bruecke.mjs`); nur Benutzerebene, `-WhatIf`-Schalter.
- [ ] Mark führt das Skript einmal aus (Aufgabenplanung wird nicht von mir verändert).

### Task 5: Freigaben

- [ ] Migration `freigaben(id, user_id, agent, aktion, text, status offen|ja|nein, erstellt_am, entschieden_am, telegram_msg_id)` mit RLS `user_id = auth.uid()`; anwenden.

### Task 6: Telegram-Logik und Brücke

**Interfaces — Produces:** `parseBefehl(text): {art:'status'|'erinnere'|'firma'|'hilfe'|'unbekannt', arg?}`, `parseErinnerung(arg, heute: Date): {titel, datum:string|null, uhrzeit:string|null}|null`, `formatStatus({termine,anrufe,todos}): string`, `formatFirma(firma, anrufe): string`, `istErlaubt(update, erlaubteChatId): boolean`.

- [ ] Tests: `/status` → `status`; `/erinnere` ohne Text → `null` bei `parseErinnerung`; „morgen 14:30 Anna anrufen“ → Datum morgen, Uhrzeit `14:30`; `istErlaubt` false bei fremder Chat-ID.
- [ ] Implementieren, `bruecke.mjs` mit Long Polling (`getUpdates`), Befehle `/status`, `/erinnere`, `/firma`, Ja/Nein-Knöpfe für `freigaben`, ungefragte `meldungen` weiterleiten; Token/Chat-ID aus `.env` (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`).

### Task 7: Bot anlegen und Doku

- [ ] Bot über BotFather (Mark meldet sich in Telegram Web an), Token nur in `.env`, Chat-ID per erster Nachricht ermitteln.
- [ ] `docs/PROJEKT-LOG.md`, `CLAUDE.md`-Abschnitt, `projekt_notizen`-Log; AURORA-Kern-Aufgaben als offener Punkt.
