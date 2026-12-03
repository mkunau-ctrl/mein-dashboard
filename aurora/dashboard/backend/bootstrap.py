"""Startet die API mit echten Abhängigkeiten (Etappe E9, T1).

Die API liest ihre Konfiguration aus der Umgebung. Ohne ``DATABASE_URL``
startet sie bewusst nicht: ein flüchtiger In-Memory-Betrieb würde Daten
verlieren. Die Bindung an ``127.0.0.1`` bleibt der Standard; im Container
ist ``0.0.0.0`` nur mit ``AURORA_API_CONTAINER=1`` erlaubt (Portfreigabe
bleibt auf dem Host ausschließlich Loopback).
"""

from __future__ import annotations

import logging

from core.approvals import ApprovalManager
from core.audit import AuditLogger
from core.budget_manager import BudgetManager
from core.config import Settings
from core.postgres_approval_repository import PostgresApprovalRepository
from core.postgres_audit_repository import PostgresAuditRepository
from core.postgres_budget_repository import PostgresBudgetRepository
from core.postgres_repository import PostgresTaskRepository
from core.task_manager import TaskManager
from dashboard.backend.app import AppDependencies, create_app
from dashboard.backend.settings import ApiSettings
from dashboard.backend.stores import (
    ConfigAgentRegistry,
    FileLogReader,
    PostgresHealthProvider,
    PostgresKnowledgeRepository,
    PostgresProjectRepository,
)
from gateway.model_catalog import load_model_config, seed_repository
from gateway.postgres_model_catalog import PostgresModelCatalogRepository

_log = logging.getLogger(__name__)


def build_dependencies_from_env() -> AppDependencies:
    api_settings = ApiSettings.from_env()
    core_settings = Settings()
    dsn = core_settings.database_url.get_secret_value()
    if not dsn:
        raise RuntimeError("DATABASE_URL fehlt; die API startet nicht ohne Datenbank")

    task_repo = PostgresTaskRepository(dsn)
    budget_repo = PostgresBudgetRepository(dsn)
    approval_repo = PostgresApprovalRepository(dsn)
    audit_repo = PostgresAuditRepository(dsn)
    model_repo = PostgresModelCatalogRepository(dsn)

    try:
        seed_repository(load_model_config(), model_repo)
    except Exception as fehler:  # noqa: BLE001 – Katalogfehler stoppt die API nicht
        _log.warning("Modellkatalog nicht aktualisiert: %s", type(fehler).__name__)

    return AppDependencies(
        settings=api_settings,
        tasks=TaskManager(task_repo),
        task_repository=task_repo,
        budgets=BudgetManager(budget_repo),
        approvals=ApprovalManager(approval_repo),
        approval_store=approval_repo,
        audit=AuditLogger(audit_repo),
        audit_store=audit_repo,
        models=model_repo,
        projects=PostgresProjectRepository(dsn),
        knowledge=PostgresKnowledgeRepository(dsn),
        agents=ConfigAgentRegistry("agents"),
        logs=FileLogReader("logs/aurora.log"),
        health=PostgresHealthProvider(dsn),
        settings_dump=core_settings.safe_dump,
        model_calls=budget_repo.list_model_calls,
    )


def main() -> None:
    import uvicorn

    from core.logging import setup_logging

    setup_logging()
    deps = build_dependencies_from_env()
    uvicorn.run(
        create_app(deps),
        host=deps.settings.host,
        port=deps.settings.port,
        log_level="info",
        access_log=False,
    )


if __name__ == "__main__":  # pragma: no cover – Startpunkt im Container
    main()
