# E5c – Denk-Aufwand je Aufgabenklasse (Plan des Chefs)

Anlass (Echtlauf 2026-11-21): V4.1 Flash denkt vor der Antwort und verbrauchte bei QA zweimal das ganze Ausgabelimit ohne sichtbaren Text. Live gemessen (gleiche Aufgabe): ohne Parameter 207 Ausgabe-Token (168 Denk-Token); `reasoning: {"effort": "low"}` 110 (87); `{"enabled": false}` 38 (0), jeweils gleiche richtige Antwort, Kosten 1/5. Der Denk-Aufwand wird je Aufgabenklasse über die Konfiguration gesteuert.

Grenzen wie `docs/PLAN-GESAMT.md` (Branch `worker/aurora-e5c-denken`, kein Push/Merge, kein Netzwerk, keine echten Modellaufrufe – nur Fake-Transport, `.env` tabu, `config/` nicht ändern; Test-Fixtures unter `tests/fixtures/` dürfen angepasst werden, keine neuen Pakete, `pytest -o addopts=''`).

## Regeln
1. In `routing.aufgabenklassen` kommt ein optionales Feld `denken` mit den Werten `aus`, `niedrig`, `standard` (Standard `standard` = Parameter nicht senden). Der Chef trägt die echten Werte in `config/models.yaml` ein; der Worker nur in den Fixtures.
2. Abbildung (im Code, nicht in der Konfiguration verstreut): `aus` → `{"reasoning": {"enabled": false}}`, `niedrig` → `{"reasoning": {"effort": "low"}}`, `standard` → nichts senden.
3. Der Parameter geht nur an Provider/Modelle, die ihn vertragen: Modellkatalog-Feld `supports_reasoning_control` (bool, Standard false). Bei false wird `denken` ignoriert (kein Fehler), nichts gesendet.
4. Unbekannter Wert für `denken` ⇒ Konfigurationsfehler beim Laden (klarer Text).
5. Das Feld wird bis in die HTTP-Anfrage durchgereicht (`ModelRequest` → `ChatRequest` → Provider-Payload) und im Fake-Transport-Test geprüft: Payload enthält bzw. enthält nicht `reasoning`.
6. Nicht abschwächen: bestehende Tests, insbesondere das Ausgabelimit-Verhalten und die Leer-Antwort-Prüfung (`ModelResult.leer`).

## Tasks
- [x] T1 Konfiguration: `denken` laden/validieren (`gateway/model_catalog.py`), Katalogfeld `supports_reasoning_control`; Fixtures und `tests/test_echte_konfiguration.py` erweitern (echte Klassen dürfen `denken` setzen, Werte nur aus der erlaubten Menge). Commit `AURORA E5c: denken laden`.
- [x] T2 Durchreichen: `core/model_router.py`, `gateway/providers.py` nach Regeln 2, 3, 5; Tests mit Fake-Transport (aus/niedrig/standard, Modell ohne Unterstützung sendet nichts). Commit `AURORA E5c: reasoning-Parameter`.
- [x] T3 Doku: `docs/PROJEKT-LOG.md` (neuester Eintrag oben), Abschlussbericht mit echten Zahlen.
