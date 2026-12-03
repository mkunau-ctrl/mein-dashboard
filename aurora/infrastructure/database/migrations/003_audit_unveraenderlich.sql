-- 003_audit_unveraenderlich.sql (Etappe E4, T3)
--
-- Audit-Einträge dürfen nur angehängt werden. Die Core-Schnittstelle bietet
-- ohnehin kein UPDATE/DELETE; dieser Trigger erzwingt es zusätzlich in der
-- Datenbank, damit auch direkter SQL-Zugriff nichts verändern kann.
-- 001_schema.sql bleibt unverändert. Nur Datei, nicht angewendet.

CREATE OR REPLACE FUNCTION aurora_audit_logs_nur_anhaengen()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'audit_logs ist nur anhaengbar: UPDATE/DELETE ist verboten';
END;
$$;

DROP TRIGGER IF EXISTS audit_logs_nur_anhaengen ON audit_logs;

CREATE TRIGGER audit_logs_nur_anhaengen
    BEFORE UPDATE OR DELETE ON audit_logs
    FOR EACH ROW
    EXECUTE FUNCTION aurora_audit_logs_nur_anhaengen();
