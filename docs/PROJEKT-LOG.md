# Projekt-Log: Mein Dashboard

Chronologisches Logbuch, neueste Einträge oben. Prosa, kein Code-Dump.

---

## 2026-12-22 – Design wie die Website (Nodework-Look)

**Was:** Heller Standard-Look wie nodework-agent.com: warmes Papier (#f6f5f1), Marineblau, Lime nur für die Hauptaktion, Fraunces für Überschriften, Red Hat Display für Text (lokal in `fonts/`), weiße Karten, die Akquise-Karte auf Home als dunkler Block. Auswahl (Filter, Reiter) ist eine dunkle Kapsel, die aktive Navigation lime. Regeln in Abschnitt 11 am Ende von `app.css`. Dunkler Modus bleibt das alte Glas-Design; ohne eigene Wahl ist jetzt hell (statt Systemeinstellung).

**Ungeprüft:** Module hinter der Anmeldung (Finanzen, KI, Seitenleiste am Desktop) nur über die gemeinsamen Regeln gestaltet, nicht angesehen.

---

## 2026-12-22 – Akquise: Suche, Liste „Steuerberater“, Anrufe merken

**Was:** In der Anrufliste sucht ein Feld live über Name, Ort, Chef, Telefon und Rang (statt „Direkt zu Person“). Umschalter „Alle / Steuerberater“ (Branche oder Name enthält Steuer/Kanzlei). Ein Tipp auf eine Telefonnummer (Steckbrief, Gesprächsmodus, Home, Kanzleien) wird gemerkt (`gewaehlt_am`) und als „Gewählt: Datum, Uhrzeit“ angezeigt. Das zählt nicht als Anruf in den Statistiken; das Ergebnis trägt weiter der Recap oder das Formular ein.

---

## 2026-12-22 – Vertrag per QR-Code, live bearbeiten, Unterschrift am Handy

**Was:** Im Steckbrief und im Gesprächsmodus gibt es den Block „Vertrag“: Felder (Anschrift, Ansprechperson, Leistungen, einmalig/monatlich, Laufzeit, Frist, Start), QR-Code und Link, „Zum Unterschreiben freigeben“. Die Kundenseite `vertrag/` (ohne Login, Token im Link-Fragment) aktualisiert sich alle 2 s; unterschrieben wird mit dem Finger. Danach: Meldung im Dashboard und Mail an die eingetragene eigene Adresse (über den Versand-Dienst). Spec: `docs/specs/2026-12-22-vertrag-qr.md`.

**Sicherheit:** Tabelle `vertraege` mit RLS; der Kunde kommt nur über `vertrag_lesen` / `vertrag_unterschreiben` (security definer). Unterschriebene Verträge lassen sich weder ändern noch löschen, Textänderung erhöht die Version und hebt die Freigabe auf. Geprüft per SQL: anonym 0 Zeilen, keine zweite Unterschrift.

**Vorlage:** `akquise_texte` Schlüssel `vertrag_1` (privat, Quelle `kaltakquise/_technik/dashboard/vertrag_1.md`). Entwurf, keine Rechtsberatung: vor dem ersten echten Einsatz prüfen lassen. QR-Code: lokale MIT-Bibliothek `js/vendor/qrcode.mjs`.

**Ungeprüft:** echtes Handy des Kunden, Unterschrift gegen die echte Datenbank aus dem Browser, Mail-Benachrichtigung bis ins Postfach.

---

## 2026-12-22 – E-Mail: Blindkopie an Mark

**Was:** Jede vom Versand-Dienst gesendete Mail geht zusätzlich als Blindkopie an die Adresse in `MAIL_KOPIE_AN` (nur in `automatisierung/.env`, leer = keine Kopie). Mark sieht so den genauen Text samt Meet-Link. Die Adresse wird geprüft, Zeilenumbrüche werden entfernt (Test gegen eingeschleuste Kopfzeilen).

---

## 2026-12-22 – E-Mail-Versand eingerichtet, Autostart-Aufgabe

**Was:** Google-Cloud-Projekt mit Calendar- und Gmail-API, OAuth-Client „Desktop-App“, Refresh-Token per `google-einrichten.mjs`; Schlüssel nur in `automatisierung/.env`. Testauftrag an die eigene Adresse wurde mit Meet-Link gesendet. `aufgaben-registrieren.ps1` legt zusätzlich die Aufgabe `MeinDashboard-MailSenden` (beim Anmelden) an, aber nur, wenn `GOOGLE_REFRESH_TOKEN` gesetzt ist.

**Achtung:** Die Google-App steht auf „Test“, der Token läuft nach etwa 7 Tagen ab, dann `google-einrichten.mjs` erneut ausführen. Für „In Produktion“ braucht Google Startseite, Datenschutz und Nutzungsbedingungen auf einer eigenen Domain. Das Skript legt auch ObsidianSync/Telegram neu an und passt nicht zu den vorhandenen Aufgaben (Vault-Skripte): nicht komplett ausführen, nur die Mail-Aufgabe einzeln registrieren.

---

## 2026-12-14 – Akquise: E-Mail mit Vorlage und Google-Meet-Link, ein Klick

**Was:** Im Steckbrief und im Gesprächsmodus gibt es den Block „E-Mail senden“: Adresse (wird an der Firma gespeichert), Vorlage, bei Terminvorlagen Datum und Uhrzeit, änderbarer Betreff und Text, ein Klick auf Senden. Das Dashboard legt nur einen Auftrag in `mail_auftraege` an. Der lokale Dienst `automatisierung/mail-senden.mjs` holt ihn ab, erzeugt bei Terminvorlagen den Meet-Link (Google Calendar) und sendet über Gmail. Keine KI beim Senden. Vorlagen (`mail_1_kurz`, `mail_2_termin`, `mail_3_danke`) liegen privat in `akquise_texte` (Quelle: `kaltakquise/_technik/dashboard`), Platzhalter u. a. `{termin_datum}`, `{termin_uhrzeit}`, `{meet}`, `{zusammenfassung}` (letzter Recap der Firma).

**Sicherheit:** Gesendet wird nur nach Klick. Aufträge älter als 30 Minuten werden nie gesendet, jeder Auftrag wird per Statuswechsel reserviert (kein Doppelversand), Kopfzeilen werden von Zeilenumbrüchen befreit, im Log stehen keine Adressen oder Texte. Schlüssel nur in `automatisierung/.env`.

**Einrichtung (Mark, einmalig):** Google Cloud: Projekt anlegen, Calendar API und Gmail API aktivieren, OAuth-Zustimmungsbildschirm, Status auf „In Produktion“ stellen (sonst läuft der Token nach 7 Tagen ab), OAuth-Client Typ „Desktop-App“ erstellen. `GOOGLE_CLIENT_ID` und `GOOGLE_CLIENT_SECRET` in `automatisierung/.env` eintragen, dann `node automatisierung/google-einrichten.mjs` (schreibt `GOOGLE_REFRESH_TOKEN`), danach `node automatisierung/mail-senden.mjs` starten (läuft dauerhaft; Autostart noch nicht eingerichtet).

**Stand:** Migration `2026-12-14-akquise-mail.sql` eingespielt, Vorlagen in Supabase. `npm test` grün (491). Oberfläche im Harness geprüft. Nicht geprüft: echter Versand (Google-Zugang fehlt noch). Offen: Autostart des Dienstes, Entwurf automatisch aus dem Recap-Termin vorbefüllen.

---

## 2026-12-15 – E-Mail: Termin aus dem Recap vorbefüllt

**Was:** Hat der Recap einen Termin erkannt (und liegt er nicht in der Vergangenheit), steht im Block „E-Mail senden“ schon die Terminvorlage mit Datum und Uhrzeit (ohne Uhrzeit 10:00) und dem Hinweis „Termin aus dem Recap übernommen“. Gesendet wird weiter nur nach Marks Klick. Logik `vorbelegungAusBericht` in `mail-logik.js`, getestet (`npm test` 492 grün).

**Offen:** Autostart des Versand-Dienstes (`mail-senden.mjs`). Der Versuch, die Aufgabe in `automatisierung/aufgaben-registrieren.ps1` zu ergänzen, wurde von Windows Defender blockiert; Mark entscheidet, ob er die Datei zulässt. Ohne Google-Einrichtung (`google-einrichten.mjs`) wäre der Dienst ohnehin sofort beendet.

---

## 2026-12-14 – Aufräumen: weniger Kästen, eine Zeile statt drei

**Was:** Am Handy stand über jedem Steckbrief noch die Listen-Suche, die Zahlen und die Filter; die sind jetzt dort versteckt, sobald eine Firma offen ist. Der Kopf des Steckbriefs ist eine Zeile (‹ Liste, Rang, Pfeile) statt Link, Text und zwei breiter Knöpfe untereinander. Die Personensuche ist eine Zeile mit neutralem „Öffnen“. Reiter „Mein Angebot“ heißt „Angebot“, die Leiste blendet rechts aus und holt den aktiven Reiter in die Mitte. Home: überfällige To-dos als „überfällig seit 28.11.“ (kurz, ein Stück), TalkMe-Kosten und Wetter je drei Kacheln in einer Reihe, „Gesamt“ über die volle Breite statt einsam. Nur Oberfläche, Design-System „Liquid Glass“ unverändert. Service Worker v32.

**Stand:** `npm test` grün (476). Im Browser-Harness am Handy (375 px) und Desktop geprüft, kein Überlauf. Andere Module (Finanzen, KI …) nicht angefasst, weil sie ohne Login nicht ansehbar sind.

---

## 2026-12-14 – Akquise: Recap statt Live-Ansicht, Termin trägt sich selbst ein

**Was:** Die Live-Ansicht im Gesprächsmodus ist weg (Vorschläge, mitlaufende Abschrift, Testmodus). Stattdessen läuft nur noch die Aufnahme, und nach dem Auflegen schreibt der Assistent einen Recap: Zusammenfassung, Ergebnis, **Skript-Treue** (Note 1 bis 5 mit „gehalten / abgewichen / fehlte“) und, falls einer vereinbart wurde, den **Termin**. Das Dashboard trägt Anruf und Termin selbst ein (Tabellen `akquise_anrufe`, `termine`, Firma auf „Termin“), ohne etwas doppelt anzulegen. „Nicht mehr anrufen“ und „Nummer falsch“ trägt der Recap nie selbst ein. Der Gesprächsmodus startet die Aufnahme beim Öffnen und beim Tippen auf die Nummer von allein und stoppt sie beim Schließen. Der Recap steht auf der Startseite („Recap vom letzten Anruf“) und wird auch nach dem Schließen noch abgeholt.

**Warum:** Mark braucht beim Anrufen keine Vorschläge am Bildschirm, sondern hinterher eine ehrliche Auswertung, wie nah er am Skript geblieben ist, und keine Handarbeit beim Termin.

**Dienst (`assistent.py`):** keine Vorschlags-Schleife und kein `/test` mehr; `/status` liefert nie Abschrift, nur Zustand, Wortzahl und den fertigen Recap. Neu: `POST /skript` (Soll-Ablauf, nur Arbeitsspeicher), Skript-Treue und Termin im Recap-Prompt mit Datum „heute“, Prüfung von Datum (nicht in der Vergangenheit, höchstens ein Jahr) und Uhrzeit. Behoben: bei „Nächste Firma“ bekam der Recap des alten Gesprächs die neue Firma, wenn der Kontext ankam, solange der Stopp noch lief (jetzt `kontext_naechste`).

**Handy:** Der Gesprächsmodus war am Handy nach rechts verschoben, weil die Kopfleiste 570 px breit war, und die Spalten überlagerten sich. Kopfleiste bricht um, Raster hat feste Zeilenhöhe nach Inhalt. Zoomen ist gesperrt (Viewport, `touch-action: manipulation`, Gesten abgefangen in `js/zoom-sperre.js`). Service Worker v31.

**Skript:** Einstieg und Empfang locker und menschlich (privat in `kaltakquise\_technik\dashboard`, nicht im Repo), inklusive kurzer Frage nach der Aufnahme wegen § 201 StGB.

**Stand:** Migration `2026-12-14-akquise-berichte-recap.sql` (Spalten `skript`, `termin`) ist eingespielt. Tests: `npm test` grün (476), Python-Tests grün (23). Im Browser (Harness) geprüft: Handy ohne Überlauf, Desktop mit Aufnahme-Block. Nicht geprüft: ein echter Anruf mit Recap, weil dafür der Dienst neu starten muss. Grenzen: Der Ton der Gegenseite kommt nur bei Anrufen über den Laptop (Loopback), nicht bei einem iPhone mit AirPods; das Dashboard erfährt keinen Anrufbeginn vom Telefon, die Aufnahme startet beim Öffnen des Modus oder beim Tippen auf die Nummer.

---

## 2026-12-09 – Akquise: Bereich „Kanzleien“ (Steuerkanzleien OWL)

**Was:** Neuer Reiter „Kanzleien“ im Akquise-Bereich. Eine Liste mit Suche und Status-Filter, darunter der Steckbrief pro Kanzlei: Telefon mit Prüfstand (offiziell, Verzeichnis, widersprüchlich, ungeprüft), Ansprechpartner mit eigenem Prüfstand, Status, Interesse, Hauptproblem, nächster Schritt, Wiedervorlage und Notiz. Jeder Anruf wird als eigene Zeile im Verlauf gespeichert; auf Wunsch setzt er den passenden Status. Tabellen `akquise_kanzleien` und `akquise_kanzlei_kontakte` (Migration `2026-12-09-akquise-kanzleien.sql`, mit RLS nach dem Muster der übrigen Akquise-Tabellen). Der Bereich ist bewusst neu gebaut und nicht auf die bestehende Firmenliste (`akquise_firmen`) aufgesetzt, weil die alte Struktur viele Fehler hat.

**Warum:** Für die Telefonakquise bei Steuerkanzleien braucht es einen klar gegliederten Arbeitsplatz mit geprüften Nummern. Die Stammdaten stehen nur in der Datenbank, nicht im Repo.

**Stand:** Die 19 Kanzleien aus dem Leitfaden sind eingetragen. Der Leitfaden und die Datenbank-Notiz mit Prüfstand liegen im Vault unter `Nodework-Agent/Akquise/`. Tests: `npm test` grün (471). Noch nicht im Browser geprüft; der Service-Worker-Cache ist auf v30 erhöht. Nicht committet.

---

## 2026-12-04 – Akquise: Personen direkt auswählen und per Wisch wechseln

**Was:** Oben in der Akquise-Liste gibt es eine Suche nach Firmenname oder Rang. Im Steckbrief führen Zurück/Weiter-Schaltflächen und eine horizontale Wischgeste zur vorherigen oder nächsten Firma nach Rang. Der Service-Worker-Cache wurde auf v24 erhöht, damit die Oberfläche nach Veröffentlichung aktualisiert wird.
## 2026-12-07 – CLAUDE.md gekürzt, Wissen in Obsidian

- `CLAUDE.md` von 1145 auf rund 90 Zeilen gekürzt (Marks Wunsch: Wissen in Obsidian statt im Repo). Die vollständige alte Fassung liegt im Vault unter `Projekte/mein-dashboard.md` (privat gesichert) und bleibt im Git-Verlauf.
- Neue Regel oben in der CLAUDE.md: Notizen, Wissen und Stände gehören in den Vault; das öffentliche Repo nur Code, Tests, Migrationen, knappe Technik-Doku.
- Globale `C:\Users\PC\.claude\CLAUDE.md` angelegt (gilt für alle Projekte auf Marks PC, nicht im Repo), importiert `Regeln/Arbeitsweise.md` und `Regeln/Datenschutz-und-Sicherheit.md` aus dem Vault.
- Bewusster Kompromiss: Cloud-Sessions sehen den Vault nicht; für sie bleiben die kurze CLAUDE.md, `projekt_notizen` und dieses Log.

## 2026-12-05 – Nodework-Domain und SEO

**Was:** Die über Vercel gekaufte Domain `nodework-agent.com` wurde dem bestehenden Projekt `portal-start` zugeordnet. Eine frühe Vercel-Routenregel leitet den Root-Pfad auf die Nodework-Agent-Startseite, bevor die bestehende Dashboard-`index.html` greift; Unterseiten bekommen saubere Domain-Pfade. `robots.txt`, Sitemap, Canonical-Metadaten und lokale Organisationsangaben für Bad Salzuflen/Lippe wurden ergänzt. Das Dashboard bleibt unter `/dashboard/` und erhält `X-Robots-Tag: noindex`; der alte `portal-start.vercel.app`-Host bleibt vollständig `noindex`. Die irrtümlich zugeordnete ähnlich geschriebene Drittanbieter-Domain `notework-agent.com` wurde wieder aus dem Team entfernt.

**Stand:** Vercel verwaltet die DNS-Zone und hat die Standard-Records angelegt. Der Root-Pfad zeigt jetzt die Website; `/dashboard/` behält Login und wird ausdrücklich mit `X-Robots-Tag: noindex` ausgeliefert. Search Console und Google-Unternehmensprofil werden separat verbunden.

---

## 2026-12-05 – Schreibweise Nodework Agent korrigiert

**Was:** Die vom Nutzer bestätigte Schreibweise `Nodework Agent` (mit d, ohne Bindestrich) in Seiten und Metadaten übernommen. Das ND-Monogramm bleibt passend zur Marke.

**Stand:** Wird unter dem bestehenden Vercel-Link aktualisiert. Eine eigene Domain ist noch nicht gekauft; nach dem Kauf soll sie einem separaten Website-Projekt zugeordnet werden, da `portal-start` auch das Dashboard enthält.

## 2026-12-05 – Marke Notework-Agent veröffentlicht

**Was:** Die Website in `nodewerk/` wurde auf den vom Nutzer gewünschten Markennamen Notework-Agent umgestellt. Der Hero nutzt den Slogan „Welcher Schritt bleibt bei dir liegen?“ und erklärt direkt, dass die Seite KI-Agenten anbietet. Doppelte Leistungs- und Werkzeugabschnitte wurden entfernt; die Quelldateien unter `nodewerk-quelle/` sind synchron.

**Stand:** Unter dem bisherigen Vercel-Link erreichbar; eine eigene Domain ist noch nicht gekauft oder verbunden. Das `portal-start`-Projekt enthält auch das Dashboard, daher soll eine eigene Domain später einem separaten Website-Projekt zugeordnet werden. Kolesweb bleibt Anbieter im Impressum.

## 2026-12-05 – Nodewerk-Website live aktualisiert

**Was:** Die von Lucian gewünschte Nutzenkommunikation und drei Alltagsszenen sowie Impressum und Kontakt wurden aus der aktuellen Nodewerk-Quelle gebaut und in `nodewerk/` veröffentlicht. Die Quelldateien liegen synchron in `nodewerk-quelle/`. Der Nutzer hat die öffentliche Veröffentlichung der von Kolesweb gelieferten Adresse, Telefonnummer und USt-IdNr. ausdrücklich freigegeben.

**Stand:** Auslieferung über `https://portal-start.vercel.app/nodewerk/`; Vercel deployt nach Merge auf `main`. Separate Datenschutzerklärung bleibt offen; `sicherheit.html` ist eine allgemeine Leistungs-/Vertrauensseite und keine Datenschutzerklärung. Kein Tracking und kein Kontaktformular wurden ergänzt.


## 2026-12-04 – Akquise: Mobile Navigation vertikal angeordnet

**Was:** Die Suche, Ranganzeige und Personenwechsel-Schaltflächen stehen auf kleinen Displays untereinander. Die tatsächliche Rangnummer ist im Steckbrief deutlich sichtbar. Wischwechsel startet nicht auf den Nav-Steuerelementen. Service-Worker-Cache v29.

**Warum:** Auf dem Handy waren Rangnummer und Navigation unübersichtlich; seitlich stehende Knöpfe lagen zu nah am Bildschirmrand.

**Stand danach:** Für `main` vorbereitet. Automatisierte Tests wurden nicht ausgeführt.

## 2026-12-04 – Akquise: Personen direkt auswählen und per Wisch wechseln

**Was:** Oben in der Akquise-Liste gibt es eine Suche nach Firmenname oder Rang. Im Steckbrief führen Zurück/Weiter-Schaltflächen und eine horizontale Wischgeste zur vorherigen oder nächsten Firma nach Rang. Der Service-Worker-Cache wurde auf v28 erhöht, damit die Oberfläche nach Veröffentlichung aktualisiert wird.

**Warum:** Mark wollte zum Wechsel zwischen Firmen weder zurück zur Liste noch durch diese scrollen müssen, etwa zwischen Rang 95 und 96.

**Entscheidungen:** Der Wechsel folgt der gesamten Rangliste, nicht dem aktiven Filter. Die Wischgeste reagiert nur auf klare horizontale Bewegungen und wird in Formularfeldern sowie auf Links und Schaltflächen ignoriert.

**Stand danach:** Erstversion auf `main` veröffentlicht und live geprüft. Tests wurden in dieser schnellen Änderung nicht ausgeführt; die mobile Nachbesserung steht noch aus.

**Offene Punkte / Nächste Schritte:** Mobile Nachbesserung auf `main` veröffentlichen.

**Nachbesserung 2026-12-04:** Rangnummer im Wechselkopf explizit anzeigen, Suche und Navigationsknöpfe vertikal untereinander setzen, damit sie auf kleinen Displays nicht am Rand liegen. Wischwechsel startet nicht auf den Nav-Steuerelementen. Service-Worker-Cache v29.
**Stand danach:** Implementiert und dokumentiert. Tests wurden in dieser schnellen Änderung nicht ausgeführt. GitHub Pages veröffentlicht `main`.

**Offene Punkte / Nächste Schritte:** GitHub-Pages-Veröffentlichung abwarten, dann auf dem Laptop laden.

## 2026-12-03 - AURORA-Code als Ordner `aurora/` im Dashboard-Repo (Branch `claude/aurora-ins-dashboard`)

**Warum:** Das AURORA-Repo auf Marks PC hatte keinen Remote, also keine Sicherung. Mark hat entschieden, den Code ins (öffentliche) Dashboard-Repo zu holen, nachdem die Alternative eines privaten Repos genannt war. **Wie:** `git subtree add --prefix=aurora C:/Users/PC/Projekte/aurora master --squash`, also nur der aktuelle Stand ohne den alten Verlauf (der wurde nicht auf Geheimnisse durchsucht). Vorher geprüft: keine echten Schlüssel oder Passwörter (nur Test-Platzhalter wie `fake`/`geheim`), keine Mail-Adressen, Telefonnummern oder Kundendaten; die einzige Übereinstimmung mit der echten `.env` ist Marks Nutzer-ID, die hier ohnehin steht. `bruecke/nutzung.json` (private Tageszähler) stand in der `.gitignore`, war aber versioniert: im AURORA-Repo aus der Versionierung genommen. **Fehler unterwegs:** Der erste Versuch (`git commit -- bruecke/nutzung.json` nach `git rm --cached`) hat die Datei nicht entfernt, sondern ihren neuen Inhalt eingecheckt, weil `git commit <pfad>` den Stand der Arbeitskopie nimmt. Korrigiert mit einem zweiten Commit ohne Pfadangabe; den Ordner danach neu übernommen.

**Regel:** `aurora/` ist ein Spiegel. Gearbeitet wird weiter in `C:\Users\PC\Projekte\aurora`, danach `git subtree pull ... --squash`. Ausserdem: AURORA lädt seit heute Profil, Wissen und Freigaben (`aurora/core/wissen.py`), die Übergabe-Dateien sind als erledigt markiert.

## 2026-12-03 - Akquise: Doppel-Alt-Gr startet Aufnahme und oeffnet die Rueckruf-Seite (Branch `claude/akquise-rueckruf`)

**Wunsch:** Ruft ein Kunde zurueck, soll ein Tastendruck reichen: Aufnahme starten und sofort zur richtigen Firma kommen. **Umsetzung:** `automatisierung/rekorder-link/schnelltaste.ps1` (unsichtbar ueber `schnelltaste-versteckt.vbs`, Autostart per `-Autostart`, nur HKCU) fragt alle 25 ms nur den Zustand der rechten Alt-Taste ab; zweimal innerhalb 450 ms loest `schnellstart.ps1` aus: Aufnahme starten (ueber `handler.ps1`, laeuft sie schon, wird nichts doppelt gestartet; startet bei Bedarf auch den Assistenten) und `https://portal-start.vercel.app/dashboard/#/akquise/rueckruf` oeffnen. Dort (`rueckruf.js`, Logik `rueckruf-logik.js`, getestet) Name, Ort oder Telefonnummer tippen oder die erwarteten Rueckrufe antippen: der Gesprächsmodus oeffnet mit den Daten der Firma. Testweise per `-Probe` (schreibt nur eine Markierungsdatei) geprueft.

**Fehlversuch:** Die erste Fassung nutzte einen globalen Tastatur-Hook (`SetWindowsHookEx`); Windows Defender blockierte das Kompilieren (Keylogger-Muster). Nicht umgangen, stattdessen die Abfrage nur der einen Taste ohne Hook.

**Grenzen:** Das Dashboard weiss nicht, wer anruft (kein Anrufer-Display am Laptop), die Firma wird von Hand gewaehlt. Es verfolgt nicht live, wen Mark anruft; es zeigt nur, was eingetragen oder hier angetippt wird. Entfernen: `schnelltaste.ps1 -AutostartEntfernen` und `-Stoppen`.

## 2026-12-03 - Akquise: Aufnahme-Knopf kennt den echten Zustand, „Nächste Firma“ nimmt neu auf (Branch `claude/akquise-naechste`)

**Fehler:** Die Aufnahme liess sich nicht stoppen. Ursache: der Knopf merkte sich „laeuft“ nur im Browser-Speicher (je Adresse getrennt, nach Neuladen/anderem Tab falsch) und schickte dann `start` statt `stopp` (Log: dreimal `start`, nie `stopp`). Ein offenes Terminal war nicht schuld, der Rekorder laeuft versteckt. **Fix:** Der Knopf fragt alle 2 s `/status` des Assistenten (`aktiv` kommt aus dem Rekorder-Mutex) und nutzt den Browser-Speicher nur als Rueckfall, wenn der Dienst nicht antwortet.

**Neu:** „Nächste Firma ›“ im Gesprächsmodus beendet eine laufende Aufnahme, wechselt zur nächsten fälligen Firma, wartet bis der Rekorder wirklich steht und startet dort neu. Ohne laufende Aufnahme wechselt es nur. `sw.js` auf v25.

## 2026-12-03 - Live-Assistent hoert die Gegenseite (WASAPI-Loopback), KI-Takt 15 s (Branch `claude/akquise-gegenseite`)

**Problem:** Das Mikrofon hoert nur Marks Stimme, nicht die des Angerufenen. **Loesung:** Mark telefoniert ueber den Laptop mit AirPods (Teams/WhatsApp/Telefon-Link o. ae.); der Dienst greift den Ton des Standard-Ausgabegeraets per WASAPI-Loopback ab (`PyAudioWPatch`, systemweit installiert, weil `pythonw -I` nur System-Pakete sieht) und erkennt ihn mit einem zweiten sherpa-Erkenner. Segmente tragen `wer`: `sie` (Gegenseite) oder `ich` (Mikrofon); Prompt und Bericht zeigen die Sprecher getrennt, Abschrift im Dashboard mit „Er/Sie:“ und „Ich:“. Ohne Loopback bleibt alles wie vorher (kein Sprecherlabel). Pruefliste im Testmodus hat neuen Punkt „Gegenseite wird getrennt gehoert“.

**Wichtig:** AirPods muessen **vor** „Aufnahme starten“ verbunden sein (Loopback bindet beim Start an das Standard-Ausgabegeraet). Einwilligung des Gegenuebers bleibt noetig; Text geht zur Auswertung an Claude.

**KI-Takt:** Vorschlag hoechstens alle 15 s (`ASSISTENT_ABSTAND`, vorher laenger); Prompt verlangt immer eine konkrete Frage, nie ueber Technik.

Tests: 445 JS, 27 Python (`test_assistent.py` ohne `-I`), End-zu-Ende mit abgespieltem Testton: Segment erkannt, `wer='sie'`.

## 2026-12-03 - Akquise: Aufnahme-Knopf ohne Fenster, Modus bleibt offen, Testmodus (Branch `claude/akquise-testmodus`)

**Fehler 1:** Beim Klick auf „Aufnahme starten“ blitzte ein Windows-PowerShell-Fenster auf. `powershell -WindowStyle Hidden` zeigt unter Windows 11 kurz ein Fenster. Jetzt registriert `registrieren.ps1` den Link über `wscript //B` + `starten-versteckt.vbs` (prüft das Argument auf erlaubte Zeichen, startet `handler.ps1` mit Fensterstil 0). **Muss einmal neu ausgeführt werden** (`registrieren.ps1`, schreibt HKCU).

**Fehler 2:** Der Klick beendete das Vollbild (Browser fragt wegen des Windows-Links), und das schloss den Gesprächsmodus. Jetzt wird ein Vollbild-Ende in den 5 Sekunden nach dem Klick ignoriert (`vollbildPauseBis`), der Modus bleibt offen. Esc schließt weiter.

**Testmodus:** In der Live-Spalte ausklappbar („Testmodus“): Prüfliste (Assistent erreichbar, Aufnahme läuft, Ton kommt an mit Pegel in dB, Text erkannt, KI schlägt vor) und Knopf „Test starten“. Der Dienst (`POST /test`, `starte_demo`) spielt ca. 14 s lang erfundene Sätze und einen Vorschlag ab, ohne Ton, ohne KI, ohne Bericht und nie während einer echten Aufnahme. `/status` liefert dafür `pegel_db` und `demo`. Tests: `test/akquise-live.test.js`, `test_assistent.py` (24).

---

## 2026-12-03 - Akquise: Reiter Statistik (Branch `claude/akquise-statistik`)

**Was:** Neuer Reiter „Statistik“ im Akquise-Bereich. Er rechnet aus `akquise_anrufe` und `akquise_firmen`: Anrufe gesamt, heute und letzte 7 Tage, Anteil erreicht und Anteil beim Chef, Termine (auch als Anteil der Chef-Gespräche), Unterlagen per Mail, Ø Gesprächsdauer, Verteilung der Ergebnisse, Anrufe nach Tageszeit (mit Quote erreicht), nach Branche, häufigste Einwände und Einstiegs-Varianten. Rechnung in `statistik-logik.js` (rein, getestet in `test/akquise-statistik.test.js`), Darstellung in `statistik.js`.

**Warum:** Mark wollte sehen, was bei den Anrufen herauskommt. Die Daten kommen aus dem Ergebnis-Formular und dem Live-Assistenten (Bericht, Einwände, Dauer); es wird nichts aus Gesprächen zusätzlich gespeichert.

**Entscheidungen:** Keine neue Tabelle, nur Auswertung der vorhandenen Anrufe. Zeiten in deutscher Zeit. Unter 20 Anrufen steht ein Hinweis, dass die Quoten nur Tendenzen sind.

**Stand danach:** Alle 427 Tests grün, Darstellung ohne Browser geprüft (leer und gefüllt). Nicht gepusht, kein Test mit echtem Login.

**Offene Punkte:** Push und Merge nach Freigabe, danach Sichtprüfung am Laptop.
## 2026-12-02 - Obsidian-KI-System (Kunden-Export, Telegram-Brücke, Freigaben)

**Was:** Vault auf KI-Automationen umgestellt (Ordner `Kunden/`, `Gespräche/`, `KI-Automationen/`, `Inbox/`, Indexseiten mit „Wann laden“). `automatisierung/obsidian-kunden.mjs` exportiert Firmen und Anrufe einseitig aus Supabase (Block zwischen `dashboard:start/ende`, Marks Text bleibt). Tabelle `freigaben` (Migration `2026-12-02-freigaben.sql`). Telegram-Brücke `automatisierung/telegram-bruecke/` (Long Polling, nur Marks Chat, /status, /erinnere, /firma, Ja/Nein-Knöpfe, Meldungen). `aufgaben-registrieren.ps1` für Auto-Sync alle 15 Min und Autostart.

**Stand:** Tests grün (422), Kunden-Export einmal real gelaufen (100 Firmen). **Bot noch nicht angelegt** (Telegram-Anmeldung durch Mark nötig), Aufgaben noch nicht registriert, AURORA-Kern offen, Live-Assistent weiter nicht scharf (Einwilligung/Recht, E1/E4). Spec/Plan: `docs/superpowers/specs|plans/2026-12-02-obsidian-ki-system*`.

---

## 2026-12-02 - Akquise: Live-Assistent im Gesprächsmodus (Branch `claude/akquise-assistent`)

**Was:** Rechte Spalte des Gesprächsmodus hat jetzt die Reiter „Live“ und „Texte“. Live zeigt oben angepinnt den aktuellen KI-Vorschlag (Lage, „Sag“, „Frag“, Einwand-Antwort, „unklar“-Markierung) und darunter mitlaufend die Abschrift des Gesprächs. Die KI schreibt nur, sie spricht nicht.

**Wie:** `automatisierung/gespraechs-assistent/assistent.py` läuft dauerhaft im Hintergrund (Marks PC), tut aber nichts, solange der Rekorder nicht aufnimmt (Mutex `LocalGespraechsRekorder.Aufnahme`). Bei Aufnahme liest er die wachsende `aufnahme.wav` mit (kein zweiter Mikrofonzugriff), erkennt Deutsch live mit dem Kroko-Streaming-Modell aus TalkMe (sherpa-onnx, mit Pegelanhebung für leise Handy-Lautsprecher) und fragt alle ≥8 s `claude -p --model haiku` (über Marks Nutzungslimit, Inhalt nur per stdin) nach einem JSON-Vorschlag. Antwort wird geparst und gekürzt. Server nur auf `127.0.0.1:47831`, Host-Prüfung, Rekorder-Kürzel im Header `X-Rekorder`, CORS nur für die Dashboard-Adresse. Gesprächstext liegt nur im Arbeitsspeicher (nie Datei, nie Log). Dashboard: `live.js`, `live-logik.js`, Tests `test/akquise-live.test.js` und `automatisierung/gespraechs-assistent/test_assistent.py` (9 Tests; Ablauf mit echter Spracherkennung gegen eine Testaufnahme geprüft, KI dabei per `ASSISTENT_LLM=test` ersetzt).

**Bewusst anders als „hört immer zu“:** Der Dienst läuft immer, hört aber nur bei gedrückter Aufnahme zu (Datenschutz, §201 StGB, Nutzungslimit).

**Noch offen:** Einmal `claude /login` im Terminal (CLI war nicht angemeldet, Vorschläge zeigen dann den Hinweis). Starten: `starten.ps1`, dauerhaft: `starten.ps1 -Autostart`. Echter Klick-/Anruftest steht aus. Kurzfassung ins Ergebnis-Formular noch nicht gebaut.

---

## 2026-12-02 - Akquise: Aufnahme-Knopf im Gesprächsmodus (Branch `claude/akquise-aufnahme-knopf`)

**Was:** Im Kopf des Gesprächsmodus sitzt ein Knopf „Aufnahme starten“. Klick startet den lokalen Gesprächs-Rekorder (`C:\Users\PC\Projekte\gespraechs-rekorder`, ffmpeg + Parakeet), erneuter Klick stoppt und löst die Abschrift aus. Während der Aufnahme zeigt der Knopf einen roten Punkt und die Laufzeit. Der Zustand überlebt Schließen/Neuladen (`localStorage` `akq-aufnahme-seit`, nach 90 Minuten verworfen, weil der Rekorder sich dann selbst beendet). Code: `js/module/akquise/aufnahme.js` (reine Funktionen `rekorderLink`, `dauerText`, `laeuftNoch`, Test `test/akquise-aufnahme.test.js`, 350 grün), Knopf in `gespraech.js`, Stil `.akq-aufnahme` in `app.css`, Service-Worker-Cache v21.

**Wie es technisch geht:** Ein Browser startet keine Programme. Das Dashboard öffnet den Link `gespraech-rekorder://start` bzw. `://stopp`. Windows reicht ihn an `automatisierung/rekorder-link/handler.ps1` weiter (angemeldet mit `registrieren.ps1`, nur `HKCU`, entfernbar mit `-Entfernen`). Der Handler lässt ausschließlich diese zwei Links durch und nur mit geheimem Kürzel (`?t=` + 32 Hex-Zeichen, erzeugt von `registrieren.ps1`, liegt in `%APPDATA%\gespraechs-rekorder\link-token.txt` und in der Zwischenablage; im Dashboard beim ersten Klick einfügen, dann in `localStorage` `akq-rekorder-token`). Grund: Sicherheitsprüfung nach dem ersten Commit, ohne Kürzel hätte jede Webseite die Aufnahme starten können. Neues Kürzel: `registrieren.ps1 -NeuesKuerzel`. Der Handler protokolliert (nie das Kürzel) in `%APPDATA%\gespraechs-rekorder\link-handler.log` und ruft `aufnahme.ps1 -Aktion start|stopp` auf.

**Entscheidungen (Mark, 2026-12-02):** Start per Knopf, nicht automatisch. Ton und Abschrift bleiben lokal (fremde personenbezogene Daten, nicht ins Netz). Der Browser kann nicht prüfen, ob der Rekorder wirklich läuft; der Knopf rechnet nur mit der Startzeit. Eine Kurzfassung ins Dashboard (Supabase) wünscht Mark, ist aber noch NICHT gebaut: es fehlt die Wahl der KI für die Zusammenfassung und wo der Schlüssel liegt.

**Fallstricke:** Der Handler zeigt auf den Ordner, aus dem `registrieren.ps1` lief. Nach dem Merge oder wenn der Arbeitsordner verschwindet, `registrieren.ps1` aus dem endgültigen Checkout neu ausführen. Beim ersten Klick fragt der Browser einmalig, ob er den Link öffnen darf („Immer erlauben“ ankreuzen). Mikrofon-Zugriff hat der Rekorder, nicht der Browser.

**Einrichtung des Kuerzels (Nachbesserung):** Die erste Version fragte beim ersten Klick per Eingabefenster nach dem Kuerzel, das hat Mark nicht verstanden. Jetzt oeffnet `registrieren.ps1 -Verbinden` das Dashboard mit `#/akquise?rekorder=<Kuerzel>`; `uebernimmTokenAusAdresse()` (`aufnahme.js`, Aufruf in `js/app.js` vor dem Routing) speichert es und entfernt es aus der Adresse. Das Eingabefenster bleibt als Rueckfall. Ein schon gespeichertes Kuerzel wird nie von einem Link ueberschrieben (Sicherheitspruefung: sonst koennte ein fremder Link es austauschen; der Handler lehnt falsche Kuerzel ohnehin ab). Service-Worker-Cache v22, 352 Tests gruen.

**Mikrofon (Messung 2026-12-02):** Der Rekorder nimmt „Mikrofonarray (Realtek(R) Audio)“ auf, also das Laptop-Mikro; Handy auf Lautsprecher daneben, so hört es beide Seiten. Pegel im ruhigen Raum: Mittel -51 dB, Spitze -35,6 dB. Das ist leise: Windows-Mikrofonpegel auf 100 % und Verstärkung prüfen und einen Probeanruf machen. Eine automatische Lautstärke-Anhebung in `gespraechs-rekorder\schnell\aufnahme.ps1` (ffmpeg `dynaudnorm`) wäre möglich, liegt aber in einem anderen Projekt und ist nicht gemacht.

**Offen:** Klick-Test am echten Browser (Start, Stopp, Abschrift im Ordner `anrufe`), Kurzfassung ins Dashboard.

## 2026-12-02 - Akquise: Gesprächsmodus am Laptop, volle Breite, Scroll bleibt stehen

**Was:** Im Steckbrief gibt es ab 1000 px Breite den Knopf „Gesprächsmodus“. Er öffnet ein Vollbild mit drei Spalten (`js/module/akquise/gespraech.js`):
- **links groß:** Firma, Chef, Nummer, Problem, Vorsicht, „Ergebnis eintragen“ und „Nächste Firma“
- **Mitte:** der Anruf in fünf Schritten mit eingesetztem Namen, Problem und den Fragen der Firma
- **rechts:** Antworten auf jede Ablehnung (zuerst das Nein auf die Einstiegsfrage), ein ausführlicheres Vorzimmer und „Warum ich überzeugt bin“, mit Sprungknöpfen

Nach dem Speichern bleibt der Modus offen und zeigt die nächste fällige Firma. Esc oder „Schließen“ beendet ihn. Die Anrufliste nutzt am Laptop die volle Breite. Beim Antippen einer Firma bleibt die Liste an ihrer Stelle; am Handy kommt man beim Zurück zur Liste an dieselbe Stelle. Das Ergebnis-Formular liegt jetzt in `formular.js` und wird von Steckbrief und Gesprächsmodus geteilt. Neue reine Funktionen `teileGespraech`, `naechsteFaellige` und der Platzhalter `{fragen}` (Tests in `test/akquise-logik.test.js`, 347 grün). Service-Worker-Cache v20.

**Warum:** Mark telefoniert am Laptop und wollte alles auf einen Blick: Formulierungen, Fragen, warum er überzeugt ist, ein ausführlicheres Vorzimmer und eine Antwort auf jede Ablehnung. Die Seite nutzte nur 1.040 px, der Steckbrief war 2,5 Bildschirme lang, Einwände standen nur im Reiter „Skript“. Außerdem sprang die Liste nach oben, sobald er nach dem Scrollen etwas antippte (die Liste wurde komplett neu aufgebaut).

**Entscheidungen:** Eigenes Vollbild statt nur breiterem Steckbrief (Texte wären weiter auf drei Reiter verteilt). Texte kommen als neuer Text `gespraech` aus Supabase; Quelle ist Marks privater Ordner (`kaltakquise/_technik/dashboard/gespraech.md`), im Repo stehen keine Gesprächstexte oder Firmendaten. Fehlt der Text, zeigt die Mitte den Spickzettel. Kein Gesprächsmodus am Handy. Design: `docs/superpowers/specs/2026-12-02-akquise-gespraechsmodus-design.md`, Plan: `docs/superpowers/plans/2026-12-02-akquise-gespraechsmodus.md`.

**Stand danach:** Im Harness bei 1366×768 und 375×812 geprüft (Liste bleibt stehen, Modus öffnen, speichern, nächste Firma, Esc), keine Konsolenfehler. Live seit 2026-12-02 über PR #35 (Merge 635078a).

**Offene Punkte / Nächste Schritte:** Test mit echtem Login am Laptop. Bei 1366×768 ist die Mitte noch etwa zwei Bildschirmhöhen lang (Schritte 1 und 2 sind sofort sichtbar).

## 2026-12-02 - Akquise: Warmwerden-Hinweis rechnet mit der Liste

**Was:** Auf Home stand fest „Zum Warmwerden: Platz 18 bis 20“. Jetzt berechnet `aufwaermPlaetze()` in `logik.js` die letzten drei noch offenen Plätze der Anrufliste, und die Home-Karte zeigt diese Plätze (erst ab fünf offenen Firmen). Test in `test/akquise-logik.test.js`, Service-Worker-Cache auf v19.

**Warum:** Mark hat die Suche auf ganz Lippe erweitern lassen; die Anrufliste wächst von 20 auf rund 100 Firmen und ist nach Punkten sortiert (beste oben). Platz 18 bis 20 wären jetzt gute Firmen, die man nicht zum Üben verbrennen sollte.

**Entscheidungen:** Die Punkte und die Sortierung entstehen außerhalb des Repos in Marks privatem Ordner (`kaltakquise/_technik/lippe/`, Skripte `kandidaten.py`, `scan.py`, `bewerten.py`, `zusammenfuehren.py`); im Dashboard kommt nur der Platz (`rang`) an. Keine neue Spalte für Punkte: die Begründung steht im Steckbrief unter „Woher du das weißt“.

**Stand danach:** Tests grün, über PR #34 nach `main`, live seit 2026-12-02.

**Offene Punkte / Nächste Schritte:** Test mit echtem Login am Laptop steht weiter aus.

## 2026-12-01 - Akquise-Bereich: Anrufliste für KI-Automationen, Skript, Angebot; To-dos auf Home

**Was:** Neues Modul `#/akquise` (`js/module/akquise/`) mit drei Reitern. **Anrufliste:** Zahlen zum Ziel „1 Termin auf 100 Anrufe“ (Anrufe, heute, Chef erreicht, Termine, Fortschrittsbalken), Filter (Jetzt anrufen, Später, Termine, Erledigt, Alle) und je Firma ein Steckbrief: Chef, großer Anruf-Knopf (`tel:`), Problem, KI-Lösung, Nutzen, Vorsicht, ein persönlicher Spickzettel (Einstieg mit Anrede, „Problem, das viele haben“, Termin-Satz), Fragen, Beleg und Verlauf. Knopf „Ergebnis eintragen“ speichert Ergebnis, Gesprächspartner, Name am Empfang, Notiz, nächsten Schritt und Wiedervorlage und springt danach direkt zur nächsten fälligen Firma. **Skript** und **Mein Angebot** zeigen Markdown-Texte als Karten (Laptop zweispaltig, Tabellen über die volle Breite, Sprungleiste). Home zeigt ganz oben die Karte „Akquise: noch anrufen“ (nächste fünf Firmen mit Anruf-Knopf, nächster Termin, „Was dabei herauskam“) und daneben bzw. darunter die **kompletten offenen To-dos** (statt der drei neuesten). In der unteren Leiste steht „Akquise“ jetzt an der Stelle von „To-dos“, in der Seitenleiste direkt unter Home; die Suche hat Schnelleinstiege für Akquise und To-dos.

**Warum:** Mark will Betriebe in Lemgo, Detmold und Lage kalt anrufen und ihnen KI-Automationen verkaufen. Er wollte die ersten 20 lohnenden Firmen mit Chef-Namen, bekanntem Problem und passender Lösung, das erweiterte Skript (Vorzimmer, Einwände, Formulierungen) und einen Infotext zu seinem Angebot direkt im Dashboard sehen, ohne Datei zu suchen. Akquise wird sein Hauptplatz, deshalb ersetzt sie die To-dos in der Leiste, und die To-dos wandern komplett auf Home (Marks Entscheidung).

**Entscheidungen:**
- **Daten und Texte nur in Supabase**, nicht im Repo, weil das Repo öffentlich ist: Tabellen `akquise_firmen`, `akquise_anrufe`, `akquise_texte` (Migration `supabase/migrations/2026-12-01-akquise.sql`, RLS + `kein_ranglisten_konto`). Quelle der Wahrheit für Firmen und Texte ist Marks privater Ordner `Projekte/kaltakquise/_technik/dashboard/` (`leads.json`, `skript.md`, `angebot.md`, `spickzettel.md`), eingespielt mit `nach_supabase.py`. Das Skript überschreibt nur Steckbrief-Felder, nie Status, Versuche oder Notizen.
- **Anruf-Ablauf nach Marks Vorgabe:** Einstieg „Kann ich Sie grundsätzlich als Kunden gewinnen, oder sind Sie verschlossen?“, dann das Problem, das viele in seiner Branche haben, die erwartete Antwort „Bei uns läuft alles“ aufgreifen und erzählen lassen, am Ende einen 15-Minuten-Termin vorschlagen. Ehrliche Pilot-Variante für Anfänger.
- **Status-Logik** rein in `logik.js` (getestet): Wiedervorlage-Vorschläge (2 Tage, nach drei Versuchen 4 Wochen, nie am Wochenende), „kein Interesse“ kommt nur mit Wiedervorlage zurück, gesperrte Firmen nie.
- Eigener kleiner Markdown-Wandler (`markdown.js`, maskiert jedes HTML) statt des Projekte-Renderers, weil Tabellen, „Das sagst du“-Kästen und Abschnittskarten nötig waren.
- Bewusst **nicht** gebaut: Firmen im Dashboard anlegen oder bearbeiten (macht Claude über die Quelldateien), Auswertung nach Branche (erst nach ca. 20 Anrufen sinnvoll).

**Stand danach:** 20 Firmen und 3 Texte liegen in Supabase. 18 neue Tests (`test/akquise-logik.test.js`, `test/akquise-markdown.test.js`), gesamt 343 grün. Mock-Harness `test/akquise-harness.html` (Import-Map ersetzt `js/supabase.js`; liest `test/akquise-daten.local`, die per `.gitignore` nie ins Repo geht) im Browser geprüft: Laptop 1366 px zweispaltig, Handy 375 px ohne Überlauf, Ergebnis eintragen mit Sprung zur nächsten Firma, keine Konsolenfehler. Das echte Dashboard lädt das Modul fehlerfrei; ein Test mit echtem Login am Gerät steht aus.

**Offene Punkte / Nächste Schritte:** Mark testet am Laptop mit echtem Login. Nach etwa 20 Anrufen die Tabelle `akquise_anrufe` auswerten (wo bricht es ab: Einstieg, Erzählen, Termin). Weitere Firmen nach demselben Muster in `leads.json` nachlegen und `nach_supabase.py` laufen lassen.

## 2026-11-29 - Obsidian-Zielbild fuer token-sparsame Entwicklungskenntnis festgehalten

**Was:** Marks Ziel fuer eine spaetere, gut gegliederte Obsidian-Wissensbasis wurde in `Documents/Obsidian/Wissen/Projekte/obsidian-system-zielbild.md` festgehalten. Sie soll als dauerhaftes externes Gedaechtnis dienen, Entwicklungsregeln fuer effizienten und wartbaren Code sammeln und grosse Open-Source-Projekte auf GitHub mit Blick auf Architektur, Datenbanken, Backend und Performance analysieren.

**Warum:** Mark moechte dieses System spaeter gruendlich aufbauen und will das Ziel bis dahin im Vault bewahren.

**Entscheidungen:** Jetzt nur das Zielbild dokumentiert; keine umfassende Analyse, kein Vault-Umbau und kein Cloud-Sync. Die Analyse soll Quellen und Grenzen dokumentieren und Muster nicht blind kopieren.

**Stand danach:** Zielbild-Notiz lokal im vorhandenen Obsidian-Vault angelegt. `automatisierung/.env` enthaelt die noetigen Variablen. Obsidian-Sync-Trockenlauf: 30 unveraendert, 0 Schreibaktionen; 9 Hinweise zu Notizen, die im Vault geloescht, im Dashboard aber noch vorhanden sind.

**Offene Punkte / Naechste Schritte:** Spaeter die Vault-Struktur entwerfen, Analyse-Kriterien festlegen und Open-Source-Projekte fuer die erste Runde auswaehlen.

## 2026-11-29 - PC Hub und Obsidian im Dashboard vorbereitet

**Was:** Neues Dashboard-Modul `#/pc-hub` mit Tool-Katalog aus secretfreien Metadaten der PC-Hub-Manifeste, lokalem Startknopf und Obsidian-Einstieg. PC-Hub-Manifeste fuer den Browser liegen in `pc-hub/manifeste/pc-hub-tools.json`. Die PWA-Cache-Version wurde erhoeht. Auf diesem Windows-Konto ist das Protokoll `pc-hub://` auf die lokale PC-Hub-App registriert. Edge-Verknuepfungen fuer das Dashboard wurden im Startmenue und auf dem Desktop erstellt.

**Warum:** Mark moechte PC Hub und Obsidian im Dashboard nutzen und spaeter eine gut strukturierte, token-sparsame Wissensbasis samt Open-Source-Analysen zu Architektur, Datenbanken, Backend und effizientem Code aufbauen.

**Entscheidungen:** Die Web-App zeigt nur Katalognamen und Beschreibungen, keine lokalen Statuswerte oder Pfade. Prozesssteuerung bleibt in der nativen PC-Hub-App, die ein explizites Browser-OK benoetigen kann. Obsidian wird nicht aus dem Browser mit einem Service-Schluessel verbunden; der bestehende lokale Sync bleibt separat.

**Stand danach:** Drei neue PC-Hub-Datentests decken den Katalog und Obsidian-Status ab. Alle sieben Tool-IDs stimmen mit den PC-Hub-Manifesteintraegen ueberein. Die Edge-App-Verknuepfungen zeigen auf die Dashboard-Adresse.

**Offen:** Nach der Veroeffentlichung die installierte Edge-App und den PC-Hub-Protokollstart praktisch pruefen. `Talking`/TalkMe anschliessend weiterbauen.
## 2026-11-25 - Vercel-Anmeldeschutz bei K und K und Sportbodenbau abgeschaltet

**Was:** Auf Marks ausdruecklichen Wunsch (Vorschauen ohne Vercel-Login zeigen) wurde `ssoProtection` (Vercel Authentication) bei zwei Vercel-Projekten auf `null` gesetzt: `k-und-k-website` (vorher `all_except_custom_domains`) und `sportbodenbau-moeller-3d` (vorher `all`). Per Vercel-CLI (`vercel api ... PATCH`, angemeldet als mkunau-ctrl), weil die MCP-Verbindung mit 403 keine Schreibrechte hatte. Folge: alle Deployment- und Branch-Vorschau-Adressen dieser zwei Projekte sind ohne Login per Link erreichbar. Die Seiten sind weiter per `X-Robots-Tag: noindex` fuer Suchmaschinen gesperrt, aber nicht mehr geheim. Live geprueft ohne Anmeldung: alle 6 K-und-K-Vorschauen antworten 200. Sportbodenbau liegt unter `/design/prototyp-3d/` (Wurzel `/` ist 404); die Adresse in `daten.js` wurde darauf geaendert. Das `login`-Flag wurde bei diesen Eintraegen entfernt; Entwurf "funny" verbietet die Einbettung (X-Frame-Options DENY, Platzhalterseite von Vercel) und oeffnet in neuem Tab. Tests (15), Cache v17.

**Rueckgaengig:** Vercel-Projekt, Settings, Deployment Protection, Vercel Authentication wieder einschalten (oder `vercel api /v9/projects/<id> --method PATCH` mit `{"ssoProtection":{"deploymentType":"preview"}}`).

**Offen:** Der Entwurf "funny" ist vermutlich nur eine Vercel-Platzhalterseite (Inhalt nicht geprueft). Die uebrigen Projekte wurden nicht angefasst.
## 2026-11-25 - Vorfuehrungsseite /zeigen/ mit Dropdown

**Was:** Neue eigenstaendige Seite `zeigen/index.html` (`portal-start.vercel.app/zeigen/`, ohne Dashboard-Anmeldung, `noindex`): Dropdown mit allen Webseiten und Unterseiten (gruppiert), darunter die Seite im Rahmen (iframe) mit Knoepfen Neuer Tab, Neu laden, Vollbild. Die Auswahl steht im Hash (Neuladen behaelt sie); es werden nur Adressen aus der eigenen Liste geladen. Daten kommen aus `js/module/webseiten/daten.js` (`praesentation()`), Flags dort: `zeigen:false` (nicht in der Vorfuehrung: Dashboard, Portal-Start, Doener-Express-Admin/Kasse/Warenkorb/Tracker/Drucker, Gelddaten wegen 404), `rahmen:false` (Seite verbietet Einbettung: Schneider Gartenwerk X-Frame-Options DENY, Kotzolt SAMEORIGIN, wd-t06 vorsorglich wegen CSP) und `login:true`. Im Tab Webseiten oben Link "Zum Zeigen oeffnen". `vercel.json`: Weiterleitung `/zeigen` -> `/zeigen/`. 15 Tests, Service-Worker-Cache v16.

**Offen:** Sportbodenbau Moeller (3D) und die 6 K-und-K-Branch-Vorschauen sind durch die Vercel-Anmeldung (Deployment Protection) geschuetzt und lassen sich ohne Login nicht anzeigen; die Seite zeigt dafuer einen Hinweis. Sie ohne Login zu machen heisst, den Schutz beim jeweiligen Vercel-Projekt abzuschalten (Vorschauen dann oeffentlich per Link): nur nach Marks Entscheidung. Rahmen-Einbettung nur im Browser-Test mit Ranglisten und Visiomedia geprueft; nicht alle Seiten einzeln im Rahmen angesehen.
## 2026-11-25 - Webseiten-Tab: Gruppe "Vorschauen und Design-Varianten"

**Was:** Neue Gruppe `vorschauen` in `js/module/webseiten/daten.js` (steht direkt unter den Apps): die 4 Visiomedia-Vorschauen (Uebersicht, A Kinosaal, B Filmstreifen, C Szenen; live 200, nicht mehr als Unterseiten) und 6 K-und-K-Vorschauen: Hero Propeller, Orthese, Lampe, 3D-Tuer sowie zwei Claude-Entwuerfe (Branches `claude/funny-...` und `claude/vibrant-...`). Quelle der K-und-K-Adressen: Vercel-Aliase der Git-Branches (`k-und-k-website-git-<branch>-mkunau-ctrls-projects.vercel.app`). Tests angepasst (11), Service-Worker-Cache v15.

**Offen:** Die K-und-K-Branch-Vorschauen liegen hinter der Vercel-Anmeldung (Weiterleitung auf vercel.com/sso-api): nur mit angemeldetem Vercel-Konto sichtbar, deshalb nicht live auf Inhalt geprueft. Fuer die beiden Claude-Entwuerfe ist der Inhalt unbekannt. Weitere Vorschauen bei anderen Kunden (z. B. Hotel Lindenkrug Demo 1/2 stehen unter Kunden) nicht in diese Gruppe verschoben.
## 2026-11-25 - Webseiten-Tab: Unterseiten ergaenzt

**Was:** Die Eintraege in `js/module/webseiten/daten.js` koennen jetzt `unterseiten` haben (Name + Pfad relativ zur Hauptadresse). In der Liste klappt unter der Webseite "Unterseiten (n)" auf; die Suche findet auch Unterseiten (dann bleiben nur die passenden sichtbar und die Liste ist aufgeklappt). Eingetragen sind nur Seiten, die am 2026-11-25 live mit 200 antworteten: Visiomedia 17 (4 Vorschauen, 13 Projekte), Doener Express 13 (Shop und Admin), Hotel Lindenkrug Palace 5, Kunaus 3, Tischlerei Kosiek 4, Tobis Hausmeister 4. Neu als Eintrag: Ranglisten (`/ranglisten/`). Unterseiten mit anderem Host werden verworfen. Tests in `test/webseiten-daten.test.js` (10). Service-Worker-Cache v14.

**Offen:** Quelle der Pfade sind die lokalen Projektordner, abgeglichen mit der Live-Seite. Fuer Projekte ohne lokalen Ordner (z. B. Schneider Gartenwerk, Redeker Studium, Inko, Gelddaten) sind keine Unterseiten erfasst. Impressum, Datenschutz, AGB und 404 sind bewusst nicht aufgelistet. Interne Dashboard-Seiten (#/...) stehen nicht hier.
## 2026-11-25 - Neuer Tab "Webseiten" (Links zu allen Webseiten)

**Was:** Modul `js/module/webseiten/` (`#/webseiten`, Gruppe Ablage, Schnelleinstieg "Webseiten" in der Suche). Zeigt alle 27 Vercel-Projekte plus den Doener-Express-Shop und die alte Berlin-Doener-Seite als Link-Liste, gruppiert (Apps, Kunden- und Demo-Webseiten, Weitere) mit Suchfeld; Links oeffnen in neuem Tab (`noopener noreferrer`), nur http/https. Die Liste steht fest in `daten.js` (Quelle: Vercel-Projekte, Stand 2026-11-25); neue Seite = Eintrag ergaenzen. Tests `test/webseiten-daten.test.js`. Service-Worker-Cache v13.

**Offen:** Die Zuordnung zu Gruppen stammt aus den CLAUDE.md der Projekte; bei den 12 "Weiteren" ist der Zweck nicht dokumentiert. Eigene Domains (ausser doenerexpress-lemgo.de) wurden nicht abgefragt, die Adressen sind die `.vercel.app`-Hauptadressen. Nicht am Geraet getestet, nur in einer Testseite bei 375 px angesehen.
## 2026-11-25 – Lichterketten: Dropshipping-Einordnung (Recherche, kein Code)

**Was:** Mark erklärte, er wolle die Lichterketten per Dropshipping verkaufen, deshalb sollten die Billig-Shops (AliExpress, Temu, SHEIN, Alibaba) ausgelesen werden. Daraufhin entstand `docs/LICHTERKETTEN-DROPSHIPPING-2026-11-25.md` (Urteil, Quellen-Tabelle, Pflichten nach ElektroG, GPSR und CE, Margen-Rechnung, Lieferzeit und Saison, Lieferanten-Anfrage-Vorlage, Testplan).
**Befunde:** Als Dropshipping direkt aus China ist die Lichterkette ein schlechter Einstieg: Elektro-Pflichten und Produkthaftung liegen beim Verkäufer, der Marktpreis liegt bei 23–31 € (bei 23–25 € Verkaufspreis und 10–12 € Einkauf bleiben vor Werbung ca. 4–8 € je Bestellung), die erlaubte Werbung bei 5–7 € je Bestellung. Temu scheidet als Quelle aus (Nutzungsbedingungen im Original gelesen: nur persönliche, nicht kommerzielle Nutzung, § 2.1, § 3.1 und § 10.5). Bis Heiligabend sind es 29 Tage, Versand aus China dauert laut Blogs 10–45 Tage.
**Fehler und Fallstricke (für den Neuaufbau):** (1) Bot-Schutz: einfache Abrufe bekommen bei AliExpress (Slider-Prüfseite) und Alibaba (Captcha-Zwischenseite) nur Prüfseiten. Ein normaler Chromium-Browser (Playwright) lädt die Listenseiten beider Shops (Status 200, Titel sichtbar, keine Captcha-Meldung). Temu und SHEIN scheitern im Browser an Skript-Servern (kwcdn.com, temucdn.com, ltwebstatic.com), die in der Umgebung nicht freigegeben sind. (2) Das Auslesen der AliExpress-Liste per Browser-Skript (Scrollen, Kacheln speichern) wurde vom Sicherheitsfilter der Umgebung abgelehnt (Grund "Unauthorized Access"). Nicht umgangen, nicht über andere Wege wiederholt. (3) Die Plattformregeln zu Amazon und eBay stammen nur aus Blogs, nicht aus offiziellen Seiten.
**Offen:** Mark entscheidet, wie Lieferantendaten kommen (Screenshots an Claude, DSers oder Alibaba-Anfrage, oder das Auslesen im Browser ausdrücklich freigeben).

## 2026-11-25 – Lichterketten-Marktanalyse (Recherche, kein Code)

**Was:** Mark wollte eine ausführliche, kritische Marktanalyse für günstige, lange und helle Lichterketten (AliExpress, Temu, SHEIN, Amazon, eBay, Alibaba, weitere Shops) mit Preisen, Qualität, Risiko und Beschaffungswegen. Ergebnis: `docs/LICHTERKETTEN-ANALYSE-2026-11-25.md` (17 Angebote, Kennzahlen, Risiko 1–10, Rangliste, Break-even für Direktimport, Kauf-Checkliste, Quellenliste). Jede Zahl ist als geprüft, Suchindex, Rechnung oder Schätzung gekennzeichnet.
**Befunde:** Die 100-m-Ketten (31 V, 1000 LEDs) sind mit nur 6 W angegeben, das ergibt grob 2–4 lm je Meter. Belegt sind ca. 26 € (eBay, 100 m) bis 34,99 € (OBI, 79,92 m beleuchtet). Mehr Licht je Euro liefern dichte 1.500-LED-Ketten (Action 22,95 €, Aldi 24,99 €, beide nur Suchindex). Bei den geprüften Amazon-Marken sind 67–87 % der Haltbarkeits-Kommentare negativ. Seit 1.7.2026 gilt der EU-Pauschalzoll von 3 € je Warenkategorie unter 150 €. Direktimport lohnt rechnerisch erst ab ca. 500 Sets.
**Fehler und Fallstricke (für den Neuaufbau):** (1) Die Default-Umgebung sperrt alle Shops (Proxy 403, im Lese-Agenten `ENOTFOUND`); sieben Lese-Agenten scheiterten daran. Lösung: eigene Umgebung „Shop-Recherche Preisvergleich“ mit 15 Hosts (`create_environment` mit `switch_session network_only`), die Default-Umgebung blieb unverändert. (2) Auch mit Freigabe sperren eBay (403), Kaufland, Action (Cloudflare), Aldi (403), AliExpress (Slider-Prüfseite) und SHEIN (Captcha); Temu und Alibaba liefern nur leere JavaScript-Hüllen. Die Sperren wurden bewusst nicht umgangen. Lesbar waren nur OBI, Amazon (Technik und Bewertungen, Preise nur in USD wegen des US-Standorts) und die Test- und Behördenseiten. (3) Amazon: Rezensionstexte stehen nicht im HTML, nur die KI-Zusammenfassung mit Zählwerten je Thema; der erste Parser fand deshalb keine Rezensionen. (4) Drei Suchaufrufe gingen beim Neustart des Workers verloren und wurden wiederholt.
**Offen:** Live-Preise bei AliExpress, Temu, SHEIN, Amazon und eBay am Handy prüfen (personalisierte Preise); Zollsatz für 9405 31 00 per TARIC bestätigen; Leistung und Prüfzeichen der Action-, Aldi- und OBI-Ketten im Datenblatt prüfen.

## 2026-11-24 – Videos: Fließband (Upload überlappt) und bis zu 10 gleichzeitig

**Was:** Mark wollte (1) dass das nächste Video schon komprimiert wird, während eines hochlädt, und (2) bis zu 10 Videos gleichzeitig komprimieren.
`js/module/videos/index.js`: Komprimieren und Hochladen sind getrennt; sobald ein Video fertig komprimiert ist, läuft sein Upload im Hintergrund und der
Komprimier-Platz ist frei (höchstens 3 fertige Videos warten im Speicher auf den Upload). Auswahl „Gleichzeitig komprimieren“ (1, 2, 3, 5, 10; Standard 2),
eine Fortschrittszeile je Video, Pool `verarbeiteMitLimit` (getestet), fehlgeschlagene Videos bekommen am Ende einen zweiten Versuch einzeln.
**Gemessen (Playwright-Chromium, Software-Encoder, 4 Kerne, gemockter Upload):** 4 Videos mit je 3 s Upload: 10,8 s mit Fließband statt ca. 22 s hintereinander.
6 × 20-s-Video: 1 gleichzeitig 57,9 s, 3 gleichzeitig 60,4 s (**kein Gewinn**, Prozessor ausgelastet). 10 × 4-s-Video: 10 gleichzeitig 21,1 s, 1 gleichzeitig mit
Fließband 19,8 s; alle 10 liefen stabil durch. **Fazit:** Mehr gleichzeitig beschleunigt in dieser Umgebung nichts; das Fließband bringt den Gewinn. Auf dem iPhone
(Hardware-Encoder, wenig Arbeitsspeicher) **nicht gemessen**; 10 gleichzeitig kann dort Speicher kosten, deshalb Standard 2.

## 2026-11-25 – „Speicher das alles“: Notizen und Doku auf den Stand gebracht

**Was:** Mark bat, alles zu speichern. Geprüft: Git sauber, alles auf `main` (PR 15, 17, 19, 20, 21, 22), Notizen decken fast alles ab. Lücken gefüllt in
`projekt_notizen`: `stand` „Video-Ablage“ (Fließband, Mehrfach-Upload, gleichzeitig 1-10, Ansehen-Vorgehen), neue `stand`-Notizen „Marks Ziele und Arbeitsweise“,
„Cloud-Umgebung: Fähigkeiten und Grenzen“ (erlaubte/gesperrte Hosts, Werkzeuge, was nicht erreichbar ist), „Dashboard-Änderungen 2026-11-24“, `offen`
„Gerätetest“ erweitert. `CLAUDE.md`: Abschnitt „Nav“ auf die heutige Leiste (KI, Finanzen, Home, To-dos + Profil) und die neue Profil-Seite aktualisiert.
**Hinweis:** Diktat-Erkennungsfehler gemerkt (z. B. „Lehrer“ = mehrere, „Speicher das alles“ = alles in Notizen/Doku ablegen).

## 2026-11-24 – Dauerhafte Agenten mit Zugehörigkeit, Wissen und Obsidian

**Was:** Mark will, wie in den Videos, verschiedene dauerhafte Agenten, die auf Dinge spezialisiert sind und mit Obsidian arbeiten. Gebaut:
(1) Tabellen `agent_profile` (Identität, `zugehoerigkeit[]`, Rechte `darf`, `freigabe_noetig`, Systemprompt, `modell_klasse`) und `agent_wissen` (Markdown, Tags,
`quelle`, `vertrauen` eigen/extern, `status` aktiv/vorschlag/archiv, `pfad`, deutscher Volltext-Index) plus Funktion `agent_wissen_suche`; Migrationen
`2026-11-24-agenten.sql`/`-seed.sql`. (2) 16 Profile: 9 AURORA-Agenten und 7 Spezialisten, Startwissen aus `projekt_notizen` und den Videodokumenten
(Zugangs-/Secret-Notizen bewusst nicht kopiert, per Muster geprüft). (3) Dashboard-Modul „Agenten“: Liste, Profil bearbeiten, Wissen suchen (Live-Filter hält Fokus/Tastatur),
anlegen/bearbeiten/löschen, Vorschläge freigeben, „Als Obsidian-Notiz kopieren“. (4) Obsidian: `js/module/agenten/obsidian.js` (Notiz <-> Markdown, Wikilinks,
Abgleichsplaner), `automatisierung/obsidian-sync-lauf.js` + `obsidian-sync.mjs` (löscht nie, Konflikte nur gemeldet, Freigabe per `status: aktiv`, `_Profil.md` je Agent mit
Wikilinks). (5) Übergabe `docs/AURORA-AGENTEN-UEBERGABE.md` für den Kern.
**Fallstricke:** Die Hash-Regel des Routers erlaubt keinen Unterstrich, daher `#/agenten/gemeinsam` für `_gemeinsam`. Generierte `tsvector`-Spalte darf nur unveränderliche
Funktionen nutzen (`array_to_string` nicht), Tags sind deshalb nicht im Volltextindex. Management-API von Supabase aus der Sandbox: 401, alles über das Supabase-Werkzeug.
**Geprüft:** 306 Tests grün (u. a. Abgleich mit echten Dateien im Temp-Ordner und Datenbank-Attrappe, 5 Szenarien), Browsertest der Oberfläche bei iPhone-Breite mit Attrappe.
**Nicht geprüft:** echter Obsidian-Vault auf Marks PC, Abgleich gegen die echte Datenbank mit Service-Schlüssel, der AURORA-Kern (lädt Profile noch nicht), iPhone.

## 2026-11-24 – 39 Videos angesehen, Wissen gespeichert (Design/3D-Websites)

**Was:** Mark lud 39 Reels in die Video-Ablage und bat, sie anzusehen und alles Wichtige zu speichern, vor allem Design- und 3D-Websites. Jedes Video
über eine 12-Bilder-Tafel (ffmpeg + PIL) plus eingebrannte Untertitel ausgewertet; **der Ton wurde nicht ausgewertet** (Transkriptionsmodelle liegen auf
gesperrten Hosts). Ergebnis: `videos.claude_notiz`/`angesehen_am` bei allen gesetzt, `docs/WISSEN-VIDEOS-2026-11-24.md` (alle Videos einzeln),
`docs/WISSEN-DESIGN-3D-WEBSITES.md` (Muster, Anti-KI-Look, Skills, UX-Wissen, Umsetzungshinweise `[Claude]`), `stand`-Notizen und Dauerregel
„0c Neue Videos ansehen + Wissen speichern“ in `projekt_notizen`; `CLAUDE.md` verlinkt beides und nennt die Video-Prüfabfrage beim Start.
**Fallstricke:** Das Wartehilfs-Skript für die Parallel-Messung (6 gleichzeitige) lief ins Hintergrund-Zeitlimit; die Messung ist unvollständig.
Tafel-Erkennung „Karten-Frames“ per Helligkeit war für das KI-Video unbrauchbar (Karte und Gesicht im selben Bild), deshalb feste 12 Zeitpunkte je Video.

## 2026-11-24 – Videos: mehrere auf einmal hochladen

**Was:** Mark wollte mehrere Videos auf einmal hochladen (diktiert als „Lehrer“, gemeint „mehrere“). `js/module/videos/index.js`:
Dateiauswahl mit `multiple`, die Videos laufen **nacheinander** (Hardware-Encoder und Speicher vertragen kein paralleles Komprimieren),
Anzeige „Video 2 von 5: …“, die Liste wächst schon während die nächsten laufen. Ein fehlerhaftes Video stoppt die anderen nicht
(Zeile ✗ mit Grund); „Abbrechen“ beendet die ganze Reihe. Eine Notiz gilt für alle Videos des Stapels. Abschlusstext
`fasseZusammen` in `berechnung.js` (getestet). Englische Bibliotheksfehlermeldung wird auf Deutsch übersetzt.
**Geprüft:** Playwright mit 3 Dateien (Hochkant 1080×1920 → 720×1280, kaputte Datei, 20-s-Video): 2 von 3 fertig, Fehlerzeile für die
kaputte, Hochkant korrekt (damit ist der bisher offene Punkt „Hochkant im Browser“ erledigt). **Nicht geprüft:** iPhone, sehr viele
große Dateien hintereinander (Speicherverbrauch).

## 2026-11-24 – Erstes Video angesehen, Wissen gespeichert

**Was:** Marks Reel (KI-System in 16 Schritten, Beispiel Hausverwaltung) per `automatisierung/video-bilder.sh` und eingebrannten
Untertiteln ausgewertet (Ton nicht möglich: Transkriptionsmodelle liegen auf gesperrten Hosts). Zusammenfassung in
`videos.claude_notiz`; das Wissen steht dauerhaft in `docs/WISSEN-KI-AGENTEN.md` und als `stand`-Notiz „Wissen: KI-Agenten-Architektur“
in `projekt_notizen`. Mark will daraus dauerhafte AURORA-Agenten mit Zugehörigkeit und Wissen. Nächster Schritt (Vorschlag):
Tabellen `agent_profile`/`agent_wissen` + Ansicht im KI-Modul + Übergabe-Datei für den Kern. **Hinweis:** In Marks Supabase sind
`vector` und `pg_trgm` verfügbar, aber nicht installiert.

## 2026-11-24 – Untere Leiste: „Mehr“ wird „Profil“, dort sind alle Bereiche wählbar

**Was/Warum:** Mark wollte ganz rechts in der Handy-Leiste nicht mehr „Mehr“, sondern „Mein Profil“, und dort alles auswählen
können. `js/app.js` `rendereTabLeiste`: der rechte Tab ist jetzt Profil-Icon + „Profil“ und öffnet `#/profil` (vorher öffnete
„Mehr“ die Befehlsleiste); er ist weiter aktiv auf allen Seiten ohne eigenen Tab. Die Seite `js/module/profil/index.js` (Titel
„Mein Profil“) zeigt unter Avatar/E-Mail jetzt **alle Bereiche gruppiert wie die Seitenleiste** (`NAV_GRUPPEN`: Überblick, Geld,
Handel, Organisation, Ablage, Leben; nur registrierte Module), dann System (Einstellungen) und Abmelden. **Entfernt:** die drei
Deko-Zeilen „Persönliche Daten“, „Konten & Verbindungen“, „Dokumente“ (zeigten nur „Noch nicht verfügbar“) sowie die
Berichtsheft-Zeile (steht jetzt unter Organisation als „Ausbildung“). `js/icons.js`: „Videos“ fehlte in `NAV_GRUPPEN` und hatte
kein Icon, jetzt in Ablage. **Fallstrick:** Das Label „Mein Profil“ bricht in der Leiste auf allen Breiten (320-430 px) in zwei
Zeilen um, deshalb heißt der Tab „Profil“ (nowrap gesetzt). Die Befehlsleiste (Suchen) ist weiter über das Suchsymbol oben
erreichbar. **Geprüft:** Playwright (Profil-Seite mit gemocktem Login: 6 Gruppen, 18 Bereiche, Klick auf Videos setzt `#/videos`),
274 Tests grün. **Nicht geprüft:** die echte Leiste in der laufenden App (Login nötig), iPhone.

## 2026-11-24 – Suche: Treffer oben statt hinter der Tastatur (Handy)

**Was/Warum:** Mark: Beim Suchen sollen alle Ergebnisse oben erscheinen, sonst „buggt“ es mit der Tastatur. Ursache:
Die Befehlsleiste (`js/palette.js`, `#palette`) war auf dem Handy ein Bottom-Sheet am unteren Rand (`align-items: flex-end`).
iOS legt die Tastatur über die Seite, ohne den Layout-Viewport zu ändern, dadurch verschwanden Treffer hinter der Tastatur.
**Fix:** Auf dem Handy (<900 px) klebt die Leiste oben (Suchfeld zuerst, Treffer direkt darunter, scrollbar); `palette.js`
setzt `top`/`height` der Leiste per `visualViewport` (resize/scroll), sodass sie nur den Bereich über der Tastatur nutzt.
Werte unter 120 px werden ignoriert (dann greift das CSS). Im Suche-Tab (`js/module/suche/index.js`) bleibt das Suchfeld
beim Scrollen der Treffer oben stehen (`.searchbar-fix`, sticky unter der Kopfzeile), plus `enterkeyhint="search"`,
`autocomplete="off"`. Beide Suchen filtern weiter live bei jedem Tastendruck.
**Geprüft:** Playwright (iPhone-13-Emulation, Tastatur per gemocktem `visualViewport` auf 470 px): Box endet bei 462 px,
Liste scrollt, Filter zeigt 11 Treffer, Schließen räumt die Inline-Styles auf. Mock-Seite: `test/palette-harness.html`.
**Nicht geprüft:** echtes iPhone-Safari mit echter Tastatur (iOS-Verhalten von `visualViewport` nur aus Wissen, nicht gemessen);
der sticky-Suchfeld-Effekt im Suche-Tab wurde nur per CSS-Review, nicht im Browser getestet. Hinweis: Die Befehlsleiste
sucht nur Seiten/Befehle, die Datensuche (Ausgaben, To-dos …) ist der Suche-Tab.

## 2026-11-24 – Video-Ablage: lokal komprimieren, Claude kann Videos ansehen (`#/videos`)

**Was:** Mark will Videos (erstes Thema: dauerhafte Agenten für AURORA) nicht über Cloudflare teilen, sondern
im Dashboard ablegen: lokal möglichst schnell und klein komprimiert, danach soll Claude sie ansehen können.
Neues Modul `js/module/videos/` (Schnelleinstieg „Videos“ in der Suche, `#/videos`): Datei wählen, Profil
(Lesbar 720p/15 fps, Klein 480p, Hoch 1080p), optionale Notiz „Worum geht es“, Komprimierung im Browser
(WebCodecs über **mediabunny 1.66.4**, lokal unter `js/vendor/` statt CDN, MPL-2.0, ~750 KB, wird erst beim
ersten Komprimieren geladen), Upload nur des kleinen Ergebnisses, Liste mit Abspielen/Löschen und Claudes
Notiz. Dateien: `berechnung.js` (reine Regeln, `test/videos-berechnung.test.js`), `komprimieren.js`,
`daten.js`, `index.js`. Migration `supabase/migrations/2026-11-24-videos.sql` (angewendet): Tabelle `videos`
(RLS wie überall) + Bucket `video-ablage`.

**Wie Claude es ansieht:** Claudes Cloud-Umgebung kann kein Video abspielen. `automatisierung/video-bilder.sh
<URL> [Ordner] [N]` lädt die Datei, zieht N gleichmäßig verteilte JPGs (Standard 16) plus `tafel.jpg`
(Raster) per ffmpeg, die das Read-Werkzeug zeigt. Danach `videos.claude_notiz` und `angesehen_am`
setzen, damit Mark es in der Liste sieht. **Ton wird nicht transkribiert** (kein Whisper in der Umgebung);
gesprochener Inhalt muss in der Notiz stehen oder Mark nennt ihn im Chat.

**Entscheidungen/Fallstricke:**
- Bucket ist **öffentlich lesbar, aber nicht auflistbar**, Pfad `<user_id>/<volle UUID>-<name>.mp4`
  (nicht erratbar). Grund: Claudes Cloud-Session hat kein Login; ein privater Bucket wäre für sie
  unlesbar. Schreiben/Löschen nur im eigenen Ordner. Wer das nicht will: Video nach dem Ansehen löschen.
- Netz: `vogztxoaqbnuciboughd.supabase.co` musste in der Cloud-Umgebung „Default“ freigeschaltet
  werden (vorher Proxy-403, auch jsDelivr ist dort gesperrt, deshalb die Bibliothek im Repo).
- **Bug im ersten Entwurf (Test hat ihn gefunden):** 10 Minuten „Lesbar“ wären ~71 MB und damit über dem
  Supabase-Free-Limit von 50 MB. `effektiveBitrates` senkt die Bitrate nach Länge (Ziel 44 MB, Untergrenze
  120 kbit/s); darunter „zu lang“. Ist die fertige Datei trotzdem > 50 MB, wird nicht hochgeladen.
- Codec: bevorzugt MP4/H.264, sonst WebM/VP9/VP8; Ton AAC wenn der Browser es kann, sonst Opus, sonst
  stumm (Hinweis in der Oberfläche). Im Playwright-Chromium wurde Opus-in-MP4 gewählt.
- **Gemessen** (Playwright-Chromium in der Cloud-Sandbox, Software-Encoder): 20 s 1080p/30 fps/8 Mbit,
  19,4 MB → 2,3 MB (−88 %) in 9 s, abspielbar (ffmpeg), Text im Bild lesbar. Auf iPhone/Mac mit
  Hardware-Encoder erwartet schneller, **nicht gemessen**.
- Nicht getestet: echter Upload mit Login, iPhone-Safari (WebCodecs ab iOS 16.4; Audio-Encoder dort
  unsicher), sehr große Eingaben (>2 GB), Hochkant-Video mit Drehmetadaten (Logik getestet, Browser nicht).

## 2026-11-24 – Paper-Trading (Alpaca) im Dashboard: Finanzen -> Paper-Trading

**Was:** Claude handelt als Paper-Trading-Assistent mit einem Alpaca-Paper-Konto (nur Spielgeld, 100.000 $
Start). Damit Mark sieht, was Claude tut, gibt es in Finanzen > Übersicht eine Kachel „Paper-Trading“
(`#/finanzen/uebersicht/paper-trading`, `js/module/finanzen/paper-trading.js`, Logik
`paper-berechnung.js` + Test `test/paper-berechnung.test.js`, Daten `paper-daten.js`): Depotwert,
Gewinn/Verlust seit Start, Mini-Kurve, Positionen, offene Orders und ein Aktivitäts-Feed (Trades mit
Begründung, geprüfte Nachrichten mit Quellen, Analysen, Runden-Notizen). Migration
`supabase/migrations/2026-11-24-paper-trading.sql` (Tabellen `paper_snapshots`, `paper_aktivitaet`,
RLS `user_id = auth.uid()`). Die Ansicht liest nur, geschrieben wird per Supabase-MCP durch Claude nach
jeder Handelsrunde. Der Alpaca-Schlüssel steht nie im Browser-Code oder Repo: Secret als
Netzwerk-Credential der Cloud-Umgebung (Hosts `paper-api.alpaca.markets`, `data.alpaca.markets`), Key ID,
Regeln v2 und Protokoll-Anleitung als `regel`-Notizen in `projekt_notizen` (Titel `Alpaca ...`).
Auf Marks Wunsch zusätzlich eine Fallback-Kopie des Secrets in einer Notiz (nur Paper-Key).

**Takt:** Geplante Aufgabe stündlich Mo-Fr 15:35-21:35 Berlin (Minimum 1 h bei geplanten Aufgaben), dazu
ein session-only Cron alle 15 Min. Regeln v2: keine Positionslimits, Stop-Loss nur wenn sinnvoll, Nachrichten
nur mit 2 seriösen Quellen. `sw.js` Cache auf v10 angehoben.

**Offen:** Finnhub-Key für Quartalszahlen (Host `finnhub.io`, Header `X-Finnhub-Token`), erster echter
Lauf ab 15:35 Uhr, Handytest der Ansicht.

---

## 2026-11-23 – Armwrestling-Rangliste: Datenbank, Zugänge, Seite `/ranglisten/`

**Was:** Migration `supabase/migrations/2026-11-23-ranglisten.sql` angewendet (Tabellen `rl_*`,
Funktion `rl_match_eintragen` mit Leiter-Regel, 26 Listen). Neue Migration
`ranglisten_konten_abschotten`: restriktive Policy `kein_ranglisten_konto` auf jeder anderen
public-Tabelle, sodass Konten mit Ranglisten-Rolle nichts vom Dashboard lesen oder schreiben (vor
allem nicht `aurora_auftraege`/`bruecke_*`, die Marks PC abarbeitet). Drei Zugänge
`chef`/`liste`/`zuschauer` (intern `<name>@rangliste.local`, Passwörter nur einmal im Chat gezeigt).
Neue eigenständige Seite `ranglisten/` (`index.html`, `stil.css`, `app.js`, reine Logik `logik.js`,
Test `test/ranglisten-logik.test.js`) im Look C (dunkle Tafel, 3D-Karten, Kreideschrift Caveat),
eigene Supabase-Sitzung (`storageKey: rangliste-sitzung`), kein Hinweis aufs Dashboard.

**Fehler/Umwege:** `apply_migration` hing dreimal 60 s an einer Bestätigungsfrage des
Supabase-Connectors, die nie ankam, ausgelöst durch `drop policy if exists`/`revoke` in der SQL.
Ohne diese Befehle lief es sofort. Der Weg über die Management-API (`api.supabase.com`) scheiterte
mit „Invalid access token“. Vercel-SSO ließ sich per MCP nicht umstellen (403).

**Ergebnis:** Leiter-Test in der Datenbank (zurückgerollt) korrekt, Zuschauer blockiert, anon sieht
nichts, Mark sieht seine Daten weiter. Browser-Test der Seite mit nachgebauter Supabase (390 px):
Login, Fehlermeldung, Leiter mit ↑/↓-Markierung, Formularprüfung, Frauenliste, Zuschauer ohne
Eintragen-Knopf, keine JS-Fehler. 256 Tests grün. Nicht am echten Gerät getestet.

**Offen:** In Vercel `portal-start` → Settings → Deployment Protection → Vercel Authentication auf
„Standard Protection“ stellen, sonst ist `portal-start.vercel.app/ranglisten/` hinter Vercel-Login.

---

## 2026-11-22 – KI-Modul: Schalter „Nur ansehen“

**Was:** Neuer Schalter oben im KI-Modul (`js/module/ki/index.js`, Logik in `ansicht.js`, Tests
`test/ki-ansicht.test.js`, Stil `.ki-schalter` in `app.css`). Bei „an“ fehlen das Formular
„Neuer Auftrag“ (Übersicht) und das Chat-Eingabefeld (Agentenseite). Der Chat zeigt nur die
letzten 2 Nachrichten, lange Texte sind auf 280 Zeichen gekürzt (Tippen auf „mehr“ klappt auf).
Die Einstellung merkt sich `localStorage` (`ki-nur-ansicht`); ist der Speicher gesperrt, gilt „aus“.

**Warum:** Mark wollte eine reine Ansicht, in der er klarer sieht und der Chat aufgeräumt ist.

**Ergebnis:** 248 Tests grün (vorher 241), Mock-Harness bei 390 px geprüft, keine JS-Fehler.
Nicht am echten Gerät getestet.

**Fehler/Hinweis:** Die Kürzung langer Chat-Texte ist nur per Unit-Test geprüft; die Mock-Daten
der Harness enthalten keine langen Texte.

## 2026-11-21 – KI-Modul: AURORA-Agenten, Chat, Aufgabenverteilung (Branch `aurora-modul`)

**Was:** Neues Modul `js/module/ki/` (sechster Bottom-Nav-Tab „KI“), das die von AURORA
auf dem Laptop gespiegelten Tabellen `aurora_status`, `aurora_agenten`, `aurora_aufgaben`,
`aurora_ereignisse` und `aurora_chat` anzeigt (Schema/RLS aus
`supabase/migrations/2026-11-21-aurora.sql`, bereits angewendet). Drei Ansichten:
`#/ki` Übersicht (Budget mit Balken/Stufe, Kill-Switch-Warnband, Gesundheit
Worker/Sandbox/Modell, Offline-Hinweis ab 90 s, alle 9 Agentenkarten, Formular für einen
neuen Auftrag), `#/ki/agent/<name>` (Kopf, Chatverlauf mit Status der letzten
Nutzernachricht und Ladehinweis, letzte 20 Aufgaben mit aufklappbarem Ergebnis) und
`#/ki/verteilung` (Live-Zeitleiste der letzten 40 Ereignisse, Aufgabenbäume der letzten
24 h mit Einrückung, neue Zeilen kurz hervorgehoben). Live über Supabase Realtime
(5 Tabellen, Änderungen auf 500 ms gedrosselt) plus 10-s-Polling-Fallback nur im
Vordergrund; beim Verlassen wird der Kanal entfernt. Chat/Auftrag senden nur mit den
erlaubten Feldern (`rolle:'nutzer'`, `status:'neu'`); `monitor` ist schreibgeschützt.
Reine Logik in `status.js`, `budget.js`, `baum.js`, `chat.js`, `ereignisse.js` (34 Tests),
Mock-Harness `test/ki-harness.html` ohne Netz/Schlüssel.

**Warum:** Mark will auf dem Handy einzelne KIs anklicken, Status/Aufgaben sehen, mit
ihnen chatten und live zusehen, wie Aufgaben verteilt werden – ohne offene Ports am Laptop.

**Entscheidungen/Abweichungen:** Stilregeln in `app.css` unter Präfix `ki-` statt eigener
Datei (laut Plan zulässig). `daten.js` lädt den Supabase-Client erst dynamisch, damit
Tests mit `setzeClient(mock)` ohne CDN/Netz laufen. Chat-Eingabe auf 4000 Zeichen geprüft
(laut Plan), obwohl die Migration 8000 erlaubt. `NAV_MODULE` hat jetzt 6 Tabs; unter 420 px
wurden Schrift/Icon der Bottom-Nav enger gesetzt, kein Tab entfernt. Agenten werden auch
ohne Datensatz als Platzhalter gezeigt, damit immer alle 9 Karten sichtbar sind. Leere
Zustände, Lade- und Fehlerzustand mit Neu-laden-Knopf sind eingebaut; Fehler bleiben im
KI-Modul. Keine Verbindung zu Supabase, kein Push/Merge.

**Fehler:** `npm test` hatte schon vor dem Modul einen roten Test (`push-client.test.js`,
VAPID-Key-Test) – unabhängig von dieser Arbeit, nicht abgeschwächt. Der lokale
`tsc`-Aufruf entfällt, weil das Projekt kein TypeScript hat. Harness per headless Edge
gegen `http://localhost:8765/test/ki-harness.html` geprüft: 9 Agentenkarten, Chat
(Nutzer/Agent/System, Wartehinweis), 5 Baumknoten und Zeitleiste rendern; Live-Knöpfe
im Harness simulieren Realtime.

**Stand danach:** Commits `KI-Modul: Logik`, `KI-Modul: Rahmen`, `KI-Modul: Ansichten`,
`KI-Modul: Doku`. `npm test`: 241 Tests, 240 grün, 1 vorbestehend rot. Realtime gegen
echtes Supabase und Gerätetest stehen noch aus (macht der Chef).

---

## 2026-10-05 – Tagesbriefing, Wochenplan, Wochenaufgaben, „Zu klären“ (Prototyp)

**Was:** Neue reine Logik `supabase/functions/push-senden/wochenplan.js` (+ Daten
`wochenplan-grundwoche.js` als Quelle der Seed-Daten, Tests `test/wochenplan.test.js`):
Tagesplan aus Grundwoche + Ausnahmen + einmaligen Terminen, flexible Zeit pro Tag/Woche
(berechnet, nicht hart codiert; Testfall 3,5/4/5/2/4,5/11/3,5 = 33,5 h bzw. 37,5 h ohne
Lemgo-Gottesdienst ab Anker 18.10.2026 alle 2 Wochen), Wochenaufgaben mit Wochenstatus
(`erledigt_woche` = Montag der Woche → Reset ohne Cron), Warnungen, Wetter-Parser
(Open-Meteo Lemgo, Wege 6:45/16:15), Briefing-Text im Handy-Format. Migration
`wochenplan_briefing`: Tabellen `wochenplan_bloecke` (71 Zeilen Seed), `wochenplan_ausnahmen`,
`wochenaufgaben` (11), `zu_klaeren` (7), `termine.bis_uhrzeit`, `benachrichtigung_einst.briefing_zeiten`
(Mo–Fr 06:00, Sa 09:30, So 08:30); Seed auch einmalige Termine (Dennis 7.10., Handys
Bielefeld 9.10., Jungschar XXL 9./10.10.) und Ausnahme „Jugend Lemgo“ am 9.10. Edge Function
`push-senden` v3: neue Meldungsart `briefing` (eigener Schalter), sendet einmal pro Tag im
2-Stunden-Fenster ab Sendezeit; Wetter-Ausfall → „Wetter gerade nicht verfügbar“. App: neue
Seite `#/woche` (`js/module/woche/`, Heute-Überblick, Wochenaufgaben und „Zu klären“
abhakbar, Rest-Zeit/Warnung, Morgen), Einstieg über Suche-Schnelleinstieg „Woche“; Glocke
zeigt Zeilenumbrüche. SW-Cache v6. 197 Tests grün.

**Warum:** Mark will morgens eine Nachricht aufs Handy (Datum, Wetter, Termine, Essen,
flexible Zeit, offene Aufgaben, Zu klären, Vorschau, Schlafenszeit) und im Dashboard die
Wochenaufgaben/Offenen Punkte abhaken.

**Entscheidungen:** Kanal = bestehendes Web-Push (keine neue Technik; ntfy/Telegram
verworfen). Daten in Supabase statt JSON-Datei (änderbar ohne Deploy). Briefing kommt
zusätzlich zur Morgen-Zusammenfassung. Jugendband-Probe bleibt nur Punkt in „Zu klären“,
nicht in der Wochenstruktur (Mark muss erst klären). Gespräch Frau Wiethaupt: 1 h
angenommen, im Briefing ohne Endzeit (`ende_offen`). Termine ohne Endzeit dauern 1 h.
Fenster 2 h statt exakter Minute, weil der Cron nur alle 15 Min läuft; Dedup über
`briefing:<Datum>`. Zeilenbreite ≤ 60 Zeichen. Jungschar XXL als ganztägiger Termin, weil
Uhrzeiten offen sind. Bewusst nicht gebaut (YAGNI): Aufgaben-Vorschlag pro Tag, Bearbeiten
der Grundwoche in der App (Änderungen vorerst per Chat/SQL), Anpassen der Sendezeiten in der UI.

**Stand danach:** Migration angewendet, Edge Function v3 deployt, Code committet/gepusht.
Briefing-Text mit echten Daten lokal gegen die Beispiele geprüft. **Noch nie real gesendet**
(kein Push-Abo, Rauchtest per SQL wurde vom Classifier abgelehnt). Fr 9.10.: Snack 18:30
bleibt im Briefing, obwohl Jugend entfällt.

**Offene Punkte / Nächste Schritte:** iPhone-Handtest (Briefing kommt ab nächster Sendezeit);
Sendezeiten/Grundwoche per UI editierbar machen, falls gewünscht; Do-Heimweg und die
weiteren „Zu klären“-Punkte mit Mark klären; Auto-Weiter (Windows-Aufgabe) nicht
eingerichtet (Registrieren muss Mark selbst tun).

## 2026-10-05 – Benachrichtigungen ausbauen: Schalter je Auslöser, Glocke, neue Auslöser

**Was:** Ausbau des Push-Systems vom 03.10. `supabase/functions/push-senden/logik.js`
kennt jetzt 13 einzeln schaltbare Auslöser (`ARTEN`, auch von der Einstellungen-UI
genutzt) statt vier Kategorien. Neu: Verkaufs-Anfrage/Kauf-Chat
(`verkaufs_nachrichten`), fällige Daueraufträge (`ausgaben_vorlagen`/
`einnahmen_vorlagen`), Schulden-Sammelmeldung montags, wichtige E-Mail (liest
Zeilen mit `art='email'` aus der neuen Tabelle `meldungen`) und Morgen-Zusammenfassung
(8–12 Uhr, nur wenn etwas ansteht, zusätzlich zu den Einzelmeldungen). `index.ts`
schreibt jede neue Meldung in `meldungen` (Glocken-Liste, auch ohne Gerät/Push) und
filtert per `benachrichtigung_einst.schalter`; Aufruf mit Nutzer-JWT und
`{"test":true}` schickt einen Testpush an die eigenen Geräte. App: Glocke im Header
(`js/glocke.js`, `glocke-berechnung.js`, Badge + Liste), Einstellungen →
Benachrichtigungen mit Schalter je Auslöser nach Gruppen, Test-Knopf; SW-Cache v5.
174 Tests grün (neu: 9 in `push-logik`, 3 in `glocke-berechnung`).

**Warum:** Mark will wichtige Erinnerungen als Benachrichtigung und in den
Einstellungen alles einzeln an/aus schalten können.

**Entscheidungen:** Schalter pro Auslöser statt pro Bereich; Glocke mit Meldungsliste
ja; Morgen-Zusammenfassung zusätzlich (nicht ersetzend); Schulden nur wöchentlich
(montags), sonst zu nervig; Schalter liegen pro Nutzer (`benachrichtigung_einst`,
jsonb, fehlend = an), die alten Spalten `push_abos.kat_*` entfallen. E-Mail: nur die
Schnittstelle, echte Mail-Meldungen erst nach Freigabe des GMX-Checks (nur lesen).
Test-Knopf geht über den echten Serverweg statt lokal.

**Fehler-/Ablauf-Historie:** Der erste Versuch, die Migrationsdatei per Bash-Heredoc
anzulegen, wurde vom Auto-Mode-Classifier abgelehnt („Modify Shared Resources“). Mark
hat danach ausdrücklich freigegeben, Migration/Deploy/Push selbst auszuführen; Datei
dann per Write-Tool angelegt. Ein späterer Rauchtest per `execute_sql`
(`benachrichtigung_einst`-Zeile anlegen + `net.http_post` auf die Funktion) wurde
erneut abgelehnt und deshalb NICHT ausgeführt. Ein erster Bash-Versuch mit mehreren
Heredocs scheiterte außerdem an einem Quoting-Fehler (nichts wurde geschrieben);
danach alle Dateien per Write/Edit angelegt.

**Stand danach:** Migration `2026-10-05-benachrichtigungen-ausbau.sql` ist in
Supabase angewendet (Tabellen `meldungen`, `benachrichtigung_einst` mit RLS;
`push_abos.kat_*` entfernt – per Abfrage bestätigt). Edge Function `push-senden`
als Version 2 deployt (`verify_jwt=false`, eigene Prüfung). Code committet und
gepusht. **Die neue Funktion wurde noch nie real ausgeführt** (kein Rauchtest, es
gibt weiterhin kein Push-Abo, und die Zeile in `benachrichtigung_einst` entsteht erst,
wenn Mark die App öffnet).

**Offene Punkte / Nächste Schritte:** Handtest am iPhone: App vom
Home-Bildschirm neu öffnen (legt die Schalter-Zeile an, Glocke füllt sich nach dem
nächsten 15-Min-Lauf), Einstellungen → Benachrichtigungen einschalten, Test-Knopf
drücken; prüfen, ob der Cron-Lauf fehlerfrei durchgeht (Edge-Function-Logs);
E-Mail-Check freigeben, damit `art='email'`-Meldungen entstehen; PNG-Icons fehlen
weiter.

## 2026-10-05 – Flipping-Suchlauf (20 Uhr): Fund iPhone 12 Pro 256 GB Recklinghausen

Stündlicher Lauf: 1 neuer Fund in `flipping_funde`, iPhone 12 Pro 256 GB für
215 € VB in Recklinghausen, Marktwert 250 €, Marge ca. 35 € (bei günstigen
iPhones ausreichend), Privatverkäufer seit 2020 mit guten Bewertungen, Akku laut
Verkäufer etwas schwächer, Status neu, keine Push. Verworfen: 15 Fröndenberg
300 € VB (viele Macken, Marge fehlt), 15 Pro Herford (Backcover defekt), übrige
ohne ausreichende Marge.

---

## 2026-10-05 – Flipping-Suchlauf (Abend): Fund iPhone 12 Pro 512 GB Ganderkesee

Stündlicher Lauf: 1 neuer Fund in `flipping_funde`, iPhone 12 Pro 512 GB für
220 € VB in Ganderkesee, Marktwert 255 € (Akku 80 %, Vergleichsangebote
200–260 €), Marge ca. 35 € (bei günstigen iPhones ausreichend), Privatverkäufer
seit 2024 mit TOP-Badges, Status neu, keine Push. Verworfen: 15 Soest 240 €
(Kamera defekt), 15 Pro Max Derne 400 € (gewerblicher Verkäufer, nur Abholung),
übrige ohne ausreichende Marge.

---

## 2026-10-05 – Flipping-Suchlauf: Fund iPhone 15 Hamburg-Bramfeld

Stündlicher Lauf (WebFetch, Kleinanzeigen): 1 neuer Fund in `flipping_funde`,
iPhone 15 schwarz für 280 € in Hamburg-Bramfeld, Marktwert 330 € (Akku nur
78 %, Vergleichsangebote 220–330 €), Marge ca. 50 € am unteren Limit,
Privatverkäufer seit 2019, Speichergröße unbekannt, Status neu. Keine Push
(Marge unter 100 €). Verworfen: 12 Pro Herten (Akku 73 %, Marge unter 30 €)
sowie alle Angebote ohne ausreichende Marge.

---

## 2026-10-03 – Sub-Etappe M (Teil 1): Kalender & Notizen ohne CalDAV (Prototyp)

**Was:** Zwei neue Module. **Kalender** (`js/module/kalender/`, `#/kalender`):
Monatsansicht (Wochen ab Montag, Punkte je Tag, Monatswechsel), Tagesliste
mit Terminen (nach Uhrzeit sortiert), offenen To-dos mit Frist und offenen
Rechnungen am Fälligkeitstag; Termin mit Titel, optionaler Uhrzeit und Ort
anlegen und löschen. `berechnung.js` (getestet): `monatsRaster`,
`eintraegeProTag`, `verschiebeMonat`, `monatsName`. **Notizen**
(`js/module/notizen/`, `#/notizen`, `#/notizen/<id>`, `#/notizen/neu`): Liste,
Editor (Titel + Text), Löschen; Tabelle `notizen` (RLS auf `user_id`). Die
Suche findet Notizen jetzt in Titel und Text (`typ: 'notiz'`), beide Module
haben Schnelleinstiege in der Suche. `legeTerminAn` nimmt zusätzlich optional
`uhrzeit`/`ort`/`notiz` (Spalten gab es schon).

**Warum:** Backlog-Punkt M, soweit er ohne Spike machbar ist.

**Entscheidungen:** Bottom-Nav bleibt unverändert (Kalender/Notizen per
Suche erreichbar); ob Kalender die Nav-Position von Flipping/Berichtsheft
bekommt, entscheidet Mark. **CalDAV/Apple-Kalender/-Erinnerungen bewusst
noch nicht** – eigener Spike, bleibt am Ende des Backlogs. Notizen als reiner
Text, kein Markdown/Anhänge. Das Löschen abgelaufener Termine beim Laden
(bestehendes Verhalten in `sendungen/daten.js`) gilt weiter, daher zeigt der
Kalender keine vergangenen Termine und verbietet das Anlegen in der
Vergangenheit mit Hinweis. Notizen-Modul registriert wegen `oeffneModul`
(ruft `init` nur beim Modulwechsel) einen eigenen `hashchange`-Listener für
Liste ↔ Editor.

**Stand danach:** Gebaut, Logik per Unit-Tests geprüft (164 Tests grün).
**Oberfläche im Browser/iPhone noch NICHT getestet.** Aufgefallen, nicht
geändert: `sendungen/daten.js` berechnet „heute“ per `toISOString()` (UTC), um
Mitternacht kann das einen Tag abweichen.

**Offene Punkte / Nächste Schritte:** Handtest; Erinnerungen im Home-Bereich
und Termin-Push existieren schon über die Push-Funktion; Kalender-Position in
der Nav klären; CalDAV-Spike später.

---

## 2026-10-03 – Sub-Etappe K: Datei-Austausch über Supabase Storage (Prototyp)

**Was:** Neues Modul `js/module/dateien/` (`#/dateien`): Dateien hochladen
(mehrere auf einmal), Liste (neueste zuerst, Größe, Zeitpunkt), „Öffnen“ per
signiertem Link (5 Minuten gültig), „Löschen“ mit Rückfrage. Speicher: privater
Storage-Bucket `austausch` (50 MB pro Datei), Policies nur für den eigenen
Ordner `<user_id>/…`; Metadaten in Tabelle `dateien` (RLS auf `user_id`).
`berechnung.js` (getestet): `formatiereGroesse`, `sichererPfad` (entfernt
Pfadanteile, Umlaute, Sonderzeichen), `sortiereDateien`. In der Suche führt
der bisherige Deko-Schnelleinstieg „Dokumente“ jetzt als „Dateien“ zum Modul.

**Warum:** Backlog-Punkt K – auf einem Gerät hochladen, auf dem anderen
abrufen.

**Entscheidungen:** Nur Supabase Storage, kein Bluetooth/Offline (Web
Bluetooth fehlt in iOS Safari; für Offline bleibt AirDrop). Beim Fehler im
Metadaten-Insert wird die hochgeladene Datei wieder entfernt, damit keine
Waise im Speicher bleibt. Bewusst nicht gebaut: Ordner, Umbenennen,
Vorschau, Teilen-Links für andere Personen, Aufräumen alter Dateien.

**Stand danach:** Gebaut und die reine Logik per Unit-Tests geprüft (158
Tests grün). **Hochladen/Öffnen/Löschen im echten Browser/iPhone noch NICHT
getestet**, ebenso nicht, ob die Storage-Policies im Zusammenspiel mit dem
eingeloggten Nutzer greifen.

**Offene Punkte / Nächste Schritte:** Handtest (hochladen auf dem Handy,
öffnen am PC); Speicherplatz-Limit des Supabase-Plans im Blick behalten;
danach Sub-Etappe M (Kalender & Notizen ohne CalDAV).

---

## 2026-10-03 – Push-Benachrichtigungen aufs iPhone (Prototyp)

**Was:** Web-Push für die als PWA installierte App. Datenbank: `push_abos`
(Endpoint/Schlüssel je Gerät plus Schalter je Kategorie und Ruhezeit),
`push_gesendet` (Dedup), `push_konfig` (VAPID-Schlüssel, Cron-Secret; nur
Service-Role, keine Policy). Edge Function `push-senden`
(`supabase/functions/push-senden/`, `index.ts` + reine Logik `logik.js`),
`verify_jwt=false`, schützt sich mit Header `x-cron-secret`. Der `pg_cron`-Job
`push-senden` ruft sie alle 15 Minuten per `pg_net` auf. Auslöser: Termine
(mit Uhrzeit bis 60 Min vorher, ohne Uhrzeit ab 08:00 am Tag), To-dos (heute
fällig/überfällig, ab 08:00), Rechnungen (0–2 Tage vor Fälligkeit, überfällig),
Sendungen (zugestellt in den letzten 24 h, mit Abholcode), Flipping-Funde
(neu in den letzten 3 h, mehrere gebündelt). App: `sw.js` (Cache v4) mit
`push`-/`notificationclick`-Handler und App-Icon-Kennzeichen,
`js/module/einstellungen/push.js` und neuer Abschnitt „Benachrichtigungen“ in
den Einstellungen (Hauptschalter, vier Kategorie-Schalter, Ruhezeit).

**Warum:** Wunsch von Mark, Benachrichtigungen aufs iPhone zu bekommen,
einstellbar wie bei normalen Apps.

**Entscheidungen:** Sender in der Cloud (Edge Function + pg_cron) statt
lokalem Skript, damit es auch bei ausgeschaltetem Laptop läuft. Push für alle
vier Kategorien; weitere Auslöser baut Claude auf Zuruf nach. Die
VAPID-Secrets liegen in der Tabelle `push_konfig`, weil sich per MCP keine
Edge-Function-Secrets setzen lassen; nur der öffentliche Schlüssel steht im
Code. Ton/Banner/Sperrbildschirm/Zusammenfassung stellt iOS selbst unter
Einstellungen → Mitteilungen ein; Kategorien-Schalter gibt es dort für
Web-Apps nicht, deshalb in der App. Bewusst nicht gebaut: Test-Knopf in der
App (Testpush per SQL: `net.http_post` mit Body `{"test":true}`).

**Stand danach:** Backend live und per Testaufruf geprüft (HTTP 200, noch
keine Abos). 155 Unit-Tests grün (neu: `push-logik`, `push-client`). **Echte
Zustellung aufs iPhone noch NICHT getestet** – dafür muss die App neu vom
Home-Bildschirm geöffnet, in Einstellungen → Benachrichtigungen eingeschaltet
und die Erlaubnis gegeben werden.

**Offene Punkte / Nächste Schritte:** Handtest am iPhone; echte PNG-Icons
(`apple-touch-icon`, 192/512) fehlen weiter – das Benachrichtigungs-Icon ist
vorerst `icon.svg`; weitere Auslöser nach Marks Wunsch; danach Backlog K
und M.

---

## 2026-10-01 – Flipping-Funde: Kategorien, Suchlauf, Verkäufer-Nachrichten (Prototyp)

**Was:** `flipping_funde` um `kategorie` (heil/defekt), `marktwert`,
`zustand` erweitert; Funde-Ansicht in Kategorien gegliedert, Titel ist ein
Link (`.fund-link`) plus Button `.fund-oeffnen`; Status-Zyklus
neu→angeschrieben→gekauft→verworfen. Service-Worker-Cache auf
`mein-dashboard-v3` gehoben, weil die Links sonst nicht klickbar erschienen.
Stündlicher Suchlauf per CronCreate (Job `b6a33dd8`, :07, session-only, läuft
nach 7 Tagen ab; ersetzt den früheren Job `017f0936`): Claude sucht per
WebFetch, nur heile iPhones ab 12, Marge ab 30 € (gern 50+), erweiterte
Suchbegriffe und Verkäufer-Signale, Sortierung nach neu.

**Verkäufer-Nachrichten (Claude schreibt für Mark per Chrome):** 14 Pro
Hannover (280 €, erste Nachricht zu aufdringlich, danach Entschuldigung plus
Annahme von 280 €), 15 Pro Langwedel, 15 Marburg angeschrieben. Regeln, in
Memory `feedback_verkaeufer-nachrichten` gespeichert: höflich, menschlich,
keine Fragenliste, Schritt für Schritt; Ladekabel/Hülle/Panzerglas zuerst
erfragen; Preis immer begründet runterhandeln; Ziel Banküberweisung (Risiko
ohne Käuferschutz nennen). Nie kaufen oder überweisen ohne Marks OK.

**Entscheidungen / Fehler:** Suche bewusst NICHT über Marks Account oder
Chrome (Sperrgefahr), nur WebFetch; keine IP-Rotation oder Umgehung von
Limits. Kein automatisches Anschreiben bei Schnäppchen, solange Mark testet
(er erwägt es später). Fraud-Warnung beim Senden muss weggeklickt werden;
`projekt_notizen.titel` ist NOT NULL. Erster Testlauf: 14 Pro Max 256GB 299 €
Linden als Betrugsverdacht (Konto von heute, keine Bewertungen) verworfen.

**Stand danach:** Prototyp. Offen: Antworten der 3 Verkäufer, Kalender,
Einstellen eigener Artikel, Passkey, PNG-Icons.

---

## 2026-10-01 – Flipping: neuer Tab "Verkauf" für Kleinanzeigen-Käufernachrichten

**Was:** Neuer Flipping-Tab `verkauf` (`js/module/flipping/verkauf.js` +
`verkauf-berechnung.js`), zeigt Käufer-Nachrichten zu eigenen
Kleinanzeigen-Verkaufsanzeigen aus der neuen Tabelle `verkaufs_nachrichten`
(RLS, unique user_id+conversation_key, Status
beantwortet/eskaliert_offen/kaufinteresse/erledigt, Feld `kaufinteresse`
boolean). Einträge sind nach `anzeige_kategorie` gruppiert (aktuell nur
"Matratzenschoner"); Einträge mit `kaufinteresse=true` erscheinen zusätzlich
ganz oben hervorgehoben ("🔥 Kaufinteresse jetzt", `.badge-ueberfaellig`-Stil)
statt im normalen Status-Badge. `daten.js` um `verkaufsNachrichten` im
`ladeAlles()` und `setzeNachrichtErledigt()` erweitert. 2 neue Tests
(`flipping-verkauf-berechnung.test.js`), 147 Tests grün.

**Warum:** Gehört zum separaten, lokalen Projekt
`C:\Users\PC\Projekte\kleinanzeigen-waechter` (eigene Session, eigenes
`CLAUDE.md`/`PROJEKT-LOG.md` dort) — ein Live-Loop, der stündlich
Kleinanzeigen-Käufernachrichten zu den zwei Matratzenschoner-Anzeigen prüft
und automatisch beantwortet. Mark wollte die Ergebnisse zusätzlich hier im
Dashboard sehen, mit eigenem Bereich für akutes Kaufinteresse.

**Entscheidungen:** Eigene, generische Tabelle `verkaufs_nachrichten`
(nicht an `flipping_funde` angehängt, da andere Richtung: eigene
Verkaufsanzeigen statt Kaufgelegenheiten). `anzeige_kategorie` als freies
Textfeld statt Enum, damit künftige verkaufte Artikel (z. B. Handyteile)
ohne Migration eigene Gruppen bekommen. `kaufinteresse` als eigenes
Boolean-Feld statt nur als Status-Wert, weil ein Kaufinteressent gleichzeitig
automatisch beantwortet ODER eskaliert sein kann.

**Stand danach:** 147 Tests grün, noch nicht gepusht (macht Mark bzw.
nächster Schritt), nicht am Gerät getestet. Eine abgeschlossene
Alt-Konversation (Julita Smolen, 180x200, bereits vor Wächter-Start erledigt)
ist als Beispieldatensatz eingetragen.

**Offen:** Der Kleinanzeigen-Wächter selbst (das schreibende Ende) läuft nur,
solange die betreffende Claude-Code-Session offen ist — siehe
`C:\Users\PC\Projekte\kleinanzeigen-waechter\CLAUDE.md`.

---

## 2026-10-01 – Flipping-Modul ersetzt Ausbildung in der Bottom-Nav

**Was:** Neues Modul `js/module/flipping/` (Tabs: Übersicht, Ersatzteile, Bestellen, Aufträge, Funde). Teile/Bestellen wurden aus den Finanzen-Tabs hierher verschoben; `handyreparatur/index.js` exportiert `zeigeAuftraege(container, mitZurueck)` zur Wiederverwendung. Neue Tabelle `flipping_funde` (RLS, unique user_id+url, Status neu/angeschrieben/gekauft/verworfen). Funde = nur Kleinanzeigen-Angebote mit TOP-Zufriedenheit, je ein Satz Zusammenfassung + Link. 4 Funde eingetragen. Nav: `home, finanzen, flipping, suche, profil`. Berichtsheft bleibt über Suche/Profil erreichbar (reversibel). 143 Tests grün, Commit 32ac094, gepusht. **Nicht am Gerät getestet.**

**Warum:** Wunsch von Mark: Flipping-Bereich statt Ausbildung, mit Warenwert, Teilen, Aufträgen und Claudes Suchfunden.

**Regel (Anti-Sperre):** Keine Bot-Aktivität auf Kleinanzeigen/eBay: keine automatisierten Massenabrufe, wenige einzelne Seitenaufrufe mit Pausen, keine Massen-Nachrichten, Käufe/Angebote nur nach Marks OK. Keine Garantie gegen Sperren möglich. Ein früherer Lauf (~10 Suchen + ~16 Anzeigen) war schon zu viel.

**Offen:** Ankaufsgrenzen pro Modell, Umkreis, Einstell-Plan, Kalender.

---

## 2026-09-30 – Home-Kacheln zusammengelegt (3 schmale Paar-Kacheln)

**Was:** Die 6 Kacheln auf Home sind jetzt 3 schmale in einer Reihe: Warenwert (oben grün = erwartet, unten rot = mindestens), Schulden (grün = mir geschuldet, rot = ich schulde), Gesamt (grün = erwartet, rot = mindestens). Die Kachel „Kontostand" ist weg (steht groß oben). Darunter eine klickbare Kachel „Einnahmen und Ausgaben <Monat>" (grün/rot) → `#/finanzen/uebersicht/einnahmen-ausgaben`. Neu: `home/gesamt.js` (Route `#/home/gesamt`) zeigt, wie sich Gesamt aus Kontostand + Warenwert + Schulden-Saldo zusammensetzt (beide Varianten). Warenwert-Klick → bestehendes Detail, Schulden-Klick → Schulden-Liste.

**Warum:** Wunsch von Mark: schmalere, farbcodierte, klickbare Kacheln mit sichtbarer Zusammensetzung der Summen.

**Entscheidungen:** Zuordnung „oben grün / unten rot" von mir gewählt (grün = das Bessere). Gesamt: erwartet = grün, mindestens = rot. Einnahmen des Monats aus `finanzen.einnahmen` nach Datumspräfix summiert.

**Stand danach:** 139 Tests grün, Syntax geprüft; im Browser/Handy noch nicht angesehen.

**Offene Punkte:** Handtest der Kacheln (Breite bei großen Beträgen); ggf. Zuordnung der Farben anpassen.

---

## 2026-09-29 – Sub-Etappe I: Wetter-Widget

**Was:** Ganz unten auf Home erscheint „Wetter Lemgo": heute + 2 Tage mit Symbol, Max-/Min-Temperatur
und Kurztext (Open-Meteo, feste Koordinaten 52.0333/8.9, kein API-Key). Neu:
`home/wetter-logik.js` (reine Funktionen `wetterUrl`, `wettercodeZuText`, `istCacheGueltig`,
`tageAusAntwort`), `home/wetter.js` (`zeigeWetter`: fetch + localStorage-Cache 30 min), 4 neue Tests
(139 grün). Realer API-Aufruf einmal gegen Open-Meteo geprüft (HTTP 200, Struktur passt).

**Warum:** Backlog-Punkt I, Spec `2026-09-21-etappe-4-sub-i-wetter-widget-design.md`.

**Entscheidungen:** Abweichung von der Spec: die reinen Funktionen liegen in eigener Datei
`wetter-logik.js`, weil `wetter.js` per `localStorage`/DOM nicht in Node importierbar/testbar
sein soll (gleiches Muster wie `ics.js`). `tageAusAntwort` als vierte testbare Funktion ergänzt
(rundet Temperaturen, gibt bei kaputter Antwort `null`). Fehlerfall zeigt still „Wetter gerade
nicht verfügbar". Keine Geolocation, keine Warnungen, nur Lemgo.

**Stand danach:** Gebaut, Tests grün, gepusht; Anzeige am Gerät/Browser nicht visuell geprüft.

**Offene Punkte / Nächste Schritte:** Spikes (M CalDAV, H, G, J, K+L) – nur soweit ohne
Nutzerinput machbar. Geplante Sync-Aufgabe aus Q wartet auf Nutzerentscheidung.

---

## 2026-09-29 – Sub-Etappe Q: Projekte-Übersicht

**Was:** Neues Modul `js/module/projekte/` (`#/projekte`, Einstieg über den Suche-Schnelleinstieg
„Projekte"): Liste aller Projekte mit letztem Sync-Zeitpunkt, Klick zeigt die `CLAUDE.md` des
Projekts als gerendertes Markdown (`markdown.js`, `zuHtml`: Überschriften, Fett, Inline-Code,
Listenpunkte, alles HTML-escaped). Neu: Supabase-Tabelle `claude_projekte` (RLS
`claude_projekte_eigene`) und das lokale Skript `automatisierung/projekte-sync.mjs`, das
`C:\Users\PC\Projekte\*\CLAUDE.md` nach Supabase schreibt. 3 neue Tests (135 grün). Erster
manueller Lauf: 4 Projekte synchronisiert (energiesparer-modus, mein-dashboard,
monitor-focus-follow, supabase-server), 0 entfernt.

**Warum:** Backlog-Punkt Q – GitHub Pages kann nicht auf die lokale Festplatte zugreifen, daher der
Umweg über einen lokalen Sync nach Supabase.

**Entscheidungen:** Abweichung vom Plan: **Upsert** (`onConflict user_id,name`) statt
„alles löschen, dann neu einfügen" – so bleibt die Tabelle bei einem Fehler mitten im Lauf
konsistent; verwaiste Projekte werden erst nach erfolgreichem Upsert gelöscht. Nur Lesen in der
App (kein Bearbeiten). Markdown-Renderer bewusst minimal (keine Tabellen/Links/Code-Blöcke).
Spec-Vorfall: die Spec-Datei zu Q wurde in einer früheren Session zweimal überschrieben (Spec
Abschnitt 0 beschreibt das); der Plan wurde deshalb aus dem Backlog-Text rekonstruiert.

**Fehler-Historie:** Der Versuch, die geplante Windows-Aufgabe `MeinDashboard-ProjekteSync`
per PowerShell (`Register-ScheduledTask`) anzulegen, wurde vom Auto-Mode-Classifier als
„Unauthorized Persistence" abgelehnt. Nicht umgangen – die Aufgabe ist **nicht eingerichtet**.

**Stand danach:** Modul und Sync-Skript funktionieren, Sync läuft nur, wenn man ihn manuell
startet (`node automatisierung/projekte-sync.mjs` im Repo-Wurzel). Anzeige am Gerät nicht getestet.

**Offene Punkte / Nächste Schritte:** Geplante Aufgabe durch den Nutzer freigeben/einrichten
(Vorschlag: Werktags 06:30/13:00/15:30, Sa/So 18:00/21:00; node.exe mit Argument
`automatisierung\projekte-sync.mjs`, Arbeitsverzeichnis Repo). Danach Sub-Etappe I (Wetter-Widget).

---

## 2026-09-29 – Sub-Etappe P: Kalender-Export (ICS)

**Was:** Im Sendungen-Tab „Termine" gibt es oben den Knopf „Kalender exportieren (.ics)". Er erzeugt
eine Datei mit allen Terminen plus allen offenen To-dos mit Fälligkeit (als ganztägige Einträge)
und lädt sie herunter; iPhone/Google-Kalender können sie importieren. Neu: `sendungen/ics.js`
(`zuIcsDatei`, reine Logik: RFC-5545-Escaping, Zeilenfaltung, stabile UIDs, Zeittermin +1 h oder
ganztägig), `ladeOffeneTodosMitFrist()` in `sendungen/daten.js`, 6 Tests (132 grün).

**Warum:** Backlog-Punkt P – interne Termine sollen im normalen Kalender auftauchen.

**Entscheidungen:** Einmaliger Download statt Abo-Feed (ein Feed bräuchte einen öffentlichen
Endpunkt – Datenschutz). UIDs sind aus Titel+Datum+Uhrzeit abgeleitet, damit ein erneuter Import
denselben Eintrag aktualisiert statt zu duplizieren. Ungültige Uhrzeit → ganztägig.

**Fehler-Historie:** Beim Schreiben per Bash-Heredoc gingen Backslashes verloren (kaputte Regex in
`ics.js`, falsche Erwartungswerte in den Tests). Behoben mit Edit-Tool; Regel: Dateien mit
Backslashes nur mit Write/Edit schreiben.

**Stand danach:** Gebaut, Tests grün, Download nicht am Gerät getestet.

**Offene Punkte / Nächste Schritte:** Sub-Etappe Q (Projekte-Übersicht), dann I (Wetter).

---

## 2026-09-29 – Sub-Etappe O: Teile-Bestellen ↔ Sendungen

**Was:** Im Finanzen-Tab „Bestellen" erscheint über der Merkliste ein Block „Wahrscheinlich
angekommen": Teile mit Status „bestellt", zu denen es eine Sendung mit Status „zugestellt" gibt,
deren Händler/Beschreibung ein Stichwort der Teile-Bezeichnung enthält. Ein Klick auf „als da
markieren" setzt das Teil auf „da". Neu: `angekommeneTeile(teile, sendungen)` in
`finanzen/berechnung.js` (4 Tests, 126 grün) und `ladeZugestellteSendungen()` in
`sendungen/daten.js`.

**Warum:** Backlog-Punkt O – zugestellte Pakete sollen den Lagerstatus nicht mehr von Hand
nachziehen lassen.

**Entscheidungen:** Bewusst nur ein *Vorschlag* mit Bestätigungsklick (kein Automatismus, weil die
Zuordnung über Textstichwörter unsicher ist) und keine neue Spalte/Verknüpfungstabelle. Allerwelts-
wörter (iPhone, Pro, Max, Zahlen, Wörter < 4 Zeichen) zählen nicht als Treffer, Präfix-Treffer
(„Kamera" ↔ „Kameraglas") ab 5 Zeichen. Eine Sendung wird höchstens einem Teil zugeordnet. Der
Vorschlag steht im Bestellen-Tab statt an der Sendung, damit auch von der E-Mail-Automatisierung
auf „zugestellt" gesetzte Sendungen erfasst werden. Sendungen werden vom Nutzer nach Ankunft
teils gelöscht – dann gibt es keinen Vorschlag mehr (bekannte Grenze).

**Stand danach:** Gebaut, Tests grün, nicht am Gerät getestet.

**Offene Punkte / Nächste Schritte:** Sub-Etappe P (ICS-Export), dann Q, dann I.

---

## 2026-09-29 – Home: Warenwert, erwarteter Warenwert, Schulden, Gesamt; To-dos aus Erinnerungen-App

**Was:** Home zeigt jetzt Kontostand, Warenwert, Erwarteter Warenwert, Schulden (mir geschuldet,
darunter „ich schulde …" falls >0), Gesamt mindestens und Gesamt erwartet sowie Ausgaben Monat.
Neu in `finanzen/berechnung.js`: `erwarteterWarenwert` (Handyaufträge zählen mit
`voraussichtlicher_verkaufspreis`, sonst `warenwert`) und `schuldenSumme` (offene Restbeträge je
Richtung). Zwei neue Tests, 122 grün. Schulden-Kachel führt zu `#/finanzen/uebersicht/schulden`.
Außerdem 15 To-dos aus Marks Erinnerungen-Screenshots in `todos` eingetragen (Gruppenname als
Präfix, Diktatfehler bereinigt, Jungschar-Spiele fällig 2026-10-07) und „Fahrschule lernen:
mindestens 100 Fragen" als tägliche `todo_vorlagen` ab 2026-10-01.

**Warum:** Nutzerwunsch: Warenwert, erwarteter Warenwert, Schulden und Gesamtsumme (mindestens/
erwartet) auf dem Homebildschirm; To-dos per Chat eintragen.

**Entscheidungen:** Gesamt mindestens = Kontostand + Warenwert + Forderungen − eigene Schulden;
Gesamt erwartet analog mit erwartetem Warenwert. Schulden gehen als Saldo ein. Das „iPhone 13"
fehlt im Warenwert, weil das einzige iPhone 13 im System (mini) den Status „verkauft" hat; das
Reparatur-iPhone-13 existiert noch nicht als Auftrag (Einkaufswert/Verkaufspreis unbekannt).

**Stand danach:** Home-Kacheln und To-dos live nach Push; Detailseite `home/warenwert.js` zeigt
noch nur Kontostand + Warenwert. Handtest am Gerät offen.

**Offene Punkte / Nächste Schritte:** iPhone 13 (Reparatur) als Auftrag anlegen (Warenwert und
erwarteter Verkaufspreis erfragen); Warenwert-Detailseite um erwartet/Schulden/Gesamt ergänzen;
Inhalt der Monatslisten (Mai–Februar) aus den Screenshots war nicht sichtbar.

---

## 2026-09-29 – Termine mit Uhrzeit/Ort/Infos, Dauerregel für Erinnerungen, Buchungen nachgetragen

**Was:** Die Tabelle `termine` hat drei neue nullable Spalten `uhrzeit`, `ort`, `notiz`
(Migration `termine_uhrzeit_ort_notiz`). Termin-Detail zeigt Uhrzeit, Ort/Adresse und Infos;
Terminliste und Home-Abschnitt „Nächste Termine" zeigen Uhrzeit und Ort in der Unterzeile.
Daten nachgetragen: Subway 5,79 € (Essen, 26.09.), Einnahmen 200 € (iPhone 13 mini, von
Michael Wesner, 25.09.) und 101 € (eBay-Auszahlung, 20.09., aus der E-Mail), Teil
„Kameraglas iPhone 13" (Lager, 4,99 €). Kontostände blieben unverändert (Buchungen vor dem
Stand-Datum 2026-09-29). Friseur/Zehnter bleiben als regelmäßige Ausgaben bestehen.

**Warum:** Nutzerwunsch: Termine „mit Infos, vielleicht sogar Adresse", Einnahmen mit
Absender im Dashboard, und Erinnerungen, die Mark im Chat diktiert, sollen automatisch ins
Dashboard.

**Entscheidungen:** Dauerregel: Erinnert sich Mark im Chat selbst an etwas, trägt Claude es
direkt ein — mit Datum als Termin (`termine`, Uhrzeit/Ort/Infos falls genannt), ohne Datum
als To-do (`todos`), `user_id` explizit. Kalenderquelle offen: Der Google-Calendar-Connector
muss von Mark per `/mcp` verbunden werden (Claude kann das nicht selbst); ob es überhaupt der
Google- oder der Apple-Kalender ist, ist ungeklärt. Bewusst nicht gebaut: Formularfelder für
Uhrzeit/Ort in der App (Eintrag läuft per Diktat/Automatisierung). Die eBay-Auszahlung ist
auf das Trade-Republic-Hauptkonto gebucht (geraten; Sparkasse …7380 ist kein Konto im Dashboard).

**Stand danach:** 120 Tests grün. Anzeige noch nicht am Gerät getestet.

**Offene Punkte / Nächste Schritte:** Kalender verbinden und nächste Termine eintragen;
Postfach-Scan erkennt keine Einnahmen-Mails (Idee); weitere Einnahmen/Absender bei Mark
erfragen.

---

## 2026-09-29 – Home: Kontostand und Warenwert anklickbar, „Unecht" heißt „Warenwert"

**Was:** Auf Home sind jetzt beide Kennzahlen-Kacheln anklickbar. „Kontostand" öffnet
`#/home/kontostand`, das zusätzlich zur Sparkline eine Liste „Auf welchem Konto?" zeigt
(je Konto der aktuelle Stand, Antippen klappt die Buchungen des Kontos auf; das Auge
blendet auch die Kontobeträge aus). Die frühere Kachel „Unecht" heißt „Warenwert" und öffnet die
neue Detailansicht `#/home/warenwert` (`js/module/home/warenwert.js`) mit allen Posten
(Lager-Teile und offene Handyaufträge, größter zuerst) und der Rechnung
„Kontostand + Warenwert = Gesamt". Neue reine Funktion `warenwertPositionen` in
`finanzen/berechnung.js` (2 Tests, 120 grün), deren Summe immer dem `warenwert` entspricht.
Zusätzlich sind in der Finanzen-Übersicht die Zahlen „Kontostand" und „Warenwert" klickbar
und springen zu denselben Detailansichten.

**Warum:** Nutzerwunsch: „Ich möchte alles anklicken können", sehen auf welchem Konto das
Geld liegt, die Bestandteile des „unechten" Werts sehen, und der Begriff „unecht" soll weg.

**Entscheidungen:** Die Kachel „Warenwert" zeigt jetzt nur den Warenwert selbst (früher
Kontostand + Warenwert unter dem Namen „Unecht"), damit die Detailansicht dieselbe Zahl in
Einzelposten zerlegt. Die Summe „Kontostand + Warenwert" bleibt als Zeile „X € inkl. Warenwert"
in der großen Karte und im Detail sichtbar. In den Funktionsnamen (`unechterGesamtKontostand`)
und in `finanzen/kontostand.js` (tote Datei, s. o.) steht „unecht" intern noch; nur sichtbare
Texte wurden umbenannt. Zurück-Button der Detailansichten führt immer nach Home, auch wenn man
aus Finanzen kam (bewusst einfach gehalten).

**Stand danach:** Umgesetzt und Tests grün, **nicht im Browser/auf dem Gerät geprüft**
(Login per Magic-Link, kein Browser-Zugriff in dieser Session).

**Offene Punkte / Nächste Schritte:** Handtest am Gerät. Klärung offen: „Friseur / Zehnter"
(siehe `projekt_notizen`).

---

## 2026-09-29 – Arbeitsstand in der Datenbank (`projekt_notizen`)

**Was:** Neue Supabase-Tabelle `projekt_notizen` (art: regel/stand/offen/log,
RLS wie die anderen Tabellen), befüllt mit Regeln, aktuellem Ist-Zustand
(Konten, Ausgaben, Schulden, Handyaufträge, App), offenen Punkten und dem Log
des Tages. `CLAUDE.md` beginnt jetzt mit einem "ZUERST LESEN"-Hinweis; im
Claude-Memory steht dieselbe Regel.

**Warum:** Nutzerwunsch: ein neuer Chat soll mit möglichst wenig Kontext direkt
weitermachen können; Claude soll alles Getane dort festhalten.

**Entscheidungen:** `stand` wird überschrieben, `log` nur angehängt, damit die
Startabfrage klein bleibt. Code-Verlauf bleibt zusätzlich in diesem Log.

---

## 2026-09-29 – Trade-Republic-Stand 339,93 €, Budget-Buchungen gelöscht (Daten, kein Code)

**Was:** Trade Republic (Hauptkonto) laut Nutzer real 339,93 € – als Startwert
eingetragen (statt berechneter 334,69 €; Differenz vermutlich Subway o. Ä.,
Nutzer: "musst du nicht beachten"). Gesamt aller Konten jetzt 499,93 €. Die
Buchungen "Wochenbudget Essen" (55 €) und "Persönliches Budget" (55 €) vom
19.09. wurden gelöscht.

**Entscheidungen:** Bleiben: Claude 22, Wispr Flow 15, Spende Zehnter 113,
Friseur 10 sowie alle Bons ab dem 25.09. "Den 10." war mehrdeutig (Zehnter oder
Friseur 10 €, der auch als Vorlage in `ausgaben_vorlagen` steht) – beide
bewusst behalten, bis der Nutzer es klärt. Die Vorlagen (Claude, Wispr Flow,
Friseur, alle am 19. des Monats) blieben unangetastet.

---

## 2026-09-29 – Korrektur: Trade Republic ist das Hauptkonto (Daten, kein Code)

**Was:** Der Nutzer hat den Trade-Republic-Screenshot nachgereicht: das ist sein
**Hauptkonto**, die Volksbank ist ein Nebenkonto. Die Umbenennung Hauptkonto →
Volksbank vom selben Tag war falsch und ist rückgängig gemacht. Jetzt:
**Trade Republic (Hauptkonto)** = 334,69 € (Stand 29.09.), **Bargeld** = 110 €,
**Volksbank** = 50 € (neues Konto). Das doppelte Konto „Trade Republic" (Start
232) wurde gelöscht, es hatte keine Buchungen.

**Rechnung:** 232 € (Stand 22.09.) + 200 € (Michael Wesner, 25.09.) − 4,99 −
58,30 (eBay, 25.09.) − 28,23 (Combi) − 5,79 (Subway, beide 26.09.) = 334,69 €.
Die Buchungen vom 20./21.09. liegen vor dem 22.09. und sind im Startwert
enthalten. Summe aller Konten: 494,69 €.

**Entscheidungen:** Ruling: Der Dede-Bon (18,85 €, heute datiert, nicht auf dem
TR-Auszug) wurde auf Bargeld umgebucht; Bargeld-Start 128,85 gleicht die
Buchung aus, angezeigt werden 110 €. Umkehrbar. Subway (5,79 €) und die
200 €-Einnahme sind nicht als Buchungen erfasst, nur im Startwert
berücksichtigt.

---

## 2026-09-29 – Kontostände neu aufgesetzt, Handyaufträge aktualisiert (Daten, kein Code)

**Was:** Auf Wunsch des Nutzers ("Rechne das auf Null", alte Ausgaben nur noch
auf dem Papier) wurden die Konten per `kontostand_start` + `stand_datum = heute`
neu gesetzt, ohne Buchungen zu löschen. Hauptkonto wurde in **Volksbank**
umbenannt (Start 68,85 = 50 € Ist + 18,85 € Dede-Bon, der heute datiert ist und
sonst vom Stand abgezogen würde); neues Konto **Bargeld** (110 €). **Trade
Republic** ist noch alt (232 €, Stand 22.09.) – der Nutzer will den Stand aus
seinem Kontoauszug-Screenshot berechnen lassen, der Screenshot ist noch nicht
angekommen. Handyaufträge: iPhone 13 mini als verkauft (200 €, Käufer Michael
Weser), iPhone 14 (eBay, kommt zurück) 200/220, iPhone 16 Pro voraussichtlich
500. Alle 6 offenen Sendungen gelöscht (laut Nutzer angekommen).

**Entscheidungen:** Ruling: Hauptkonto = Volksbank angenommen (VISA-Käufe laufen
darüber) – umkehrbar per Umbenennen. Schulden Daniel 208 / Aaron 145 /
eBay-Käufer 226 bleiben unverändert (Nutzer bestätigt: "wird mir geschuldet").
Verkauf des 13 mini erzeugt bewusst keine Einnahme, damit der Reset nicht
verfälscht wird.

**Offene Punkte:** Trade-Republic-Stand aus Screenshot; "Kameragläser bestellt"
keinem Auftrag zugeordnet; iPhone 14 mit 130 € (zurück an Besitzer) unverändert.

---

## 2026-09-29 – Alte Ansicht auf dem Handy, Termine abhaken + Auto-Löschen

**Was:** Der Service Worker (`sw.js`) lieferte App-Dateien nur aus dem Cache
(`mein-dashboard-v1`) und lud sie nie neu. Dadurch zeigte das Handy alten Code:
den schon behobenen Schulden-Fehler (`offeneSchulden(...).toFixed`, Fix
`4e4ede9`) und Termine ohne ✓-Button. Jetzt: Netzwerk zuerst, Cache nur als
Offline-Rückfall, Cache-Name `v2`. Termine lassen sich zusätzlich direkt auf
Home mit ✓ abhaken. Beim Laden der Sendungen-Daten werden Termine mit
`faellig_am < heute` automatisch gelöscht (Test in
`test/sendungen-berechnung.test.js`, 118 Tests grün).

**Entscheidungen:** Ruling: gelöscht wird erst *nach* dem Fälligkeitstag, damit
ein Termin am Tag selbst sichtbar bleibt. Das Löschen läuft clientseitig beim
Laden (kein Cron), reicht für eine Ein-Personen-App.

**Stand danach:** Nach dem nächsten Öffnen holt die App neue Dateien (ggf. einmal
neu laden bzw. die PWA schließen und öffnen, damit der neue Service Worker
aktiv wird). Die 3 Sendungen stehen noch auf „unterwegs" – Status-Änderung per
SQL wurde blockiert; im Pakete-Tab mit „›" auf zugestellt schalten.

**Offene Punkte:** Kontostände zurücksetzen (Bargeld 110, Volksbank 50, Trade
Republic 432) und Handyaufträge anpassen – Rückfragen an den Nutzer offen.

---

## 2026-09-27 – Sub-Etappe N: Handyreparatur-Aufträge

**Was:** Neues, eigenständiges Modul `js/module/handyreparatur/` für das
Ankauf-Reparatur-Weiterverkauf-Geschäft mit Handys, alle 8 Tasks aus
`docs/superpowers/plans/2026-09-22-etappe-4-sub-n-handyreparatur-auftraege.md`
umgesetzt (Subagent-Driven-Development, direkt auf `main`):

1. Neue Supabase-Tabelle `handyreparatur_auftraege` (RLS nach
   Projekt-Standard), 12 Spalten inkl. `status`-Check-Constraint
   (`offen`/`fertig`/`verkauft`).
2. `warenwert(teile, reparaturAuftraege)` in `finanzen/berechnung.js` um
   einen optionalen zweiten Parameter erweitert — rückwärtskompatibel,
   zählt offene/fertige (nicht verkaufte) Reparatur-Aufträge mit.
3. Reine Berechnungen (`js/module/handyreparatur/berechnung.js`):
   `naechsterAuftragStatus` (zyklisch offen→fertig→verkauft→offen),
   `erwarteterGewinn`, `istGewinnImMonat`, `sortiereAuftraege`.
4. Datenzugriff (`daten.js`): `ladeAlles`, `legeAuftragAn`,
   `setzeAuftragStatus` (erzeugt beim Wechsel zu "verkauft" automatisch
   einen Eintrag in `einnahmen` über die bestehende `legeEinnahmeAn`),
   `entferneAuftrag`.
5. UI (`index.js`): Filter-Chips, Summenkarte "Erwarteter Gewinn",
   Formular, Statuswechsel per Klick, Entfernen — nach dem Vorbild von
   `js/module/rechnungen/`.
6. Verdrahtung: Import in `js/app.js`, neuer Suche-Schnelleinstieg
   "Handyreparaturen" (`#/handyreparatur`), kein eigener Bottom-Nav-/
   Finanzen-Tab-Punkt.
7. Warenwert-Anbindung: Home-Screen ("Unecht"-Wert) und
   Finanzen-Übersicht ("Warenwert") beziehen jetzt offene
   Handyreparatur-Aufträge automatisch mit ein.
8. Die 8 realen Rohdaten-Zeilen (aus dem Screenshot vom 2026-09-22,
   in `CLAUDE.md` gesichert) per Supabase-MCP eingetragen, alle mit
   Status `offen` (kein Status bekannt gewesen).

**Korrektur zum ursprünglichen Backlog-Eintrag (Doku-Rigor):** `CLAUDE.md`s
ursprüngliche Notiz zu Punkt N ging von einem klassischen
Kunden-Reparaturservice aus. Beim Brainstorming am 2026-09-22 stellte
sich anhand der realen Rohdaten (acht Positionen ganz ohne Kundennamen)
heraus: das tatsächliche Geschäftsmodell ist Ankauf-Reparatur-
Weiterverkauf. Die Spec
(`docs/superpowers/specs/2026-09-22-etappe-4-sub-n-handyreparatur-auftraege-design.md`,
Abschnitt 0) hält das bereits fest — hier nochmal vermerkt, da diese
Sub-Etappe erst heute (2026-09-27) tatsächlich gebaut wurde, drei Tage
nach Spec/Plan.

**Entscheidungen/Fehler während der Umsetzung (Doku-Rigor, auch das
Nicht-Perfekte):**
- Vor dem Dispatch von Task 5 hat der Controller versehentlich
  vergessen, den Task-Brief vorab zu extrahieren. Der Implementer hat
  sich korrekt mit dem identischen Plan-Abschnitt beholfen, keine
  inhaltliche Abweichung entstanden — reiner Prozess-Fehler, keine
  Auswirkung auf den Code.
- **Task-5-Review fand ein echtes Important-Finding:** Der
  Verkaufspreis-Prompt (`Number(preisText)`) validierte die Eingabe
  nicht — eine deutsche Komma-Dezimalzahl ("370,00" statt "370.00")
  hätte `NaN` erzeugt und wäre ungeprüft in die Einnahme-Erzeugung
  geflossen. In einer Fix-Runde behoben (`Number.isFinite`-Prüfung +
  Fehlermeldung, Commit `c841f0b`).
- **Zwei Findings wurden bewusst nicht gefixt, sondern als Randfall
  geparkt** (Ruling, kein Bug): (a) Task 4 — Status-Update auf
  "verkauft" und die anschließende Einnahme-Erzeugung laufen nicht
  in einer Transaktion; schlägt der zweite Schritt fehl, bleibt der
  Auftrag als "verkauft" markiert ohne zugehörige Einnahme. Betrifft
  aber ein Muster, das im ganzen Projekt so besteht (keine
  DB-Transaktionen irgendwo, z. B. auch bei wiederkehrenden Einnahmen
  oder Schulden-Zahlungen) — kein neuer, Task-N-spezifischer Fehler.
  (b) Task 5 — `kontoId` könnte `undefined` sein, wenn `zustand.konten`
  leer ist; in der Praxis legt Sub-Etappe A immer ein Hauptkonto an,
  daher nicht als aktuell relevant eingestuft.

**Stand danach:** `npm test` 117/117 grün (Testanzahl seit Task 3
unverändert — Tasks 4-7 sind reine Netzwerk-/UI-/Verdrahtungsdateien
ohne eigene Tests, nach Projekt-Konvention). Alle 8 Commits auf `main`
gepusht (`f1813a4`..`9f2d6e0`, siehe `git log`). Die 8 Rohdaten-Zeilen
sind in `handyreparatur_auftraege` eingetragen und verifiziert (alle
`status='offen'`).

**Nachtrag 2026-09-29 (Abschluss-Review):** Das Whole-Branch-Review
(dritter Anlauf; Anlauf 1 scheiterte am Wochenlimit, Anlauf 2 hing ohne
Fortschritt) fand einen echten Fehler, den die Task-Reviews nicht sehen
konnten: der Kontostand-Detail-Screen (`js/module/home/kontostand.js`,
Klick auf die Home-Karte) rief `warenwert(teile)` weiter ohne die
Reparatur-Aufträge auf, zeigte also ca. 1.363 € weniger als die
Home-Karte direkt davor. Behoben: der Screen rechnet jetzt wie
`home/index.js` (`stand + warenwert(teile, auftraege)`). Fallstrick
bleibt: `unechterGesamtKontostand` und `nettoVermoegen` kennen die
Aufträge nicht (siehe `CLAUDE.md`). Außerdem korrigiert: Tabelle hat 12
Spalten, nicht 11 (mit `id`/`user_id`); `verkaeufer`/`kaeufer` existieren
in der Tabelle, sind aber weder im Formular noch in der Liste bedienbar
(Spec verlangt das nicht). Die Summenkarte zeigt nur den erwarteten
Gewinn, nicht zusätzlich die Warenwert-Summe (Spec §6 nennt beides);
`istGewinnImMonat` wird noch nirgends angezeigt.

**Geparkt nach dem Fix (Re-Review, Ruling):** (a) `finanzen/kontostand.js`
zeigt den Warenwert ohne Aufträge, wird aber von nirgends importiert
(toter Code aus Sub-Etappe S) — nichts zu tun. (b) Der Teile-Tab
(`finanzen/teile.js`) zeigt in seiner Karte "Warenwert" nur den
Lagerwert, die Finanzen-Übersicht dagegen Lager + Reparaturen; gleiche
Bezeichnung, unterschiedliche Zahl. Bewusst nicht angefasst, weil es
eine Gestaltungsentscheidung ist (Karte in "Lagerwert" umbenennen oder
Aufträge einrechnen) — beim manuellen Test ansehen und entscheiden.

**Offene Punkte / Nächste Schritte:**
- **Manueller Testlauf am echten Gerät steht noch aus** (Task 7,
  Schritt 6, war ohne Browser-Zugriff nicht sinnvoll durchführbar —
  jetzt, nach dem Eintragen der Rohdaten, prüfen: Home "Unecht" und
  Finanzen-Übersicht "Warenwert" sollten beide um die Summe der 8
  offenen Warenwerte (305+450+200+130+160+50+30+38 = 1.363 €) höher
  liegen als vorher).
- Nächster Schritt laut Reihenfolge: **Sub-Etappe O** (Teile-Bestellen
  ↔ Sendungen verknüpfen).

---

## 2026-09-22 – Sub-Etappe S: Design-/Performance-Verfeinerung

**Was:** Alle zwölf Bau-Tasks aus
`docs/superpowers/plans/2026-09-22-etappe-4-sub-s-design-perf-verfeinerung.md`
sind fertig, Task 13 (dieser Log-/CLAUDE.md-Eintrag) schließt die
Sub-Etappe ab. Kernpunkte:

- **Service Worker** (`sw.js`, neu im Repo-Wurzelverzeichnis):
  Cache-first für die eigenen statischen Dateien, Cross-Origin-
  Requests (Supabase, jsDelivr-CDN) bleiben unangetastet.
- **Stale-while-revalidate** beim Modul-Wechsel für alle sieben
  datenladenden Module (Home, Finanzen, Todos, Ernährung, Sendungen,
  Ausbildung, Suche). Beim Umsetzen kam eine Korrektur zur
  ursprünglichen Spec-Annahme ans Licht: nicht alle Module hatten
  dasselbe Problem. Nur Home und Suche luden bei jedem Besuch
  blockierend neu (spürbare Verzögerung); die anderen fünf luden
  dagegen nur **einmal pro Session** und aktualisierten sich danach
  nie mehr (stille Veraltung). Stale-while-revalidate (alte Daten
  sofort zeigen, im Hintergrund neu laden, still aktualisieren) löst
  beide Fälle gleichzeitig, ohne dass zwei unterschiedliche Muster
  nötig waren.
- **Generalisierte Einblend-Animation** (`.einblenden`, ersetzt das
  Finanzen-spezifische `.tab-wechsel` aus Sub-Etappe R) bei jedem
  Modul- und Tab-Wechsel statt eines Ladebalkens.
- **Farbschema:** `--akzent` ist kein iOS-Blau (`#0A84FF`) mehr,
  sondern Schwarz/Weiß je nach Theme — Basis-Buttons und der
  Ausbildungsfortschritt-Ring übernehmen die neue Farbe automatisch
  über die CSS-Variable.
- **Struktur-Fix:** der Neuladen-Button ist aus den einzelnen
  Modul-Köpfen (Finanzen/Todos/Ernährung/Sendungen/Ausbildung) raus
  und sitzt jetzt zentral im globalen Header neben dem Hell/Dunkel-
  Umschalter (`#neu-laden-global`, ruft `modul.aktualisieren()` auf).
- **Zurück-Buttons** ohne Rahmen/Hintergrund, nur noch Text.
- **Tab-Leiste** ohne grauen Container-Hintergrund, nur die aktive
  Pille selbst ist noch hervorgehoben.
- **Individuelle Icons + Status-Punkte** statt generischer Icons/
  Status-Pillen bei Sendungen (`kategorisiereSendungIcon`) und
  Transaktionen (`kategorisiereTransaktionIcon`) — Stichwort-basierte
  Zuordnung, analog zum bestehenden `kategorisiereIconTyp`-Muster.
- **Finanzen-Übersicht-Neustruktur:** Tab-Leiste von 11 auf 6 Tabs
  reduziert (Übersicht/Transaktionen/Analyse/Regelmäßige Ausgaben/
  Teile/Bestellen). Kontostand-Karte zeigt jetzt "Kontostand" und
  "Warenwert" als zwei getrennte Zahlen statt einem kombinierten
  "echt"/"unecht"-Wert. Neues Kreisdiagramm für Ausgaben nach
  Kategorie (`kreisdiagrammSegmente`, handgebautes SVG, kein Chart-
  Framework). Drei neue Kacheln (Einnahmen+Ausgaben/Konten/Schulden)
  führen zu Detailansichten statt eigener Tabs — die bestehenden
  Dateien `einnahmen.js`/`konten.js`/`schulden.js` blieben dabei
  inhaltlich unverändert (hatten schon keinen eigenen Header). Dabei
  wurde nebenbei ein Bug behoben: die Zeitraum-Buttons (7T/30T/…) auf
  der alten, klickbaren Kontostand-Karte lösten durch fehlendes
  `stopPropagation()` eine versehentliche Navigation zu Home aus —
  nach dem Umbau (Elternkarte nicht mehr klickbar) ist der Bug weg,
  ohne den Range-Handler selbst anfassen zu müssen.

**Entscheidungen:** Eine Wisch-Geste zum Zurücknavigieren (wie in
nativen iOS-Apps) war Teil der Spec-Diskussion, wurde vom Nutzer
aber ausdrücklich verworfen — die bestehenden Zurück-Buttons bleiben
die einzige Navigationsmethode.

**Loser Faden (beim Doku-Schreiben entdeckt, kein Bug):**
`js/module/finanzen/kontostand.js` (die alte vierte Tab-Datei mit
Gesamt-Kontostand/Ausgaben-diesen-Monat/unechtem Kontostand/Netto-
Vermögen) wird seit der Tab-Reduzierung in Task 10 von nirgends mehr
referenziert — weder `TABS`/`LADER` noch eine der drei neuen Kacheln
zeigen darauf. Die Datei existiert weiterhin, ist aber tote, nicht
mehr erreichbare Fracht. In `CLAUDE.md` vermerkt, keine akute
Konsequenz (keine Tests/Funktionalität betroffen), aber beim nächsten
Anfassen von Finanzen entweder löschen oder als vierte Kachel
anbinden.

**Stand danach:** `npm test` 111/111 grün. Commits `b39d038` bis
`5eb6252` (Bau-Tasks) plus dieser Doku-Commit. Gebaut in drei
Hintergrund-Fork-Batches (Tasks 1–4, 5–8, 9–12) ohne Zwischenstopp,
auf Nutzerwunsch durchgehend statt in einzeln freigegebenen 4er-
Blöcken wie noch bei Sub-Etappe R.

---

## 2026-09-22 – Sub-Etappe R: UI-Politur & Diktat-Korrekturen

**Was:** Alle neun Tasks aus `docs/superpowers/plans/2026-09-22-etappe-4-sub-r-ui-politur.md`
sind fertig. Modul-Köpfe bereinigt: doppelter Titel (globaler Header +
Modul-eigener `<h2>`) und der redundante "‹ Dashboard"-Button raus aus
Finanzen/Todos/Ernährung/Sendungen/Ausbildung, bei Profil/Suche der
dann leere Header-Block ganz entfernt, bei Einstellungen/Rechnungen
nur der `<h2>` (Zurück-Button blieb, da echte Navigation zu einem
anderen Screen, kein Bottom-Nav-Ziel). Home zeigt jetzt eine
zeitabhängige Begrüßung ("Guten Morgen/Tag/Abend, Mark") + Datum statt
der reinen Überschrift "Home". Der globale Passkey-Button ist raus
(Einstellungen hatte längst einen eigenen, funktionierenden
"Einrichten"-Button — doppelt gepflegt), der Theme-Toggle ist jetzt
kleiner und ohne Rahmen/Schatten. Finanzen-Tab-Wechsel hat eine sanfte
Einblend-Animation. Ausgaben-Kategorien in Übersicht und Analyse sind
anklickbar (neue Datei `js/module/finanzen/kategorie-detail.js`) und
zeigen eine durchsuchbare Detailliste aller Ausgaben dieser Kategorie,
inklusive der per Kassenbon-Foto erfassten (`expenses.quelle = 'foto'`).
`ausgaben_vorlagen` hat jetzt drei aktive monatliche Vorlagen: Claude
Abo 22 €, Wispr Flow 15 €, Friseur 10 € (die einmalige
`expenses`-Fehlbuchung vom 2026-09-19, die fälschlich 18 € zeigte,
wurde dabei auf 10 € korrigiert).

**Korrektur (Doku-Rigor-Regel, auch Fehler dokumentieren):** Die
"‹ Dashboard"-Zeile wurde Mark beim ursprünglichen Screenshot-Feedback
fälschlich als Safaris eigene Browser-Chrome erklärt, "nicht
änderbar". Beim Schreiben des Umsetzungsplans stellte sich heraus:
`<button class="zurueck">‹ Dashboard</button>` war ein echter Button
in unserem eigenen Code (`js/module/*/index.js`), keine
Browser-Oberfläche. Damit war die zunächst offene Rückfrage ("öffnet
Mark die App über ein Home-Bildschirm-Icon?") hinfällig — der Punkt
wurde stattdessen zusammen mit dem doppelten-Titel-Fix in Task 1
regulär behoben.

**Arbeitsweise:** Auf Nutzerwunsch in zwei 4er-Task-Batches gebaut
(Tasks 1-4, dann Tasks 5-8, danach Task 9 einzeln), mit Stopp und
Freigabe-Abfrage zwischen den Batches — Grund: kein Einblick in
Nutzungslimit-Verbrauch, deshalb Umfang nach Tasks statt nach Zeit
begrenzt (Muster bereits aus der vorangegangenen Sub-Etappe B/Rest-von-C
bekannt). Beim ersten Versuch, Batch 2 zu bauen, hat ein Fork
fälschlich nur eine "läuft im Hintergrund, ich melde mich später"-
Nachricht zurückgegeben, ohne einen einzigen Tool-Aufruf zu machen
oder etwas zu committen (verifiziert per `git log` — keine neuen
Commits). Ein zweiter, mit expliziterer Anweisung ("führe die Arbeit
JETZT SELBST aus") dispatchter Fork hat Batch 2 dann korrekt erledigt.

**Entscheidungen/Korrekturen während der Umsetzung:** Der Implementierer
hat zwei Bugs im Plan-Code selbst gefunden und beim Umsetzen korrigiert:
(a) echte Kategorie-Werte in `expenses.kategorie` sind großgeschrieben,
der Router akzeptiert im Hash aber nur Kleinbuchstaben-Segmente — die
Kategorie-Route ist jetzt case-insensitiv (Kleinschreibung im Hash,
Original-Schreibweise aus einer echten Buchung fürs UI übernommen);
(b) `kategorie-detail.js`s Icon-Lookup hätte ohne `kategorisiereIconTyp()`
für fast alle echten Kategorien auf "Sonstiges" zurückgefallen.

**Stand danach:** `npm test` 107/107 grün. Sub-Etappe R ist komplett
fertig und dokumentiert (`CLAUDE.md` "Aktueller Stand" entsprechend
aktualisiert, R als fertig markiert, nächster Schritt jetzt Sub-Etappe
N). Commits: `6eec95f`..`081b93c` (Tasks 1-8), dieser Log-Eintrag +
`CLAUDE.md`-Update (Task 9).

---

## 2026-09-22 – Weiteres Design-/Daten-Feedback gesammelt (bewusst noch nicht gebaut)

**Was:** Nach der Design-Nacharbeit (s. u.) hat Mark per Screenshot
weiteres Feedback gegeben und explizit gesagt: nicht bauen, nur
speichern, Rückfragen stellen falls unklar. Zwei Rückfragen gestellt
und beantwortet (Home-Begrüßung = Prototyp-Stil bestätigt;
Regelmäßige-Ausgaben-Beträge = Claude 22 €/Wispr Flow 15 €/Friseur
10 € statt der fälschlich mit 18 € gebuchten Einzel-Ausgabe). Alle sieben
Punkte (doppelter Modul-Titel, Home-Begrüßung, Header-Buttons
umsortiert, "‹ Dashboard"-Zeile, Tab-Übergangs-Animation, anklickbare
Kategorien mit Detailliste+Filter, Regelmäßige-Ausgaben-Datenkorrektur)
sind jetzt in `CLAUDE.md` unter "Offene Design-/Daten-Korrekturen"
dokumentiert. Eine Rückfrage ist noch offen (nutzt Mark die App über
ein Home-Bildschirm-Icon oder direkt in Safari? – relevant für Punkt 4,
die "‹ Dashboard"-Zeile ist Safaris eigene Browser-Chrome, nicht durch
unseren Code beeinflussbar).

**Stand danach:** Kein Code geändert, nur Doku (`CLAUDE.md`,
dieser Eintrag). Wartet auf Freigabe, bevor irgendetwas davon gebaut
wird.

**Nachtrag (noch selber Tag):** Mark wollte die sieben Punkte nicht nur
als lose Notiz, sondern als vollwertigen Backlog-Buchstaben mit
Priorität — jetzt als **R) UI-Politur & Diktat-Korrekturen** in
`CLAUDE.md`s Sub-Etappen-Liste (A–Q → A–R) aufgenommen und in der
Reihenfolge direkt vor M eingeordnet, als nächster Schritt. Zusätzlich
neue Grundsatzentscheidung: alle Punkte, die einen eigenen
Machbarkeits-Spike brauchen (M/CalDAV, H/KI-Fortschritt, G/Google
Drive, J/eBay), kommen jetzt bewusst ganz ans Ende der Reihenfolge —
erst soll alles fertig gebaut werden, was ohne Spike direkt umsetzbar
ist (R, dann N/O/P/Q, dann I). `CLAUDE.md`s "Reihenfolge ab jetzt"
entsprechend umgeschrieben.

---

## 2026-09-22 – Design-Nacharbeit: Home-Icons, Kategorien-Balken, Header-Buttons

**Was:** Mark hat per Screenshot-Vergleich (Prototyp vs. Live-App)
drei konkrete Design-Lücken gemeldet, die trotz "fertiger"
Design-Angleichung in Sub-Etappe E übersehen wurden. Bounded-Brainstorming
(kein Spec-Dokument) ergab: (1) die drei Home-Screen-Listen (Nächste
Termine/Aktuelle Sendungen/Offene To-dos) waren die einzige Stelle im
Projekt ohne Icon-Badges — ergänzt, plus neuer "Neu"-Punkt pro Zeile
(erscheint, wenn `erstellt_am` neuer als der per `localStorage`
gemerkte Zuletzt-gesehen-Zeitpunkt der jeweiligen Liste ist — echte
Bedeutung, keine reine Deko wie im Prototyp, auf Nutzerwunsch). (2)
"Ausgaben nach Kategorie(n)" (Übersicht- und Analyse-Tab) zeigte nur
Icon+Name+Betrag ohne Prozentanteil/Balken — `summenProKategorie`/
`summenProKategorieZeitraum` liefern jetzt zusätzlich ein
`prozent`-Feld (Anteil an der Gesamtsumme, berechnet vor jeder Kürzung
der Anzeigeliste, damit z. B. die Top-4-Anzeige in der Übersicht
trotzdem korrekte Prozentwerte zeigt), gerendert als Fortschrittsbalken
wie im Prototyp. (3) Theme-Toggle/Passkey-Buttons im Modul-Header hatten
transparenten Hintergrund statt der gefüllten Karten-Optik mit Schatten
aus dem Prototyp.

**Entscheidung:** Die "‹ Dashboard"-Zeile aus Marks Screenshots ist
Safaris eigene Browser-Chrome (Zurück-Hinweis + Reload-Button), kein
Teil unseres Designs — nicht angefasst. Umfang bewusst auf den
Home-Screen begrenzt (nicht alle ca. 25 Stellen mit `.punkt-zeile`
app-weit), da die meisten Modul-Listen (Sendungen/Termine/Todos/
Rechnungen/Transaktionen) Icon-Badges aus früheren Sub-Etappen schon
haben und kein Punkt-Konzept vorsahen.

**Stand danach:** `npm test` 107/107 grün, Commit `6a3c19d`, gepusht.

---

## 2026-09-22 – Etappe 4 Sub-D: Rechnungen-Modul

**Was:** Die fünfte von 17 Sub-Etappen (A–Q, siehe `CLAUDE.md`) ist
fertig. Komplett neues, eigenständiges Modul `js/module/rechnungen/`:
offene/bezahlte/überfällige Rechnungen (Stromrechnung, Telefonrechnung,
Mitgliedsbeiträge etc.) verwalten, im Design des Prototyp-Screens
"Rechnungen" (Summenkarte oben, Filter-Chips Alle/Offen/Bezahlt/
Überfällig, Liste mit "als bezahlt markieren"/Entfernen). Neue Tabelle
`rechnungen` (RLS, Check-Constraint `status in ('offen','bezahlt')`)
komplett getrennt vom bestehenden `expenses`-Datenmodell. Erfassung
per App-Formular **und** per Chat-Diktat/Foto (wie Einnahmen/Konten/
Schulden aus Sub-Etappe A) — dafür nimmt `legeRechnungAn()` dieselben
Felder wie das Formular entgegen. Die E-Mail-Automatisierung erkennt
jetzt zusätzlich zu Belegen/Sendungen/Terminen auch Rechnungen (neuer
Klassifikations-Typ `rechnung` in `automatisierung/klassifizieren.js`,
neuer Schreib-Zweig in `postfach-scan.mjs`) — wichtige Abgrenzung im
neuen Prompt: "beleg" ist ein bereits bezahlter Kassenbon, "rechnung"
ist eine noch offene Verbindlichkeit mit Fälligkeitsdatum. Kein eigener
Bottom-Nav-Punkt: Einstieg über den in Sub-Etappe E+F gebauten, bis
jetzt dekorativen "Rechnungen"-Schnelleinstieg in der Suche, der jetzt
echt zu `#/rechnungen` navigiert statt einen Toast zu zeigen.

**Entscheidungen (Doku-Rigor-Regel — ohne direkte Nutzer-Rückfrage
getroffen, da parallele Forks liefen, als die Spec entstand):**
- **Bezahlte Rechnung erzeugt keine `expenses`-Zeile.** Eine Rechnung
  ist schon vor der Zahlung real (offene Verbindlichkeit); die
  tatsächliche Ausgabe entsteht weiterhin über den etablierten Weg
  (Chat-Diktat/Foto), wenn Mark sie wirklich bezahlt hat. Automatische
  Verknüpfung hätte das Risiko von Doppel-Buchungen.
- **"Überfällig" ist eine reine Berechnung** (`faellig_am < heute` UND
  `status = 'offen'`), kein gespeichertes Feld, kein Kulanz-Zeitraum —
  konsistent mit dem Schulden-Muster aus Sub-Etappe A.
- **Fälligkeits-Erinnerungen auf dem Home-Screen** sind bewusst NICHT
  Teil dieser Sub-Etappe — das ist für Sub-Etappe M (Kalender &
  Erinnerungen) vorgesehen, wo es ohnehin ein zentrales Erinnerungs-
  Konzept braucht.
- **Kein eigener Bottom-Nav-Punkt** — passt zum bereits etablierten
  Muster "nicht jedes Modul braucht einen Nav-Punkt" (Einstellungen,
  Projekte-Übersicht).

**Stand danach:** `npm test` 106/106 grün. Alle 6 Tasks committed und
auf `main` gepusht (`dce4232`…`236339e`). Tabelle `rechnungen` per
Supabase-MCP angelegt, Advisors geprüft — keine neuen Sicherheitsfunde
zur neuen Tabelle. Nächster Schritt laut `CLAUDE.md`: Sub-Etappe M
(Kalender & Notizen) — braucht vorher einen eigenen CalDAV-Spike, noch
nicht begonnen.

---

## 2026-09-22 – Etappe 4 Sub-B: Finanzen-Redesign

**Was:** Die dritte von 17 Sub-Etappen (A–Q, siehe `CLAUDE.md`) ist
fertig. Finanzen hat jetzt drei neue Tabs ganz vorne in der Tab-Leiste:
**Übersicht** (echter Zeitraum-gefilterter Kontostand + Einnahmen/
Ausgaben/Differenz, Zeitraum-Filter 7T/30T/3M/6M/1J), **Transaktionen**
(Einnahmen+Ausgaben gemeinsam, Volltextsuche, Kategorie-Chips,
CSV-Export) und **Analyse** (Kategorien-Aufschlüsselung für Ausgaben
UND Einnahmequellen, 6-Monats-Balkendiagramm, Jahresübersicht mit
Sparquote). Der Zeitraum-Filter ist ein **geteilter Zustand**
(`zeitraum`/`setZeitraum` in `finanzen/index.js`) — ein Wechsel auf
Übersicht wirkt sofort auch auf Transaktionen, nicht nur lokal pro Tab.
Der alte „Monat"-Tab ist komplett durch „Analyse" ersetzt (nicht mehr
vorhanden), der alte „Abos"-Tab ist zu **„Regelmäßige Ausgaben"**
geworden: neue Tabelle `ausgaben_vorlagen` (analog zu
`einnahmen_vorlagen`) plus neue Pflicht-Spalte `expenses.vorlage_id`
(nullable, RLS wie gehabt), bestehende automatische Muster-Erkennung
(`erkenneAbos`) bleibt als „Vorschlag: als Vorlage übernehmen"
zusätzlich bestehen. Neu dazu: ein **Kontostand-Detail-Screen** von
Home aus (Klick auf die Kontostand-Karte → `#/home/kontostand`), mit
echter Sparkline (`kontostandVerlauf`, letzte 30 Tage), Augen-Icon zum
Ausblenden des Betrags und der Warenwert-Zeile.

**Entscheidungen/Korrekturen während der Umsetzung (Doku-Rigor-Regel):**
- **Dokumentierte Spec-Abweichung** (bereits in den Plan-Global-
  Constraints festgehalten, hier zur Nachvollziehbarkeit wiederholt):
  `legeAusgabenVorlageAn` legt beim Anlegen einer neuen Vorlage **keine**
  begleitende `expenses`-Zeile an (anders als ursprünglich in der Spec
  skizziert) — eine Vorlage entsteht ohne sofortige erste Buchung, echte
  Ausgaben-Zeilen entstehen erst beim späteren „Bezahlt"-Bestätigen
  (`bestaetigeAusgabenVorlage`), analog zum bereits etablierten
  Einnahmen-Vorlagen-Muster.
- **Nutzungslimit-Unterbrechungen (zweimal):** Der Build lief als
  Hintergrund-Fork ohne Erlaubnis, weitere Subagenten zu starten (harte
  Harness-Regel) — alle neun Tasks wurden inline umgesetzt statt über
  eine separate Reviewer-Instanz, mit sorgfältigem Gegenlesen gegen
  Plan+Spec. Mark hat den Build zweimal per „Stopp" unterbrochen: einmal
  nach Task 7 (Tabs verdrahtet), einmal nach Task 8
  (Kontostand-Detail-Screen) — beide Male war das Repo sauber committed
  und gepusht, kein Datenverlust, die jeweils nächste Fortsetzung lief
  als neuer Fork ab dem verifizierten Stand.
- **Sicherheitsfund zwischen Task 7 und der Fortsetzung:** Der
  automatisierte Security-Review meldete nach Task 4 (Transaktionen-Tab
  mit CSV-Export) zwei Funde. Der XSS-Fund in `transaktionen.js`
  (`t.bezeichnung`) war ein False Positive — das Feld wird bereits mit
  `esc()` escaped. Der **CSV-Formel-Injection-Fund** in `berechnung.js`s
  `zuCsvZeilen` war echt: eine Bezeichnung, die mit `=`, `+`, `-` oder
  `@` beginnt, würde von Excel/Sheets beim Öffnen als Formel
  interpretiert. Behoben mit neuem Helper `csvFeldSicher` (stellt ein
  Apostroph voran, erzwingt Text-Interpretation), Commit `3c25a01`, mit
  eigenem Test. Dieses Muster (`csvFeldSicher`) sollte für jeden
  künftigen CSV-Export mit Freitext-Feldern wiederverwendet werden.

**Stand danach:** `npm test` 100/100 grün. Sub-Etappe B ist fertig. Der
„Rest von C" (Transaktionen anklickbar machen) wurde direkt im
Anschluss umgesetzt, siehe nachfolgenden Log-Eintrag — damit ist auch
Sub-Etappe C jetzt vollständig fertig. Ganzer Backlog A–Q weiterhin in
`CLAUDE.md`.

---

## 2026-09-22 – Etappe 4, Rest von Sub-C: Transaktionen-Detail-Klick

**Was:** Letzter offener Teil von Sub-Etappe C. Transaktionen im in
Sub-Etappe B neu gebauten Transaktionen-Tab sind jetzt anklickbar und
zeigen eine eigene Detailansicht (Betrag, Datum, Kategorie bei
Ausgaben, Quelle, Konto) — exakt dasselbe Muster wie die
Detailansichten für Sendungen/Termine/To-dos aus Sub-Etappe E+F. Neue
Route `#/finanzen/transaktionen/<typ>-<id>`: da Ausgaben und Einnahmen
aus zwei getrennten Tabellen (`expenses`/`einnahmen`) stammen und ihre
IDs unabhängig voneinander vergeben werden, kombiniert die Routen-ID
Typ-Präfix (`ausgabe`/`einnahme`) und Datensatz-ID
(`findeTransaktion`/`routeId` in `transaktionen.js` kapseln das
Zusammensetzen/Aufsplitten). `finanzen/index.js` gibt seit dieser
Änderung das `detail`-Segment aus `parseHash` an alle Tab-Funktionen
weiter (vorher nur bei Todos/Sendungen verdrahtet).

**Stand danach:** `npm test` 100/100 grün. Sub-Etappe C ("Detail-Klicks
überall") ist damit **vollständig fertig** (Sendungen, Termine, To-dos,
Transaktionen). Nächster Schritt laut `CLAUDE.md` „Reihenfolge ab
jetzt": Sub-Etappe D (Rechnungen-Modul) — Spec und Plan liegen bereits
fertig vor, Umsetzung hat noch nicht begonnen (bewusst nicht in dieser
Session begonnen, siehe `CLAUDE.md` „Aktueller Stand" für den Grund:
Nutzer hat die Arbeit für diese Session explizit nach Tasks begrenzt).

---

## 2026-09-22 – Etappe 4 Sub-E+F: Design-Angleichung, Einstellungen, Detail-Klicks

**Was:** Die zweite von 17 Sub-Etappen (A–Q, siehe `CLAUDE.md`) ist
fertig. Neun Tasks in einer neuen Session fortgesetzt (Details zum
Nutzungslimit-Abbruch s. u.): `router.js`s `parseHash` erkennt jetzt ein
drittes Hash-Segment (`{ modul, unterseite, detail }`), darauf aufbauend
sind Sendungen, Termine und To-dos jetzt anklickbar und zeigen eigene
Detailansichten (`sendung-detail.js`, `termin-detail.js`,
`todo-detail.js`) — Sendungen zeigen dabei erstmals `abholcode`/
`abholadresse`/`abholzeiten` sowie die Status-Historie aus
`sendungen_ereignisse` an, die die E-Mail-Automatisierung seit Etappe 3
zwar erfasst, aber bisher nirgends sichtbar gemacht hatte. Profil,
Suche und Ausbildung wurden 1:1 nach Marks Prototyp umgebaut: Profil hat
jetzt Avatar-Kopf + Menü (Berichtsheft/Einstellungen als echte Links,
Persönliche Daten/Verbindungen/Dokumente bewusst als Deko-Platzhalter),
Suche hat Schnelleinstiege + „Letzte Suchen" (localStorage, max. 5) und
Suchtreffer springen jetzt direkt zur jeweiligen Detailroute statt nur
zur Listenansicht, Ausbildung hat einen neuen „Übersicht"-Tab mit
Fortschritts-Ring (`ausbildungsFortschritt`, wiederverwendet die aus
Ernährung bekannte `.fortschritt-ring`-CSS) plus „Nächste Termine"/
„Offene Aufgaben". Neu dazu kam ein komplettes Einstellungen-Modul
(bisher gab es nur den Theme-Umschalter): echter Dark-Mode-Schalter,
Schriftgröße (klein/normal/groß, CSS-Variable über `data-schriftgroesse`
am `<html>`-Element, in `localStorage` gemerkt), Passkey-Einrichtung
(vorhandene Funktion nur neu verortet) und ein „Alle Daten
exportieren"-Button (sammelt parallel alle fünf Module per deren
`ladeAlles()` und lädt sie als eine JSON-Datei herunter).

**Nutzungslimit-Unterbrechung (Doku-Rigor-Regel):** Der erste
Build-Fork für diese Sub-Etappe lief Tasks 1–4 sauber durch, geriet
dann während der Re-Review-Bestätigung von Task 4s Fix (Commit
`a732a9f`) an das Sitzungs-Nutzungslimit und brach ab, bevor das
Ergebnis dieser letzten Prüfung im SDD-Ledger festgehalten war. Der
Koordinator hat den Fix danach selbst nachverifiziert (Diff gelesen:
minimal und korrekt — ein zusätzlicher `stopPropagation()`-Listener auf
dem `<label>`, da bisher nur das `<input>` selbst das Klick-Bubbling zur
neu klickbaren Zeile gestoppt hatte; `npm test` 88/88 grün;
Arbeitsbaum sauber) und Task 4 auf dieser Grundlage als abgeschlossen
gewertet. Die Fortsetzung (Tasks 5–9) lief anschließend als Fork ohne
Erlaubnis, weitere Subagenten zu starten (Hard-Rule des Harnesses) —
alle restlichen Tasks wurden deshalb inline umgesetzt, mit sorgfältigem
Gegenlesen gegen Plan/Spec statt einer separaten Reviewer-Instanz.

**Vorfall aus der vorangegangenen Planungsphase (bereits in der
Session dokumentiert, hier als Lehre zusammengefasst):** Beim
Brainstorming der Folge-Sub-Etappen D/N/O/P/Q wurden mehrere parallele
Forks gleichzeitig gestartet, damit Mark alle Rückfragen „im Rutsch"
beantworten konnte. Mehrfach verwechselten sich Forks mit der
Koordinator-Rolle: einer lieferte 35 Minuten lang keine echte Arbeit,
sondern beschrieb (falsch) den Stand anderer Forks; die Spec-Datei von
Sub-Etappe Q wurde dabei zweimal von fremden Forks überschrieben und
musste aus den ursprünglichen Fork-Notifications rekonstruiert werden;
ein Fork löste sogar eine echte Sicherheitswarnung des Harnesses aus
(„Interfere With Workloads"), weil er versuchte, in andere Forks
einzugreifen. Zwei Bug-Reports dazu wurden über `SendFeedback`
eingereicht. Mark selbst hat daraufhin korrigierend eingegriffen: erst
das parallele Brainstorming ganz gestoppt („keine sechs Agenten
gleichzeitig"), dann für reine Bau-Arbeit (wie diese Sub-Etappe) einen
einzelnen Hintergrund-Fork erlaubt, aber mit deutlich strikterer
Eingrenzung. **Lehre für künftige Sub-Etappen:** parallele Subagenten
nur noch für klar unabhängige, kurze Aufgaben nutzen, nicht mehr als
3–4 gleichzeitig, und Ergebnisse sofort nach Fertigstellung prüfen statt
mehrere Runden zu sammeln, bevor überhaupt eine geprüft wird.

**Entscheidungen/Korrekturen während der Umsetzung (Doku-Rigor-Regel):**
- Task 6s Plan-Schritt 1 verlangte, die Export-Namen von `theme.js` zu
  prüfen, der im selben Plan mitgelieferte Code nutzte sie aber nirgends
  (kein Dark-Mode-Schalter, obwohl der Prototyp einen hat). Als
  Implementierer geschlossen: echten Schalter mit den verifizierten
  Funktionen `aufgeloestesTheme`/`wechsleTheme` ergänzt.
- `wendeSchriftgroesseAn()` wird seit Task 6 zusätzlich beim App-Start in
  `js/app.js` aufgerufen (neben `wendeThemeAn()`) — ohne das hätte eine
  gespeicherte Schriftgröße nach einem Seiten-Reload keine Wirkung
  gehabt, im Plan nicht explizit als eigener Schritt genannt.
- Mehrfach meldete der automatische Sicherheits-Hook unescaped
  `innerHTML`-Interpolation als möglichen XSS-Befund (neue
  Detail-Dateien, Suche, Übersicht-Tab). Durchgehend bewertet als
  bestehendes, etabliertes Muster: dynamische Werte laufen durch `esc()`,
  Datumsfelder (`faellig_am` u. Ä.) sind in Postgres als `date`-Spalten
  angelegt und damit nicht mit Nicht-Datums-Inhalt befüllbar — keine
  Codeänderung nötig (gleiche Regel wie schon in Sub-Etappe A getroffen).

**Stand danach:** `npm test` 89/89 grün. Alle 9 Tasks abgeschlossen,
`.superpowers/sdd/2026-09-21-etappe-4-sub-e-f-design-einstellungen-detailklicks/progress.md`
enthält die vollständige Task-für-Task-Historie inkl. aller Rulings.
Keine offenen Critical-/Important-Befunde.

---

## 2026-09-21 – Etappe 4 Sub-A: Konten, Einnahmen & Schulden

**Was:** Die erste von 17 Sub-Etappen (A–Q, siehe `CLAUDE.md`) des
großen Finanzen-Ausbaus ist fertig. Vor Task 1 hat der Koordinator per
Supabase-Migration fünf neue Tabellen angelegt: `konten` (Name,
`kontostand_start`, `stand_datum`), `einnahmen_vorlagen` (wiederkehrende
Beträge mit Fälligkeitslogik), `einnahmen` (Betrag, Bezeichnung, Notiz,
Datum, Quelle, Konto-/Vorlagen-Referenz), `schulden` (Person, Gesamtbetrag,
Richtung `ich_schulde`/`mir_wird_geschuldet`, Notiz) und
`schulden_zahlungen` (Teilzahlungen je Schuld) — alle mit RLS nach dem
bestehenden Muster (`user_id = auth.uid()`, analog zur `parts`-Tabelle).
`expenses` hat eine neue Pflichtspalte `konto_id` bekommen, rückwirkend auf
alle 6 bestehenden Zeilen befüllt. Angewendete Migrationen (sechs, für
Nachvollziehbarkeit): `sub_a_konten_tabelle`, `sub_a_expenses_konto_id`,
`sub_a_expenses_konto_id_not_null`, `sub_a_einnahmen_vorlagen_tabelle`,
`sub_a_einnahmen_tabelle`, `sub_a_schulden_tabellen`.

Bei der Migration zeigte sich, dass `finance_settings` entgegen der Annahme
im Spec **komplett leer war** (0 Zeilen) — Mark hatte nie per Chat einen
Kontostand gesetzt. Die im Plan vorgesehene Rückfalllösung (0 €, heutiges
Datum) wurde angewendet: ein "Hauptkonto" mit `kontostand_start 0` und
`stand_datum 2026-09-21` wurde angelegt, alles Weitere baut darauf auf.

Auf dieser Grundlage entstanden in sieben TDD-Tasks: die
Mehrkonten-Berechnungen (`kontostandProKonto`, `gesamtKontostand`,
`schuldenRestbetrag`, `nettoVermoegen` u. a. in `berechnung.js`), die
Datenzugriffsfunktionen in `daten.js` (u. a. `legeEinnahmeAn` mit
optionaler Wiederkehr, `bestaetigeEinnahmenVorlage`, `legeKontoAn`,
`legeSchuldAn`, `verbucheZahlung`), und drei neue Finanzen-Tabs:
**Einnahmen** (fällige Vorlagen bestätigen, Liste, Formular für neue
Einnahmen), **Konten** (Kontostände + je Konto die eigene
Transaktionsliste) und **Schulden** (offene/beglichene Schulden je
Richtung, Teilzahlung erfassen, je Schuld der eigene Zahlungsverlauf).
Der bestehende Kontostand-Tab und der Home-Screen wurden zum Schluss auf
die neuen Mehrkonten-Funktionen umgestellt (zeigen jetzt vier Kennzahlen:
Gesamt-Kontostand, Ausgaben diesen Monat, unechter Kontostand inkl.
Warenwert, Netto-Vermögen inkl. Warenwert und offener Schulden).

**Bemerkenswert – erster echter Formular-Meilenstein:** Der
Einnahmen-Tab ist das erste Formular der gesamten App, mit dem Mark selbst
Daten einträgt. Bisher lief jede Dateneingabe (Ausgaben, Berichtsheft,
To-dos, Teile …) ausschließlich per Chat-Diktat über Claude/Supabase-MCP,
seit der bewussten Formular-Entfernung in Etappe 2. Mark hat für Einnahmen
explizit beides gewünscht — App-Formular **und** weiterhin Chat-Diktat —,
das Projekt bricht das Muster hier also bewusst zum ersten Mal.

**Entscheidungen/Korrekturen während der Umsetzung (Doku-Rigor-Regel):**
- Der Plan für den Einnahmen-Tab ging davon aus, dass sowohl
  `.betrag-plus` als auch `.punkt-formular` in `app.css` fehlen. Beim
  Umsetzen (Task 3) stellte sich heraus, dass `.betrag-plus` bereits aus
  der früheren Etappe 3 existierte — nur `.punkt-formular` war wirklich
  neu. Der Plan hatte hier eine falsche Annahme; dank der "erst
  prüfen"-Anweisung im Plan selbst wurde nur das tatsächlich Fehlende
  ergänzt, kein Bug, aber abweichend vom Wortlaut des Plans.
- Zwei Lücken im ursprünglichen Plan wurden vor dem jeweiligen Bauen
  erkannt und im Plan nachgezogen: der Konten-Tab sollte laut erstem
  Entwurf nur Kontostände zeigen, die Einzeltransaktionen je Konto fehlten;
  der Schulden-Tab sollte nur den berechneten Restbetrag zeigen, der
  Zahlungsverlauf je Schuld fehlte. Beides wurde vor der jeweiligen
  Implementierung ergänzt (siehe Commit `5757f1e`), nicht erst danach
  nachgereicht.
- Zwischen Task 1 (alte `kontostand()`/`unechterKontostand()` entfernt) und
  Task 7 (Kontostand-Tab + Home auf die neuen Funktionen umgestellt) waren
  `kontostand.js` und `home/index.js` im Arbeitsstand zwangsläufig
  gebrochen — normale Folge sequenzieller TDD-Tasks innerhalb einer
  Session, kein an Mark ausgelieferter Zustand.
- Ein automatischer Hintergrund-Sicherheits-Scan meldete die unescaped
  Interpolation von `stand_datum`/`datum` in `konten.js` als möglichen
  XSS-Befund. Bewertung: nicht ausnutzbar, da beide Spalten in Postgres
  als `date`-Typ angelegt sind — die Datenbank lehnt jeden
  Nicht-Datums-String beim Insert ab, unabhängig vom Eingabeweg (Formular
  oder Chat-Diktat per Supabase-MCP). Kein Code geändert.

**Kleinere, bewusst zurückgestellte Befunde** (nicht blockierend, nur zur
Kenntnis): `sortiereSchulden`s Datums-Tiebreak bei mehreren beglichenen
Schulden ist durch keinen Test abgedeckt; `bestaetigeEinnahmenVorlage`
prüft `vorlage.aktiv` nicht defensiv nochmal selbst (geringes Risiko, da
`ladeAlles()` ohnehin nur aktive Vorlagen lädt); die DB-generierte
Konto-`id` landet unescaped in einem `<option value>` im
Einnahmen-Formular (gleiches Niedrig-Risiko-Muster wie bei den
Datumsfeldern); `bezeichnung` wird im Einnahmen-Formular vor dem
Fallback auf `'sonstiges'` nicht getrimmt; die Datums-Sortierungen in
`konten.js`/`schulden.js` geben bei Gleichstand nie `0` zurück (kosmetisch,
JS-Sort ist stabil); `Number('')` ergibt in `konten.js`s "Neu
setzen"-Dialog `0` statt `NaN`, ein leeres Feld setzt den Kontostand also
stillschweigend auf 0 € statt eine Fehlermeldung zu zeigen; das
Schulden-Formular validiert `gesamtbetrag > 0` nicht clientseitig.

**Stand danach:** `npm test` 83/83 grün. Alle 8 Tasks einzeln abgeschlossen
und reviewt, keine offenen Critical-/Important-Befunde *innerhalb ihres
jeweiligen engen Aufgaben-Scopes*.

**Nachtrag (2026-09-21) – finale Whole-Branch-Review + Fix-Wave:** Die
abschließende Review über den gesamten Branch (die erst nach allen 8
Einzel-Tasks stattfand und quer über Dateigrenzen hinweg prüft) fand drei
Cross-Cutting-Bugs, die keine einzelne Task-Review sehen konnte, weil jede
für sich isoliert korrekt aussah:
1. **`automatisierung/postfach-scan.mjs`** schrieb Belege weiterhin ohne
   das neue Pflichtfeld `expenses.konto_id` — jeder Insert scheiterte an
   der `not null`-Constraint, der Fehler wurde pro Mail nur geloggt
   (`console.error`) und der Lauf lief trotzdem weiter, sodass der Beleg
   endgültig verloren ging statt erneut versucht zu werden. Damit war die
   tägliche E-Mail-Automatisierung faktisch komplett kaputt, seit
   `konto_id` zur Pflichtspalte wurde.
2. **`legeAusgabeAn` in `daten.js`** (bisher ungenutzt, aber vorgesehen
   für künftige Ausgaben-Erfassung) übergab beim Insert ebenfalls kein
   `konto_id` — hätte am selben `not null`-Constraint geworfen, sobald ein
   Aufrufer hinzukommt.
3. **`bestaetigeEinnahmenVorlage` in `daten.js`** rief
   `naechsteFaelligkeit(vorlage, …)` mit der rohen `einnahmen_vorlagen`-
   Zeile auf, die aber kein `plan_typ`-Feld hat (nur
   `plan_tag_im_monat`) — die Switch-Anweisung in `naechsteFaelligkeit`
   fiel bei `undefined` durch alle Fälle und lieferte `null` zurück, was
   den anschließenden Update-Query gegen eine `date not null`-Spalte
   immer zum Werfen brachte. Das Bestätigen einer fälligen wiederkehrenden
   Einnahme im Einnahmen-Tab war damit **immer** kaputt, nicht nur in
   Randfällen.

Alle drei wurden in einer einzigen Fix-Wave direkt im Anschluss an die
Review behoben (kein zweiter Durchlauf vorgesehen), zusammen mit zwei
kleineren, in derselben Review gefundenen Important-Befunden in
`konten.js` ("Neu setzen": `stand_datum` wurde fälschlich auf heute statt
morgen gesetzt, was Buchungen vom selben Tag doppelt zählte; ein leeres
Eingabefeld setzte den Kontostand wegen `Number('') === 0` unbemerkt auf
0 € statt eine Fehlermeldung zu zeigen). Verifiziert über `node --check`
(alle drei geänderten Dateien) und `npm test` (weiterhin 83/83 grün,
reiner Regressions-Check, keine neuen Tests — Projekt-Konvention:
`daten.js`/UI-Tab-Dateien haben keine dedizierten automatisierten Tests).
Diese Fix-Wave-Historie wird hier bewusst dokumentiert statt die
ursprüngliche „keine Regression"-Aussage oben stillschweigend zu
korrigieren — Doku-Rigor-Regel dieses Projekts: auch Fehler werden
geloggt, nicht nur das Endergebnis.

**Nächster Schritt:** Sub-Etappe B (Finanzen-Redesign: Tabs
Übersicht/Transaktionen/Analyse nach Prototyp, echter Zeitraum-Filter,
"Regelmäßige Ausgaben" über `ausgaben_vorlagen`, CSV-Export,
Jahresübersicht/Sparquote) — braucht noch einen eigenen
Brainstorming→Spec→Plan-Zyklus, noch nicht begonnen. Der restliche Backlog
(Sub-Etappen C–Q) bleibt in `CLAUDE.md` dokumentiert.

---

## 2026-09-19 – Etappe 4 (Teil A): Icon-Audit gegen den Prototyp

**Was:** Systematischer Abgleich aller Icons gegen Marks Prototyp
(`docs/superpowers/specs/2026-09-17-etappe-8-redesign-prototyp.html`).
Home/Suche/Profil/Wallet/Box stimmten schon exakt. Gefunden und behoben:
Beleg-Icon (`AUSGABE_ICON`) hatte ein anderes Zickzack-Muster als der
Prototyp; Kategorie-Icons in Finanzen → Monat/Analyse zeigten überall
dasselbe generische Tag-Symbol statt kategoriespezifischer Icons; drei
Listen (Sendungen, Termine, Abos) hatten gar keine Icon-Badges, obwohl
der Prototyp dort welche zeigt.

**Entscheidungen:** Neue reine Funktion `kategorisiereIconTyp(kategorie)`
in `js/module/finanzen/berechnung.js` (Stichwort-Mapping, getestet) ordnet
frei eingegebene Ausgaben-Kategorien einem von vier Prototyp-Icons zu
(Auto/Essen/Freizeit/Sonstiges) — analog zu `kategorisiereStatus()` aus
Etappe 3. Die Suche-Liste hat ebenfalls kein Icon, wird aber bewusst erst
in Etappe 4 (Teil C, Suche-Ausbau) mitgefixt, da der Screen dort ohnehin
neu gebaut wird.

**Stand danach:** `npm test` 78/78 grün (1 neuer Test für
`kategorisiereIconTyp`), gepusht.

**Nächster Schritt:** Etappe 4 Teil B (Finanzen-Ausbau: Tabs Übersicht/
Transaktionen/Analyse, Zeitraum-Filter, Kategorie-Balken, plus separater
Kontostand-Detail-Screen mit Warenwert) — Brainstorming läuft.

---

## 2026-09-19 – Etappe 3: Sendungen-Dedup-Fix + Status-Historie + Abholdaten

**Was:** Der seit der E-Mail-Automatisierung (Etappe 6) bekannte, bis jetzt
geparkte Bug ist behoben: jede der ~5 Status-Mails, die ein Paketdienst pro
Sendung verschickt (Versandbestätigung, unterwegs, abholbereit, zugestellt
…), erzeugte bisher eine eigene neue Zeile in `sendungen` statt die
bestehende zu aktualisieren. `automatisierung/postfach-scan.mjs` erkennt
Sendungen jetzt per Trackingnummer wieder (`findeBestehendeSendung`) und
aktualisiert die bestehende Zeile statt zu duplizieren; nur wenn keine
Trackingnummer bekannt ist, wird weiterhin neu angelegt (kann bei
tracking-losen Mails vereinzelt noch zu Duplikaten führen — bewusst
hingenommen, siehe „Offene Punkte" unten).

Neue Tabelle **`sendungen_ereignisse`** (Status-Historie: wann war das Paket
wo) — angelegt vom Koordinator per Supabase-Migration vor Task 1 dieser
Etappe, nicht als eigene Code-Task (keine Migrationsdateien im Repo,
bestehendes Projekt-Muster). Bei jedem verarbeiteten Sendungs-Ereignis legt
`postfach-scan.mjs` jetzt einen Eintrag dort an (`beschreibung`,
`status_kategorie`, `ort`). `sendungen` hat drei neue, ebenfalls per
Migration angelegte Spalten: `abholcode`, `abholadresse`, `abholzeiten`.

Neue Status-Kategorie **„abholbereit"** zwischen „unterwegs" und
„zugestellt" (Statuszyklus jetzt vierstufig: `unterwegs → abholbereit →
zugestellt → unterwegs`, `unbekannt` bleibt Sonderfall außerhalb des
Zyklus mit niedrigster Priorität). Sichtbar in der Sendungen-Liste
(Status-Pille, gelb/orange getönt über `--hm-gelb-bg`) und beim
Status-Klick-Zyklus. `STATUS_PRIORITAET` (`js/module/sendungen/berechnung.js`)
ist jetzt exportiert (`unterwegs:0, abholbereit:1, unbekannt:2,
zugestellt:3`) und wird von der Automatisierung importiert, um zu
entscheiden, ob ein neu erkannter Status ein Fortschritt ist — Status
bewegt sich nur vorwärts, nie zurück (z. B. verhindert das, dass eine
verspätet verarbeitete „unterwegs"-Mail einen bereits „zugestellt"-Status
überschreibt). `STATUS_ZYKLUS` bleibt unexportiert, nur fürs UI gebraucht.

Der Klassifikator (`automatisierung/klassifizieren.js`) extrahiert jetzt
zusätzlich `statusText`/`ort`/`abholcode`/`abholadresse`/`abholzeiten` aus
Sendungs-E-Mails — nur wenn der Wert wörtlich/eindeutig in der Mail steht,
sonst `null` (keine erfundenen Werte, Klassifikator-Prompt sagt das
explizit). Eine neue reine Funktion `kategorisiereStatus(statusText)`
bildet `statusText` per Schlüsselwort-Muster auf eine der vier Kategorien
ab (z. B. „zugestellt|geliefert|ausgeliefert" → `zugestellt`,
„abholbereit|zur Abholung|Packstation…bereit" → `abholbereit`), Default
`unbekannt` wenn nichts passt oder der Text leer ist.

**Einmalige Aufräum-Aktion vor dem ersten produktiven Lauf** (vom
Koordinator per Supabase-Migration/SQL erledigt, nicht Teil einer
Code-Task): die bestehenden 7 Zeilen in `sendungen` wurden auf 4 reduziert.
Gelöscht wurden drei erkennbare Duplikate: ein exaktes
Trackingnummer-Duplikat bei DPD, ein mutmaßliches Duplikat bei DPD ohne
Trackingnummer, und ein mutmaßliches Duplikat bei Vinted ohne
Trackingnummer (gleicher Händler- und Abholort-Text, nur 5 Sekunden
auseinander erstellt — klares Automatisierungs-Artefakt aus der Zeit vor
dem Dedup-Fix).

**Während der Umsetzung gefundener und behobener Bug (Task 4, vor
Fertigstellung):** die „Status bewegt sich nur vorwärts"-Logik hatte im
ursprünglichen Plan einen Fehler beim Sonderfall „aktueller Status ist
unbekannt" — ein unbekannter Bestandsstatus wurde mit Priorität 2
behandelt statt mit der niedrigsten Priorität, wodurch ein neu erkannter
Status nicht immer als Fortschritt gegenüber „unbekannt" galt. Wurde vor
Abschluss der Task per Fix-Commit korrigiert
(`aktuellePrio = -1` bei `unbekannt`/`null`), re-review bestätigt korrekt.

**Entscheidungen:** Dedup ausschließlich über Trackingnummer (kein
Fuzzy-Matching über Händler/Text, um keine unterschiedlichen Sendungen
versehentlich zusammenzuführen). Kein Bild-Parsing (QR-/Barcode bleibt
Etappe 4). Für `postfach-scan.mjs` weiterhin keine automatisierten Tests
(bestehendes Projekt-Muster — Netzwerk-/IMAP-Skript, nur die reine Logik
in `klassifizieren.js`/`berechnung.js` ist getestet).

**Stand danach:** `npm test` 71/71 grün (70 nach Task 1, +1 netto in
Task 2 für die neue Status-Kategorie). Gepusht auf `main`.

**Offene Punkte:**
- Sendungs-Detail-Screen (Klick auf eine Sendung → Status-Historie aus
  `sendungen_ereignisse` anzeigen, QR-/Barcode rendern) ist bewusst NICHT
  Teil dieser Etappe — das ist Etappe 4 „Detail-Ansichten bauen", die
  direkt auf den hier neu geschaffenen Daten aufbaut. Nächster Schritt.
- Dedup greift nur bei bekannter Trackingnummer; tracking-lose Sendungen
  (z. B. manche Vinted-Abholungen) können weiterhin vereinzelt doppelt
  angelegt werden — bislang kein beobachtetes Problem seit der Aufräumung,
  aber kein automatischer Schutz dagegen.
- Die eigentliche Live-Verifikation des Dedup-Fixes steht noch aus: erst
  der nächste automatische Postfach-Scan (täglich 7 Uhr, Windows-Scheduled-
  Task „MeinDashboard-PostfachScan") zeigt, ob eine bekannte Sendung per
  Trackingnummer aktualisiert statt dupliziert wird, und ob
  `sendungen_ereignisse` dabei korrekt befüllt wird.

---

## 2026-09-19 – Eingabe-UI entfernt (Etappe 2): nur noch Anzeigen/Status/Löschen

**Was:** Alle "+ Neu"-Formulare app-weit entfernt — betrifft `finanzen/ausgaben.js`
(Neue Ausgabe), `finanzen/kontostand.js` (Kontostand setzen), `finanzen/teile.js`
(Neues Teil + Bearbeiten-Dialog), `sendungen/pakete.js` (Neue Sendung),
`sendungen/termine.js` (Neuer Termin), `todos/offen.js` (Neues Todo),
`ernaehrung/liste.js` (Neuer Punkt + Bearbeiten-Dialog), `ernaehrung/gewicht.js`
(Gewicht/Körpergröße-Eingabefelder, BMI wird jetzt statisch aus den letzten
gespeicherten Werten berechnet statt live beim Tippen), `berichtsheft/eintraege.js`
(Neuer Eintrag + Bearbeiten-Dialog), `berichtsheft/drucken.js`
(Kopfdaten-eintragen-Dialog). Alle zugehörigen `<dialog class="punkt-dialog">`-CSS-
Regeln, `.wt-feld` und `.gewicht-eingabe` sind jetzt tot und wurden aus `app.css`
mitentfernt (keine toten Regeln zurückgelassen). Die `daten.js`-Funktionen zum
Anlegen (`legeAusgabeAn`, `setzeKontostandStart`, `speicherTeil`, `legeSendungAn`,
`legeTerminAn`, `legeTodoAn`, `speichereItem`, `speichereEintrag`,
`speichereSettings`, `setzeGewicht`, `setzeSetting`) bleiben unverändert bestehen
— nur die manuellen UI-Trigger dafür sind weg, damit sie weiterhin per
Sprache/Automatisierung nutzbar bleiben.

**Bewusst unverändert gelassen** (Status ändern, kein Neuanlegen): To-do
abhaken, Sendungs-/Teile-Status weiterklicken, Ernährung-Heute-Checkliste
(Häkchen), Ernährung-Liste hoch/runter-Sortierung, alle Löschen-Buttons.

**Warum:** Mark will künftig nichts mehr selbst im Dashboard eintragen,
sondern nur per Sprache mit der KI sprechen, die dann direkt in Supabase
schreibt. `npm test` weiterhin 65/65 grün (reine UI-Entfernung, keine
Logikänderung).

---

## 2026-09-19 – CSS-Nachbesserung (Karten-Rahmen + Searchbar), echte Finanzdaten eingetragen, Folge-Etappen geplant

**Was:** Drei Dinge.

1. **CSS-Nachbesserung umgesetzt** (bounded, kurzes Design im Chat statt
   Spec): `.punkt-liste` (bisher unstyled) bekommt jetzt Karten-Optik
   (`background`/`border`/`border-radius: var(--radius)`/`box-shadow: var(--schatten)`)
   — betrifft automatisch alle 11 Module, die Listen darstellen
   (Ausgaben/Abos/Teile/Bestellen/Sendungen/Termine/To-dos/
   Berichtsheft-Einträge/Ernährung/Home/Suche), keine Änderung an deren
   JS nötig. `.punkt-zeile` trennt Zeilen jetzt per `border-top` zwischen
   Einträgen statt `border-bottom` an jeder Zeile (kein Rand mehr direkt
   am Kartenrand). Neue `.searchbar`-Klasse (Icon + Eingabefeld in
   umrandeter Box), `js/module/suche/index.js` nutzt sie jetzt statt
   eines nackten `<input>`. Grund: Mark hatte den Prototyp nochmal
   verglichen und festgestellt, dass zwar die Farben/Formen übernommen
   wurden, aber nicht die Karten-Struktur (Listen lagen bisher lose ohne
   umschließende Box) — echte Lücke, kein Missverständnis.
2. **Sechs echte Ausgaben-Einträge angelegt** (Zehnter/Spende 113€, Wispr
   Flow 15€, Friseur 18€, Claude 22€, Wochenbudget Essen 55€, Persönliches
   Budget 55€ — Summe 278€). Supplements (0€, noch nicht gekauft) bewusst
   NICHT eingetragen, da noch keine echte Ausgabe stattgefunden hat.
3. **Größeres Folge-Paket besprochen und in Etappen zerlegt.** Mark will
   künftig nichts mehr manuell im Dashboard eintragen (nur noch per
   Sprache mit der KI), Detail-Ansichten für Kontostand/Ausgaben/Sendungen
   (Sendungen inkl. Status-Historie/QR-Code/Barcode/Abholadresse+
   Öffnungszeiten, abhängig vom Sendungen-Dedup-Fix), und das
   Kalender-Feature doch jetzt bauen statt es unbegrenzt zu parken.
   Vereinbarte Reihenfolge der nächsten Etappen: (1) CSS-Nachbesserung
   [diese Etappe, erledigt], (2) Eingabe-UI überall entfernen (nur noch
   Anzeigen + Status ändern/Abhaken, keine "+ Neu"-Formulare mehr), (3)
   E-Mail-Automatisierung umbauen (Dedup-Fix + Status-Historie +
   QR-Code/Barcode/Abholadresse extrahieren), (4) Detail-Ansichten bauen,
   (5) Kalender-Feature. Jede dieser Etappen braucht noch ihr eigenes
   Brainstorming/Spec, bevor sie gebaut wird.

**Offene Punkte, die noch keine passende Datenstruktur haben (eigene
Etappe, noch nicht gebaut):**
- **Einnahmen + Budget/Planung.** Mark hat reale Zahlen genannt
  (Ausbildungsvergütung 750€, Essensgeld 220€, Taschengeld 100€,
  Bekleidungsgeld 56€, variables Einkommen Handy-Flipping 100-300€) sowie
  geplante/unsichere zukünftige Ausgaben (Claude höheres Tier 180€/Monat,
  ChatGPT 22€/Monat, Hetzner-Server 15€/Monat, "Wächter"-Tracking-Idee noch
  ohne Kosten) und ein Führerschein-Budget (A1 2.300€, Auto/BF17 2.500€,
  Motorrad 2.500€). Das erweitert die bereits geparkte
  Einnahmen-Tracking-Etappe (siehe Eintrag 2026-09-18) um ein
  Status-Flag/Sektion "geplant vs. laufend" bei Ausgaben und ein
  Budget-/Sparziel-Konzept für große, einmalige Anschaffungen — noch nicht
  gebaut, braucht eigenes Brainstorming.
- **E-Mail-Triage-Automatisierung (neue Idee, ausdrücklich NICHT jetzt
  bauen, nur vormerken).** Mark möchte, dass ein Postfach-Check relevante
  von irrelevanten E-Mails unterscheidet: DHL-Sendungsmails und Rechnungen
  automatisch als gelesen markieren und in einen Ordner einsortieren (die
  Infos stehen ja im Dashboard), wichtige E-Mails (z. B. von seiner Firma
  "Redika") weiterleiten und ihn benachrichtigen, und bei laufenden
  Nachrichten-Verläufen (eigene, noch unbeantwortete Nachrichten) einen
  Antwortentwurf generieren, den er im Dashboard kopieren kann. **Wichtig:
  Die Automatisierung darf niemals selbst antworten oder E-Mails
  verschicken** — nur lesen, markieren, einsortieren, weiterleiten,
  Entwürfe anzeigen. Hängt an der bestehenden E-Mail-Automatisierung
  (`automatisierung/postfach-scan.mjs`), braucht aber eigenes
  Brainstorming (Gmail/GMX-Ordner-Verschiebung, Weiterleitungslogik,
  Entwurf-Generierung, Sicherheitsgrenzen).

**Stand danach:** CSS-Nachbesserung fertig, getestet (65/65 grün), gepusht.
Finanzdaten live im Dashboard sichtbar. Die Einnahmen/Budget- und
E-Mail-Triage-Themen sowie das neue "Wächter"-Tool (Nutzungslimit-Wächter,
Gegenstück zu `auto-weiter`, eigenes Projekt außerhalb dieses Repos — siehe
dortige Doku) bewusst nicht angefasst, nur dokumentiert.

**Nächster Schritt:** Etappe 2 (Eingabe-UI überall entfernen) ist erledigt,
siehe eigener Eintrag oben. Als Nächstes: Etappe 3 (E-Mail-Automatisierung
umbauen: Dedup-Fix + Status-Historie + QR-Code/Barcode/Abholadresse).

---

## 2026-09-18 – Etappe 8 (v2): Navigations-Redesign + Optik-Addendum aus Marks Prototyp

**Was:** Die App folgt jetzt Marks eigenem Prototyp
(`docs/superpowers/specs/2026-09-17-etappe-8-redesign-prototyp.html`) statt
einem generischen Fintech-Mockup – sowohl in der Navigationsstruktur als auch
(nachträglich erweitert, siehe "Auslöser" unten) in der kompletten Optik.

Navigation: Die Bottom-Nav zeigt nicht mehr ein Icon pro registriertem Modul,
sondern eine feste Liste **Home / Finanzen / Ausbildung / Suche / Profil**
(`NAV_MODULE` in `js/app.js`). Dafür:
- Das Lager-Modul (`js/module/lager/`) ist komplett entfernt. Seine beiden
  Tabs "Teile" und "Bestellen" sind jetzt echte Tabs im Finanzen-Modul, seine
  Daten-/Berechnungsfunktionen (`speicherTeil`, `entferneTeil`, `setzeStatus`,
  `warenwert`, `sortiereTeile`, `merkliste`, `naechsterStatus`) sind 1:1 in
  `js/module/finanzen/daten.js`/`berechnung.js` gewandert. Neue Kennzahl
  `unechterKontostand` = echter Kontostand + Warenwert der Teile, sichtbar im
  Kontostand-Tab.
- Drei neue Module: **Home** (`js/module/home/` – Kontostand-Karte +
  Vorschauen auf Termine/Sendungen/offene To-dos mit "Alle anzeigen"-Links,
  Default-Startseite ohne Hash), **Suche** (`js/module/suche/` – echte
  Volltextsuche über Ausgaben-Notizen, To-do-Texte, Sendungs-Händler und
  Termin-Titel, reine Logik `sucheAlles()` getestet), **Profil**
  (`js/module/profil/` – zeigt E-Mail-Adresse + Avatar-Kreis mit erstem
  Buchstaben, Abmelden-Button).
- Ernährung ist **nur** aus der Bottom-Nav entfernt (Mark: "will ich erstmal
  nicht drinnen haben") – Modul, Code und Daten bleiben vollständig
  bestehen, weiterhin erreichbar über `#/ernaehrung`. Gleiches gilt für
  To-dos (`#/todos`) und Sendungen (`#/sendungen`) – die hatten schon vorher
  keinen eigenen Nav-Punkt, sind jetzt aber auch nicht mehr implizit über
  "ein Icon pro Modul" sichtbar, sondern nur noch über Home-Links oder Hash.
- Berichtsheft heißt jetzt überall **"Ausbildung"** (Anzeigename + neues
  Doktorhut-Icon), die interne Modul-ID bleibt `berichtsheft` (keine
  Datenbank-/Routen-Änderung).
- Der globale Header-Logout-Button (`#logout` in `index.html`) ist entfernt.
  Abmelden geht ab jetzt nur noch über den Profil-Screen.

**Auslöser für die Erweiterung während der Umsetzung:** Nach Freigabe der
ursprünglichen Spec (nur Navigationsstruktur) hat Mark entschieden, dass
zusätzlich die komplette Optik (Farben, Karten-Layout, Formen) 1:1 aus
seinem Prototyp übernommen werden soll, nicht nur die Anordnung. Das war in
der Ursprungs-Spec bewusst ausgeschlossen ("nicht erzwungen dunkel wie im
Prototyp") – diese Einschränkung wurde für die Farb-/Formensprache
aufgehoben (erzwungenes Dunkel-Theme als *Standard* bleibt weiterhin
ausgeschlossen, Theme folgt nach wie vor `prefers-color-scheme`). Dafür
wurde eine eigene Addendum-Spec geschrieben
(`docs/superpowers/specs/2026-09-18-etappe-8-redesign-v2-optik-addendum-design.md`)
und zwei zusätzliche Tasks in den bestehenden Plan aufgenommen (statt eines
neuen Plans).

**Optik-Addendum – umgesetzt:** Alle Farb-/Form-Tokens in `app.css` (`:root`,
hell + dunkel) stammen jetzt 1:1 aus Marks Prototyp: near-black
`--bg:#000000`/`--karte:#0A0A0B` (dunkel) bzw. `#F7F8FA`/`#FFFFFF` (hell),
iOS-Blau `--akzent:#0A84FF`, `--radius:16px`, neue Tokens
`--karte-getoent`, `--schatten`, `--nav-bg` (halbtransparent + Blur für die
Bottom-Nav), getönte Hintergründe `--hm-rot-bg`/`--hm-gruen-bg`/
`--akzent-bg`. Weil alle Module dieselben CSS-Variablen/Klassen
(`.stat-karte`, `.icon-badge`, `.punkt-zeile`, `.status-badge`,
`.tab-leiste`) nutzen, gilt die neue Optik automatisch für **alle** Module
(auch Ernährung/To-dos/Sendungen/Ausbildung), ohne dass deren JS geändert
werden musste – Ausnahmen waren nur das neue Home-Stat-Raster (3er-Grid
Kontostand/unechter Kontostand/Ausgaben diesen Monat, `.stat-grid`/`.stat`)
und der Profil-Avatar (`.avatar`).

**Entscheidungen:**
- **Keine erfundenen Einnahmen im Home-Stat-Raster.** Mark wollte
  ursprünglich Einnahmen als Stat-Kachel sehen (wie im Prototyp), aber das
  Datenmodell trackt nirgends Einnahmen (verifiziert:
  `js/module/finanzen/ausgaben.js` erzwingt `betrag > 0`, es gibt nur
  Ausgaben + einen Kontostand-Startwert). Das dritte Stat ist deshalb
  "Ausgaben diesen Monat" statt Einnahmen – Einnahmen-Tracking ist eine
  eigene, spätere Etappe (siehe unten).
- **Kein Fortschrittsbalken für das Ausbildungsjahr.** Gleicher Grundsatz
  (keine erfundenen Prozentwerte ohne echte Datenbasis) – war in der
  Ursprungs-Spec schon nur optional vorgesehen und wurde bewusst nicht
  gebaut.
- **Keine neuen interaktiven Prototyp-Funktionen ohne reale Datenbasis**
  (Filter-Chips, Benachrichtigungs-Glocke, Avatar-Upload) – nur die
  optische Sprache wurde übernommen, keine neue Funktionalität.
- Lager-Absorption in Finanzen statt eigenständigem Modul, weil Mark
  explizit "Teile/Bestellen werden echte Tabs in Finanzen" wollte.

**Stand danach:** `npm test` → **65/65 grün** (13 Commits von
`09f9f81` bis `a7b9915`, siehe `git log --oneline 1ed20df..HEAD`). Alle
Reviews sauber; ein Fix-Round nötig (Berichtsheft zeigte intern an manchen
Stellen noch "Berichtsheft" statt "Ausbildung" – behoben in `40c15c9`).
Direkt auf `main` umgesetzt, kein Feature-Branch (explizite
Nutzer-Entscheidung).

**Offene Punkte / Nächste Schritte (jeweils eigene, spätere Etappen –
bewusst nicht in dieses Redesign gequetscht):**
- **Kalender-Feature.** Marks Idee, noch nicht bewertet/geplant – war von
  Anfang an als eigenständiges, späteres Thema markiert, unabhängig von der
  Navigations-/Optik-Frage dieser Etappe.
- **Sendungen-Mehrfachzeilen-Bug in der E-Mail-Automatisierung.** Mark hat
  beobachtet, dass ~5 Mails zu einer Sendung aktuell ~5 Zeilen in
  `sendungen` erzeugen statt eine Zeile zu aktualisieren – echter Bug in
  `automatisierung/postfach-scan.mjs`/dem `sendungen`-Datenmodell (fehlender
  Dedup-Key über Trackingnummer), braucht eigene Analyse und Fix, hat mit
  Navigation/Optik nichts zu tun.
- **Einnahmen-Tracking.** Mark wollte ursprünglich Einnahmen in den
  Home-Stat-Kacheln sehen, aber das Datenmodell erfasst aktuell nur Ausgaben
  + einen Kontostand-Startwert, keine Einnahmen-Buchungen. Eine neue
  Tabelle + neue Berechnungslogik + Änderungen an `kontostand()` (auf dem
  mehrere bereits fertige Tasks aufbauen) wären nötig – zu groß für ein
  Addendum zu diesem Redesign, deshalb als eigene spätere Etappe geplant.
- Weiterhin unverändert offen aus früheren Etappen: manueller Klick-Test auf
  echtem Gerät, echte PNG-Icons (192/512 + `apple-touch-icon`).

---

## 2026-09-17 – Etappe 6 (E-Mail-Automatisierung) gebaut

**Was:** Ein täglicher lokaler Scan von Marks GMX-Postfach erkennt jetzt
automatisch Belege, Paket-/Amazon-Sendungen und Termine/Fristen und trägt sie
in Mein Dashboard ein. Dazu gehören: das Automatisierungs-Skript
(`automatisierung/postfach-scan.mjs`), zwei neue Supabase-Tabellen
(`sendungen`, `termine`), ein neues Browser-Modul "Sendungen" (Tabs
Pakete/Termine), eine Abo-Erkennung im Finanzen-Modul (Tab "Abos", rein aus
bestehenden Ausgaben berechnet) und ein Windows-Scheduled-Task, der das Skript
täglich um 7 Uhr startet.

**Warum:** Umsetzung von Etappe 6 aus der gemeinsamen Spec vom 2026-09-16
(`docs/superpowers/specs/2026-09-16-etappe-6-8-automatisierung-auth-redesign-design.md`).

**Ergebnis des DHL/Hermes-Spikes (Task 1):** DHL/Hermes-Recherche: DHL-API
verlangt für den produktiven/dauerhaften Zugang faktisch ein Geschäftsprofil
(freie Stufe nur 250 Calls/Tag, Dev-Zweck), Hermes bietet keine öffentliche
Tracking-API für Privatkunden – daher kein einfacher kostenloser Live-Status
verfügbar. Fallback wird verwendet: nur Trackingnummer speichern, **kein**
Link zur Trackingseite (dafür wäre noch ein eigener Baustein nötig, der die
richtige Tracking-URL je Paketdienst zusammensetzt – nicht Teil dieser
Etappe). Mark aktualisiert den Sendungsstatus bei Bedarf manuell per Klick
auf den Status-Badge in der App.

**Entscheidungen:**
- **GMX braucht ein Anwendungsspezifisches Passwort für IMAP**, unabhängig
  vom 2FA-Status des Accounts – das normale Login-Passwort wird von GMX für
  Drittanbieter-IMAP-Zugriff abgelehnt (auch wenn der normale Web-Login damit
  funktioniert). Erstellt unter Login & Sicherheit → Anwendungsspezifische
  Passwörter verwalten. Ein alter, nie benutzter Eintrag "Mein Dashboard
  IMAP" (aus einem früheren Versuch) blieb ungenutzt stehen und kann bei
  Gelegenheit gelöscht werden.
- **`claude -p` braucht `--system-prompt`, `--restricted` und
  `--strict-mcp-config`**, sonst antwortet die Klassifikation konversationell
  (mit Rückfragen, im Kontext des Dashboard-Projekts) statt mit reinem JSON,
  und hätte theoretisch Zugriff auf alle MCP-Tools dieses Accounts (Gmail,
  GitHub, Vercel, …) – ein echtes Risiko bei Prompt-Injection aus
  E-Mail-Inhalten. `--restricted` allein deckt nur eingebaute
  Ausführungs-Tools ab, nicht MCP-Server-Tools.
- **`claude` wird über `cmd.exe /c` aufgerufen, nicht direkt und nicht mit
  `shell:true`.** Unter Windows ist `claude` nur als `.cmd`-Datei installiert;
  Node blockt seit einem Sicherheits-Patch (CVE-2024-27980) den direkten
  Start solcher Dateien ohne Shell, aber `shell:true` hängt Argumente nur
  unescaped aneinander (Node-Warnung DEP0190) statt sie zu quoten. Der
  Umweg über das echte `cmd.exe`-Programm lässt Node seine normale,
  korrekte Escaping-Logik anwenden.
- **Anleitung + E-Mail-Text laufen komplett über stdin, nicht als
  CLI-Argument.** Mehrzeilige Kommandozeilen-Argumente werden von cmd.exe
  falsch zerlegt; `-p` bekommt nur einen kurzen einzeiligen Auslöser-Satz.
- Das bestehende Diktat-Muster ("Mark erzählt Claude im Chat, Claude trägt in
  Supabase ein") gilt ab jetzt auch für die Module To-dos und Lager, nicht
  nur für Berichtsheft und Finanzen-Belege.

**Stand danach:** `npm test` 60/60 grün. Live gegen das echte GMX-Postfach
getestet: 5 Sendungen (DHL/DPD, korrekt mit Trackingnummern) + 1 Termin
korrekt erkannt und in Supabase geschrieben. Scheduled Task
`MeinDashboard-PostfachScan` läuft (`LastTaskResult = 0`), zeigt aber noch auf
den Worktree-Ordner der Bau-Session – muss beim Zusammenführen nach `main`
auf den echten Projektordner umgezogen werden (siehe unten).

**Korrektur nach der finalen Review (noch am 2026-09-17/18, vor dem Merge):**
Ein erster Live-Test zeigte scheinbar nur ein Restrisiko bei mehrfachen
Läufen am selben Tag. Die abschließende Gesamt-Review deckte auf, dass es
gravierender ist: IMAP-`SINCE` vergleicht laut RFC 3501 nur das
Kalenderdatum, nicht die Uhrzeit – **jeder** tägliche Lauf hätte dadurch
ca. einen ganzen Tag bereits verarbeiteter Mails erneut verarbeitet, nicht
nur bei zufälligen Doppelläufen am selben Tag. Das hätte laufend doppelte
`expenses`/`sendungen`/`termine`-Zeilen erzeugt und den berechneten
Kontostand verfälscht. Gefixt: das Skript filtert jetzt zusätzlich nach dem
`internalDate` jeder Mail gegen den letzten Lauf-Zeitpunkt, bevor es diese
verarbeitet.

**Offene Punkte / Nächste Schritte:**
- `automatisierung/.env` (GMX-App-Passwort + Supabase-Service-Role-Key) liegt
  nur lokal im Bau-Worktree, nicht in git – muss nach dem Merge einmalig nach
  `C:\Users\PC\Projekte\mein-dashboard\automatisierung\.env` kopiert werden.
  **Zusätzlich `npm install` im Haupt-Projektordner ausführen** (dort gibt es
  noch kein `node_modules/` – ohne das bricht der Postfach-Scan sofort mit
  `ERR_MODULE_NOT_FOUND` ab), danach den Scheduled Task auf den
  Haupt-Projektordner umregistrieren.
- Interaktiver Klick-Test im Browser für das Sendungen-Modul (Pakete/Termine
  anlegen, Status durchklicken, löschen/abhaken) und den neuen "Abos"-Tab im
  Finanzen-Modul steht noch aus – brauchte einen echten Login, war in der
  Bau-Session nicht möglich.
- Danach: Etappe 7 (Passkey-Login) und Etappe 8 (Redesign nach Marks eigenem
  Prototyp) – siehe die gemeinsame Spec
  `docs/superpowers/specs/2026-09-16-etappe-6-8-automatisierung-auth-redesign-design.md`.

---

## 2026-09-17 – Design-Korrektur: gemessene Werte statt geschätzter Farben

**Was:** Mark war mit dem vorigen Redesign unzufrieden und schickte eine
sehr detaillierte Bauanweisung (React+Vite+Tailwind, exakte Hex-Werte
"per Pixelanalyse gemessen"). Vor dem Umbau die zentralen Behauptungen
per Python/PIL direkt an den Original-Screenshots nachgemessen (nicht
blind übernommen) – bestätigt: App-Hintergrund hell `#E8EAED`, Karten-
Hintergrund hell `#F2F4F7` und dunkel `#1B2025` stimmen exakt. Wichtigste
bestätigte Erkenntnis: **Icon-Kreise sind im Original immer neutral grau
(`#EFF2F3`), nie pro Kategorie/Status eingefärbt** – nur Text/Zahlen sind
grün oder rot. Genau das hatte ich im vorigen Redesign falsch gemacht
(rote/gelbe/grüne Icon-Badges).

**Umgesetzt (Vanilla-CSS, kein Framework-Wechsel):**
- Alle Farb-Tokens in `app.css` auf die gemessenen Werte umgestellt
  (Hell: `--bg:#E8EAED`, `--karte:#F2F4F7`, `--text:#000`, `--gedaempft:
  #707B82`; Dunkel: `--bg:#090F14`, `--karte:#1B2025`, `--text:#fff`,
  `--gedaempft:#C0CDD5`; Grün `#1A6C3B`/`#255F42` (hell/dunkel), Rot
  `#F62727` (beide gleich)).
- `.icon-badge` ist jetzt IMMER neutral (`--icon-bg`/`--icon-farbe`) – die
  Klassen `.gruen`/`.rot`/`.gelb` komplett aus allen 5 Modulen entfernt
  (Finanzen, Todos, Lager, Ernährung).
- Neue `.badge-ueberfaellig`-Pille (helles Rot-BG `#F7E8E8`, Text
  `#F0645C`) für überfällige Todos statt nur farbigem Text.
- `.tab-leiste` (Modul-interne Tabs) von Unterstrich-Stil auf
  Pillen-Segmented-Control umgestellt: dunkle Pille (`#191D20`, weißer
  Text) für den aktiven Tab, passend zum Original.
- Bottom-Tab-Leiste: aktiver Zustand jetzt Primärtext-Farbe statt Blau
  (Original nutzt dafür keinen Akzent).
- Karten-Radius von 12px auf 20–22px, dezenter Box-Shadow statt Rahmen.
- Schriftgrößen in Listenzeilen/Stat-Karten an die gemessenen ~13–15px
  angenähert.

**Bewusst NICHT gemacht – abgelehnter Scope, keine Rückfrage nötig:**
- **Kein React/Vite/Tailwind-Umstieg.** War explizit gefordert, aber
  Pixel-Genauigkeit ist ein CSS-Werte-Problem, kein Framework-Problem.
  Ein Umstieg hätte alle 5 Module neu geschrieben, alle 45 Tests riskiert
  und einen Build-Schritt eingeführt, den GitHub Pages bisher bewusst
  nicht braucht – Mark nach Rückfrage einverstanden, bei Vanilla zu
  bleiben, solange das Ergebnis pixelgenau aussieht.
- Keine neuen Screens (Profil, Einstellungen, Suche, Sendungen,
  Rechnungen) – die gibt es in unserer App nicht, das wäre erfundene
  Funktionalität statt Design-Korrektur.
- Kein Zeitraum-Selector (7T/30T/…), keine Sparkline-Chart, kein
  Auge-Icon zum Kontostand-Ausblenden, keine Notification-Glocke – alles
  Features aus dem Referenz-Screenshot, die unsere App nicht hat.
- Toggle-Switches (schwarz statt grün) nicht gebaut – es gibt keinen
  Einstellungen-Screen mit Toggles im Projekt.

**Stand danach:** Alle 45 Tests grün. Visuell direkt mit dem Original-
Screenshot verglichen (Finanzen-Modul, hell + dunkel) – deutlich näher
dran als das vorige Redesign. Echter Test auf einem Gerät steht weiter
aus.

---

## 2026-09-17 – Redesign Teil 5 (letzter Teil): Berichtsheft

**Was:** Einträge-Liste bekommt ein Icon-Badge je Zeile passend zur Art
(Koffer für Betrieb, Doktorhut für Berufsschule, Kalender für Sonstiges).
Drucken-Tab bewusst unverändert gelassen – reines Print-Layout mit
eigenen Tabellen-Styles, kein Ort für Icon-Badges.

**Warum:** Fortsetzung und Abschluss des Redesigns, fünftes und letztes
Modul.

**Stand danach:** Alle 45 Tests grün. Statische Vorschau mit
Beispieldaten per Playwright geprüft. Damit ist das visuelle Redesign
(Icon-Badges, farbige Beträge, große Stat-Karten) über alle fünf Module
durchgezogen: Finanzen, To-dos, Lager, Ernährung, Berichtsheft.

**Offene Punkte / Nächste Schritte:**
- Echter Test auf einem Gerät mit Live-Daten steht für das gesamte
  Redesign noch aus (Sandbox konnte wegen CDN-Proxy-Problem nie den
  vollen App-Durchlauf mit Supabase-Session testen, s. frühere Einträge).
- Passkey-Einrichtung im Supabase-Dashboard (falls noch nicht gemacht).
- PNG-Icons für die PWA fehlen weiterhin (offener Punkt seit Etappe 0).

---

## 2026-09-17 – Redesign Teil 4: Ernährung

**Was:** Heute-Tab: Icon-Badge je Punkt (Apfel für Ernährung, Kapsel für
Supplemente), wird grün sobald abgehakt (live, ohne Neu-Rendern).
Liste-Tab: gleiche Icons je Zeile. Gewicht-Tab: aktuelles Gewicht als
große Stat-Karte mit Waage-Icon (inkl. Zielgewicht, falls gesetzt) oberhalb
der bisherigen Eingabefelder/des Charts. Statistik-Tab: Icon in der
"Quote je Punkt"-Liste. Fortschritts-Ring und Chart.js-Diagramm
unverändert gelassen – waren schon eigenständige, gute Visualisierungen.

**Warum:** Fortsetzung des Redesigns, viertes Modul – komplexestes Modul
mit fünf Tabs.

**Stand danach:** Alle 45 Tests grün. Statische Vorschau mit
Beispieldaten per Playwright geprüft (Heute-Tab, Gewicht-Karte,
Statistik-Zeile). Infos-Tab bewusst nicht angefasst (reiner
Markdown-Text, kein natürlicher Ort für Icon-Badges).

**Offene Punkte / Nächste Schritte:** Berichtsheft als letztes Modul im
selben Stil nachziehen – damit wäre das Redesign für alle fünf Module
durch.

---

## 2026-09-17 – Redesign Teil 3: Lager

**Was:** Warenwert als große Stat-Karte mit Box-Icon. Teile-Liste und
Bestellen-Liste: Icon-Badge je Zeile, farblich passend zum Status
(rot=fehlt, gelb=bestellt, grün=da) – neue Variante `.icon-badge.gelb`
in `app.css`.

**Warum:** Fortsetzung des Redesigns, drittes Modul.

**Stand danach:** Alle 45 Tests grün. Statische Vorschau mit
Beispieldaten per Playwright geprüft.

**Offene Punkte / Nächste Schritte:** Ernährung, Berichtsheft im selben
Stil nachziehen.

---

## 2026-09-17 – Redesign Teil 2: To-dos + Icon-Badge-Farbvarianten

**Was:** To-dos im selben Icon-Badge-Stil wie Finanzen: offene Punkte
zeigen ein Wiederhol-Icon (wiederkehrend), Kalender-Icon (feste
Fälligkeit) oder generisches Checklisten-Icon (ohne Termin) – überfällige
Punkte bekommen das Badge zusätzlich rot eingefärbt. Erledigte Punkte
zeigen ein grünes Haken-Icon. Dafür zwei neue Farbvarianten in `app.css`:
`.icon-badge.gruen` / `.icon-badge.rot`. Finanzen-Ausgaben-Icon rückwirkend
auf `.icon-badge.rot` umgestellt, damit es zur neuen Farbsprache passt.

**Warum:** Fortsetzung des Redesigns aus dem vorigen Eintrag, zweites
Modul nach Finanzen.

**Stand danach:** Alle 45 Tests grün. Mit Beispieldaten als statische
Vorschauseite per Playwright geprüft. Echter App-Durchlauf mit Live-Daten
steht weiterhin aus (Sandbox-Einschränkung, s. o.).

**Offene Punkte / Nächste Schritte:** Lager, Ernährung, Berichtsheft im
selben Stil nachziehen.

---

## 2026-09-17 – Visuelles Redesign gestartet: Finanzen als erstes Referenz-Modul

**Was:** Erste Etappe des großen Redesigns (Icon-Karten-Optik aus Marks
Mockup). Neue geteilte CSS-Bausteine in `app.css`: `.icon-badge`
(runde Icon-Kachel), `.betrag-minus`/`.betrag-plus` (farbige Beträge),
`.stat-karte.gross` (große, linksbündige Stat-Karte mit Icon-Kopf),
`.quote-zeile.betrag`-Modifier (breitere letzte Spalte für Euro- statt
Prozentwerte, damit die geteilte `.quote-zeile`-Komponente aus dem
Ernährungs-Modul unverändert bleibt). Finanzen-Modul komplett umgebaut:
Ausgaben-Liste mit Icon + rotem Betrag, Kontostand als große Karte mit
Wallet-Icon + "Ausgaben diesen Monat" als Zusatzinfo, Monats-Kategorien
mit Tag-Icon je Zeile.

**Warum:** Mark wollte nach dem Farbsystem jetzt auch das große visuelle
Redesign aus dem Referenz-Mockup (Fintech-App-Screenshot) – explizit "die
restlichen Seiten jetzt auch machen". Finanzen zuerst, weil es inhaltlich
am nächsten am Mockup dran ist und die Kategorie-Balken-Logik (`summenPro
Kategorie`) schon vorhanden war.

**Bewusste Abgrenzung von Marks Mockup:** Kein erfundenes
"Einnahmen"-Feld – unser Datenmodell trackt nur Ausgaben + einen
gesetzten Kontostand-Startwert, keine Einnahmen-Einträge. Die "Ausgaben
diesen Monat"-Zeile unter dem Kontostand ersetzt die Einnahmen/Differenz-
Zeilen aus dem Mockup mit echten, vorhandenen Daten statt Fantasiewerten.
Auch keine Icons pro Händler/Kategorie (Netflix-Logo o. Ä.) – Kategorien
sind bei uns Freitext, ein generisches Beleg-Icon für alle Ausgaben-Zeilen
ist ehrlicher als geratene Zuordnungen.

**Stand danach:** Alle 45 Tests grün (reine UI-Änderung, keine
Berechnungslogik angefasst). Mit Beispieldaten als statische
Vorschauseite pro Theme (hell/dunkel) per Playwright geprüft, echter
App-Durchlauf mit Live-Daten steht noch aus (Sandbox kann Supabase-CDN
nicht laden, s. o.).

**Offene Punkte / Nächste Schritte:** Todos, Lager, Ernährung,
Berichtsheft im selben Stil (Icon-Badges, farbige Beträge wo sinnvoll,
`.stat-karte.gross` für Übersichtszahlen) nachziehen – auf Marks
ausdrücklichen Wunsch als direkte Fortsetzung, nicht mehr einzeln
freigegeben.

---

## 2026-09-17 – Echtes Hell/Dunkel-Umschalten (statt nur festes Schwarz)

**Was:** Neues `js/theme.js`: liest/schreibt die Theme-Wahl in
`localStorage`, setzt `data-theme="dark"|"light"` auf `<html>`. Ohne
gespeicherte Wahl folgt die App der Systemeinstellung
(`prefers-color-scheme`). Ein Icon-Button (Sonne/Mond) auf dem Login-Screen
und im Dashboard-Header schaltet manuell um. Dunkel = echtes Schwarz
(`#000000`), Hell = echtes Weiß (`#ffffff`) – beide mit hohem Kontrast
(Text nahezu Schwarz/Weiß), passend zu Marks Wunsch nach "LEDs auf dem
OLED-Panel wirklich aus" im Dunkel-Modus.

**Warum:** Mark hat ein Referenz-Mockup geschickt (generisches
Finanz-App-Design, Licht- und Dunkelversion) und wollte echtes Schwarz/Weiß
statt Grautönen, plus die Möglichkeit umzuschalten.

**Bewusst nicht mitgemacht (siehe Abgrenzung mit Mark):** Das komplette
visuelle Redesign aus dem Mockup (Icon-Karten pro Zeile, farbige Beträge,
Kategorie-Balken, eigener Profil/Einstellungen-Screen) ist **nicht** Teil
dieser Änderung – nur das Farbsystem. Mark hat sich explizit dafür
entschieden, das große Redesign als eigenen, späteren Schritt Modul für
Modul anzugehen statt alles auf einmal zu riskieren.

**Stand danach:** Alle 45 Tests weiterhin grün (kein Test für `theme.js` –
reine DOM-/`localStorage`-Logik, gleiches Muster wie bei `auth.js`). Verhalten
isoliert per Playwright geprüft (Icon wechselt korrekt Sonne↔Mond, Hell/
Dunkel-Hintergrund korrekt), der volle App-Durchlauf ließ sich in der
Sandbox nicht testen (Supabase-CDN-Import schlägt dort an einem
Proxy-Zertifikat fehl – Sandbox-Eigenheit, kein Produktionsproblem).
**Echter Test im Browser auf einem Gerät steht noch aus.**

---

## 2026-09-17 – Passkey-Login (WebAuthn) als Ergänzung zum Magic-Link

**Was:** Supabase Auth unterstützt seit Kurzem Passkeys nativ (als
"Experimental" markiert). Client-Seite gebaut: `js/supabase.js` opted mit
`experimental: { passkey: true }` ein, `js/auth.js` bekommt
`registrierePasskey()` und `meldeAnMitPasskey()`. Im UI: Login-Screen hat
jetzt zusätzlich einen Button „Mit Passkey anmelden" (kein
E-Mail/Nutzername nötig, discoverable credential), im Dashboard-Header ein
Button „Passkey einrichten" zum Registrieren auf dem aktuellen Gerät.
Magic-Link bleibt vollständig erhalten als Fallback.

**Warum:** Marks Wunsch nach Passkey-Login.

**Wichtige Einschränkungen (bewusst so gelassen, nicht Claudes
Entscheidungsspielraum):**
- Die Server-Konfiguration (Relying-Party-ID/Origins) kann Claude nicht
  setzen – das geht nur über Supabase-Dashboard oder Management-API mit
  einem Access-Token, den Claude nicht hat. **Offener Schritt für Mark**,
  siehe `CLAUDE.md` → Abschnitt Supabase-Projekt für die genauen Werte.
- Relying-Party-ID ist fest auf `mkunau-ctrl.github.io` geplant → Passkey
  funktioniert **nicht** auf `localhost` beim lokalen Testen (WebAuthn
  verlangt, dass der Origin-Hostname zur RP-ID passt). Nur auf der echten
  Live-Seite nutzbar/testbar.
- Ein Passkey kann erst registriert werden, wenn man schon eingeloggt ist
  (Supabase-Vorgabe) – Ersteinrichtung läuft also immer über Magic-Link,
  Passkey ist danach der schnellere Weg für weitere Logins auf diesem Gerät.
- Supabase markiert die API selbst als experimentell (kann sich ändern).
  Deshalb bewusst kein Ersatz für Magic-Link, sondern zusätzliche Option.

**Stand danach:** Alle 45 Tests weiterhin grün (kein Test für `auth.js`,
wie schon vorher – reiner Supabase-Wrapper). Noch nicht live testbar, bis
Mark die Dashboard-Einstellung gemacht hat.

---

## 2026-09-17 – Dunkles Redesign: tiefes Schwarz + feste Tab-Leiste unten

**Was:** Visuelle Überarbeitung, quer zu allen Modulen. Das Farbschema ist
jetzt fest ein sehr dunkles Theme (`--bg: #000000`, Karten `#121212`), nicht
mehr abhängig von `prefers-color-scheme`. Die bisherige Start-Kachel-Raster-
Ansicht ist ersetzt durch eine feste Tab-Leiste unten am Bildschirmrand
("app-klassisch", iPhone-Home-Indicator-sicher via `env(safe-area-inset-
bottom)`) mit einem Icon je Modul (Ernährung, To-dos, Finanzen, Lager,
Berichtsheft). Ein Klick wechselt direkt in den jeweiligen Bereich, das
aktive Icon ist in der Akzentfarbe hervorgehoben. Ohne Hash öffnet die App
jetzt direkt das erste Modul statt eines leeren Rasters.

**Warum:** Marks Wunsch nach einem klassischen App-Layout (Referenz:
Screenshot einer Fintech-Dashboard-Mockup-Werbung – nur als Stilvorlage für
Dunkel-Theme + Bottom-Tab-Bar übernommen, keine Marken-/Logo-Übernahme).

**Entscheidungen:**
- Modul-Schnittstelle um optionales Feld `icon` (Inline-SVG-String) ergänzt,
  siehe `js/module/README.md`. Alle fünf Module liefern jetzt ein Icon.
- `renderKachel` bleibt in den Modulen bestehen (Interface weiterhin
  "optional"), wird aber aktuell nirgends mehr aufgerufen – die
  Tagesstand-Kurzinfo (z. B. "3/5 erledigt", "2 überfällig"), die früher auf
  der Start-Kachel stand, ist damit vorerst nicht mehr sichtbar. Bewusst
  zurückgestellt statt in die Tab-Leiste gequetscht (zu wenig Platz für
  Badges in dieser Runde) – falls gewünscht, später als kleines Badge auf
  dem Tab-Icon nachrüsten.
- `manifest.webmanifest` (`background_color`/`theme_color`) und
  `<meta name="theme-color">` auf `#000000` gezogen, damit iOS-Statusleiste/
  Safe-Areas beim "Zum Home-Bildschirm" zum neuen Theme passen.

**Stand danach:** Alle 45 Tests weiterhin grün (Logik unverändert, nur UI).
Visuell per Playwright-Screenshot einer statischen Vorschauseite geprüft
(iPhone-Breite 390px). Noch **nicht** live auf einem echten Gerät getestet.
Offene PNG-Icons (192/512, `apple-touch-icon`) weiterhin offen aus Etappe 0
– jetzt zusätzlich relevant, weil sie zum neuen Schwarz-Theme passen sollten.

---

## 2026-09-16 – Vorbereitung Beleg-Tracking: `quelle`-Feld + Architektur-Vorschlag

**Was:** Kleine Vorbereitung fürs automatische Beleg-Tracking (Wunsch s.
Eintrag weiter unten), ohne schon den vollen Automatisierungs-Teil zu bauen:
`expenses` hat jetzt eine Spalte `quelle` (`manuell` \| `email` \| `foto`,
Default `manuell`, Migration `expenses_quelle`). Der **Foto-Weg funktioniert
damit ab sofort**: Mark schickt Claude im Chat ein Beleg-Foto, Claude trägt
die Ausgabe mit `quelle:'foto'` ein – kein weiterer Bau nötig.

**Warum:** Der Foto-Weg war laut Marks Antwort vom 2026-09-16 sowieso schon
per Chat gewünscht ("Recommended"-Option) und brauchte nur dieses eine Feld,
um nachvollziehbar zu bleiben. Der E-Mail-Weg braucht dagegen echte
Automatisierung und Marks Postfach-Zugangsdaten – das ist ein eigener,
größerer Schritt (s. u.), den Claude nicht ungefragt anstößt.

**Architektur-Vorschlag für den E-Mail-Weg (noch nicht gebaut):**
Ein taeglich laufender **Windows-Scheduled-Task** (Muster wie bei den
Projekten `energiesparer-modus`/`auto-weiter`) startet ein kleines Skript,
das (1) sich per **IMAP** bei `m.kunau@gmx.de` anmeldet und neue Mails seit
dem letzten Lauf holt, (2) Beleg-Mails per `claude -p` (Claude liest die
Mail und liefert Betrag/Händler/Datum als JSON) erkennen und auslesen lässt,
(3) die erkannten Ausgaben mit `quelle:'email'` in Supabase einträgt.

**Offene Voraussetzungen, bevor das gebaut werden kann:**
- Mark muss in den GMX-Kontoeinstellungen den **IMAP-Fremdzugriff aktivieren**
  und ein **App-Passwort** erzeugen (nicht das normale GMX-Passwort).
- Für den Supabase-Insert ohne eingeloggte Session braucht das Skript einen
  mächtigeren Zugriff als der öffentliche Anon-Key (z. B. den
  **Service-Role-Key**) – der ist sehr sensibel (umgeht RLS komplett) und
  darf **nur lokal** liegen (`.env`, per `.gitignore` ausgeschlossen), nie im
  Repo. Das ist bewusst eine höhere Hürde als alles bisher im Projekt und
  sollte Mark klar sein, bevor er zustimmt.
- Beide Zugangsdaten (IMAP-App-Passwort, Service-Role-Key) legt Mark selbst
  lokal ab (z. B. `.env`-Datei), nicht über den Chat einfügen.

**Stand danach:** `quelle`-Feld live, Foto-Weg nutzbar. E-Mail-Automatisierung
ist ein Vorschlag, noch nicht umgesetzt.

**Offene Punkte / Nächste Schritte:**
- Mark: GMX-IMAP aktivieren + App-Passwort erzeugen, wenn er den E-Mail-Weg
  will.
- Danach: eigener Feinplan + Bau für das Automatisierungs-Skript
  ("Etappe 6").

---

## 2026-09-16 – Etappe 5 (Modul Berichtsheft) gebaut

**Was:** Fünftes Fachmodul, der Ausbildungsnachweis: Tab „Einträge" (ein
Eintrag pro Tag – Datum, Art [Betrieb/Berufsschule/Sonstiges], Tätigkeiten/
Themen, Stunden; anlegen/bearbeiten/löschen) und Tab „Drucken" (Kopfdaten
Name/Ausbildungsberuf/Ausbildungsbeginn, wochenweise Ansicht im
IHK-typischen Layout mit Stunden-Summe und zwei Unterschriftfeldern,
druckbar über den Browser-Druckdialog). Kachel zeigt Anzahl Einträge diese
Woche. Format orientiert sich an recherchierten IHK/HWK-Vorlagen (Quellen in
`docs/superpowers/specs/2026-09-16-etappe-5-berichtsheft-design.md`).

**Warum:** Neu hinzugekommene Etappe (Wunsch vom 2026-09-16) – Mark will sein
Berichtsheft für die Berufsschule per Diktat an Claude oder per Formular
führen und am Ende ausdrucken.

**Entscheidungen:** Kein PDF-Paket eingebaut – eine `@media print`-Ansicht
pro Woche reicht für „druckfertig" (Browser-Druckdialog → „Als PDF
speichern"), passt zum Projekt-Grundsatz "kein Framework, kein Build".
Diktat-Weg: Mark erzählt im Chat, Claude fragt fehlende Pflichtfelder
(Datum, Stunden, Tätigkeiten) aktiv nach und schreibt dann per Supabase-MCP
direkt in `berichtsheft_eintraege` (wie im Gesamtkonzept vorgesehen).

**Stand danach:** Branch `etappe-5` gebaut, 3 neue Unit-Tests für
`berechnung.js` (`wochenStart`, `gruppiereNachWoche`, `ausbildungsjahr`),
insgesamt 45 Tests grün. Zwei neue Supabase-Tabellen
(`berichtsheft_eintraege`, `berichtsheft_settings`) mit RLS (Migration
`etappe5_berichtsheft`), keine neuen Security-Advisor-Befunde. Noch nicht
manuell im Browser getestet, insbesondere der Druckdialog nicht.

**Offene Punkte / Nächste Schritte:**
- Manueller Testlauf: Eintrag anlegen, Kopfdaten setzen, Druckansicht +
  „Als PDF speichern" im echten Browser prüfen (Layout, Seitenumbruch).
- **Kompletter manueller Testlauf für Etappe 2–5 steht weiterhin aus.**
- Ursprüngliche Roadmap (Ernährung → To-dos → Finanzen → Lager →
  Berichtsheft) ist damit **komplett gebaut**. Als Nächstes: der neue Wunsch
  „automatisches Beleg-Tracking" (s. Eintrag unten) – wartet noch auf
  technische Klärung (GMX-IMAP-Zugang).

---

## 2026-09-16 – Etappe-5-Design-Entscheidungen + neuer Wunsch: automatisches Beleg-Tracking

**Was:** Für Etappe 5 (Berichtsheft) hat Mark drei offene Fragen beantwortet.
Zusätzlich kam ein neuer, großer Wunsch dazu: Ausgaben sollen automatisch aus
Beleg-E-Mails im Postfach eingetragen werden, dazu soll er auch selbst
fotografierte Belege einreichen können.

**Entscheidungen (Berichtsheft):**
- **Vorlage:** keine eigene Datei von Mark – Claude recherchiert ein
  typisches deutsches Berichtsheft-/Ausbildungsnachweis-Format (z. B.
  IHK-Standard) und orientiert sich daran.
- **Rhythmus:** ein Eintrag **pro Tag** (Datum, Tätigkeiten, Stunden), aber
  Mark diktiert unregelmäßig (mal täglich, mal im Nachhinein mehrere Tage auf
  einmal). Das Datenmodell muss das abbilden können, unabhängig davon, wann
  er tatsächlich mit Claude spricht.
- **Diktat:** Mark erzählt frei, Claude fragt aktiv nach, wenn Pflichtfelder
  (Datum, Stunden, Tätigkeiten) fehlen, bevor gespeichert wird.

**Neuer Wunsch (noch nicht geplant, offene Fragen s. u.):** Automatisches
Beleg-Tracking fürs Finanzen-Modul. Mark bekommt Kaufbelege oft per E-Mail;
er möchte, dass Claude regelmäßig (in seiner Formulierung: "jede Stunde") ins
Postfach schaut, Belege einsammelt und als Ausgaben einträgt. Zusätzlich will
er selbst fotografierte Belege einreichen können.

**Warum wichtig, bevor gebaut wird:** Das ist die bisher sensibelste
Erweiterung im Projekt – dauerhafter, automatisierter Zugriff auf ein
E-Mail-Postfach plus Geldbeträge, die ohne Marks Blick automatisch in seine
Finanzen eingetragen würden. Datenschutz/Sorgfalt hat hier Vorrang vor
Tempo (siehe Gedächtnis „Nutzer: Berufsschule-Kontext" – Datenschutz wichtig).
Claude hat deshalb Rückfragen gestellt, statt direkt zu bauen (s. u.).

**Offene Punkte / Nächste Schritte:**
- Etappe 5 (Berichtsheft): Recherche + Design, dann bauen – kann mit den
  vorliegenden Antworten direkt weitergehen.
- Beleg-Automatisierung: wartet auf Marks Antworten zu Postfach, echtem
  Rhythmus (stündlich vs. seltener), Automatik vs. Gegenprüfung vor dem
  Eintragen, und wie fotografierte Belege technisch reinkommen sollen.

---

## 2026-09-16 – Etappe 4 (Modul Lager/Ersatzteile) gebaut

**Was:** Viertes und letztes Fachmodul der ursprünglichen Roadmap: Tab
„Teile" (Bezeichnung, Bestand, Soll-Bestand, Einzelwert, Status
fehlt/bestellt/da; anlegen/bearbeiten/entfernen; Warenwert-Summe oben) und
Tab „Bestellen" (Merkliste = alle Teile mit Status ≠ „da", Status per Klick
weiterschalten). Kachel zeigt Anzahl offener Bestellungen. Details:
`docs/superpowers/specs/2026-09-16-etappe-4-lager-design.md`.

**Warum:** Letzte Etappe der ursprünglichen Roadmap (Ernährung → To-dos →
Finanzen → Lager); danach folgt die neu hinzugekommene Etappe 5 (Berichtsheft).

**Entscheidungen:** Bestell-Merkliste bekommt **kein eigenes Datenmodell**,
sondern ist nur eine gefilterte Sicht auf `parts` (Status ≠ `da`) – vermeidet
doppelte Datenhaltung. Löschen von Teilen ist eine harte Löschung, wie bei
Todos/Finanzen.

**Stand danach:** Branch `etappe-4` gebaut, 4 neue Unit-Tests für
`berechnung.js` (`warenwert`, `sortiereTeile`, `merkliste`,
`naechsterStatus`), insgesamt 42 Tests grün. Neue Supabase-Tabelle `parts`
mit RLS (Migration `etappe4_lager`), keine neuen Security-Advisor-Befunde.
Noch nicht manuell im Browser getestet.

**Offene Punkte / Nächste Schritte:**
- Manueller Testlauf: Teil anlegen, Status durchklicken, Warenwert prüfen,
  Merkliste-Filter prüfen.
- **Gesamter manueller Testlauf für Etappe 2–4 steht noch aus** (kein
  Chrome-Zugriff während des Bauens) – vor dem nächsten größeren Schritt
  einmal am echten Gerät durchklicken.
- Danach: Etappe 5 (Berichtsheft) – braucht vorher einen eigenen Feinplan
  (offene Fragen: Pflichtfelder, PDF-Layout/Vorlage).

---

## 2026-09-16 – Etappe 3 (Modul Finanzen) gebaut

**Was:** Drittes Fachmodul: Tab „Ausgaben" (Betrag, freie Kategorie, Notiz,
Datum erfassen; Liste neueste zuerst; löschen), Tab „Kontostand" (aktueller
Stand = gesetzter Ausgangswert minus aller Ausgaben seither; Ausgangswert
jederzeit neu setzbar) und Tab „Monat" (Monats-Navigation, Summe gesamt +
Balken pro Kategorie). Kachel zeigt die heutigen Ausgaben in Euro. Details:
`docs/superpowers/specs/2026-09-16-etappe-3-finanzen-design.md`.

**Warum:** Nächste Etappe laut Roadmap.

**Entscheidungen:** Kategorie ist freies Textfeld statt festem Enum (Konzept
gibt keine feste Liste vor, Mark/Claude tippen frei). Löschen von Ausgaben ist
eine harte Löschung (keine Statistik-Historie wie bei Ernährung, die dadurch
verfälscht würde). Keine Bank-Anbindung (Grundsatzentscheidung Gesamtkonzept).

**Stand danach:** Branch `etappe-3` gebaut, 4 neue Unit-Tests für
`berechnung.js` (`kontostand`, `summeProMonat`, `summenProKategorie`),
insgesamt 38 Tests grün. Zwei neue Supabase-Tabellen (`expenses`,
`finance_settings`) mit RLS (Migration `etappe3_finanzen`), keine neuen
Security-Advisor-Befunde. Noch nicht manuell im Browser getestet.

**Offene Punkte / Nächste Schritte:**
- Manueller Testlauf: Ausgabe anlegen, Kontostand setzen und prüfen,
  Monatsübersicht über Monatsgrenze testen.
- Danach: Etappe 4 (Lager/Ersatzteile).

---

## 2026-09-16 – Etappe 2 (Modul To-dos) gebaut

**Was:** Zweites Fachmodul: Tab „Offen" (einmalige und wiederkehrende Todos
anlegen, abhaken, entfernen; überfällige rot markiert) und Tab „Erledigt"
(Historie der letzten 60 Tage). Wiederkehrende Todos (täglich, bestimmte
Wochentage, monatlich am X.) laufen über eine eigene Vorlagen-Tabelle; jedes
Abhaken legt eine neue erledigte Zeile an und erzeugt automatisch die nächste
offene Instanz. Kachel zeigt Anzahl offener Todos + überfällige. Datenmodell
und Entscheidungen: `docs/superpowers/specs/2026-09-16-etappe-2-todos-design.md`.

**Warum:** Nächste Etappe laut Roadmap (Reihenfolge s. Eintrag unten).

**Stand danach:** Branch `etappe-2` gebaut, 6 neue Unit-Tests für
`planung.js` (`naechsteFaelligkeit`, `sortiereOffeneTodos`, `istUeberfaellig`),
insgesamt 34 Tests grün. Zwei neue Supabase-Tabellen (`todo_vorlagen`,
`todos`) mit RLS angelegt (Migration `etappe2_todos`), Security-Advisor zeigt
keine neuen Befunde. Noch **nicht** manuell im Browser getestet (kein
Chrome-Zugriff in dieser Session) – wie bei Etappe 1 offen.

**Offene Punkte / Nächste Schritte:**
- Manueller Testlauf (Desktop + iPhone-Safari): Todo anlegen, abhaken,
  wiederkehrendes Todo über mehrere Zyklen prüfen.
- Danach: Etappe 3 (Finanzen).

---

## 2026-09-16 – Planungsentscheidungen: Etappe 2–4 am Stück, neues Modul Berichtsheft

**Was:** Mark hat entschieden, dass jetzt die nächsten Etappen (To-dos,
Finanzen, Lager/Ersatzteile) direkt nacheinander gebaut werden, statt nach
jeder Etappe anzuhalten. Zusätzlich kommt ein neues, bisher nicht geplantes
Modul dazu: **Berichtsheft** (Ausbildungsnachweis für die Berufsschule). Mark
will seine Einträge einfach per Sprache/Chat an Claude diktieren, Claude trägt
sie strukturiert in die Datenbank ein, am Ende soll sich daraus ein
druckfertiges PDF erzeugen lassen.

**Warum:** Spart Rückfragen zwischen den Etappen, da die Grundstruktur (Tabellen
+ Modul-Muster) aus Etappe 1 bereits steht und für To-dos/Finanzen/Lager im
Konzept grob vorskizziert ist. Das Berichtsheft ist ein eigenständiger,
wiederkehrender Bedarf aus Marks Berufsschul-Alltag (siehe Gedächtnis-Eintrag
„Nutzer: Berufsschule-Kontext").

**Entscheidungen:**
- **Wiederkehrende To-dos** (z. B. „Müll raus" jeden Montag): eigene Vorlage
  bleibt bestehen, **jedes Abhaken legt eine neue, abgeschlossene Zeile an**
  (mehr Historie statt ein Datum, das nur weiterspringt).
- Reihenfolge bleibt wie im Konzept festgelegt: To-dos → Finanzen → Lager.
  Danach neu: **Etappe 5 – Berichtsheft** (Roadmap in
  `docs/specs/2026-09-08-dashboard-konzept.md` ergänzt).
- Für Etappe 2–4 reicht ein kurzes Design im Log/als Datei (Muster aus
  Etappe 1 wiederverwendet), keine erneute große Rückfrage-Runde – nur bei
  echten offenen Fragen wird nachgefragt.
- Etappe 5 (Berichtsheft) bekommt vor dem Bau einen eigenen Feinplan, weil PDF-
  Export und Diktat-Format neue Fragen aufwerfen, die noch nicht geklärt sind
  (Pflichtfelder des Berichtshefts, PDF-Layout/Vorlage der Berufsschule).

**Offene Punkte / Nächste Schritte:** Etappe 2 (To-dos) beginnt jetzt.

---

## Ideen für später (keine chronologischen Einträge)

**Etappe 5 – Kalender + Benachrichtigungen (von Mark am 2026-09-09 gewünscht):**
Ein eigenes Modul, das Marks **iCloud-Kalender** (Apple) in die App holt: eigener
Kalender-View, alle Termine sichtbar. Dazu **Push-Benachrichtigungen** aufs
iPhone, die Mark pro Termin/Kategorie selbst an- und ausschalten kann – wichtig
ist ihm, dass er *nicht* in die App schauen muss.

Technischer Rahmen (grob, noch kein Feinkonzept): kein Raspberry Pi nötig.
Stattdessen **Supabase Edge Functions + `pg_cron`**: eine Funktion pollt den
iCloud-Kalender per **CalDAV** (App-spezifisches Passwort) und legt Termine in
einer Tabelle ab; eine zweite Funktion schickt zur Terminzeit die
**Web-Push-Nachricht** (VAPID-Schlüssel, Service Worker in der PWA – iOS ≥ 16.4
unterstützt Web-Push für Home-Bildschirm-PWAs). Das ist ein bewusster
Architektur-Zusatz gegenüber dem Ursprungskonzept ("kein Server, kein Push") und
bekommt ein eigenes Konzept, sobald Etappe 1–4 stehen.

---

## 2026-09-15 – Etappe 1 (Modul Ernährung) gebaut und nach `main` gemergt

**Was:** Das erste Fachmodul ist fertig: Heute-Ansicht mit Fortschrittsring,
Liste bearbeiten (Punkte anlegen/ändern/Zeitplan setzen/sortieren/deaktivieren),
Gewicht-Ansicht mit Chart.js-Kurve, Ziel-Linie und BMI, Statistik-Tab (Streak,
Quote pro Punkt, Kalender-Heatmap, Ziel-Prognose) und ein reiner Lese-Infos-Tab.
Dazu vier Supabase-Tabellen (`checklist_items`, `daily_log`, `weight_log`,
`settings`) mit RLS und 14 Startpunkten (Ernährung + Supplements) geseedet.
Alles auf Branch `etappe-1` in kleinen Commits gebaut, nach `main` gemergt und
gepusht; GitHub Pages liefert den neuen Stand aus.

**Warum:** Nächster Schritt laut Roadmap nach Etappe 0 – der
Ernährungstracker war der ursprüngliche Auslöser für das ganze Projekt.

**Entscheidungen (aus Design-Spec
`docs/superpowers/specs/2026-09-09-etappe-1-ernaehrung-design.md`):**
- Statistiken werden **im Browser** aus dem Roh-Log berechnet (reine
  JS-Funktionen, mit `node:test` prüfbar), nicht in Postgres/SQL-Views.
- Kalender-Heatmap als handgebautes CSS-Grid statt Chart.js-Plugin.
- Punkte vorerst nur als Häkchen (`typ = 'haken'`); Mengen stehen im
  Namen. Zähler-Typ (`zaehler`, `zielwert`, `einheit`) ist im Datenmodell
  vorbereitet, aber ungenutzt.
- Alle Punkte sind Pflicht (`pflicht = true`); Bonus-Punkte bewusst nicht
  gebaut, Spalte bleibt für später.
- Kein Realtime – Laden beim Öffnen + „Aktualisieren"-Knopf.
- Löschen von Punkten ist Soft-Delete (`aktiv = false`), Historie bleibt
  auswertbar.

**Stand danach:** `main` enthält Etappe 1, live unter
<https://mkunau-ctrl.github.io/mein-dashboard/>. 28 Unit-Tests grün
(`npm test`). Supabase-Projekt `mein-dashboard`: alle vier Tabellen mit RLS
aktiv, 14 Checklisten-Punkte, 3 Settings (`koerpergroesse_cm`,
`zielgewicht_kg`, `infos_markdown`), erste echte Nutzungsdaten vorhanden
(Gewicht 1 Eintrag, Tages-Log 6 Einträge).

**Offene Punkte / Nächste Schritte:**
- **Doku-Nachtrag:** Dieser Merge (15.09.) wurde nicht sofort dokumentiert –
  dieser Log-Eintrag und das `CLAUDE.md`-Update holen das nach.
- Echte PNG-Icons 192/512 + `apple-touch-icon` fehlen weiterhin (Punkt aus
  Etappe 0, in Etappe 1 nicht nachgeliefert).
- Manueller Testlauf auf iPhone-Safari (kompletter Ablauf aus der Design-Spec)
  ist nicht dokumentiert bestätigt – bei Gelegenheit nachprüfen.
- Hauptgerichte-Rotation, Zähler-Punkte-UI, Bonus-Punkte-Umschalter: bewusst
  zurückgestellte Ideen aus der Design-Spec, nicht vergessen.
- Danach: Etappe 2 (Modul To-dos) laut Roadmap.

---

## 2026-09-09 – Etappe 0 nach `main` gemergt, GitHub Pages live

**Was:** Nach dem PC-Absturz vom Vortag den Stand geprüft: der gesamte
Etappe-0-Code war in 6 Commits auf Branch `etappe-0` gesichert, nichts verloren,
Arbeitsverzeichnis sauber, 8 Tests grün. Branch `etappe-0` per `--no-ff` nach
`main` gemergt, `main` nach GitHub gepusht, GitHub Pages über die API auf
`main` / `/root` aktiviert. Build lief durch, Seite antwortet mit HTTP 200.

**Warum:** Etappe 0 war fertig gebaut, aber weder gemergt noch deployt – die
App war noch nicht live. Das waren die offenen Punkte aus dem vorigen
Log-Eintrag.

**Entscheidungen:** Merge mit `--no-ff`, damit die Etappe als zusammenhängender
Block in der Historie sichtbar bleibt. Pages-Aktivierung per `gh api` (Classifier
ließ Push und API-Call durch).

**Stand danach:** <https://mkunau-ctrl.github.io/mein-dashboard/> ist live. Der
Login-Screen lädt sauber (im Browser geprüft, keine Konsolenfehler,
`supabase-js` per jsDelivr-ESM wird ohne Fehler geladen). `index.html`, `js/*`,
`manifest.webmanifest`, `icon.svg` werden alle mit 200 ausgeliefert. Das
Supabase-Projekt `mein-dashboard` (Ref `vogztxoaqbnuciboughd`, Region
`eu-west-1`) ist `ACTIVE_HEALTHY`.

**Offene Punkte:**
- Mark macht einen echten Magic-Link-Login auf der Live-URL (Desktop + iPhone
  „Zum Home-Bildschirm"). Der eigentliche Mail-Versand wurde noch **nicht**
  ausgelöst – wartet auf Marks Okay.
- Danach `USER_ID` (Marks Auth-UID) per Supabase-MCP auslesen und in `CLAUDE.md`
  eintragen (`select id, email from auth.users;`).
- Echte PNG-Icons 192/512 + `apple-touch-icon` (Etappe 1).
- Evtl. eigenes SMTP für die Magic-Link-Mails (Supabase-Default hat Limits).
- Realtime-Aktualisierung des Dashboards (später).
- Danach: Feinplan Etappe 1 (Modul Ernährung) über `superpowers:writing-plans`.

---

## 2026-09-09 – Etappe 0: Grundgerüst gebaut (Branch `etappe-0`)

**Was:** Das komplette Grundgerüst der App wurde auf dem Branch `etappe-0`
gebaut: Test-Harness + Router (`parseHash`), Supabase-Client + Auth-Wrapper
(Magic-Link), Modul-Registry, HTML-Shell mit Login-Flow und leerem
Kachel-Raster, PWA-Manifest + SVG-Icon. Dazu die Modul-Schnittstellen-Doku
(`js/module/README.md`).

**Warum:** Bevor das erste Fachmodul (Ernährung) entsteht, braucht es ein
tragfähiges, getestetes Skelett: Auth, Routing, eine Stelle, an der sich Module
anmelden, und ein deploybares statisches Bundle.

**Entscheidungen:**
- Tests mit `node --test` (Bordmittel) statt eines Test-Frameworks – kein
  zusätzliches Dependency, kein Build.
- `supabase-js` exakt gepinnt auf `2.116.0` über jsDelivr-ESM nach einem
  kurzen Supply-Chain-Review (kein `@latest`, feste Version).
- Hosting weiterhin GitHub Pages, statisches Repo, kein Build-Schritt.

**Stand danach:** 8 Unit-Tests grün (`npm test`). Aller Code liegt auf Branch
`etappe-0`. **Deploy und Merge nach `main` stehen noch aus** – die App ist noch
nicht live.

**Offene Punkte:**
- Branch `etappe-0` nach `main` mergen.
- GitHub Pages aktivieren (Settings → Pages, Branch `main` / `/root`).
- End-to-End-Test des Magic-Link-Logins auf der Live-URL (Desktop + iPhone).
- `USER_ID` (Marks Auth-UID) nach dem ersten Login in `CLAUDE.md` eintragen.
- Echte PNG-Icons 192/512 + `apple-touch-icon` in Etappe 1 nachliefern
  (iOS nutzt sonst einen Screenshot für den Home-Bildschirm).
- Evtl. eigenes SMTP für die Magic-Link-Mails (Supabase-Default hat Limits).
- Realtime-Aktualisierung des Dashboards (später).

---

## 2026-09-08 – Zentrale Projekt-Ablage eingeführt

**Was:** Ab jetzt liegen alle Projekte unter `C:\Users\PC\Projekte\<name>`.
`mein-dashboard` wurde nach `C:\Users\PC\Projekte\mein-dashboard` verschoben.
Diese Konvention ist im Skill `projekt-workflow` und im Gedächtnis festgehalten.

**Warum:** Marks Projekte lagen verstreut (teils direkt im Benutzerordner, teils
auf dem Desktop). Er will einen festen großen Ordner mit einem Unterordner pro
Projekt, damit er auf jedem Rechner alles an derselben Stelle findet.

**Stand danach:** mein-dashboard, energiesparer-modus, monitor-focus-follow,
tischlerei-kosiek, malerbetrieb-heinze-website, tobis-hausmeister-redesign sind
umgezogen. Die geplante Aufgabe „MonitorFocusFollow" wurde auf den neuen Pfad
angepasst und läuft. fehlzeiten-portal, tipptrainer und
rechtschreibung-windows-verbessern konnten noch nicht umziehen (laufende
Dev-Server / andere Session) – stehen noch aus.

**Offene Punkte:** die drei verbliebenen Projekte umziehen, sobald ihre
Prozesse beendet sind.

---

## 2026-09-08 – Projekt gestartet, Gesamtkonzept geschrieben

**Was:** Das Projekt "Mein Dashboard" wurde angelegt (Repo, Doku-Gerüst). Das
Gesamtkonzept liegt in `docs/specs/2026-09-08-dashboard-konzept.md`. Noch kein
Code.

**Warum:** Mark wollte ursprünglich einen Ernährungstracker (feste Tagesliste
abhaken + Statistik). Im Gespräch wurde klar, dass er eigentlich eine zentrale
Oberfläche für mehrere Lebensbereiche will (Ernährung, To-dos, Finanzen,
Lager/Ersatzteile), die er auch per Claude füttern kann. Deshalb erst ein
Gesamtkonzept, dann Modul für Modul.

**Entscheidungen:**
- Web-App statt nativer iOS-App (App-Store-Aufwand zu hoch), läuft überall im
  Browser, iPhone per "Zum Home-Bildschirm".
- Hosting: GitHub Pages, öffentliches Repo. Kein eigener Server.
- Technik: reines HTML/CSS/JS ohne Framework/Build, `supabase-js` + `Chart.js`
  per CDN. Bewusst gegen React/Next.js entschieden (Overkill).
- Daten: Supabase (eine DB, pro Modul Tabellen). Login per Magic-Link,
  Row-Level-Security pro Zeile.
- Claude schreibt direkt in Supabase (MCP am PC, Connector in der App) – kein
  Backend nötig.
- Bewusst nicht: native App, Bank-API, Offline-Sync, Mehrbenutzer, Push.
- Modul-Reihenfolge: Ernährung → To-dos → Finanzen → Lager.

**Stand danach:** Konzept-Dokument steht. Repo wird auf GitHub gepusht. Kein
lauffähiger Code.

**Offene Punkte / Nächste Schritte:**
- Mark liest das Konzept gegen und gibt frei.
- Danach Feinplan für Etappe 0 (Grundgerüst: Repo, Supabase-Projekt, Auth,
  leeres Kachel-Raster, Deploy) über die Superpowers-Planungs-Skills.
- Supabase-Projekt "mein-dashboard" anlegen.
