"""Gemeinsame Fixtures für die Repository-/Task-Manager-Tests (E2).

Alle Vertragstests laufen gegen zwei Implementierungen:

* ``memory`` – ``InMemoryTaskRepository`` (immer, auch ohne Docker).
* ``postgres`` – ``PostgresTaskRepository``, markiert mit ``db``. Dieser Lauf
  braucht ``AURORA_TEST_DB_URL`` und wird **nicht** vom Worker ausgeführt,
  sondern vom Chef in WSL. Ohne die Variable werden diese Tests übersprungen.

Die Postgres-Variante setzt voraus, dass ``001_schema.sql`` bereits
angewendet wurde; sie leert vor und nach jedem Test die Aufgabentabellen.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from core.repository import InMemoryTaskRepository, TaskRepository

DB_URL = os.environ.get("AURORA_TEST_DB_URL")


def _tabellen_leeren() -> None:
    import psycopg

    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute(
            "TRUNCATE task_events, task_dependencies, tasks RESTART IDENTITY CASCADE"
        )


@pytest.fixture(params=["memory", pytest.param("postgres", marks=pytest.mark.db)])
def repo(request: pytest.FixtureRequest) -> Iterator[TaskRepository]:
    if request.param == "memory":
        yield InMemoryTaskRepository()
        return

    if not DB_URL:
        pytest.skip("AURORA_TEST_DB_URL nicht gesetzt")

    from core.postgres_repository import PostgresTaskRepository

    _tabellen_leeren()
    repository = PostgresTaskRepository(DB_URL)
    try:
        yield repository
    finally:
        _tabellen_leeren()
        repository.close()


@pytest.fixture
def manager(repo: TaskRepository):
    from core.task_manager import TaskManager

    return TaskManager(repo)


def _budget_tabellen_leeren() -> None:
    import psycopg

    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute(
            "TRUNCATE model_calls, budget_reservations, budgets RESTART IDENTITY CASCADE"
        )


@pytest.fixture(
    params=["memory", pytest.param("postgres", marks=pytest.mark.db)],
    name="budget_store",
)
def budget_store_fixture(request: pytest.FixtureRequest) -> Iterator[object]:
    """Budget-Speicher: In-Memory immer, Postgres nur mit ``AURORA_TEST_DB_URL``.

    Die Postgres-Variante setzt ``001_schema.sql`` und
    ``002_budget_erweiterung.sql`` voraus und leert die Budget-Tabellen vor
    und nach jedem Test.
    """
    if request.param == "memory":
        from core.budget_repository import InMemoryBudgetRepository

        yield InMemoryBudgetRepository()
        return

    if not DB_URL:
        pytest.skip("AURORA_TEST_DB_URL nicht gesetzt")

    from core.postgres_budget_repository import PostgresBudgetRepository

    _budget_tabellen_leeren()
    repository = PostgresBudgetRepository(DB_URL)
    try:
        yield repository
    finally:
        _budget_tabellen_leeren()
        repository.close()


def _permission_tabellen_leeren() -> None:
    import psycopg

    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("TRUNCATE permissions RESTART IDENTITY CASCADE")


@pytest.fixture(
    params=["memory", pytest.param("postgres", marks=pytest.mark.db)],
    name="permission_store",
)
def permission_store_fixture(request: pytest.FixtureRequest) -> Iterator[object]:
    """Berechtigungsspeicher: In-Memory immer, Postgres nur mit ``AURORA_TEST_DB_URL``."""
    if request.param == "memory":
        from core.permission_repository import InMemoryPermissionRepository

        yield InMemoryPermissionRepository()
        return

    if not DB_URL:
        pytest.skip("AURORA_TEST_DB_URL nicht gesetzt")

    from core.postgres_permission_repository import PostgresPermissionRepository

    _permission_tabellen_leeren()
    repository = PostgresPermissionRepository(DB_URL)
    try:
        yield repository
    finally:
        _permission_tabellen_leeren()
        repository.close()


def _beispielaufgabe_anlegen() -> None:
    """Freigaben verweisen per Fremdschlüssel auf tasks; die Tests nutzen diese feste ID."""
    import psycopg

    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO tasks (id, creator) VALUES "
            "('11111111-1111-1111-1111-111111111111', 'test') ON CONFLICT DO NOTHING"
        )


def _approval_tabellen_leeren() -> None:
    import psycopg

    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("TRUNCATE approvals RESTART IDENTITY CASCADE")


@pytest.fixture(
    params=["memory", pytest.param("postgres", marks=pytest.mark.db)],
    name="approval_store",
)
def approval_store_fixture(request: pytest.FixtureRequest) -> Iterator[object]:
    """Freigabenspeicher: In-Memory immer, Postgres nur mit ``AURORA_TEST_DB_URL``."""
    if request.param == "memory":
        from core.approvals import InMemoryApprovalRepository

        yield InMemoryApprovalRepository()
        return

    if not DB_URL:
        pytest.skip("AURORA_TEST_DB_URL nicht gesetzt")

    from core.postgres_approval_repository import PostgresApprovalRepository

    _approval_tabellen_leeren()
    _beispielaufgabe_anlegen()
    repository = PostgresApprovalRepository(DB_URL)
    try:
        yield repository
    finally:
        _approval_tabellen_leeren()
        repository.close()


def _modellkatalog_tabellen_leeren() -> None:
    import psycopg

    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("TRUNCATE model_catalog RESTART IDENTITY CASCADE")


@pytest.fixture(
    params=["memory", pytest.param("postgres", marks=pytest.mark.db)],
    name="model_catalog_store",
)
def model_catalog_store_fixture(request: pytest.FixtureRequest) -> Iterator[object]:
    """Modellkatalog: In-Memory immer, Postgres nur mit ``AURORA_TEST_DB_URL``.

    Die Postgres-Variante setzt ``001_schema.sql`` und
    ``004_model_catalog_erweiterung.sql`` voraus.
    """
    if request.param == "memory":
        from gateway.model_catalog import InMemoryModelCatalogRepository

        yield InMemoryModelCatalogRepository()
        return

    if not DB_URL:
        pytest.skip("AURORA_TEST_DB_URL nicht gesetzt")

    from gateway.postgres_model_catalog import PostgresModelCatalogRepository

    _modellkatalog_tabellen_leeren()
    repository = PostgresModelCatalogRepository(DB_URL)
    try:
        yield repository
    finally:
        _modellkatalog_tabellen_leeren()
        repository.close()


def _audit_tabellen_leeren() -> None:
    import psycopg

    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("TRUNCATE audit_logs RESTART IDENTITY")


@pytest.fixture(
    params=["memory", pytest.param("postgres", marks=pytest.mark.db)],
    name="audit_store",
)
def audit_store_fixture(request: pytest.FixtureRequest) -> Iterator[object]:
    """Audit-Speicher: In-Memory immer, Postgres nur mit ``AURORA_TEST_DB_URL``.

    Die Postgres-Variante setzt ``001_schema.sql`` und
    ``003_audit_unveraenderlich.sql`` voraus.
    """
    if request.param == "memory":
        from core.audit import InMemoryAuditStore

        yield InMemoryAuditStore()
        return

    if not DB_URL:
        pytest.skip("AURORA_TEST_DB_URL nicht gesetzt")

    from core.postgres_audit_repository import PostgresAuditRepository

    _audit_tabellen_leeren()
    repository = PostgresAuditRepository(DB_URL)
    try:
        yield repository
    finally:
        _audit_tabellen_leeren()
        repository.close()


@pytest.fixture(autouse=True)
def _platzhalter_konfiguration(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests laufen gegen feste Platzhalter-Konfigurationen, nie gegen die echte config/.

    Die echte Konfiguration (Modelle, Preise) ändert sich; ihre Gültigkeit prüft
    ``tests/test_echte_konfiguration.py`` ausdrücklich über eigene Pfade.
    """
    import gateway.model_catalog as katalog
    import gateway.pricing as preise

    fixtures = Path(__file__).parent / "fixtures"
    monkeypatch.setattr(katalog, "STANDARD_PFAD", fixtures / "models_platzhalter.yaml")
    monkeypatch.setattr(preise, "STANDARD_PFAD", fixtures / "pricing_platzhalter.yaml")
