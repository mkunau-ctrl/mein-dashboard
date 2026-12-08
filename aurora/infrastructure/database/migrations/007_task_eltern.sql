-- 007_task_eltern.sql (E14, Worker)
--
-- Teilaufgaben eines Orchestrator-Plans tragen ihre Elternaufgabe. Die
-- Beziehung ersetzt keinen Abhängigkeitsgraphen: ein Kind hängt nicht von
-- der Elternaufgabe ab (die Elternaufgabe bleibt bis zur Zusammenfassung
-- offen). Nur eine Spalte ergänzen; 001 bis 006 bleiben unverändert.
-- Idempotent; der Worker wendet die Migration nicht an.

ALTER TABLE tasks
    ADD COLUMN IF NOT EXISTS parent_id UUID
        REFERENCES tasks (id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_tasks_parent_id ON tasks (parent_id);
