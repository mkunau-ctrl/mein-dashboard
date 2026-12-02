# Akquise: Gesprächsmodus am Laptop (Design, 2026-12-02)

## Warum
Mark telefoniert am Laptop. Heute nutzt die Akquise-Seite dort nur 1.040 px Breite. Der Steckbrief ist eine Spalte von etwa 680 px und 2,5 Bildschirme lang. Vorzimmer und Einwände stehen nur im Reiter „Skript“. Während eines Anrufs muss er scrollen und den Reiter wechseln. Außerdem springt die Liste nach oben, sobald er nach dem Scrollen etwas antippt.

## Ziele
- Ein Knopf „Gesprächsmodus“ im Steckbrief öffnet ein Vollbild mit allem für diesen Anruf, ohne Reiterwechsel.
- **Links groß:** Firma, Chef, Nummer, Problem, Vorsicht, Ergebnis eintragen, nächste Firma.
- **Mitte groß:** die fünf Sätze des Anrufs mit eingesetztem Namen, Problem und den Fragen der Firma.
- **Rechts kleiner:** jede Ablehnung mit Antwort (zuerst das Nein auf die Einstiegsfrage), ein ausführlicheres Vorzimmer, „Warum ich überzeugt bin“.
- Die normale Anrufliste nutzt am Laptop die volle Breite.
- Antippen nach dem Scrollen lässt die Position stehen. Am Handy kommt man beim Zurück zur Liste an dieselbe Stelle.

## Nicht-Ziele
- Keine Firmendaten oder Gesprächstexte im öffentlichen Repo.
- Kein eigener Bearbeiten-Dialog für Texte.
- Kein Gesprächsmodus am Handy (Knopf erst ab 1.000 px Breite).

## Ansätze
1. **Eigenes Vollbild mit drei Spalten (gewählt).** Bündelt alles und lässt sich auf Wichtigkeit gewichten.
2. Den Steckbrief nur breiter machen. Verworfen: Die Texte blieben auf drei Reiter verteilt, und er müsste weiter scrollen.
3. Ausdruckbarer Spickzettel. Verworfen: Firmendaten sind nicht eingesetzt, und ein Ergebnis lässt sich nicht eintragen.

## Entscheidungen
- **Texte:** Neuer Text `gespraech` in `akquise_texte`. Quelle ist `kaltakquise/_technik/dashboard/gespraech.md`, eingespielt mit `nach_supabase.py`.
  - Der erste `##`-Abschnitt kommt in die Mitte, alle weiteren nach rechts.
  - Platzhalter wie im Spickzettel, dazu `{fragen}` (die Fragen der Firma als Liste).
- **Vollbild:** über die Fullscreen-API, falls der Browser es erlaubt. Sonst ein festes Overlay über die ganze Seite.
  - Esc oder „Schließen“ beendet den Modus.
- **Nach dem Speichern:** Der Modus bleibt offen und zeigt die nächste fällige Firma (gleiche Reihenfolge wie „Jetzt anrufen“).
- **Scroll:** Beim Neuaufbau merkt sich die Liste ihre Scroll-Position und stellt sie wieder her. Am Handy gilt das auch für die Fensterposition der Liste.

## Offen für den Bau
- Spaltenbreiten und Schriftgrößen für 1366×768 bis 1920×1080 abstimmen.
