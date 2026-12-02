# Mein Dashboard

> **ZUERST LESEN (jeder neue Chat):** Kompakter Arbeitsstand liegt in der
> Supabase-Tabelle `projekt_notizen` (Projekt `vogztxoaqbnuciboughd`, per MCP
> `execute_sql`). Zuerst ausfuehren:
> `select art, titel, inhalt from projekt_notizen where art in ('regel','stand','offen') and not erledigt order by art, titel;`
> und `select titel, inhalt, erstellt_am from projekt_notizen where art='log' order by erstellt_am desc limit 10;`
> **Neue Videos prüfen (Dauerregel, Mark 2026-11-24):** `select id, name, pfad, dauer_s, notiz from videos where angesehen_am is null;`
> Neue Videos selbst ansehen und Wichtiges speichern (vor allem Design/3D-Websites), Vorgehen siehe `regel`-Notiz „0c Neue Videos ansehen + Wissen speichern“.
> **Nach JEDER Aenderung** (Code oder Daten) dort einen `log`-Eintrag anhaengen,
> betroffene `stand`-Zeilen aktualisieren, `offen`-Punkte pflegen. Der Rest
> dieser Datei und `docs/PROJEKT-LOG.md` sind fuer Code-Details/Verlauf.

**Ablage:** `C:\Users\PC\Projekte\mein-dashboard` (alle Projekte liegen unter
`C:\Users\PC\Projekte\<projektname>` – siehe Skill `projekt-workflow`).

## Zweck

Private Web-App für Mark, aufrufbar auf jedem Gerät im Browser (iPhone: "Zum
Home-Bildschirm"). Bündelt Lebensbereiche als Module: Ernährung (zuerst), dann
To-dos, Finanzen, Lager/Ersatzteile. Daten in Supabase. Mark trägt selbst ein
oder bittet Claude, Einträge in Supabase zu machen; das Dashboard zeigt sie an.
**Navigation seit Etappe 8 v2:** feste Bottom-Nav Home/Finanzen/Flipping/
Suche/Profil statt einem Icon pro Modul – siehe Abschnitt "Aufbau" und "Nav"
unten für Details.

## Flipping-Suche und Verkäufer-Nachrichten (Prototyp, 2026-10-01)

Funde stehen in `flipping_funde` (Kategorie heil/defekt, Status
neu/angeschrieben/gekauft/verworfen). Der stündliche Suchlauf ist ein
session-only CronCreate-Job (7 Tage Laufzeit) und sucht NUR per WebFetch,
nie über Marks Account oder Chrome, ohne IP-Tricks. Nachrichten an Verkäufer
schreibt Claude nur auf Marks Wunsch: höflich, menschlich, schrittweise,
zuerst Ladekabel/Hülle/Panzerglas, Preis begründet verhandeln, Ziel
Überweisung. Nie kaufen oder überweisen ohne Marks ausdrückliches OK. Details
im Eintrag "Flipping-Funde: Kategorien, Suchlauf, Verkäufer-Nachrichten" in
`docs/PROJEKT-LOG.md`.

## Kalender & Notizen (Sub-Etappe M Teil 1, 2026-10-03, Prototyp)

`js/module/kalender/` (`#/kalender`, Monatsraster aus Termine + To-do-Fristen +
Rechnungen, Termin anlegen) und `js/module/notizen/` (`#/notizen[/id|neu]`,
Tabelle `notizen`, in der Suche auffindbar). Nicht in der Bottom-Nav, nur per
Suche-Schnelleinstieg. CalDAV/Apple bewusst noch offen. Tests:
`test/kalender-berechnung.test.js`. Noch nicht am Gerät getestet.

## Datei-Austausch (Sub-Etappe K, 2026-10-03, Prototyp)

Modul `js/module/dateien/` (`#/dateien`, Schnelleinstieg „Dateien“ in der
Suche). Privater Bucket `austausch` (50 MB/Datei, Pfad `<user_id>/<id>-<name>`),
Tabelle `dateien`. Logik in `berechnung.js` (Test `test/dateien-berechnung.test.js`).
Noch nicht am echten Gerät getestet. Details: `docs/PROJEKT-LOG.md`.

## Video-Ablage (2026-11-24, Prototyp)

Modul `js/module/videos/` (`#/videos`, Schnelleinstieg „Videos“ in der Suche): Video wird im Browser
lokal komprimiert (WebCodecs, `js/vendor/mediabunny.min.mjs`, Profile in `berechnung.js`), nur das kleine
Ergebnis geht in den **öffentlich lesbaren** (nicht auflistbaren) Bucket `video-ablage`, Metadaten in
Tabelle `videos` (Migration `2026-11-24-videos.sql`). **Claude ansehen:** Zeile in `videos` lesen, Datei per
`curl` von `https://vogztxoaqbnuciboughd.supabase.co/storage/v1/object/public/video-ablage/<pfad>` holen
(Host ist in der Cloud-Umgebung freigeschaltet) bzw. `automatisierung/video-bilder.sh <URL> [Ordner] [N]`
(ffmpeg: Einzelbilder + `tafel.jpg`, mit Read ansehen), danach `videos.claude_notiz`/`angesehen_am`
setzen. Ton wird nicht transkribiert. Tests: `test/videos-berechnung.test.js`. Details/Fallstricke:
`docs/PROJEKT-LOG.md` (2026-11-24).

## Dauerhafte Agenten + Obsidian (2026-11-24, Prototyp)

Modul `js/module/agenten/` (`#/agenten`, Gruppe Überblick, Schnelleinstieg „Agenten“): Profile (`agent_profile`: Zugehörigkeit, Rechte, Freigabe-Liste,
Systemprompt) und Wissen je Agent (`agent_wissen`, Volltextsuche, Status aktiv/vorschlag/archiv). 16 Profile (9 AURORA-Agenten + dashboard, design3d, flipping,
trading, finanzen, ausbildung, kundenseiten) mit Startwissen aus den `projekt_notizen`. **Obsidian:** `automatisierung/obsidian-sync.mjs` (Logik
`obsidian-sync-lauf.js`, `js/module/agenten/obsidian.js`) gleicht den Vault-Ordner `Agenten/` mit `agent_wissen` ab, löscht nie, meldet Konflikte;
Freigabe per `status: aktiv` in Obsidian. **Der AURORA-Kern auf Marks PC lädt die Profile noch nicht**, Aufgabenliste: `docs/AURORA-AGENTEN-UEBERGABE.md`.
Migrationen `2026-11-24-agenten.sql` + `-seed.sql`. Tests: `test/agenten-*.test.js`. Details: `docs/PROJEKT-LOG.md` (2026-11-24).

## Webseiten-Tab (2026-11-25)

Modul `js/module/webseiten/` (`#/webseiten`, Gruppe Ablage): Link-Liste aller Webseiten und Web-Apps mit Suche. Die Daten stehen fest in `daten.js` (`WEBSEITEN`, Gruppen `apps`/`vorschauen`/`kunden`/`weitere`); neue Seite = Eintrag + `npm test`. Pro Eintrag optional `unterseiten` (`{name, pfad}`, nur live geprueft eintragen); die Suche findet auch Unterseiten. **Vorfuehrung:** `zeigen/index.html` (`/zeigen/`, ohne Anmeldung) zeigt dieselbe Liste als Dropdown mit Rahmen; Flags `zeigen`/`rahmen`/`login` in `daten.js`, `praesentation()` im Test. Test: `test/webseiten-daten.test.js`. Details: `docs/PROJEKT-LOG.md` (2026-11-25).

## Akquise (2026-12-01) – Marks Hauptplatz

Modul `js/module/akquise/` (`#/akquise`, Reiter `liste`/`skript`/`angebot`, Steckbrief `#/akquise/firma/<id>`). Untere Leiste seit 2026-12-01: KI, Finanzen, Home, **Akquise**, Profil (Akquise ersetzt To-dos); Home zeigt oben die Akquise-Karte (`home-karte.js`) und daneben/darunter **alle** offenen To-dos (`todos/offen.js` wiederverwendet). Daten **nur in Supabase**, weil das Repo öffentlich ist: `akquise_firmen` (Steckbrief + Stand), `akquise_anrufe` (jedes Telefonat), `akquise_texte` (Markdown für `spickzettel`, `skript`, `angebot`; Platzhalter `{anrede}`, `{anrede_dativ}`, `{einstieg}`, `{firma}`, `{chef}`). **Firmen oder Texte ändern:** nicht hier, sondern in Marks privatem Ordner `C:\Users\PC\Projekte\kaltakquise\_technik\dashboard\` (`leads.json`, `*.md`) und dort `python -I -X utf8 nach_supabase.py` (aktualisiert nur Steckbrief-Felder, Status/Notizen bleiben). Logik (Status, Wiedervorlage, Kennzahlen, `tel:`) in `logik.js`, Markdown in `markdown.js`, beide getestet (`test/akquise-*.test.js`). Oberfläche ohne Login prüfen: `test/akquise-harness.html` per `python -m http.server` (liest `test/akquise-daten.local`, per `.gitignore` nie im Repo, sonst Demo-Firmen). Seit 2026-12-02 rund 100 Firmen aus ganz Lippe, `rang` = Platz nach Punkten (beste oben, berechnet in `kaltakquise/_technik/lippe/`); der Warmwerden-Hinweis auf Home nimmt die letzten drei offenen Plätze (`aufwaermPlaetze()`). Details: `docs/PROJEKT-LOG.md` (2026-12-01, 2026-12-02). **Gesprächsmodus** (seit 2026-12-02, `gespraech.js`, Knopf im Steckbrief ab 1000 px): Vollbild-Overlay mit drei Spalten (Firma links, Anruf Mitte, Ablehnungen/Vorzimmer/Überzeugung rechts), Text `gespraech` aus `akquise_texte` (erster `##`-Abschnitt = Mitte, Platzhalter inkl. `{fragen}`), Ergebnis-Formular geteilt in `formular.js`. `liste.js` merkt sich Scroll-Positionen über den Neuaufbau (Liste am Laptop, Fenster am Handy). **Aufnahme-Knopf** (seit 2026-12-02, `aufnahme.js`): startet/stoppt den lokalen Gesprächs-Rekorder über den Link `gespraech-rekorder://start|stopp` → `automatisierung/rekorder-link/handler.ps1` (einmalig `registrieren.ps1`, nur HKCU; bei Ordnerwechsel neu ausführen). Ton/Abschrift bleiben lokal in `kaltakquise\anrufe`; Kurzfassung ins Dashboard noch offen. Details: `docs/PROJEKT-LOG.md` (2026-12-02). **Live-Assistent** (seit 2026-12-02, `live.js`/`live-logik.js`, Dienst `automatisierung/gespraechs-assistent/assistent.py`, Start `starten.ps1`): rechte Spalte des Gesprächsmodus, Reiter Live = angepinnter KI-Vorschlag + mitlaufende Abschrift; Dienst nur lokal (127.0.0.1:47831, Rekorder-Kürzel), schreibt nur bei laufender Aufnahme mit, `claude -p`, Text nur im Arbeitsspeicher, geht aber zur Auswertung an Claude (Einwilligung des Gegenübers nötig); braucht einmal `claude /login`.

**Situationskarten, Weiche, Formular v2 (2026-12-02, Branch `claude/akquise-karten`, gepusht, PR/Merge noch offen):**
- **Daten:** Tabellen `akquise_situationen` (155 Karten, Gruppen VB/LT/WE/VZ/ST/EW/FR/ER/TE/RE/NA/RZ, Status `vorschlag`/`aktiv`/`archiv`, Spalten u. a. `trigger_woerter`, `trigger_beispiele`, `antwort`, `folgefrage`, `ergebnis_code`, `mit_wem_code`, `phase`, `taste`) und `akquise_behauptungen` (Register der geprüften Aussagen). Neue Spalten an `akquise_anrufe` (`einwaende`, `phase_ende`, `variante`, `dauer_s`, `interesse`, `rueckruf_um`, `kontakt_mail`) und `akquise_firmen` (`anlass`, `einstieg_frage`, `kontakt_mail`, `durchwahl`, `rueckruf_um`, `termin_id`). Elf Ergebnisse (neu: `unterlagen`, `spaeter`, `ungueltig`). Migrationen `2026-12-02-akquise-situationen.sql` und `-ergebnisse.sql` (die zweite hat `drop constraint`, läuft nur über die Management-API, nicht über den MCP-Connector). **Kartentexte stehen nur in Supabase und in Marks privatem Ordner, nie im öffentlichen Repo.** Import/Aktualisierung: `kaltakquise\_technik\dashboard\katalog_nach_supabase.py` (Quelle `situationskatalog.md`, Status bleibt erhalten, entfernte Karten → `archiv`). Neue Texte in `akquise_texte`: `nicht_sagen`, `katalog_regeln`, `bestaetigung`. Die Karten sind **Vorschläge**: Mark gibt sie im Karten-Reiter einzeln frei (Lesetest).
- **Code (alles in `js/module/akquise/`, reine Logik getestet, 409 Tests grün):** `zeit.js` (deutsche Zeit, `zeitAusText` liest „Freitag 16 Uhr“ aus Notizen, `schnellzeiten`), `karten-logik.js` (Gruppen, Phasen, Weiche, Suche, Tastenkürzel), `termin-logik.js` (Termin-Zeile, Bestätigungstext, mailto), `formular-logik.js` (Eingabe bauen/prüfen, Anruf-Zeile), `karten.js` (HTML-Bausteine), erweitert `gespraech.js`, `formular.js`, `steckbrief.js`, `daten.js` (lädt Karten fehlertolerant, `setzeKartenStatus`), `logik.js`. Tests: `test/akquise-zeit|karten-logik|formular-logik|logik.test.js`; Mock-Harness hat erfundene Demo-Karten.
- **Bedienung im Gesprächsmodus:** Weiche „Wer ist dran?“ per `C B K M W N`, Schnellwahl `1–0`, `F1`, `F2`, `/` = Suche, `Esc` = Karte zu (im Eingabefeld nur Fokus weg), `Strg+Enter` = Speichern. Offene Karte steht in der Mitte über dem Skript, schlägt Ergebnis/„Mit wem“ vor (Marks eigene Wahl hat Vorrang), genutzte Karten landen als `einwaende` im Anruf, Stoppuhr liefert `dauer_s`. Formular: Wiedervorlage mit Uhrzeit und Schnellwahl, Zeit aus Notiz, Termin-Block (Eintrag in `termine`, Push-Erinnerung, Bestätigungstext zum Kopieren/Mailen), Interesse 0–3, Variante A/B, Versuchszähler.
- **Marks PLAN (Gedächtnis, noch NICHT gebaut):** Die KI soll ein Gedächtnis in Obsidian haben und nur noch daraus nachschlagen, damit es nicht ewig dauert und die Wissensdatenbank mit jedem Anruf wächst. Der **Live-Assistent (`gespraechs-assistent`, Abschrift + `claude -p`) ist unverändert** und kennt die Karten noch nicht. Nächste Schritte in dieser Reihenfolge: (1) Pull Request/Merge dieses Branches; (2) Assistent baut auf Karten-ID um: erst Stichwort-Suche über `trigger_woerter`/`trigger_beispiele` ohne KI-Aufruf, `claude -p` nur für Unklares, Antwort = Karten-ID + Vorschlag; (3) Karten nach Obsidian spiegeln (Ordner `Agenten/` bzw. neuer Kartenordner, `automatisierung/obsidian-sync.mjs` nach demselben Muster, Freigabe per `status: aktiv`, nie löschen, Konflikte melden; Vault `C:\Users\PC\Documents\Obsidian\Wissen`, Zielbild `Projekte/obsidian-system-zielbild.md`, Spec einer anderen Sitzung: `docs/superpowers/specs/2026-12-02-obsidian-ki-system-design.md`, untracked); (4) Karten-Wertung nach jedem Anruf (passte / passte nicht / fehlte, Tabelle `akquise_karten_nutzung`) und neue Erkenntnisse als Vorschlag zurück ins Gedächtnis; (5) Rollenspiel-Probe, danach 20 echte Anrufe; (6) `gespraech`/`skript` aus freigegebenen Karten erzeugen. Weitere offene Punkte: Entscheidungen E1–E10 aus der Analyse (`kaltakquise\_technik\docs\ANALYSE-AKQUISEBOGEN-2026-12-02.md`), `anlass` pro Firma befüllen, Rückruf-Push für `rueckruf_um`, `{anrede}`-Fallback „den Chef“ bei Firmen ohne Namen, Handytest, Doku in `docs/PROJEKT-LOG.md` und `projekt_notizen` (log/stand/offen) für diese Etappe nachziehen. Bei echten Anrufen den Live-Assistenten bis dahin aus lassen.

## PC Hub im Dashboard (2026-11-29, lokal vorbereitet)

Modul `js/module/pc-hub/` (`#/pc-hub`, Gruppe Überblick): secretfreier Katalog aus `pc-hub/manifeste/pc-hub-tools.json`; der Browser steuert keine Prozesse und liest keine lokalen Tool-Statusdaten. `pc-hub://` ist auf diesem Windows-Konto auf die PC-Hub-App registriert. Edge-App-Verknüpfung erstellt; sie zeigt auf die gehostete Dashboard-Adresse. Das Dashboard-Modul ist lokal, noch nicht deployed. Obsidian-Vault: `C:\Users\PC\Documents\Obsidian\Wissen`; Zielbild: `Projekte/obsidian-system-zielbild.md`. Vorhandener Agenten-Sync ist ein separates lokales Node-Skript und wurde nicht ausgeführt. Details/offene Schritte: `docs/PROJEKT-LOG.md` (2026-11-29).
## Push-Benachrichtigungen (2026-10-03, Prototyp)

Web-Push aufs iPhone (nur als Home-Bildschirm-App). Tabellen `push_abos`/
`push_gesendet`/`push_konfig` (VAPID privat + Cron-Secret nur dort). Edge
Function `push-senden` (`supabase/functions/push-senden/`, Logik in
`logik.js`, Tests `test/push-logik.test.js`), `pg_cron`-Job alle 15 Min.
Einstellungen → Benachrichtigungen (`js/module/einstellungen/push.js`). Neue
Auslöser: in `logik.js` ergänzen + Test, Funktion neu deployen. Testpush:
`net.http_post` auf die Funktion mit Header `x-cron-secret` und Body
`{"test":true}`. Details: `docs/PROJEKT-LOG.md` (2026-10-03).

**Ausbau 2026-10-05:** 13 einzeln schaltbare Auslöser (`ARTEN` in `logik.js`, wird
auch von `einstellungen/index.js` importiert; neuer Auslöser = Eintrag in `ARTEN` +
Logik + Test). Schalter pro Nutzer in `benachrichtigung_einst.schalter` (jsonb,
fehlend = an), Glocke im Header (`js/glocke.js`) liest die Tabelle `meldungen`, in die
die Edge Function jede neue Meldung schreibt. Externe Quellen (z. B. der geplante
E-Mail-Check) legen einfach eine `meldungen`-Zeile mit `art='email'` an → wird als
Push verschickt. Test-Knopf in den Einstellungen ruft die Funktion mit Nutzer-JWT und
`{"test":true}` auf. **Noch nie real gelaufen/auf dem iPhone getestet.** Details:
`docs/PROJEKT-LOG.md` (2026-10-05).

**Tagesbriefing / Wochenplan (2026-10-05):** Meldungsart `briefing` in `push-senden`
(Logik `wochenplan.js`, Grundwoche-Seed `wochenplan-grundwoche.js`). Daten in Supabase:
`wochenplan_bloecke` (Grundwoche, `rhythmus` für den 2-Wochen-Gottesdienst Lemgo, Anker
18.10.2026), `wochenplan_ausnahmen` (Block an einem Datum aussetzen), `wochenaufgaben`
(Status pro Woche via `erledigt_woche`), `zu_klaeren`; einmalige Termine = normale
`termine` (neu: `bis_uhrzeit`). Sendezeiten: `benachrichtigung_einst.briefing_zeiten`
(Wochentag 1–7 → 'HH:MM', 2-h-Fenster). Dashboard-Seite `#/woche` (`js/module/woche/`).
Grundwoche ändern = Zeilen in `wochenplan_bloecke` ändern (flexible Zeit rechnet sich
selbst); neuer Einmaltermin = Zeile in `termine`. Wetter: Open-Meteo, bei Fehler Hinweis.

## KI-Modul „AURORA“ (2026-11-21, live auf `main`)

`js/module/ki/` zeigt die von AURORA gespiegelten Tabellen `aurora_status`,
`aurora_agenten`, `aurora_aufgaben`, `aurora_ereignisse`, `aurora_chat` und
`aurora_auftraege` (Schema/RLS in `supabase/migrations/2026-11-21-aurora.sql`,
bereits angewendet). Seitdem sechster Bottom-Nav-Tab „KI“. Drei Ansichten:
`#/ki` (Budget, Kill-Switch, Gesundheit, 9 Agentenkarten, neuer Auftrag),
`#/ki/agent/<name>` (Chat + letzte 20 Aufgaben) und `#/ki/verteilung`
(Live-Zeitleiste + Aufgabenbäume der letzten 24 h). Live über Supabase
Realtime (5 Tabellen, 500 ms gedrosselt) plus 10-s-Polling im Vordergrund;
Kanal wird beim Verlassen entfernt. Schalter „Nur ansehen“ (2026-11-22, `ansicht.js`) blendet
Eingabeformulare aus und kürzt den Chat. Schreiben nur Chat (`rolle:'nutzer'`,
`status:'neu'`) und Aufträge; `monitor` ist schreibgeschützt. Mock-Harness
ohne Netz: `test/ki-harness.html` (lokal per `python -m http.server` öffnen).
Logik-Tests: `test/ki-*.test.js`. Details: `docs/F1-BERICHT.md`,
`docs/PROJEKT-LOG.md` (2026-11-21). Echttest Chat → Antwort lief (2026-11-21), Realtime
live; offen: Handytest mit echtem Login. Der AURORA-Kern selbst liegt auf Marks PC
(`C:\Users\PC\Projekte\aurora`, `docs/DASHBOARD-ANBINDUNG.md`) und ist aus Cloud-Sessions
nicht erreichbar. Aktueller Stand und offene Punkte: Tabelle `projekt_notizen`.

**Für geplante Aufgaben / andere Claude-Sessions (E-Mail-Check, Flipping, Nachrichten):**
Eine Push-Meldung entsteht automatisch (alle 15 Min), wenn die Aufgabe ihre Ergebnisse
in die bestehenden Tabellen schreibt: neue Funde → `flipping_funde` (status `neu`),
Verkaufs-Anfragen/Kauf-Chats → `verkaufs_nachrichten` (status nicht `erledigt`), Termine
→ `termine`. **Wichtige Mails** → eine Zeile in `meldungen` mit `art='email'`,
`schluessel='mail:<eindeutige Message-ID>'` (verhindert Doppel), `titel`, `text`
(kurz, ohne sensible Details), `url` (z. B. `#/rechnungen`) und explizitem
`user_id` (`df0b24a6-6a74-4830-995c-84015161dcc3`). Mehr braucht es nicht; Schalter pro
Auslöser und Ruhezeit stellt Mark in der App ein.

## Armwrestling-Rangliste (2026-11-23, eigenständige Seite)

`ranglisten/` ist **kein Dashboard-Modul**, sondern eine eigene neutrale Seite unter
`portal-start.vercel.app/ranglisten/` (keine Links/Namen zum Dashboard). Daten: Tabellen `rl_*`
(Migration `supabase/migrations/2026-11-23-ranglisten.sql`), Schreiben nur über die Funktion
`rl_match_eintragen` (Rollen `chef`/`liste`), Lesen für alle drei Rollen. **Seit 2026-11-24 ist die Liste ohne Login lesbar** (Policies `rl_*_oeffentlich` für `anon`, Migration
`2026-11-24-ranglisten-oeffentlich.sql`), Anmelden-Knopf oben rechts nur zum Eintragen. Zugänge `chef`, `liste`
(`zuschauer` wird nicht mehr gebraucht) = Supabase-Nutzer `<name>@rangliste.local` mit Zeile in `rl_rollen`. Die Policy
`kein_ranglisten_konto` sperrt diese Konten auf allen anderen Tabellen; **neue Tabellen bekommen sie
nicht automatisch** und müssen sie selbst anlegen. Logik + Test: `ranglisten/logik.js`,
`test/ranglisten-logik.test.js`. Migrationen ohne `drop`/`revoke` schreiben (sonst hängt der
Supabase-Connector an einer Rückfrage).

## Paper-Trading (2026-11-24, Prototyp)

Claude handelt mit einem Alpaca-**Paper**-Konto (nur Spielgeld). Dashboard: Finanzen > Übersicht >
Kachel „Paper-Trading“ (`js/module/finanzen/paper-trading.js`, Tabellen `paper_snapshots`/
`paper_aktivitaet`, Migration `2026-11-24-paper-trading.sql`); die Ansicht liest nur, Claude schreibt nach
jeder Handelsrunde. Zugang, Regeln v2 und Protokoll-Anleitung stehen als `regel`-Notizen `Alpaca ...` in
`projekt_notizen` (nie Secrets ins Repo). Geplante Aufgabe stündlich Mo-Fr 15:35-21:35 Berlin. Details:
`docs/PROJEKT-LOG.md` (2026-11-24).

## Wo weiterlesen

- **Design (seit 2026-11-20 Liquid Glass):** `docs/DESIGN-SYSTEM.md` und `app.css`. Neue Oberflächen nur mit den dortigen Tokens, keine Ampelfarben.
- **KI-Agenten-Wissen (aus Marks Video, 2026-11-24):** `docs/WISSEN-KI-AGENTEN.md` – 16-Schritte-Architektur (Systemprompt, RAG, MCP, Rechte, Guardrails, Kosten, Observability, Evals) und wie sie auf Marks dauerhafte AURORA-Agenten übertragen wird.
- **Design- und 3D-Websites, Claude-Design-Skills, UX-Tricks (aus Marks 39 Videos, 2026-11-24):** `docs/WISSEN-DESIGN-3D-WEBSITES.md` (Muster, Skills, Anwendung) und `docs/WISSEN-VIDEOS-2026-11-24.md` (alle Videos einzeln).
- **Verlauf / warum was so ist:** `docs/PROJEKT-LOG.md` (neueste Einträge oben).
- **Gesamtkonzept:** `docs/specs/2026-09-08-dashboard-konzept.md`.
- **Feinpläne pro Etappe:** weitere Dateien in `docs/specs/`.

## Aktueller Stand (2026-09-27) / Nächste Schritte

**Etappe 4 Teil A (Icon-Audit) ist fertig** (Commit `57b623f`). Teil B
("Finanzen-Ausbau") ist beim Brainstorming zu einem **deutlich größeren,
mehrteiligen Vorhaben angewachsen** (Nutzerwunsch: echte
Einnahmen-Erfassung, Detail-Klicks überall, neues Rechnungen-Modul,
Design-Angleichung weiterer Screens, mehr Einstellungen). Zu groß für
einen Spec — deshalb in **Sub-Etappen A–Q, seit 2026-09-22 A–R** zerlegt (ursprüngliche
Reihenfolge vom Nutzer am 2026-09-19 bestätigt, dann am 2026-09-21/22
nochmal umsortiert — s. u. „Reihenfolge ab jetzt"):

- **A) Konten-, Einnahmen- & Schulden-Grundlage** — **fertig
  (2026-09-21)**, siehe `docs/PROJEKT-LOG.md` (Umfang war gegenüber der
  ursprünglichen Idee "nur Einnahmen" nochmal deutlich gewachsen):
  - **Einnahmen:** neue Tabelle `einnahmen` + `einnahmen_vorlagen`
    (wiederkehrende Beträge, Nutzer nannte 380 €/750 € als Beispiele,
    z. B. Ausbildungsvergütung), Erfassung per App-Formular **und** per
    Chat-Diktat (wie bei Ausgaben/Berichtsheft). Datenmodell-Ansatz vom
    Nutzer bestätigt: **eigene Tabelle** (nicht die bestehende
    `expenses`-Tabelle um ein `art`-Feld erweitern), um den bestehenden
    Ausgaben-Code nicht anzufassen.
  - **Mehrkonten (neu, 2026-09-19):** statt einem einzelnen
    `kontostand_start`/`stand_datum` in `finance_settings` gibt es eine
    neue Tabelle `konten` (z. B. "Hauptkonto"/Girokonto, "Trade
    Republic", "Volksbank", je eigener `kontostand_start` +
    `stand_datum`). `expenses` und `einnahmen` haben ein
    **pflicht-`konto_id`-Feld** (`not null`, **kein** DB-Default —
    Formular und Chat-Diktat-Inserts per Supabase-MCP müssen es immer
    explizit mitgeben). Die meisten Buchungen laufen laut Nutzer sowieso
    nur über das eine Hauptkonto, Nebenkonten
    (z. B. Trade Republic) können entweder auch Buchungen zugeordnet
    bekommen oder einfach nur gelegentlich manuell auf einen neuen Stand
    gesetzt werden (wie bisher `setzeKontostandStart`, nur pro Konto).
    Drei Kontostand-Sichten gewünscht: **Gesamt-Kontostand** (Summe
    aller Konten), **"echter"/unechter Kontostand inkl. Gerätewert**
    (bestehendes `unechterKontostand`-Konzept, jetzt auf die
    Konten-Summe angewendet), **einzelne Konten** mit ihren jeweiligen
    Transaktionen (neuer "Konten"-Tab/Screen in Finanzen). Die
    Übersicht in Finanzen zeigt weiterhin nur den einen
    Gesamt-Kontostand, Detail-Aufschlüsselung nach Konto gibt es dann
    im neuen Konten-Bereich.
  - **Schulden (neu, 2026-09-19):** neue Tabelle `schulden` (Person,
    Gesamtbetrag, Richtung: ich-schulde/mir-wird-geschuldet, Notiz,
    Status) **plus Teilzahlungen/Verlauf** (eigene Tabelle
    `schulden_zahlungen`: schuld_id, Betrag, Datum) — Restbetrag =
    Gesamtbetrag minus Summe der Zahlungen, nicht nur offen/beglichen.
  - Die Kontostand-Berechnungen sind entsprechend erweitert (ersetzen die
    alte Einzelkonto-Formel `start − Ausgaben`): `kontostandProKonto`,
    `gesamtKontostand`, `unechterGesamtKontostand`, `nettoVermoegen` —
    siehe Abschnitt "Aufbau" weiter unten (`js/module/finanzen/`).
- **B) Finanzen-Redesign** — **fertig (2026-09-22)**. Tabs Übersicht/
  Transaktionen/Analyse nach Prototyp
  (`docs/superpowers/specs/2026-09-17-etappe-8-redesign-prototyp.html`)
  jetzt ganz vorne in der Finanzen-Tab-Leiste, mit **echten Einnahmen
  UND Ausgaben**. Zeitraum-Filter (7T/30T/3M/6M/1J) wirken **gemeinsam**
  auf Übersicht- und Transaktionen-Tab (geteilter Zustand in
  `finanzen/index.js`, echte Filterung, keine neue Tabelle). Analyse-Tab
  (ersetzt den alten "Monat"-Tab vollständig): Balkendiagramm Einnahmen/
  Ausgaben über 6 Monate + Kategorien-Aufschlüsselung (inkl.
  Einnahmequellen) + Jahresübersicht/Sparquote. Bestehender
  Kontostand-Tab **bleibt zusätzlich** in der Tab-Leiste (nicht
  ersetzt). Separater **Kontostand-Detail-Screen** von Home aus (Klick
  auf Kontostand-Karte → `#/home/kontostand`): Prototyp-Balance-Karte
  (Augen-Icon zum Ausblenden, echte Sparkline über `kontostandVerlauf`)
  **plus** Warenwert-Zeile. "Abos"-Tab ist zu **"Regelmäßige Ausgaben"**
  geworden: echte `ausgaben_vorlagen`-Tabelle (analog zu
  `einnahmen_vorlagen`) zusätzlich zur bisherigen automatischen
  Muster-Erkennung (`erkenneAbos` bleibt als Vorschlag). Dazu:
  CSV-Export für Transaktionen (`zuCsvZeilen`, mit
  `csvFeldSicher`-Schutz gegen CSV-Formel-Injection in Freitextfeldern).
  Details: `docs/superpowers/specs/2026-09-21-etappe-4-sub-b-finanzen-redesign-design.md`
  und `docs/PROJEKT-LOG.md` (Eintrag 2026-09-22).
- **C) Detail-Klicks überall** — **fertig (2026-09-22)**. Sendungen
  (inkl. `abholcode`/`abholadresse`/`abholzeiten`, die die
  E-Mail-Automatisierung seit Etappe 3 schon erfasst, aber bisher
  nirgends anzeigte), Termine, To-dos (alle drei aus Sub-Etappe E+F) und
  seit heute auch Transaktionen (Einnahmen/Ausgaben aus dem
  Finanzen-Transaktionen-Tab von Sub-Etappe B) sind anklickbar und
  zeigen eine eigene Detailansicht. Details:
  `docs/PROJEKT-LOG.md` (Eintrag "Rest von Sub-C", 2026-09-22).
- **D) Neues Rechnungen-Modul** — **fertig (2026-09-22)**. Komplett
  neues, eigenständiges Modul (kein bisheriges Datenmodell): offen/
  bezahlt/überfällig mit Filter-Chips + Summenkarte (Vorbild:
  Prototyp-Screen "Rechnungen"), Erfassung per Formular und
  Chat-Diktat/Foto, E-Mail-Automatisierung erkennt Rechnungen jetzt
  automatisch. Fälligkeits-Erinnerungen auf dem Home-Screen sind
  bewusst NICHT Teil dieser Sub-Etappe (kommt mit Sub-Etappe M). Details:
  `docs/superpowers/specs/2026-09-21-etappe-4-sub-d-rechnungen-design.md`
  und `docs/PROJEKT-LOG.md` (Eintrag 2026-09-22).
- **E) Design-Angleichung an Prototyp** — **fertig (2026-09-22)**.
  Profil-, Suche- (inkl. Schnelleinstiege + Letzte Suchen) und
  Ausbildung-Screen (Fortschritts-Ring) sehen jetzt 1:1 wie im Prototyp
  aus/funktionieren so (deckt auch das alte "Teil C" Suche-Ausbau ab).
- **F) Einstellungen ausbauen** — **fertig (2026-09-22)**. Neues
  Einstellungen-Modul: echter Dark-Mode-Schalter, Schriftgröße
  (klein/normal/groß, per `data-schriftgroesse`-Attribut), Passkey-
  Einrichtung, "Alle Daten exportieren"-Button (JSON-Backup aller
  Module). Details Sub-Etappe E+F:
  `docs/superpowers/specs/2026-09-21-etappe-4-sub-e-f-design-einstellungen-detailklicks-design.md`
  und `docs/PROJEKT-LOG.md` (Eintrag 2026-09-22).
- **G) Google Drive** — erst ein **Spike** (Machbarkeits-Check: Supabase
  unterstützt Google als Auth-Provider, aber Datei-Zugriff auf Drive ist
  ein eigenes Google-API-Thema mit eigenen Zugangsdaten), bevor fest
  eingeplant wird.
- **H) KI-Fortschritts-Anzeige + Wächter-System** (ganz ans Ende gestellt,
  2026-09-19) — technisch anders als der Rest (braucht eine Brücke
  zwischen Claude-Code-Sessions auf dem Rechner und der Browser-App,
  z. B. per Hook, der Status nach Supabase schreibt): Live-Fortschritt
  in 5%-Schritten + Zeitschätzung für laufende Claude-Aufgaben, Erkennung
  "arbeitet KI gerade", Projekt-Übersicht im Dashboard. **Wächter**: (1)
  während größerer Bauvorhaben laufend nach Bugs/Fehlern suchen und
  schnell beheben, (2) erkennen, wenn eine **Cloud-Claude-Session**
  (claude.ai/code) hängt/abbricht, kurzen Status-Text schreiben und die
  Session fortsetzen. Erst eigener Spike nötig, bevor Design.
- **I) Wetter-Widget** — **fertig (2026-09-29)**: `js/module/home/wetter.js`
  (UI, fetch + 30-min-localStorage-Cache) + `wetter-logik.js` (reine, getestete
  Funktionen), Open-Meteo, Lemgo, 3 Tage, ganz unten auf Home. Tests: 139 grün.
- **J) eBay-Nachrichten sehen + beantworten** — braucht eBay-
  Entwicklerkonto + OAuth + Messaging-API, eigener Spike wie bei G.
- **K) Geräte-übergreifender Datei-Austausch via Supabase Storage** —
  Hochladen auf einem Gerät, Abrufen auf dem anderen. **Wichtig:**
  Bluetooth/Offline-Übertragung ist mit einer Web-App technisch nicht
  möglich (Web Bluetooth fehlt in iOS Safari komplett) — für echtes
  Offline-Teilen bleibt AirDrop/Nearby Share (bereits vorhanden, nichts
  zu bauen), Supabase Storage deckt den Fall "beide Geräte haben
  irgendeine Internetverbindung" ab.
- **L) Geräte-Verwaltung/-Freigabe** — eigene Sicherheits-Logik (Supabase
  liefert das nicht von Haus aus): angemeldete Geräte sehen, neue Geräte
  erst nach Bestätigung auf einem bereits eingeloggten Gerät freischalten.
- **M) Eigener Kalender & Notizen** (ersetzt "Ausbildung" als Bottom-Nav-
  Punkt; Ausbildung bleibt als Modul normal bestehen, nur nicht mehr in
  der festen Nav-Leiste — analog dazu, wie Ernährung/To-dos/Sendungen
  seit Etappe 8 v2 schon nur per Hash erreichbar sind): eigener
  Kalender-Bereich mit Erinnerungen im Home-Bereich. Datenquellen:
  E-Mails (Termine-Erkennung existiert in der Automatisierung schon
  teilweise seit Etappe 6, hier ausbauen), **Apple-Kalender** und
  **Apple-Erinnerungen** aus iCloud — technisch machbar über **CalDAV**
  (Apple unterstützt das mit App-spezifischem Passwort, ähnliches Muster
  wie der bestehende GMX-IMAP-Zugriff in `automatisierung/`; Erinnerungen
  laufen über dieselbe CalDAV-Verbindung als VTODO-Objekte) — realistisch
  machbar, aber eigene Spec/Spike wert, da neue Technologie fürs Projekt.
  Dazu **Notizen**: eigenes Notiz-Feature, auffindbar auch über Suche
  ("auf Notizen klicken → Erinnerungen/Notizen einspeichern").
- **N) Handyreparatur-Aufträge** — **fertig (2026-09-27)**. Beim
  Brainstorming stellte sich anhand der realen Rohdaten heraus: das
  tatsächliche Geschäftsmodell ist **Ankauf-Reparatur-Weiterverkauf**
  (kein Kunden-Reparaturservice wie ursprünglich hier notiert, s.
  Spec Abschnitt 0) — Statusübergänge sind entsprechend
  **offen→fertig→verkauft**, kein Kundenname-Feld. Erzeugt beim
  Wechsel zu "verkauft" automatisch eine Einnahme (Tabelle `einnahmen`,
  Item A). Neues Modul `js/module/handyreparatur/` (s. u. "Aufbau"),
  Warenwert-Anbindung in Home/Finanzen-Übersicht.
  **Reale Rohdaten von Mark (Screenshot, 2026-09-22) — eingetragen,
  s. `docs/PROJEKT-LOG.md` (Eintrag 2026-09-27):** iPhone 14 Pro:
  Warenwert 305 €, voraussichtlich 370 €. iPhone 16 Pro: 450 €,
  voraussichtlich 550 €. iPhone 13 mini: 200 €. iPhone 14: 130 €.
  iPhone 14: 160 €, voraussichtlich 220 € (zwei separate
  iPhone-14-Aufträge). iPhone 15 Pro, 2 Rückseiten: 50 €. iPhone 15,
  Kamera: 30 €. iPhone 14, Kamera: 38 €. Kein Kundenname/Status pro
  Zeile bekannt gewesen — alle acht mit Status `offen` eingetragen.
  Ideen-Ergänzung 2026-09-19, noch nicht gebaut: Abholdatum eines
  Auftrags könnte automatisch einen Kalender-Termin/Erinnerung
  erzeugen (Verknüpfung mit Item M, existiert noch nicht). Details:
  `docs/superpowers/specs/2026-09-22-etappe-4-sub-n-handyreparatur-auftraege-design.md`,
  `docs/superpowers/plans/2026-09-22-etappe-4-sub-n-handyreparatur-auftraege.md`,
  `docs/PROJEKT-LOG.md` (Eintrag 2026-09-27).
- **O) Teile-Bestellen ↔ Sendungen verknüpfen** — **fertig (2026-09-29)**:
  Bestellen-Tab zeigt „Wahrscheinlich angekommen" (Stichwort-Abgleich Teil ↔
  zugestellte Sendung, `angekommeneTeile` in `finanzen/berechnung.js`), Klick setzt
  Teil auf „da". Details: `docs/PROJEKT-LOG.md`.
- **P) Kalender-Export (ICS)** — **fertig (2026-09-29)**: Knopf im Termine-Tab
  (`sendungen/ics.js`, Termine + offene To-dos mit Frist → .ics-Download). Ursprüngliche Idee: Termine/Ausbildung, damit sie auch im
  iPhone-/Google-Kalender auftauchen — Gegenrichtung zu Item M (M holt
  externe Termine rein, P schickt interne Termine raus).
- **Q) Projekte-Übersicht** — **fertig (2026-09-29)**: Modul `js/module/projekte/`
  (`#/projekte`, Schnelleinstieg in der Suche; `daten.js`, `index.js`, `markdown.js`),
  Tabelle `claude_projekte`, Sync-Skript `automatisierung/projekte-sync.mjs`
  (`node automatisierung/projekte-sync.mjs`, upsert + Aufräumen). **Geplante Aufgabe
  `MeinDashboard-ProjekteSync` ist NICHT eingerichtet** (Classifier hat abgelehnt) — Nutzer
  entscheidet, s. `docs/PROJEKT-LOG.md`. Tests: 135 grün. Ursprüngliche Idee: (neu, 2026-09-19) — eigener Bereich im
  Dashboard, der alle Projekte unter `C:\Users\PC\Projekte\<name>`
  auflistet und pro Projekt den Inhalt von dessen `CLAUDE.md` anzeigt
  (damit sowohl Mark als auch Claude jederzeit den Stand jedes Projekts
  sehen können). Technisch nötig: GitHub Pages kann nicht lokal auf die
  Festplatte zugreifen — braucht einen lokalen Sync-Schritt (Skript,
  ähnliches Muster wie `automatisierung/postfach-scan.mjs`), der die
  `CLAUDE.md`-Inhalte aller Projekte periodisch nach Supabase schreibt,
  von dort zeigt die App sie an. War schon mal als "Projekte"-Kachel in
  einem früheren Plan einer anderen Session angedacht (siehe
  `docs/superpowers/specs/2026-09-16-etappe-6-8-automatisierung-auth-redesign-design.md`),
  aber nie gebaut — jetzt explizit erneut bestätigt.
- **R) UI-Politur & Diktat-Korrekturen** — **fertig (2026-09-22)**,
  sieben Punkte aus Screenshot-Feedback nach der Design-Nacharbeit,
  bounded-Brainstorming im Chat, in zwei 4er-Batches gebaut (Nutzer-
  Vorgabe wegen Nutzungslimit-Unsicherheit):
  1. **Doppelter Modul-Titel** (globaler Header + jedes Modul selbst)
     entfernt — in Finanzen/Todos/Ernährung/Sendungen/Ausbildung dabei
     auch der redundante "‹ Dashboard"-Button, bei Profil/Suche der
     ganze leere Header-Block, bei Einstellungen/Rechnungen nur der
     `<h2>` (Zurück-Button blieb, da echte Navigation).
  2. **Home-Begrüßung statt "Home":** zeitabhängige Begrüßung ("Guten
     Morgen/Tag/Abend, Mark") + heutiges Datum, wie im Prototyp.
  3. **Passkey-Button raus aus dem globalen Header** (war in
     Einstellungen bereits vorhanden, doppelt gepflegt) — **Theme-
     Toggle unauffälliger** (kleiner, ohne Rahmen/Schatten).
  4. **"‹ Dashboard"-Zeile war KEIN Safari-Browserelement** — hier
     dem Nutzer ursprünglich fälschlich als Browser-Chrome erklärt,
     tatsächlich aber ein echter `.zurueck`-Button in unserem eigenen
     Code (`js/module/*/index.js`). Mit Punkt 1 zusammen behoben, keine
     offene Rückfrage nötig gewesen.
  5. **Sanfter Tab-Übergang in Finanzen** beim Wechsel zwischen den
     Tabs (CSS-Einblend-Animation).
  6. **Ausgaben-Kategorien anklickbar** (Übersicht- und Analyse-Tab) →
     neue Datei `js/module/finanzen/kategorie-detail.js`: Detailliste
     aller Ausgaben dieser Kategorie inkl. per Kassenbon-Foto
     erfasster (`expenses.quelle = 'foto'`), mit Textsuche.
  7. **Regelmäßige-Ausgaben-Datenkorrektur:** `ausgaben_vorlagen` hat
     jetzt drei aktive monatliche Vorlagen: Claude Abo 22 €, Wispr Flow
     15 €, Friseur 10 € (die einmalige `expenses`-Fehlbuchung vom
     2026-09-19, die fälschlich 18 € zeigte, wurde auf 10 € korrigiert).

  Details: `docs/superpowers/plans/2026-09-22-etappe-4-sub-r-ui-politur.md`,
  `docs/PROJEKT-LOG.md`, Einträge 2026-09-22 ("Weiteres Design-/Daten-
  Feedback gesammelt", "Sub-Etappe R: UI-Politur & Diktat-Korrekturen").
- **S) Design-/Performance-Verfeinerung** — **fertig (2026-09-22)**,
  direkt im Anschluss an R vom Nutzer als eigener Vorzug eingeschoben
  (architektonisches Brainstorming, eigene Spec):
  1. **Service Worker** (`sw.js`, neu im Wurzelverzeichnis):
     Cache-first für die eigenen statischen Dateien, damit die App vom
     Home-Bildschirm-Icon aus sofort erscheint statt jedes Mal neu zu
     laden. Supabase/CDN-Requests bleiben unangetastet.
  2. **Stale-while-revalidate** beim Modul-Wechsel für alle sieben
     datenladenden Module — alte Daten sofort anzeigen, im Hintergrund
     aktualisieren. Löst zwei unterschiedliche Probleme gleichzeitig:
     Home/Suche luden vorher bei jedem Besuch blockierend neu, die
     anderen fünf Module luden dagegen nur einmal pro Session und
     wurden nie wieder aktualisiert.
  3. **Generalisierte Einblend-Animation** (`.einblenden`) bei jedem
     Modul-/Tab-Wechsel statt Ladebalken.
  4. **Farbschema:** `--akzent` von iOS-Blau auf Schwarz/Weiß
     umgestellt (passend zum Prototyp, der Blau nur für den
     Sendungsstatus "unterwegs" nutzt, nicht als UI-Akzent).
  5. **Neuladen-Button** aus den einzelnen Modul-Köpfen raus, sitzt
     jetzt zentral im globalen Header (`#neu-laden-global`, ruft
     `modul.aktualisieren()` des jeweils aktiven Moduls auf).
  6. **Zurück-Buttons** ohne Rahmen/Hintergrund, nur noch Text. **Tab-
     Leiste** ohne grauen Container-Hintergrund.
  7. **Individuelle Icons + Status-Punkte** statt generischer Icons/
     Status-Pillen bei Sendungen (`kategorisiereSendungIcon`) und
     Transaktionen (`kategorisiereTransaktionIcon`).
  8. **Finanzen-Übersicht-Neustruktur:** Tab-Leiste 11 → 6 Tabs
     (Übersicht/Transaktionen/Analyse/Regelmäßige Ausgaben/Teile/
     Bestellen). Kontostand-Karte zeigt "Kontostand" und "Warenwert"
     getrennt statt einem kombinierten "echt"/"unecht"-Wert. Neues
     Kreisdiagramm für Ausgaben nach Kategorie
     (`kreisdiagrammSegmente`, handgebautes SVG). Drei neue Kacheln
     (Einnahmen+Ausgaben/Konten/Schulden) führen zu Detailansichten
     statt eigener Tabs. Dabei nebenbei behoben: Klick auf die
     Zeitraum-Buttons (7T/30T/…) löste durch fehlendes
     `stopPropagation()` eine versehentliche Navigation zu Home aus.

  **Explizit nicht umgesetzt:** eine Wisch-Geste zum Zurücknavigieren
  war Teil der Spec-Diskussion, vom Nutzer aber verworfen.

  Details: `docs/superpowers/specs/2026-09-22-etappe-4-sub-s-design-perf-verfeinerung-design.md`,
  `docs/superpowers/plans/2026-09-22-etappe-4-sub-s-design-perf-verfeinerung.md`,
  `docs/PROJEKT-LOG.md`, Eintrag 2026-09-22 ("Sub-Etappe S: Design-/
  Performance-Verfeinerung").

**Wichtige Arbeitsweise-Regel ab 2026-09-19 (Prototyp-Phase):** Diese
gesamte Backlog-Abarbeitung (A–Q, seit 2026-09-22 A–S) wird bewusst als **Prototyp**
behandelt, kein sauberer Endzustand. Jeden Coding-Schritt beim Umsetzen
dokumentieren — **auch Fehler im Code und Ansätze, die nicht
funktioniert haben**, nicht nur das Endergebnis. Grund: Mark erwartet,
danach vieles zu ändern/Fehler zu finden, und will die Doku (inkl.
Fehler-Historie) später nutzen, um mit einem einzigen guten Plan einen
sauberen Neuaufbau zu machen.

**Weiterhin unverändert offen** (nicht Teil dieser Sub-Etappen-Liste):
echte PNG-Icons (192/512, `apple-touch-icon`, seit Etappe 0), kompletter
manueller Testlauf am echten Gerät (seit Etappe 2–5).

**Reihenfolge ab jetzt (Nutzer-Entscheidung 2026-09-21/22, R-Vorzug +
Spikes-ans-Ende-Regel 2026-09-22):** Nachdem das parallele Brainstorming
vieler Sub-Etappen gleichzeitig zu den oben dokumentierten
Fork-Vorfällen führte, hat Mark die Reihenfolge bewusst zurück auf "eine
Sache nach der anderen, fertig bauen" gestellt: erst **E+F** (fertig),
dann **B** (Finanzen-Redesign, fertig), dann der **Rest von C**
(Transaktionen-Detail-Klick, fertig — damit auch ganz C fertig), dann
**D** (Rechnungen-Modul, fertig), dann **R** (UI-Politur &
Diktat-Korrekturen, fertig), dann **S** (Design-/Performance-
Verfeinerung — vom Nutzer am 2026-09-22 direkt im Anschluss an R
eingeschoben, jetzt ebenfalls **fertig**).

**Danach explizit (Nutzer-Entscheidung 2026-09-22): erst alles bauen,
was ohne Spike direkt umsetzbar ist — Spikes kommen ganz zuletzt,
Mark will zuerst, dass alles Bestehende funktioniert.** **N ist jetzt
fertig (2026-09-27).** Als **nächster Schritt O**, dann **P**, **Q**
(Spec+Plan jeweils schon geschrieben, siehe Bullets oben), danach **I**
(Wetter-Widget —
hat bereits eine Spec, aber noch keinen fertig abgestimmten Plan,
prüfen ob noch offene Fragen aus dem ursprünglichen Brainstorming
bestehen). **Ganz zuletzt, in beliebiger Reihenfolge, alles was einen
Spike/Machbarkeits-Check braucht:** **M** (CalDAV-Spike), **H**
(KI-Fortschritt/Wächter-Spike), **G** (Google-Drive-Spike), **J**
(eBay-Spike), sowie die Sicherheits-/Auth-lastigen Punkte **K+L**.

**Session-Begrenzung 2026-09-22 (Nutzer-Entscheidung):** Der Nutzer hat
Bau-Sessions explizit **nach Tasks begrenzt** statt "immer weiter bis
zum Nutzungslimit" — Grund: Claude hat keinen Einblick in
Token-Verbrauch/Nutzungslimit-Prozentzahlen und kann eine
zeit-/tokenbasierte Grenze nicht selbst einhalten. Sub-Etappe D wurde
danach in einer eigenen, freigegebenen Session gebaut. Für künftige
Sessions: Umfang lieber explizit nach Tasks/Sub-Etappen begrenzen
lassen statt nach Zeit/Tokens.

**Nächster Schritt beim Fortsetzen:** Sub-Etappen A, E+F, B, C, D, R, S
und N sind komplett umgesetzt und dokumentiert (A: Spec
`docs/superpowers/specs/2026-09-19-etappe-4-sub-a-konten-einnahmen-schulden-design.md`,
Plan `.superpowers/sdd/2026-09-19-etappe-4-sub-a-konten-einnahmen-schulden/`;
E+F: Spec
`docs/superpowers/specs/2026-09-21-etappe-4-sub-e-f-design-einstellungen-detailklicks-design.md`,
Plan + Ledger
`.superpowers/sdd/2026-09-21-etappe-4-sub-e-f-design-einstellungen-detailklicks/`;
B: Spec
`docs/superpowers/specs/2026-09-21-etappe-4-sub-b-finanzen-redesign-design.md`,
Plan + Ledger
`.superpowers/sdd/2026-09-21-etappe-4-sub-b-finanzen-redesign/`; Rest
von C: kein eigener Plan nötig, kleine Erweiterung nach bestehendem
Muster, siehe `docs/PROJEKT-LOG.md`; D: Spec
`docs/superpowers/specs/2026-09-21-etappe-4-sub-d-rechnungen-design.md`,
Plan + Ledger
`.superpowers/sdd/2026-09-21-etappe-4-sub-d-rechnungen/`; R: kein
eigenes Spec-Dokument (bounded-Brainstorming im Chat), Plan
`docs/superpowers/plans/2026-09-22-etappe-4-sub-r-ui-politur.md`,
9 Tasks in zwei 4er-Batches + einem Doku-Task gebaut; S: Spec
`docs/superpowers/specs/2026-09-22-etappe-4-sub-s-design-perf-verfeinerung-design.md`,
Plan `docs/superpowers/plans/2026-09-22-etappe-4-sub-s-design-perf-verfeinerung.md`,
13 Tasks in drei 4er-Batches + einem Doku-Task gebaut, durchgehend ohne
Zwischenstopp auf Nutzerwunsch); N: Spec
`docs/superpowers/specs/2026-09-22-etappe-4-sub-n-handyreparatur-auftraege-design.md`
(wichtige Korrektur zur ursprünglichen Backlog-Notiz: Geschäftsmodell
ist Ankauf-Reparatur-Weiterverkauf, kein Kunden-Reparaturservice), Plan
+ Ledger
`.superpowers/sdd/2026-09-22-etappe-4-sub-n-handyreparatur-auftraege/`,
8 Tasks gebaut am 2026-09-27 — Tasks 1-4 mit Nutzer-Freigabe zwischen
den Blöcken, Tasks 5-8 auf explizite Nutzer-Freigabe hin durchgehend
ohne weiteren Zwischenstopp, ein Fix-Round (NaN-Validierung
Verkaufspreis-Prompt, s. `docs/PROJEKT-LOG.md`)). Als Nächstes:
**Sub-Etappe O** (Teile-Bestellen ↔ Sendungen verknüpfen) — noch keine
Spec/Plan, Jede weitere Sub-Etappe danach ebenso einzeln, nicht alles
auf einmal.

**Muster für alle Etappen dieser Session** (bei Fortsetzung beibehalten,
falls nicht anders gesagt): `superpowers:brainstorming` →
`superpowers:writing-plans` → `superpowers:subagent-driven-development`,
direkt auf `main` (kein Feature-Branch, Nutzer-Entscheidung), nach jeder
Task/jedem Meilenstein `git push origin main` (Controller pusht selbst,
nicht der Nutzer). Nach jeder fertigen (Sub-)Etappe: `docs/PROJEKT-LOG.md`
+ `CLAUDE.md` aktualisieren.

## Aufbau (Stand Etappe 8 v2 – Navigations-Redesign + Optik-Addendum nach Marks Prototyp)

- `index.html` – App-Hülle: Login-Ansicht + Dashboard-Ansicht mit fester
  Tab-Leiste unten. **Kein globaler Logout-Button mehr** (`#logout` entfernt
  seit Etappe 8 v2) – Abmelden läuft nur noch über den Profil-Screen.
- `app.css` – gemeinsames Design-Token-System (`:root`-CSS-Variablen, hell +
  dunkel), Quelle seit Etappe 8 v2: **Marks eigener Prototyp**
  (`docs/superpowers/specs/2026-09-17-etappe-8-redesign-prototyp.html`), 1:1
  übernommen (nicht mehr das ältere Pixelanalyse-Redesign). Dunkel:
  `--bg:#000000`, `--karte:#0A0A0B`, `--karte-getoent:#0D0D0F`,
  `--text:#fff`, `--akzent:#ffffff` (**seit Sub-Etappe S**, 2026-09-22 —
  ursprünglich `#0A84FF`/iOS-Blau wie im Prototyp übernommen, auf
  Nutzerwunsch auf neutrales Schwarz/Weiß umgestellt; der Prototyp
  selbst nutzt Blau ohnehin nur für die Sendungsstatus-Markierung
  "unterwegs", nicht als UI-Akzent). Hell: `--bg:#F7F8FA`,
  `--karte:#fff`, `--text:#14161A`, `--akzent:#14161A`. Gemeinsam für beide Themes:
  `--radius:16px`, `--schatten` (Box-Shadow-Token), `--nav-bg`
  (halbtransparent + `backdrop-filter: blur(10px)` für die Bottom-Nav),
  getönte Hintergründe `--hm-rot-bg`/`--hm-gruen-bg`/`--akzent-bg`. Default
  folgt Systemeinstellung (`prefers-color-scheme`), überschreibbar über
  `js/theme.js` (`data-theme`-Attribut auf `<html>`, Wahl landet in
  `localStorage`) – **kein** erzwungenes Dunkel-Theme, obwohl der Prototyp
  selbst dunkel als Standard hat. Icon-Karten-Designsprache (gilt für alle
  Module automatisch, da alle dieselben Klassen nutzen): `.icon-badge`
  (rund, neutral, `--icon-bg`/`--icon-farbe`), `.stat-karte`/`.stat-karte.gross`
  (große Übersichtskarten, `.gross` nutzt `--karte-getoent`),
  `.stat-grid`/`.stat` (3er-Raster für Mini-Kennzahlen, Home), `.tab-leiste`
  als Pillen-Segmented-Control (aktiv = dunkle Pille `--pille-bg`),
  `.avatar` (Kreis mit Anfangsbuchstabe, Profil).
- `js/app.js` – Einstieg: verdrahtet Auth, Routing, Registry, Tab-Leiste unten
  und Detail-Routing (`#/modul/unterseite`) mit dem DOM. **Seit Etappe 8 v2:**
  feste Nav-Liste `NAV_MODULE = ['home', 'finanzen', 'berichtsheft', 'suche',
  'profil']` – die Bottom-Nav wird aus dieser Liste gerendert, **nicht** mehr
  automatisch aus allen registrierten Modulen (`alleModule()`). Ohne Hash
  öffnet die App `holeModul('home')`. Ernährung/To-dos/Sendungen sind
  weiterhin über `registriere()` registriert und per Hash erreichbar
  (`#/ernaehrung`, `#/todos`, `#/sendungen`), tauchen aber nicht in
  `NAV_MODULE` auf, haben also keinen eigenen Bottom-Nav-Punkt mehr.
- `js/router.js` – `parseHash('#/modul/unterseite/detail')` → `{ modul,
  unterseite, detail }`. **Seit Sub-Etappe E+F (2026-09-22)** erkennt
  die Regex ein drittes Segment (`detail`, z. B. eine Datensatz-ID),
  `null` wenn nicht vorhanden — Grundlage für die Detail-Klick-Routen
  in Sendungen/Termine/To-dos (s. u.).
- `js/view.js` – `entscheideAnsicht(session)` → `'login'` | `'dashboard'`.
- `js/auth.js` – Auth-Wrapper: `sendeMagicLink`, `holeSession`, `meldeAb`,
  `beiAuthWechsel` (Magic-Link) sowie `registrierePasskey`, `meldeAnMitPasskey`
  (Passkey/WebAuthn, seit 2026-09-17 – Supabase-Feature ist "Experimental",
  Magic-Link bleibt als Fallback). Passkey funktioniert nur auf der echten
  Live-Domain, nicht auf `localhost` (Relying-Party-ID ist fest auf
  `mkunau-ctrl.github.io`).
- `js/supabase.js` – Supabase-Client (Projekt-URL + Publishable-Key, öffentlich ok); `supabase-js@2.116.0` per jsDelivr-ESM.
- `js/theme.js` – Hell/Dunkel-Umschalter: `wendeThemeAn` (beim Start), `wechsleTheme`, `aufgeloestesTheme`.
- `js/registry.js` – Modul-Registry: `registriere`, `alleModule`, `holeModul`, `leereRegistry`.
- `js/module/README.md` – Modul-Schnittstelle (`id`, `titel`, `renderKachel`, `init`).
- `js/module/ernaehrung/` – erstes Fachmodul:
  - `index.js` – Registrierung, Tab-Leiste, Unter-Routing, Kachel-Text.
  - `daten.js` – einzige Datei mit Supabase-Netzwerkzugriff (Items, Log, Gewicht, Settings).
  - `zeitplan.js` – `istFaellig` (täglich/wochentage/intervall).
  - `berechnung.js` – `tagesStatus`, `streak`, `quoteProPunkt`, `prognose`, `heatmapDaten`.
  - `heute.js`, `liste.js`, `gewicht.js`, `statistik.js`, `infos.js` – die fünf Tabs.
  Details/Entscheidungen: `docs/superpowers/specs/2026-09-09-etappe-1-ernaehrung-design.md`.
- `js/module/todos/` – zweites Fachmodul (Aufgaben):
  - `index.js` – Registrierung, Tabs „Offen"/„Erledigt", Kachel-Text.
  - `daten.js` – Supabase-Zugriff auf `todos` + `todo_vorlagen`.
  - `planung.js` – `naechsteFaelligkeit`, `sortiereOffeneTodos`, `istUeberfaellig`.
  - `offen.js`, `erledigt.js` – die zwei Tabs. **Seit Sub-Etappe E+F
    (2026-09-22)** sind Zeilen anklickbar → `#/todos/offen/<id>` bzw.
    `#/todos/erledigt/<id>`; Abhak-Checkbox und Löschen-Button stoppen
    das Klick-Bubbling weiterhin selbst (bei der Checkbox zusätzlich
    das umschließende `<label>`, siehe Fix-Historie in
    `docs/PROJEKT-LOG.md`).
  - `todo-detail.js` (neu) – `zeigeTodoDetail`, Detailansicht mit
    Zurück-Navigation.
  Details: `docs/superpowers/specs/2026-09-16-etappe-2-todos-design.md`
  und `docs/superpowers/specs/2026-09-21-etappe-4-sub-e-f-design-einstellungen-detailklicks-design.md`.
- `js/module/finanzen/` – drittes Fachmodul (Ausgaben/Einnahmen/Kontostand/
  Konten/Schulden), **seit Etappe 8 v2 inklusive des ehemaligen
  Lager-Moduls**, **seit Sub-Etappe A (2026-09-21) inklusive Mehrkonten,
  Einnahmen und Schulden**, **seit Sub-Etappe B (2026-09-22) mit den
  drei Prototyp-Tabs Übersicht/Transaktionen/Analyse ganz vorne**,
  **seit Sub-Etappe S (2026-09-22) auf 6 Tabs reduziert**:
  - `index.js` – Registrierung, Tabs „Übersicht"/„Transaktionen"/
    „Analyse"/„Regelmäßige Ausgaben"/„Teile"/„Bestellen", Kachel-Text.
    **Seit Sub-Etappe S kein eigener Neuladen-Button mehr im
    Modul-Kopf** — stattdessen `aktualisieren()`-Methode im
    `registriere`-Block, die der globale Header-Button
    (`#neu-laden-global` in `js/app.js`) aufruft. Hält seit Sub-Etappe B
    den **geteilten Zeitraum-Zustand** (`zeitraum`/`setZeitraum`), der an
    `zeigeFn(inhalt, zustand, aktualisieren, zeitraum, setZeitraum,
    detail)` durchgereicht wird — Übersicht und Transaktionen teilen
    sich denselben Zeitraum-Filter. **„Ausgaben"/„Einnahmen"/
    „Kontostand"/„Konten"/„Schulden" sind seit Sub-Etappe S keine
    eigenen Tabs mehr** — ihre Funktionalität ist in die Übersicht
    gewandert (s. u.), die zugehörigen Dateien bestehen unverändert
    fort und werden per Detail-Route aus der Übersicht heraus geladen.
  - `daten.js` – Supabase-Zugriff auf `expenses` + `finance_settings` +
    `parts` (Teile-Zugriff `speicherTeil`/`entferneTeil`/`setzeStatus` 1:1
    aus dem ehemaligen `lager/daten.js` übernommen) + seit Sub-Etappe A
    zusätzlich `konten`/`einnahmen`/`einnahmen_vorlagen`/`schulden`/
    `schulden_zahlungen` (`legeEinnahmeAn` inkl. optionaler Wiederkehr,
    `bestaetigeEinnahmenVorlage`, `entferneEinnahme`, `legeKontoAn`,
    `legeSchuldAn`, `verbucheZahlung`) + seit Sub-Etappe B zusätzlich
    `ausgaben_vorlagen` (`legeAusgabenVorlageAn`,
    `bestaetigeAusgabenVorlage` — **legt beim Anlegen bewusst KEINE
    begleitende `expenses`-Zeile an**, dokumentierte Spec-Abweichung,
    siehe `docs/PROJEKT-LOG.md` Eintrag 2026-09-22).
  - `berechnung.js` – `summeProMonat`, `summenProKategorie`,
    `erkenneAbos`, plus aus dem ehemaligen `lager/berechnung.js`
    übernommen: `warenwert`, `sortiereTeile`, `merkliste`,
    `naechsterStatus`; seit Sub-Etappe A: `kontostandProKonto`,
    `gesamtKontostand`, `unechterGesamtKontostand`,
    `schuldenRestbetrag`, `offeneSchulden`, `sortiereSchulden`,
    `nettoVermoegen`; seit Sub-Etappe B zusätzlich: `zeitraumVon`,
    `summenProKategorieZeitraum`, `summenProBezeichnungZeitraum`,
    `letzteMonate`, `jahresUebersicht`, `kontostandVerlauf`,
    `zuCsvZeilen` (nutzt intern `csvFeldSicher` — stellt Freitextfeldern,
    die mit `=`/`+`/`-`/`@` beginnen, ein Apostroph voran, Schutz gegen
    CSV-Formel-Injection beim Öffnen in Excel/Sheets); seit Sub-Etappe S
    zusätzlich `kategorisiereTransaktionIcon` (Stichwort-Zuordnung für
    individuelle Transaktions-Icons, analog `kategorisiereIconTyp`) und
    `kreisdiagrammSegmente` (reine Segment-/Farb-/Offset-Berechnung
    fürs Kategorien-Kreisdiagramm, handgebautes SVG ohne Chart-Framework).
  - `uebersicht.js` – seit Sub-Etappe S die zentrale Seite des Moduls:
    Kontostand-Karte zeigt „Kontostand" und „Warenwert" als zwei
    getrennte Zahlen (ersetzt das frühere kombinierte „echt"/„unecht"),
    darunter das neue Kreisdiagramm für Ausgaben nach Kategorie, darunter
    drei Kacheln „Einnahmen & Ausgaben"/„Konten"/„Schulden", die per
    Detail-Route (`#/finanzen/uebersicht/einnahmen-ausgaben` bzw.
    `konten`/`schulden`) die bestehenden, inhaltlich unveränderten
    Dateien `einnahmen.js`/`konten.js`/`schulden.js` einblenden statt
    eigener Tabs. Seit Sub-Etappe R zusätzlich klickbare
    Ausgaben-Kategorien auf `kategorie-detail.js` (Detailliste inkl.
    Kassenbon-Foto-Ausgaben, mit Textsuche). Ein Bug aus der
    ursprünglichen Kontostand-Karte (Klick auf Zeitraum-Buttons löste
    durch fehlendes `stopPropagation()` eine versehentliche Navigation
    zu Home aus) ist seit dem Sub-Etappe-S-Umbau (Elternkarte nicht mehr
    klickbar) behoben. **Bekannter loser Faden aus Sub-Etappe S:**
    `finanzen/kontostand.js` (die alte, vierte "Kontostand"-Tab-Datei
    mit Gesamt-Kontostand/Ausgaben-diesen-Monat/unechtem
    Kontostand/Netto-Vermögen) ist seit der Tab-Reduzierung **von
    nirgends mehr referenziert** (verifiziert: weder in `TABS`/`LADER`
    noch als Kachel-Ziel) — kein Fehler/Bug, aber totes Gewicht im
    Repo, das bei Gelegenheit entweder gelöscht oder als vierte Kachel
    ergänzt werden sollte. `transaktionen.js` (seit "Rest von C" mit
    Detail-Klick auf `transaktion-detail.js`, seit Sub-Etappe S mit
    individuellen Icons je Händler/Kategorie statt generischem
    Einnahme-/Ausgabe-Icon), `analyse.js` (seit Sub-Etappe R zusätzlich
    mit klickbaren Ausgaben-Kategorien auf `kategorie-detail.js`),
`regelmaessige-ausgaben.js`
    (seit Sub-Etappe B, **ersetzt** `abos.js` — echte
    `ausgaben_vorlagen` + „Bezahlt"-Bestätigung + weiterhin die
    automatische Muster-Erkennung `erkenneAbos` als Vorschlag), `teile.js`,
    `bestellen.js`. **`monat.js` und `abos.js` existieren seit
    Sub-Etappe B nicht mehr** (vollständig durch `analyse.js` bzw.
    `regelmaessige-ausgaben.js` ersetzt). Seit Sub-Etappe A: `einnahmen.js`
    (fällige wiederkehrende Einnahmen bestätigen, Liste, Formular für
    neue Einnahmen — **das erste echte Eingabeformular der ganzen App**,
    bisher lief jede Dateneingabe seit Etappe 2 nur per Chat-Diktat;
    Einnahmen unterstützen jetzt beides), `konten.js` (Kontostände +
    Anlegen-Formular + „Neu setzen" + je Konto die eigene
    Transaktionsliste), `schulden.js` (Schulden je Richtung
    `ich_schulde`/`mir_wird_geschuldet` + Anlegen-Formular + Teilzahlung
    erfassen + je Schuld der eigene Zahlungsverlauf). **Neue
    wiederkehrende Einnahmen-Vorlagen anlegen ist bewusst nur per
    Chat-Diktat möglich** (`legeEinnahmeAn`s optionaler
    `wiederkehr`-Parameter existiert genau dafür): `einnahmen.js`s
    Formular bestätigt nur fällige, bereits bestehende Vorlagen und
    zeigt kein Feld zum Anlegen einer neuen Wiederkehr – so von der
    Definition-of-Done dieser Sub-Etappe vorgesehen, kein fehlendes
    Feature (Fix wave 2026-09-21 hat das geprüft, keine Änderung nötig).
  Details Ursprungs-Modul: `docs/superpowers/specs/2026-09-16-etappe-3-finanzen-design.md`
  (Lager-Ursprung: `docs/superpowers/specs/2026-09-16-etappe-4-lager-design.md`).
  Absorption in Etappe 8 v2:
  `docs/superpowers/specs/2026-09-18-etappe-8-redesign-v2-design.md`
  (Abschnitt 5). **`js/module/lager/` existiert nicht mehr** (Modul,
  Tests und Registrierung in `js/app.js` entfernt; die `parts`-Tabelle in
  Supabase ist unverändert, nur der Zugriff ist gewandert). Details
  Sub-Etappe A: `docs/superpowers/specs/2026-09-19-etappe-4-sub-a-konten-einnahmen-schulden-design.md`
  und `docs/PROJEKT-LOG.md` (Eintrag 2026-09-21). Details Sub-Etappe B:
  `docs/superpowers/specs/2026-09-21-etappe-4-sub-b-finanzen-redesign-design.md`
  und `docs/PROJEKT-LOG.md` (Eintrag 2026-09-22).
- `js/module/home/` – Home-Screen (Etappe 8 v2, kein eigenes `berechnung.js`,
  nur Zusammenstellung bestehender Logik):
  - `daten.js` – lädt parallel `finanzen/daten.js:ladeAlles()`,
    `todos/daten.js:ladeAlles()`, `sendungen/daten.js:ladeAlles()`.
  - `index.js` – Registrierung (`id:'home'`, Default-Startseite ohne Hash).
    Zeigt Kontostand-Karte (echt + unecht) sowie "Nächste Termine"/
    "Aktuelle Sendungen"/"Offene To-dos" mit "Alle anzeigen"-Links. Klick
    auf die Kontostand-Karte springt zu `#/home/kontostand`.
  - `kontostand.js` (neu seit Sub-Etappe B, 2026-09-22) –
    `zeigeKontostandDetail`: eigener Detail-Screen mit Prototyp-Balance-
    Karte (Augen-Icon zum Ausblenden des Betrags), echter Sparkline über
    `kontostandVerlauf` (30 Tage) und Warenwert-Zeile. Routing über das
    `unterseite`-Segment von `parseHash` (`#/home/kontostand`), nicht
    über das dritte `detail`-Segment.
  Details: `docs/superpowers/specs/2026-09-18-etappe-8-redesign-v2-design.md`
  (Abschnitt 4), Kontostand-Detail-Screen:
  `docs/superpowers/specs/2026-09-21-etappe-4-sub-b-finanzen-redesign-design.md`.
- `js/module/suche/` – Suche-Screen (Etappe 8 v2), **seit Sub-Etappe E+F
  (2026-09-22) nach Prototyp umgebaut**:
  - `berechnung.js` – `sucheAlles(zustand, suchtext)`: reine Volltextsuche
    über `expenses.notiz`, `todos.text`, `sendungen.haendler`/`beschreibung`,
    `termine.titel`, case-insensitiv, liefert `{ typ, titel, info, ziel }[]`
    (getestet, kein Netz/DOM). **Seit E+F:** `ziel` zeigt bei
    todo/sendung/termin auf die jeweilige Detailroute inkl. ID
    (`#/todos/offen/<id>` etc.) statt nur auf die Listenansicht.
  - `daten.js` – lädt dieselben drei Quellen wie Home.
  - `index.js` – Registrierung (`id:'suche'`). **Seit E+F:** zeigt ohne
    Eingabe Schnelleinstiege (Kontostand/Rechnungen/Sendungen/
    Berichtsheft/Dokumente, zwei davon vorerst Deko-Platzhalter) und
    „Letzte Suchen" (`localStorage`-Schlüssel `letzteSuchen`, max. 5),
    mit Eingabe die Live-Trefferliste mit Sprung zur Detailroute.
  Details: `docs/superpowers/specs/2026-09-18-etappe-8-redesign-v2-design.md`
  (Abschnitt 7) und
  `docs/superpowers/specs/2026-09-21-etappe-4-sub-e-f-design-einstellungen-detailklicks-design.md`.
- `js/module/profil/` – Profil-Screen (Etappe 8 v2), **seit Sub-Etappe
  E+F (2026-09-22) nach Prototyp umgebaut**:
  - `index.js` – Registrierung (`id:'profil'`), kein eigenes `daten.js`
    (nutzt `holeSession()` aus `js/auth.js`). Zeigt Avatar-Kreis mit erstem
    Buchstaben der E-Mail-Adresse, E-Mail-Adresse, ein Menü (Persönliche
    Daten/Konten & Verbindungen/Dokumente sind bewusst Deko-Platzhalter,
    „Berichtsheft" → `#/berichtsheft`, „App-Einstellungen" →
    `#/einstellungen`) und Abmelden-Button (ruft `meldeAb()`). Der
    frühere globale Header-Logout-Button ist entfernt – Abmelden geht
    nur noch hier. Der Prototyp-Menüpunkt "Sicherheit" ist bewusst
    weggelassen (in Einstellungen aufgegangen, s. u.).
  Details: `docs/superpowers/specs/2026-09-18-etappe-8-redesign-v2-design.md`
  (Abschnitt 8) und
  `docs/superpowers/specs/2026-09-21-etappe-4-sub-e-f-design-einstellungen-detailklicks-design.md`.
- `js/module/einstellungen/` – Einstellungen-Screen (neu, Sub-Etappe E+F,
  2026-09-22), kein eigener Bottom-Nav-Punkt (s. Abschnitt "Nav"):
  - `index.js` – Registrierung (`id:'einstellungen'`). Abschnitte
    Darstellung (Dark-Mode-Schalter, Schriftgröße-Auswahl,
    Push-/E-Mail-Benachrichtigungen als Deko-Schalter), Verbundene
    Dienste (Deko), Sicherheit (Passkey-Einrichtung, nutzt bestehendes
    `registrierePasskey`), App (Datenexport-Button, Versionsnummer).
  - `schriftgroesse.js` – `aktuelleSchriftgroesse`/`setzeSchriftgroesse`/
    `wendeSchriftgroesseAn`: Werte klein/normal/groß, `localStorage`-
    Schlüssel `schriftgroesse`, setzt `data-schriftgroesse` am
    `<html>`-Element; `app.css` hat dafür `font-size`-Overrides. Wird
    beim App-Start zusätzlich zu `wendeThemeAn()` aus `js/app.js`
    aufgerufen, sonst wirkt eine gespeicherte Schriftgröße erst nach dem
    nächsten manuellen Wechsel.
  - `export.js` – `sammleAlleDaten()` (lädt parallel alle fünf Module
    über deren jeweiliges `ladeAlles()`), `ladeAlsDatei(daten)`
    (Blob-Download als JSON).
  Details: `docs/superpowers/specs/2026-09-21-etappe-4-sub-e-f-design-einstellungen-detailklicks-design.md`.
- `js/module/rechnungen/` – neues, eigenständiges Modul (Sub-Etappe D,
  2026-09-22): offene/bezahlte/überfällige Rechnungen (Stromrechnung,
  Telefonrechnung, Mitgliedsbeiträge etc.), komplett getrennt vom
  `expenses`-Datenmodell. Kein eigener Bottom-Nav-Punkt (s. Abschnitt
  "Nav") – Einstieg über den Suche-Schnelleinstieg "Rechnungen"
  (`#/rechnungen`, seit E+F dekorativ, jetzt echt verlinkt):
  - `berechnung.js` – `istUeberfaellig(rechnung, heute)` (reiner
    Datumsvergleich: `status==='offen'` und `faellig_am < heute`, kein
    gespeichertes Feld, kein Kulanz-Zeitraum),
    `sortiereRechnungen(rechnungen, heute)` (überfällig → offen →
    bezahlt, jeweils nach Fälligkeit/`bezahlt_am` sortiert),
    `summeOffenerRechnungen(rechnungen)`.
  - `daten.js` – Supabase-Zugriff auf `rechnungen`: `ladeAlles`,
    `legeRechnungAn({haendler,betrag,faellig_am,notiz,quelle})` (auch
    für Chat-Diktat/Foto-Erfassung nutzbar, analog Einnahmen/Konten/
    Schulden aus Sub-Etappe A), `setzeRechnungBezahlt(id)`,
    `entferneRechnung(id)`.
  - `index.js` – Registrierung (`id:'rechnungen'`), Summenkarte
    "Offene Rechnungen", Filter-Chips (Alle/Offen/Bezahlt/Überfällig,
    wiederverwendet `.chips`/`.chip`-CSS aus Sub-Etappe B), Formular,
    Liste mit "als bezahlt markieren"/Entfernen.
  Eine bezahlte Rechnung erzeugt **bewusst keine** `expenses`-Zeile
  (Doppel-Buchungs-Risiko) – die tatsächliche Ausgabe läuft weiterhin
  über den etablierten Chat-Diktat/Foto-Weg. Fälligkeits-Erinnerungen
  auf dem Home-Screen sind bewusst nicht Teil dieser Sub-Etappe
  (kommt mit Sub-Etappe M). Details:
  `docs/superpowers/specs/2026-09-21-etappe-4-sub-d-rechnungen-design.md`
  und `docs/PROJEKT-LOG.md` (Eintrag 2026-09-22).
- `js/module/handyreparatur/` – neues, eigenständiges Modul
  (Sub-Etappe N, 2026-09-27): Ankauf-Reparatur-Weiterverkauf von
  Handys. Kein eigener Bottom-Nav-/Finanzen-Tab-Punkt — Einstieg über
  den Suche-Schnelleinstieg "Handyreparaturen" (`#/handyreparatur`):
  - `berechnung.js` – `naechsterAuftragStatus` (zyklisch
    offen→fertig→verkauft→offen), `erwarteterGewinn` (Summe
    voraussichtlicher Verkaufspreis minus Warenwert über offene
    Aufträge mit hinterlegtem Preis), `istGewinnImMonat` (Ist-Gewinn
    aus im Monat verkauften Aufträgen), `sortiereAuftraege` (offen vor
    fertig vor verkauft, sonst neueste zuerst).
  - `daten.js` – Supabase-Zugriff auf `handyreparatur_auftraege`:
    `ladeAlles` (lädt zusätzlich `konten` fürs Hauptkonto),
    `legeAuftragAn`, `setzeAuftragStatus` (erzeugt beim Wechsel zu
    "verkauft" automatisch einen `einnahmen`-Eintrag über die
    bestehende `legeEinnahmeAn`), `entferneAuftrag`.
  - `index.js` – Filter-Chips (Alle/Offen/Fertig/Verkauft),
    Summenkarte "Erwarteter Gewinn", Formular, Statuswechsel per
    Klick (Verkaufspreis-Prompt mit `Number.isFinite`-Validierung
    gegen Fehleingaben wie Komma-Dezimalzahlen), Entfernen — nach dem
    Vorbild von `js/module/rechnungen/`.
  `finanzen/berechnung.js`s `warenwert(teile, reparaturAuftraege)`
  bezieht offene/fertige (nicht verkaufte) Aufträge automatisch mit
  ein — genutzt von Home ("Unecht"-Wert), dem Kontostand-Detail-Screen
  (`home/kontostand.js`) und Finanzen-Übersicht ("Warenwert").
  `unechterGesamtKontostand`/`nettoVermoegen` in `finanzen/berechnung.js`
  kennen die Aufträge NICHT (Fallstrick: dort `warenwert(teile)` ohne
  Aufträge — Aufrufer müssen `stand + warenwert(teile, auftraege)`
  selbst rechnen). Kein Kundenname-Feld (Geschäftsmodell ist
  Ankauf/Weiterverkauf, kein Kundenservice). Details:
  `docs/superpowers/specs/2026-09-22-etappe-4-sub-n-handyreparatur-auftraege-design.md`
  und `docs/PROJEKT-LOG.md` (Eintrag 2026-09-27).
- `js/module/berichtsheft/` – fünftes Fachmodul (Ausbildungsnachweis),
  **Anzeigename seit Etappe 8 v2 "Ausbildung"** (interne Modul-ID bleibt
  unverändert `berichtsheft`, keine Routen-/Datenbank-Änderung):
  - `index.js` – Registrierung, Kachel-Text. **Seit Sub-Etappe E+F
    (2026-09-22):** Tabs „Übersicht"/„Berichtsheft"/„Drucken" (vorher
    „Einträge"/„Drucken"), Default-Tab ist jetzt „Übersicht" statt
    „Einträge".
  - `daten.js` – Supabase-Zugriff auf `berichtsheft_eintraege` +
    `berichtsheft_settings`. **Seit E+F:** `ladeAlles` lädt zusätzlich
    alle `termine` und offene `todos` (für den Übersicht-Tab).
  - `berechnung.js` – `wochenStart`, `gruppiereNachWoche`,
    `ausbildungsjahr`, seit E+F zusätzlich `ausbildungsFortschritt`
    (Jahr + Prozent, für den Fortschritts-Ring).
  - `uebersicht.js` (neu, E+F) – Fortschritts-Ring (nutzt die aus dem
    Ernährung-Modul bekannte `.fortschritt-ring`-CSS) + „Nächste
    Termine" (`sortiereTermine` aus `sendungen/berechnung.js`) +
    „Offene Aufgaben" (`sortiereOffeneTodos` aus `todos/planung.js`).
  - `eintraege.js` – Liste + Formular.
  - `drucken.js` – Wochenweise Druckansicht (`@media print`, `window.print()`).
  Details: `docs/superpowers/specs/2026-09-16-etappe-5-berichtsheft-design.md`
  und `docs/superpowers/specs/2026-09-21-etappe-4-sub-e-f-design-einstellungen-detailklicks-design.md`.
  **Diktat-Weg:** Erzählt Mark im Chat einen oder mehrere Tage, fehlende
  Pflichtfelder (Datum, Stunden, Tätigkeiten) aktiv erfragen, dann direkt per
  Supabase-MCP in `berichtsheft_eintraege` schreiben (`user_id` s. u.).
- `js/module/sendungen/` – sechstes Fachmodul (Pakete/Termine, aus der
  E-Mail-Automatisierung befüllt, aber auch manuell nutzbar):
  - `index.js` – Registrierung, Tabs „Pakete"/„Termine", Kachel-Text.
  - `daten.js` – Supabase-Zugriff auf `sendungen` + `termine`.
  - `berechnung.js` – `sortiereSendungen`, `offeneSendungen`, `sortiereTermine`,
    `naechsterSendungStatus`; seit Sub-Etappe S zusätzlich
    `kategorisiereSendungIcon` (Stichwort-Zuordnung Handy/Kopfhörer/
    Kleidung/Elektronik, sonst Box-Icon — nutzt `haendler`+`beschreibung`).
    Vier Status-Kategorien: **`unterwegs`** →
    **`abholbereit`** (seit Etappe 3, 2026-09-19) → **`zugestellt`**, dazu
    der Sonderfall **`unbekannt`**. Zwei getrennte, exportierte Konstanten/
    Funktionen dafür (bewusst getrennt seit der Whole-Branch-Review von
    Etappe 3, da eine gemeinsame Zahl beide Zwecke nicht sauber abdeckte):
    `STATUS_PRIORITAET` (Sortierreihenfolge fürs UI, `unterwegs:0 <
    abholbereit:1 < unbekannt:2 < zugestellt:3`) und `STATUS_FORTSCHRITT` +
    `istStatusFortschritt(bestehenderStatus, neueKategorie)` (reine
    Vorwärts-Vergleichsfunktion für die Automatisierung, `unbekannt` im
    Bestand zählt dort als niedrigste Priorität `-1`). `STATUS_ZYKLUS`
    (unexportiert, nur fürs UI) definiert den Klick-Zyklus `unterwegs →
    abholbereit → zugestellt → unterwegs` (`unbekannt` klickt zu
    `unterwegs`).
  - `pakete.js`, `termine.js` – die zwei Tabs. **Seit Sub-Etappe
    E+F (2026-09-22)** sind Zeilen anklickbar → `#/sendungen/pakete/<id>`
    bzw. `#/sendungen/termine/<id>`; Status-/Löschen-Buttons stoppen das
    Klick-Bubbling selbst. **Seit Sub-Etappe S:** individuelles Icon
    (`kategorisiereSendungIcon`) statt immer derselben Box, Status als
    kleiner farbiger Punkt (`.dot`+Farbmodifikator) inline neben dem
    Statustext statt als separate rechtsbündige Pille (`.status-badge`
    existiert als CSS-Klasse weiterhin, wird hier aber nicht mehr
    verwendet) — der Klick-zum-Status-weiterschalten-Mechanismus blieb
    unverändert erhalten, nur die Optik änderte sich.
  - `sendung-detail.js`, `termin-detail.js` (neu, E+F) –
    `zeigeSendungDetail`/`zeigeTerminDetail`: Detailansicht mit
    Zurück-Navigation; bei Sendungen zusätzlich `abholcode`/
    `abholadresse`/`abholzeiten` und die Status-Historie aus
    `sendungen_ereignisse`. Seit Sub-Etappe S ebenfalls mit
    individuellem Icon + Status-Punkt statt Pille.
  - `daten.js` – **seit E+F:** `ladeAlles()` lädt zusätzlich
    `sendungen_ereignisse` (für die Detailansicht).
  Details: `docs/superpowers/specs/2026-09-16-etappe-6-8-automatisierung-auth-redesign-design.md`
  (Abschnitt 3.4), `docs/superpowers/plans/2026-09-16-etappe-6-email-automatisierung.md`,
  (Dedup/Status-Historie/Abholdaten) `docs/superpowers/specs/2026-09-19-etappe-3-sendungen-automatisierung-design.md`
  und `docs/superpowers/specs/2026-09-21-etappe-4-sub-e-f-design-einstellungen-detailklicks-design.md`.
- `js/module/ki/` – Modul „KI“ (AURORA-Anbindung, 2026-11-21, Branch
  `aurora-modul`): `index.js` (Registrierung, Router, Realtime-/Polling-Leben,
  `aktualisieren`), `daten.js` (einziger Supabase-Zugriff, Client für Tests
  über `setzeClient()` injizierbar; `ladeAlles`, `sendeChat`, `sendeAuftrag`,
  `abonniere`, `beende`), reine Logik `status.js`, `budget.js`, `baum.js`,
  `chat.js`, `ereignisse.js` (Tests `test/ki-*.test.js`), Ansichten
  `uebersicht.js`/`agent.js`/`verteilung.js`, DOM-Helfer `helfer.js`, Stil
  in `app.css` unter `ki-`. Mock-Harness `test/ki-harness.html` ohne Netz.
- `manifest.webmanifest`, `icon.svg` – PWA. **Echte PNG-Icons (192/512) und
  `apple-touch-icon` fehlen weiterhin** (offener Punkt seit Etappe 0).
- `sw.js` – **neu seit Sub-Etappe S (2026-09-22)**, Service Worker im
  Wurzelverzeichnis: Cache-first für die eigenen statischen Dateien
  (`CACHE_NAME` versioniert, alte Caches werden im `activate`-Event
  aufgeräumt), Cross-Origin-Requests (Supabase, jsDelivr-CDN) werden im
  `fetch`-Handler unangetastet durchgereicht. Registrierung in
  `js/app.js` am Dateiende (`navigator.serviceWorker.register`, mit
  Feature-Check, blockiert den App-Start nicht bei fehlender
  Unterstützung).
- `automatisierung/` – **lokales** Node-Skript, kein Teil der Browser-App:
  - `postfach-scan.mjs` – täglicher Scan von Marks GMX-Postfach per IMAP,
    Klassifikation jeder Mail per `claude -p` (Details/Warum siehe
    `docs/PROJEKT-LOG.md`, Eintrag 2026-09-17), schreibt Belege/Sendungen/
    Termine/**Rechnungen** (seit Sub-Etappe D, 2026-09-22) nach Supabase.
    **Seit Etappe 3 (2026-09-19):** erkennt
    bestehende Sendungen per Trackingnummer wieder
    (`findeBestehendeSendung`) und aktualisiert sie statt eine neue Zeile
    anzulegen (behebt den seit Etappe 6 bekannten Duplikat-Bug — jede
    Status-Mail einer Sendung erzeugte vorher eine eigene Zeile). Status
    bewegt sich dabei nur vorwärts (`istStatusFortschritt()` aus
    `js/module/sendungen/berechnung.js`). Legt bei jedem
    verarbeiteten Sendungs-Ereignis einen Eintrag in `sendungen_ereignisse`
    an (Status-Historie). Ohne bekannte Trackingnummer wird weiterhin neu
    angelegt (seltene Restlücke für Duplikate, siehe PROJEKT-LOG).
  - `klassifizieren.js` – `baustePrompt`, `parseKlassifikation`,
    seit Etappe 3 zusätzlich `kategorisiereStatus(statusText)` (bildet
    Freitext per Schlüsselwort-Muster auf eine der vier Status-Kategorien
    ab, Default `unbekannt`) — extrahiert dafür `statusText`/`ort`/
    `abholcode`/`abholadresse`/`abholzeiten` aus Sendungs-Mails (nur wenn
    wörtlich in der Mail vorhanden, sonst `null`) (reine Logik, getestet).
    **Seit Sub-Etappe D (2026-09-22):** `ERLAUBTE_TYPEN` kennt zusätzlich
    `rechnung` (noch offene, zu bezahlende Rechnung mit Fälligkeitsdatum
    — Abgrenzung zu `beleg`, das ein bereits bezahlter Kassenbon ist);
    `postfach-scan.mjs`s `schreibeErgebnis()` schreibt diesen Typ nach
    `rechnungen` (ohne `konto_id` — eine Rechnung ist noch keine
    Kontobuchung).
  - `letzter-lauf.js` – `leseLetztenLauf`, `schreibeLetztenLauf` (reine Logik, getestet).
  - `.env` (nicht im Repo, siehe Konventionen unten) – GMX- und Supabase-Zugangsdaten.
  - `letzter-lauf.json` (nicht im Repo) – Zeitstempel des letzten erfolgreichen Laufs.
  Läuft per Windows-Scheduled-Task täglich 7 Uhr, siehe unten.
- `test/` – `node --test` Unit-Tests: `router` (seit E+F inkl. Test für
  das dritte Hash-Segment `detail`), `view`, `registry`,
  `ernaehrung-zeitplan`, `ernaehrung-berechnung`, `todos-planung`,
  `finanzen-berechnung` (seit Etappe 8 v2 inkl. der ehemaligen
  Lager-Fälle: `warenwert`/`sortiereTeile`/`merkliste`/`naechsterStatus`;
  seit Sub-Etappe A, 2026-09-21, inkl. `kontostandProKonto`/
  `gesamtKontostand`/`unechterGesamtKontostand`/`schuldenRestbetrag`/
  `offeneSchulden`/`sortiereSchulden`/`nettoVermoegen` — die alten
  Einzelkonto-Funktionen `kontostand`/`unechterKontostand` gibt es nicht
  mehr), `berichtsheft-berechnung` (seit E+F inkl. `ausbildungsFortschritt`),
  `sendungen-berechnung`
  (seit Etappe 3, 2026-09-19, inkl. `abholbereit`-Sortierung/-Priorität/
  -Zyklus), `suche-berechnung` (seit E+F: `ziel` zeigt auf Detailrouten
  mit ID), `automatisierung-klassifizieren`
  (seit Etappe 3 inkl. `kategorisiereStatus`, seit Sub-Etappe D inkl.
  Typ `rechnung`), `automatisierung-letzter-lauf`, seit Sub-Etappe D
  neu: `rechnungen-berechnung` (`istUeberfaellig`/`sortiereRechnungen`/
  `summeOffenerRechnungen`), seit Sub-Etappe N (2026-09-27) zusätzlich
  `handyreparatur-berechnung` (`naechsterAuftragStatus`/
  `erwarteterGewinn`/`istGewinnImMonat`/`sortiereAuftraege`) und
  `finanzen-berechnung` inkl. der um `warenwert()`s zweiten Parameter
  erweiterten Fälle
  (117 grün, verifiziert 2026-09-27; `lager-berechnung.test.js`
  existiert seit Etappe 8 v2 nicht mehr).
- `.nojekyll` – GitHub Pages soll das Repo unverändert ausliefern.
- `docs/` – Projekt-Doku.

## Nav (Bottom-Nav-Struktur, seit Etappe 8 v2)

**AKTUELL (2026-12-01, überschreibt die Beschreibung darunter):** Die Handy-Leiste unten zeigt `NAV_MODULE = ['ki', 'finanzen', 'home', 'akquise']` (bis 2026-11-30 stand dort `todos`; die To-dos stehen jetzt komplett auf Home)
plus ganz rechts **„Profil“** (`js/app.js` `rendereTabLeiste`, öffnet `#/profil`, aktiv auf allen Seiten ohne eigenen Tab). Die Seite „Mein Profil“
(`js/module/profil/index.js`) listet **alle Bereiche gruppiert wie die Seitenleiste** (`NAV_GRUPPEN` in `js/icons.js`: Überblick inkl. Agenten, Geld, Handel,
Organisation, Ablage inkl. Videos, Leben), dazu Einstellungen und Abmelden; die früheren Platzhalterzeilen sind entfernt. Neue Module: in `js/icons.js`
(`ICONS` + `NAV_GRUPPEN`) eintragen, dann erscheinen sie automatisch im Profil und in der Befehlsleiste. Die Befehlsleiste (Lupe oben) ist auf dem Handy oben
verankert und folgt per `visualViewport` der Tastatur (`js/palette.js`).

**Ältere Beschreibung (Etappe 8 v2, nur noch als Verlauf):**

Feste Reihenfolge, **nicht** mehr automatisch aus allen registrierten
Modulen erzeugt: **Home → Finanzen → Ausbildung → Suche → Profil**
(`NAV_MODULE` in `js/app.js`). Ernährung, To-dos und Sendungen sind
weiterhin vollständig registrierte Module mit Code und Daten, haben aber
**keinen** eigenen Bottom-Nav-Punkt mehr – erreichbar nur noch per Hash
(`#/ernaehrung`, `#/todos`, `#/sendungen`) oder über die "Alle
anzeigen"-Links auf dem Home-Screen. Ohne Hash öffnet die App den
Home-Screen. Details/Begründung: `docs/PROJEKT-LOG.md`, Eintrag
2026-09-18, und `docs/superpowers/specs/2026-09-18-etappe-8-redesign-v2-design.md`
(Abschnitt 2–3). **Seit Sub-Etappe E+F (2026-09-22)** gibt es zusätzlich
einen **Einstellungen-Screen** (`js/module/einstellungen/`, `id:
'einstellungen'`), der bewusst **keinen** eigenen Bottom-Nav-Punkt hat —
erreichbar nur per Hash (`#/einstellungen`) über den Menüpunkt "App-
Einstellungen" im Profil-Screen.

## Starten / Testen / Bauen

- **Lokal ansehen:** kein Build. Im Repo-Wurzel
  (`C:\Users\PC\Projekte\mein-dashboard`) einen statischen Server starten,
  `python -m http.server 8000`, dann `http://localhost:8000` öffnen.
  (Datei direkt öffnen geht wegen Supabase-Auth-Redirect nicht zuverlässig.)
- **Tests:** `npm test` (läuft `node --test` über `test/`). Stand: 117 grün
  (verifiziert 2026-09-27, nach Sub-Etappe N).
- **Deploy:** Push auf `main` → GitHub Pages veröffentlicht automatisch unter
  `https://mkunau-ctrl.github.io/mein-dashboard/`. Pages ist aktiv (Source:
  Branch `main`, Ordner `/root`). Seit 2026-09-09 live.
- **Postfach-Scan manuell testen:** `node automatisierung/postfach-scan.mjs`
  im Repo-Wurzel (braucht `automatisierung/.env`, siehe Konventionen unten).

## Arbeitsweise

Dieses Projekt folgt dem Skill `projekt-workflow`: erst planen, dann bauen,
danach `docs/PROJEKT-LOG.md` und diese Datei aktualisieren. Antworten und Doku
auf Deutsch. Datenschutz beachten.

## Konventionen / Fallstricke

- **Keine Geheimnisse ins Repo.** Supabase-**Anon**-Key ist unkritisch und darf
  im Quelltext stehen (Schutz kommt über Row-Level-Security + Magic-Link-Login).
  Service-Role-Key, Zugangsdaten o. Ä. niemals committen.
- **`automatisierung/.env`** enthält GMX-App-Passwort + Supabase-
  Service-Role-Key, liegt nur lokal (per `.gitignore` ausgeschlossen), niemals
  committen oder in den Chat einfügen. Vorlage: `automatisierung/.env.example`.
  GMX braucht dafür ein **Anwendungsspezifisches Passwort** (Login &
  Sicherheit → Anwendungsspezifische Passwörter verwalten) – das normale
  GMX-Passwort funktioniert für IMAP nicht.
- **Scheduled Task `MeinDashboard-PostfachScan`** startet
  `automatisierung/postfach-scan.mjs` täglich 7 Uhr. Entfernen:
  `Unregister-ScheduledTask -TaskName "MeinDashboard-PostfachScan" -Confirm:$false`.
- Alle Supabase-Tabellen haben `user_id` mit RLS `user_id = auth.uid()`.
- **Claude schreibt Daten:** Beim Insert über Supabase-MCP die `user_id` explizit
  auf Marks Auth-ID setzen: `USER_ID = df0b24a6-6a74-4830-995c-84015161dcc3`.
- GitHub-Account: `mkunau-ctrl`. Falls ein Push blockiert wird, pusht Mark selbst
  mit `!git push`.
- Datum im Log absolut schreiben (kein "heute").
- **Finanzen – Belege per Chat:** Schickt Mark im Chat ein Foto eines
  Kassenbons, trägt Claude die Ausgabe direkt in `expenses` ein
  (`quelle:'foto'`). Kommt eine Ausgabe später automatisiert aus E-Mails,
  `quelle:'email'` setzen. Manuell in der App eingetragene Ausgaben haben
  `quelle:'manuell'` (Default). **Seit Sub-Etappe A (2026-09-21) ist
  `konto_id` Pflicht** (`expenses.konto_id` ist `not null`, kein
  DB-Default) — Claude muss beim Insert per Supabase-MCP immer ein Konto
  mitgeben (in der Regel das "Hauptkonto", `konten`-Tabelle), sonst
  schlägt der Insert fehl. Siehe auch offener Punkt „automatisches
  Beleg-Tracking" im Log.
- **Erinnerungen per Chat (Dauerregel seit 2026-09-29):** Spricht Mark im Chat
  Erinnerungen an sich selbst ein, trägt Claude sie automatisch ein — mit Datum
  in `termine` (`titel`, `faellig_am`, optional `uhrzeit`/`ort`/`notiz`, `quelle`
  `manuell`), ohne Datum in `todos`; `user_id` explizit. Vergangene Termine löscht
  die App beim Laden selbst.
- **Berichtsheft – Diktat per Chat:** Erzählt Mark Arbeitstage, fehlende
  Pflichtfelder (Datum, Stunden, Tätigkeiten) aktiv erfragen, dann in
  `berichtsheft_eintraege` schreiben (ein Eintrag pro Tag, `unique
  (user_id, datum)` – bei erneutem Diktat für denselben Tag überschreibt
  das den alten Eintrag, nicht duplizieren).
- **To-dos/Lager – auch per Chat diktierbar:** Wie bei Berichtsheft/Finanzen
  kann Mark auch Aufgaben (`todos`) oder Lagerbestände (`parts`) einfach im
  Chat erzählen; Claude fragt fehlende Pflichtfelder nach und trägt direkt
  per Supabase-MCP ein, statt dass Mark es selbst in der App eingeben muss.
- **E-Mail-Automatisierung – Dedup-Key nur in `sendungen`:** IMAP-`SINCE`
  liefert nur Tagesgenauigkeit; `postfach-scan.mjs` filtert deshalb
  zusätzlich selbst nach `internalDate` gegen den letzten Lauf-Zeitpunkt
  (`letzter-lauf.json`), damit nicht täglich derselbe Tag doppelt
  verarbeitet wird. Dedup-Key nur in `sendungen` (Trackingnummer, seit
  Etappe 3); `expenses`/`termine`/`sendungen_ereignisse` haben weiterhin
  keinen Dedup-Key. Wird `letzter-lauf.json` gelöscht/zurückgesetzt (z. B.
  für einen manuellen Test), verarbeitet der nächste Lauf denselben
  Zeitraum erneut – bei `expenses`/`termine` (und bei `sendungen` ohne
  bekannte Trackingnummer) ggf. Duplikate danach manuell in Supabase
  löschen.

### Supabase-Projekt

- Name `mein-dashboard`, Ref `vogztxoaqbnuciboughd`.
- URL `https://vogztxoaqbnuciboughd.supabase.co`; Publishable-Key steht in
  `js/supabase.js` (öffentlich, unkritisch).
- Auth: E-Mail-Provider an. Site URL
  `https://mkunau-ctrl.github.io/mein-dashboard/`. Redirect-Allowlist:
  `http://localhost:8000/**` und `https://mkunau-ctrl.github.io/mein-dashboard/**`.
- `USER_ID` (Marks Auth-UID) = `df0b24a6-6a74-4830-995c-84015161dcc3`
  (erster Login am 2026-09-09).
- **Passkeys (offener manueller Schritt für Mark):** Claude hat keinen
  Zugriff auf die Auth-Konfiguration (nur übers Dashboard/Management-API
  mit Access-Token einstellbar). Im Supabase-Dashboard unter
  **Authentication → Passkeys** einmalig aktivieren mit:
  - Relying Party Display Name: `Mein Dashboard`
  - Relying Party ID: `mkunau-ctrl.github.io`
  - Relying Party Origins: `https://mkunau-ctrl.github.io`
  Danach in der App einloggen (Magic-Link) und oben „Passkey einrichten"
  tippen – erst dann geht „Mit Passkey anmelden" auf dem Login-Screen.
- Tabellen (Stand Sub-Etappe D, 2026-09-22): `checklist_items`, `daily_log`,
  `weight_log`, `settings` (Ernährung), `todos`, `todo_vorlagen`, `expenses`
  (seit Sub-Etappe A zusätzlich Pflichtspalte `konto_id`, seit
  Sub-Etappe B zusätzlich nullable `vorlage_id`),
  `finance_settings`, `parts`, `berichtsheft_eintraege`,
  `berichtsheft_settings`, `sendungen` (seit Etappe 3 zusätzlich
  `abholcode`/`abholadresse`/`abholzeiten`), `termine`,
  `sendungen_ereignisse` (Etappe 3: Status-Historie pro Sendung —
  `sendung_id`, `beschreibung`, `status_kategorie`, `ort`), sowie neu seit
  Sub-Etappe A: **`konten`** (Name, `kontostand_start`, `stand_datum`),
  **`einnahmen`** (Betrag, Bezeichnung, Notiz, Datum, Quelle,
  `konto_id`/`vorlage_id`), **`einnahmen_vorlagen`** (wiederkehrende
  Einnahmen: Bezeichnung, Betrag, Plan-Tag im Monat,
  `naechste_faelligkeit`, `konto_id`, `aktiv`), **`schulden`** (Person,
  Gesamtbetrag, Richtung `ich_schulde`/`mir_wird_geschuldet`, Notiz),
  **`schulden_zahlungen`** (Teilzahlungen je Schuld: `schuld_id`, Betrag,
  Datum, Notiz), sowie neu seit Sub-Etappe B (2026-09-22):
  **`ausgaben_vorlagen`** (analog zu `einnahmen_vorlagen`: Bezeichnung,
  Betrag, Plan-Tag im Monat, `naechste_faelligkeit`, `konto_id`,
  `aktiv`), sowie neu seit Sub-Etappe D (2026-09-22): **`rechnungen`**
  (Händler, Betrag, `faellig_am`, `status` `offen`/`bezahlt` mit
  Check-Constraint, `bezahlt_am`, Notiz, Quelle
  `manuell`/`foto`/`email`), komplett getrennt vom
  `expenses`-Datenmodell, sowie neu seit Sub-Etappe N (2026-09-27):
  **`handyreparatur_auftraege`** (Gerät, Notiz, `status`
  `offen`/`fertig`/`verkauft` mit Check-Constraint, Warenwert,
  voraussichtlicher/tatsächlicher Verkaufspreis, Verkäufer, Käufer,
  `verkauft_am`). Alle acht neuen Tabellen mit RLS nach dem
  bestehenden Muster (`user_id = auth.uid()`, `for all to authenticated`).
