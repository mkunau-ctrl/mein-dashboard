-- 005_model_calls_task_class.sql (E5b, Chef)
--
-- Das Klassen-Routing protokolliert die Aufgabenklasse je Modellaufruf.
-- Nur Spalte ergänzen, 001 bis 004 bleiben unverändert. Idempotent.

ALTER TABLE model_calls
    ADD COLUMN IF NOT EXISTS task_class TEXT;

CREATE INDEX IF NOT EXISTS idx_model_calls_task_class ON model_calls (task_class);
