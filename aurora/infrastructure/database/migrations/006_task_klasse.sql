-- 006_task_klasse.sql (E13, Worker)
--
-- Eine Aufgabe kann für ihren Lauf eine Aufgabenklasse aus
-- ``routing.aufgabenklassen`` mitgeben. Sie überschreibt dann die
-- Standardklasse des Agenten. Nur Spalte ergänzen, 001 bis 005 bleiben
-- unverändert. Idempotent; der Worker wendet die Migration nicht an.

ALTER TABLE tasks
    ADD COLUMN IF NOT EXISTS task_class TEXT;
