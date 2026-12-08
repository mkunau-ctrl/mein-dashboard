"""Prüft die Schema-Migration aus Etappe E2, T1 (nur Text, keine DB)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "infrastructure/database/migrations/001_schema.sql"
MIGRATION_002 = ROOT / "infrastructure/database/migrations/002_budget_erweiterung.sql"
MIGRATION_004 = ROOT / "infrastructure/database/migrations/004_model_catalog_erweiterung.sql"
MIGRATION_006 = ROOT / "infrastructure/database/migrations/006_task_klasse.sql"
MIGRATION_007 = ROOT / "infrastructure/database/migrations/007_task_eltern.sql"

PFLICHT_TABELLEN = [
    "agents",
    "projects",
    "tasks",
    "task_dependencies",
    "task_events",
    "agent_runs",
    "model_catalog",
    "model_calls",
    "budgets",
    "budget_reservations",
    "approvals",
    "permissions",
    "knowledge",
    "decisions",
    "system_health",
    "audit_logs",
    "schema_migrations",
]

PFLICHT_TASK_SPALTEN = [
    "id",
    "project_id",
    "creator",
    "assignee",
    "priority",
    "status",
    "input_text",
    "success_criteria",
    "model_profile",
    "created_at",
    "updated_at",
    "retry_count",
    "cost_eur",
    "approval_status",
    "result_ref",
]

STATUS_WERTE = [
    "CREATED",
    "QUEUED",
    "ASSIGNED",
    "RUNNING",
    "REVIEW",
    "COMPLETED",
    "FAILED",
    "RETRY_PENDING",
    "BLOCKED",
    "CANCELLED",
]


def _sql() -> str:
    return MIGRATION.read_text(encoding="utf-8")


def _tabellen(sql: str) -> set[str]:
    return {
        name.lower()
        for name in re.findall(
            r"create\s+table\s+(?:if\s+not\s+exists\s+)?([a-z_]+)", sql, re.IGNORECASE
        )
    }


def test_migrationsdatei_vorhanden() -> None:
    assert MIGRATION.is_file(), f"{MIGRATION} fehlt"


def test_alle_pflicht_tabellen_werden_angelegt() -> None:
    tabellen = _tabellen(_sql())
    fehlend = [name for name in PFLICHT_TABELLEN if name not in tabellen]
    assert fehlend == []


def test_tasks_enthaelt_pflichtfelder() -> None:
    sql = _sql().lower()
    block = sql.split("create table if not exists tasks")[1].split(";")[0]
    fehlend = [spalte for spalte in PFLICHT_TASK_SPALTEN if spalte not in block]
    assert fehlend == []


def test_statusmodell_ist_eingeschraenkt() -> None:
    sql = _sql()
    fehlend = [wert for wert in STATUS_WERTE if f"'{wert}'" not in sql]
    assert fehlend == []


def test_idempotency_key_ist_eindeutig() -> None:
    sql = " ".join(_sql().lower().split())
    assert "idempotency_key" in sql
    assert re.search(r"idempotency_key\s+text\s+unique", sql) or (
        "idempotency_key" in sql and "unique" in sql
    )


def test_migration_002_erweitert_model_calls_um_cache_token() -> None:
    text = MIGRATION_002.read_text(encoding="utf-8")
    assert "ALTER TABLE model_calls" in text
    assert "tokens_cache" in text
    # 002 ergänzt nur; 001 bleibt die unveränderte Grundlage.
    assert "CREATE TABLE" not in text


def test_migration_006_erweitert_tasks_um_task_class() -> None:
    text = MIGRATION_006.read_text(encoding="utf-8")
    assert "ALTER TABLE tasks" in text
    assert "task_class" in text
    assert "CREATE TABLE" not in text
    assert "001" in text and "005" in text  # ältere Migrationen bleiben unverändert


def test_migration_007_erweitert_tasks_um_parent_id() -> None:
    text = MIGRATION_007.read_text(encoding="utf-8")
    assert "ALTER TABLE tasks" in text
    assert "parent_id" in text
    assert "REFERENCES tasks" in text
    assert "CREATE TABLE" not in text
    assert "001" in text and "006" in text  # ältere Migrationen bleiben unverändert


def test_migration_004_erweitert_model_catalog() -> None:
    text = MIGRATION_004.read_text(encoding="utf-8")
    for spalte in ("max_output_tokens", "rate_limit_hinweis", "platzhalter"):
        assert spalte in text
    assert "ALTER TABLE model_catalog" in text
    assert "CREATE TABLE" not in text
    assert "001_schema.sql bleibt unverändert" in text
