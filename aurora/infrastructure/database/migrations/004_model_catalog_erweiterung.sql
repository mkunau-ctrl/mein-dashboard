-- 004_model_catalog_erweiterung.sql (Etappe E5, T2)
--
-- Ergänzt model_catalog um die in Master-Prompt 6.1 geforderten Angaben
-- "maximale Ausgabe" und dokumentierte Rate-Limits sowie um die Kennzeichnung
-- als Platzhalter. 001_schema.sql bleibt unverändert. Nur Datei, nicht
-- angewendet.

ALTER TABLE model_catalog
    ADD COLUMN IF NOT EXISTS max_output_tokens INTEGER;

ALTER TABLE model_catalog
    ADD COLUMN IF NOT EXISTS rate_limit_hinweis TEXT;

ALTER TABLE model_catalog
    ADD COLUMN IF NOT EXISTS platzhalter BOOLEAN NOT NULL DEFAULT TRUE;

-- Idempotent, damit ein erneuter Lauf nicht bricht.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'model_catalog_max_output_positiv'
    ) THEN
        ALTER TABLE model_catalog
            ADD CONSTRAINT model_catalog_max_output_positiv
            CHECK (max_output_tokens IS NULL OR max_output_tokens > 0);
    END IF;
END $$;

INSERT INTO schema_migrations (version) VALUES ('004_model_catalog_erweiterung')
ON CONFLICT (version) DO NOTHING;
