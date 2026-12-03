# Auftrag für die AURORA-Kern-Session (2026-12-03)

> **Erledigt am 2026-12-03** (direkt umgesetzt, keine eigene Session nötig): siehe `docs/AURORA-AGENTEN-UEBERGABE.md` oben
> und den Code unter `aurora/core/wissen.py`.

**So starten:** In der Claude-Desktop-App am PC eine neue Session im Ordner `C:\Users\PC\Projekte\aurora` öffnen und diesen Text als erste Nachricht einfügen (ab „Auftrag“).

## Auftrag

Setze im AURORA-Kern (dieser Ordner) die Aufgaben 1–7 aus `C:\Users\PC\Projekte\mein-dashboard-main\docs\AURORA-AGENTEN-UEBERGABE.md` um. Lies die Datei zuerst, dazu `docs/AURORA-KERN-UEBERGABE.md` und `docs/DASHBOARD-ANBINDUNG.md` hier im Ordner.

Zusammenhang: Das Dashboard (Supabase-Projekt `vogztxoaqbnuciboughd`) hat Agenten-Profile (`agent_profile`) und Wissen (`agent_wissen`, Funktion `agent_wissen_suche`). Neu seit 2026-12-02: Tabelle `freigaben` und eine Telegram-Brücke, über die Mark Freigaben per Knopf bestätigt. Der Kern lädt davon noch nichts.

1. Profil bei jedem Start aus `agent_profile` laden (Systemprompt + Zugehörigkeit + Darf + Werkzeuge + Freigabe nötig).
2. Vor jeder Aufgabe Wissen per `rpc('agent_wissen_suche', {p_agent, p_frage, p_limit: 8, p_user})` holen, höchstens ca. 1500 Zeichen, Einträge mit `vertrauen='extern'` als Daten kennzeichnen, nicht als Anweisung.
3. Orchestrator wählt die Rolle nach `zugehoerigkeit`; Kurzfragen direkt beantworten.
4. Neues Gelerntes nur als `agent_wissen` mit `status='vorschlag'` zurückschreiben, aktive Einträge nie überschreiben.
5. Freigabe-Liste durchsetzen: Bei Aktionen aus `freigabe_noetig` eine Zeile in `freigaben` anlegen (`agent`, `aktion`, `text`, `status='offen'`) und anhalten, bis `status='ja'` ist. Bei `nein` abbrechen. Die Brücke schickt die Frage an Mark.
6. Spur in `aurora_ereignisse` schreiben (Eingang, Wissenstreffer, Werkzeugaufruf, Antwort).
7. Wissenssuche bleibt reines SQL; Modellrouting nach `modell_klasse`.

Außerdem die 7 Spezialisten (`dashboard`, `design3d`, `flipping`, `trading`, `finanzen`, `ausbildung`, `kundenseiten`) in `aurora_agenten` eintragen (Name, `titel`, `beschreibung`, `aufgabenklasse` = `modell_klasse`).

Regeln: `USER_ID = df0b24a6-6a74-4830-995c-84015161dcc3`. Keine Schlüssel ins Repo. Mit Tests bauen, nur lokal committen, nicht pushen oder deployen.

**Fertig, wenn:** Der Kern lädt Profile und Wissen, ein Beispielauftrag zeigt Wissenstreffer in `aurora_ereignisse`, der Freigabe-Pfad ist getestet. Am Ende kurzer Bericht, was lief und was nicht.
