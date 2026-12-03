-- 002_budget_erweiterung.sql (Etappe E3, T3)
--
-- Ergänzt ausschließlich die Tabelle model_calls um separat gemeldete
-- Cache-Lesetoken. Die Kostenberechnung (gateway/pricing.py) bepreist diese
-- Token günstiger; ohne eigene Spalte wären sie nicht nachvollziehbar.
-- 001_schema.sql bleibt unverändert. Nur Datei, nicht angewendet.

ALTER TABLE model_calls
    ADD COLUMN IF NOT EXISTS tokens_cache INTEGER NOT NULL DEFAULT 0;

-- Idempotent, damit ein erneuter Lauf nicht bricht.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'model_calls_tokens_cache_nicht_negativ'
    ) THEN
        ALTER TABLE model_calls
            ADD CONSTRAINT model_calls_tokens_cache_nicht_negativ
            CHECK (tokens_cache >= 0);
    END IF;
END $$;
