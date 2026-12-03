-- AURORA – Grundschema (Etappe E2, T1)
-- Ziel: PostgreSQL >= 13 (nutzt das eingebaute gen_random_uuid()).
-- Diese Datei wird NICHT automatisch angewendet; Anwendung erfolgt bewusst
-- durch den Chef (z. B. psql -v ON_ERROR_STOP=1 -f 001_schema.sql).
-- Zeitstempel sind durchgehend timestamptz (UTC). updated_at pflegt die
-- Anwendung beim Schreiben (kein Trigger, damit Migrationen einfach bleiben).

-- 1) Verwaltung der Migrationen selbst -------------------------------------
CREATE TABLE IF NOT EXISTS schema_migrations (
    version    TEXT        PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2) Agenten ---------------------------------------------------------------
CREATE TABLE IF NOT EXISTS agents (
    id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    name       TEXT        NOT NULL UNIQUE,
    role       TEXT        NOT NULL,
    enabled    BOOLEAN     NOT NULL DEFAULT TRUE,
    config     JSONB       NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3) Projekte --------------------------------------------------------------
CREATE TABLE IF NOT EXISTS projects (
    id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    name        TEXT        NOT NULL UNIQUE,
    path        TEXT,
    status      TEXT        NOT NULL DEFAULT 'active',
    description TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 4) Aufgaben --------------------------------------------------------------
-- Statusmodell laut Master-Prompt Abschnitt 7; Übergänge prüft die Anwendung
-- (core/states.py), die Datenbank sichert nur die erlaubten Werte ab.
CREATE TABLE IF NOT EXISTS tasks (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id      UUID        REFERENCES projects (id) ON DELETE SET NULL,
    creator         TEXT        NOT NULL,
    assignee        TEXT,
    priority        INTEGER     NOT NULL DEFAULT 0,
    status          TEXT        NOT NULL DEFAULT 'CREATED'
                    CHECK (status IN (
                        'CREATED', 'QUEUED', 'ASSIGNED', 'RUNNING', 'REVIEW',
                        'COMPLETED', 'FAILED', 'RETRY_PENDING', 'BLOCKED',
                        'CANCELLED'
                    )),
    input_text      TEXT        NOT NULL DEFAULT '',
    success_criteria TEXT       NOT NULL DEFAULT '',
    model_profile   TEXT,
    retry_count     INTEGER     NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
    max_retries     INTEGER     NOT NULL DEFAULT 2 CHECK (max_retries >= 0),
    cost_eur        NUMERIC(12, 4) NOT NULL DEFAULT 0,
    budget_reference TEXT,
    approval_status TEXT        NOT NULL DEFAULT 'none',
    result_ref      TEXT,
    idempotency_key TEXT        UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_tasks_queue
    ON tasks (status, priority DESC, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_tasks_project ON tasks (project_id);
CREATE INDEX IF NOT EXISTS idx_tasks_assignee ON tasks (assignee);

-- 5) Abhängigkeiten zwischen Aufgaben --------------------------------------
CREATE TABLE IF NOT EXISTS task_dependencies (
    task_id            UUID        NOT NULL REFERENCES tasks (id) ON DELETE CASCADE,
    depends_on_task_id UUID        NOT NULL REFERENCES tasks (id) ON DELETE CASCADE,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (task_id, depends_on_task_id),
    CHECK (task_id <> depends_on_task_id)
);

CREATE INDEX IF NOT EXISTS idx_task_dependencies_depends_on
    ON task_dependencies (depends_on_task_id);

-- 6) Ereignisse zu Aufgaben (nur anhängen) ---------------------------------
CREATE TABLE IF NOT EXISTS task_events (
    id          BIGSERIAL   PRIMARY KEY,
    task_id     UUID        NOT NULL REFERENCES tasks (id) ON DELETE CASCADE,
    event_type  TEXT        NOT NULL,
    from_status TEXT,
    to_status   TEXT,
    actor       TEXT,
    detail      TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_task_events_task ON task_events (task_id, created_at);

-- 7) Agentenläufe ----------------------------------------------------------
CREATE TABLE IF NOT EXISTS agent_runs (
    id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id    UUID        REFERENCES agents (id) ON DELETE SET NULL,
    task_id     UUID        REFERENCES tasks (id) ON DELETE SET NULL,
    status      TEXT        NOT NULL DEFAULT 'RUNNING',
    started_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    result      JSONB,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_agent_runs_task ON agent_runs (task_id);
CREATE INDEX IF NOT EXISTS idx_agent_runs_agent ON agent_runs (agent_id);

-- 8) Modellkatalog (Inhalt pflegt Etappe E5; Preise nur als Konfiguration) --
CREATE TABLE IF NOT EXISTS model_catalog (
    id             TEXT        PRIMARY KEY,
    provider       TEXT        NOT NULL,
    is_free        BOOLEAN     NOT NULL DEFAULT FALSE,
    price_in_usd   NUMERIC(12, 6),
    price_out_usd  NUMERIC(12, 6),
    price_cache_usd NUMERIC(12, 6),
    context_window INTEGER,
    supports_tools BOOLEAN     NOT NULL DEFAULT FALSE,
    supports_json  BOOLEAN     NOT NULL DEFAULT FALSE,
    supports_vision BOOLEAN    NOT NULL DEFAULT FALSE,
    supports_streaming BOOLEAN NOT NULL DEFAULT FALSE,
    geprueft_am    DATE,
    minimaltest_ok BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 9) Modellaufrufe ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS model_calls (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id         UUID        REFERENCES tasks (id) ON DELETE SET NULL,
    agent_run_id    UUID        REFERENCES agent_runs (id) ON DELETE SET NULL,
    provider        TEXT        NOT NULL,
    model_id        TEXT        REFERENCES model_catalog (id) ON DELETE SET NULL,
    tokens_in       INTEGER     NOT NULL DEFAULT 0,
    tokens_out      INTEGER     NOT NULL DEFAULT 0,
    cost_eur        NUMERIC(12, 4) NOT NULL DEFAULT 0,
    duration_ms     INTEGER,
    fallback_reason TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_model_calls_task ON model_calls (task_id);
CREATE INDEX IF NOT EXISTS idx_model_calls_created ON model_calls (created_at);

-- 10) Budgets (ein Datensatz pro Kalendermonat, UTC) -----------------------
CREATE TABLE IF NOT EXISTS budgets (
    id            UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    month         DATE        NOT NULL UNIQUE,
    limit_eur     NUMERIC(12, 4) NOT NULL,
    reserved_eur  NUMERIC(12, 4) NOT NULL DEFAULT 0,
    spent_eur     NUMERIC(12, 4) NOT NULL DEFAULT 0,
    kill_switch   BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (limit_eur >= 0),
    CHECK (reserved_eur >= 0),
    CHECK (spent_eur >= 0)
);

-- 11) Budget-Reservierungen ------------------------------------------------
CREATE TABLE IF NOT EXISTS budget_reservations (
    id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    budget_id  UUID        NOT NULL REFERENCES budgets (id) ON DELETE CASCADE,
    task_id    UUID        REFERENCES tasks (id) ON DELETE SET NULL,
    amount_eur NUMERIC(12, 4) NOT NULL CHECK (amount_eur >= 0),
    state      TEXT        NOT NULL DEFAULT 'RESERVED'
               CHECK (state IN ('RESERVED', 'SETTLED', 'RELEASED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    settled_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_budget_reservations_budget_state
    ON budget_reservations (budget_id, state);

-- 12) Freigaben ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS approvals (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id         UUID        REFERENCES tasks (id) ON DELETE CASCADE,
    requested_by    TEXT        NOT NULL,
    action_class    TEXT        NOT NULL,
    status          TEXT        NOT NULL DEFAULT 'PENDING'
                    CHECK (status IN ('PENDING', 'APPROVED', 'DENIED', 'EXPIRED')),
    decided_by      TEXT,
    decision_reason TEXT,
    expires_at      TIMESTAMPTZ,
    decided_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_approvals_status ON approvals (status, created_at);

-- 13) Berechtigungen je Agent ----------------------------------------------
CREATE TABLE IF NOT EXISTS permissions (
    id           UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_name   TEXT        NOT NULL,
    action_class TEXT        NOT NULL,
    resource     TEXT        NOT NULL,
    allowed      BOOLEAN     NOT NULL DEFAULT TRUE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (agent_name, action_class, resource)
);

-- 14) Wissen (Verweis auf Markdown in knowledge/) --------------------------
CREATE TABLE IF NOT EXISTS knowledge (
    id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID        REFERENCES projects (id) ON DELETE SET NULL,
    title      TEXT        NOT NULL,
    content    TEXT        NOT NULL DEFAULT '',
    source     TEXT,
    tags       TEXT[]      NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 15) Entscheidungen -------------------------------------------------------
CREATE TABLE IF NOT EXISTS decisions (
    id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID        REFERENCES projects (id) ON DELETE SET NULL,
    task_id    UUID        REFERENCES tasks (id) ON DELETE SET NULL,
    title      TEXT        NOT NULL,
    rationale  TEXT        NOT NULL DEFAULT '',
    decided_by TEXT        NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 16) Systemgesundheit -----------------------------------------------------
CREATE TABLE IF NOT EXISTS system_health (
    id         BIGSERIAL   PRIMARY KEY,
    component  TEXT        NOT NULL,
    status     TEXT        NOT NULL,
    detail     JSONB,
    checked_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_system_health_component
    ON system_health (component, checked_at DESC);

-- 17) Audit-Protokoll (nur anhängen) ---------------------------------------
CREATE TABLE IF NOT EXISTS audit_logs (
    id         BIGSERIAL   PRIMARY KEY,
    actor      TEXT        NOT NULL,
    action     TEXT        NOT NULL,
    target     TEXT,
    result     TEXT,
    detail     JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs (created_at);

-- Migration als angewendet vermerken (nur wenn der Aufrufer das will).
INSERT INTO schema_migrations (version) VALUES ('001_schema')
ON CONFLICT (version) DO NOTHING;
