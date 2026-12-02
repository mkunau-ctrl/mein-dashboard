# Akquise-Gesprächsmodus: Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (Native, Mark will keine Subagenten). Steps use checkbox (`- [ ]`) syntax.

**Goal:** Vollbild-Gesprächsmodus am Laptop, volle Breite für die Anrufliste und Scroll-Position, die beim Antippen erhalten bleibt.

**Architecture:**
- Reine Funktionen in `logik.js`, getestet mit node --test.
- Neue Ansicht `gespraech.js`, die ein Overlay in `document.body` hängt. Das Ergebnis-Formular ist aus `steckbrief.js` ausgelagert und wird von beiden Ansichten genutzt.
- Texte kommen aus `akquise_texte` mit dem Schlüssel `gespraech`.

**Tech Stack:** Vanilla JS (ES-Module), CSS in `app.css`, Supabase.

**Spec:** `docs/superpowers/specs/2026-12-02-akquise-gespraechsmodus-design.md`

## Global Constraints
- Keine Firmendaten oder Gesprächstexte im Repo.
- Jede Ausgabe läuft durch `esc()` oder `zuHtml()`.
- `sw.js` CACHE_NAME auf `mein-dashboard-v20`. Neue Dateien kommen in APP_SHELL, falls die Liste Module aufzählt.
- Der Knopf „Gesprächsmodus“ erscheint erst ab 1000 px Breite.

## Review Focus
- **Kein Text `gespraech` in Supabase:** Die Mitte zeigt den Spickzettel, rechts steht ein Hinweis. Es gibt keinen Absturz.
- **Firma ohne Fragen oder Anrede:** `{fragen}` wird leer, `{anrede}` wird zu „den Chef“.
- **Keine nächste fällige Firma nach dem Speichern:** Hinweis „Für heute ist niemand mehr dran“, der Modus bleibt bei der Firma.
- **Fullscreen-API fehlt oder wird abgelehnt:** Das Overlay funktioniert trotzdem.
- **Filterwechsel:** Die Liste beginnt oben. Nur beim Auswählen einer Firma bleibt die Position erhalten.

---

### Task 1: Logik
**Files:** Modify `js/module/akquise/logik.js`; Test `test/akquise-logik.test.js`

**Interfaces:**
- `fuelleVorlage(vorlage, firma)` erhält den Platzhalter `{fragen}`: `fragenListe(firma.fragen)` als Markdown-Liste (`- …`), sonst `''`.
- `teileGespraech(markdown) -> { mitte: string, rechts: string }`
  - `mitte`: erster `##`-Abschnitt samt Überschrift.
  - `rechts`: alle folgenden Abschnitte.
  - Text vor dem ersten `##` fällt weg. Ohne `##` landet alles in `mitte`.
- `naechsteFaellige(firmen, aktuelleId, heute) -> firma|null`
  - Liefert `anrufListe(firmen ohne aktuelle, heute)[0]` oder `null`.

- [ ] **Tests schreiben:**
  - `{fragen}` mit `"A\nB"` ergibt `"- A\n- B"`, leer ergibt `''`.
  - `teileGespraech("x\n## Eins\na\n## Zwei\nb\n## Drei\nc")` ergibt `mitte = "## Eins\na"`, und `rechts` enthält „## Zwei“ und „## Drei“.
  - `naechsteFaellige` überspringt die aktuelle Firma und liefert `null`, wenn keine Firma fällig ist.
- [ ] `node --test` muss zuerst rot sein, nach der Umsetzung grün.

### Task 2: Scroll erhalten, volle Breite
**Files:** Modify `js/module/akquise/liste.js`, `app.css`
- [ ] **In `zeigeListe`:**
  - Vor dem Neuaufbau `scrollTop` von `.akq-liste` merken (Modulvariable, getrennt nach Filter). Danach wiederherstellen, beim Filterwechsel auf 0.
  - Am Handy (`max-width: 999px`) ohne Auswahl die gemerkte `window.scrollY` der Liste wiederherstellen. Beim Öffnen einer Firma vorher merken.
  - Am Laptop: Liegt der Steckbrief-Anfang über dem sichtbaren Bereich, dorthin scrollen.
- [ ] **CSS:**
  - `#modul-detail:has(.akq-zweispaltig) { max-width: none; }` ab 900 px.
  - Spalten `minmax(300px, 380px) minmax(0, 1fr)`.
- [ ] **Im Harness prüfen:** Liste scrollen, Firma antippen, die Liste bleibt stehen.

### Task 3: Ergebnis-Formular auslagern
**Files:** Create `js/module/akquise/formular.js`; Modify `steckbrief.js`

**Interfaces:**
- `formularHtml(firma, heute)`
- `verbindeFormular(form, firma, zustand, beiGespeichert(naechste))`
  - Übernimmt Speichern, Wiedervorlage-Vorschlag und Mit-wem-Vorschlag aus dem bisherigen Code.
  - Ruft nach dem Speichern `beiGespeichert` mit der nächsten fälligen Firma auf.
- [ ] Der Steckbrief nutzt beide Funktionen, sein Verhalten bleibt gleich (sessionStorage-Hinweis, `neuLaden`).
- [ ] `node --test` muss grün sein.

### Task 4: Gesprächsmodus
**Files:** Create `js/module/akquise/gespraech.js`; Modify `steckbrief.js`, `index.js`, `app.css`, `sw.js`

**Interfaces:** `oeffneGespraech(firma, zustand, neuLaden)`

- [ ] **Overlay `.akq-gespraech`** (fixed, inset 0, Grid 3 Spalten, jede Spalte scrollt für sich):
  - **Links:** Rang, Ort, Firma, Anrede groß, Chef, Nummer sehr groß (tel-Link), Problem, Vorsicht, Empfang-Name, Stand.
  - **Links, Knöpfe:** „Ergebnis eintragen“ (Formular inline), „Nächste Firma“, „Schließen“.
  - **Mitte:** `teileGespraech(fuelleVorlage(text))`.mitte. Fallback ist der Spickzettel.
  - **Rechts:** der Rest der Texte.
- [ ] **Verhalten:**
  - Fullscreen versuchen.
  - Esc schließt, das Overlay wird entfernt.
  - Nach dem Speichern `neuLaden`, danach den Modus mit der nächsten fälligen Firma neu zeichnen (Hinweiszeile „Gespeichert bei …“).
- [ ] Im Steckbrief-Kopf kommt der Knopf `data-gespraech` dazu (Klasse `nur-breit`).
- [ ] Dazu gehören CSS, `sw.js` v20 und ein Test im Harness.

### Task 5: Texte und Doku
- [ ] `kaltakquise/_technik/dashboard/gespraech.md` schreiben und in `nach_supabase.py` bei `TEXTE` eintragen. Danach `nach_supabase.py` laufen lassen und die Daten für den Harness neu exportieren.
- [ ] Doku nachziehen:
  - Dashboard: `CLAUDE.md`, `docs/PROJEKT-LOG.md`.
  - kaltakquise: `CLAUDE.md`, `PROJEKT-LOG.md`.
  - `projekt_notizen`, Memory.
- [ ] Lokal committen. Push und Merge erst nach Freigabe.
