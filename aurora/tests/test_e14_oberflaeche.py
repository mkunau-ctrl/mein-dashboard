"""API und Dashboard: Plan-Kette sichtbar machen (Etappe E14, T4).

Kein Netzwerk, keine Datenbank: alle Speicher sind In-Memory. Auftragstexte
werden escaped, Schreibformulare bleiben CSRF-pflichtig, Eltern- und
Kindaufgaben sind verlinkt, die Gesamtkosten werden summiert.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from core.approvals import ApprovalManager, InMemoryApprovalRepository
from core.audit import AuditLogger, InMemoryAuditStore
from core.budget_manager import BudgetManager
from core.budget_repository import InMemoryBudgetRepository
from core.repository import InMemoryTaskRepository, Task
from core.task_manager import TaskManager
from dashboard.backend.app import AppDependencies, create_app
from dashboard.backend.auth import hash_password
from dashboard.backend.settings import ApiSettings
from dashboard.backend.stores import (
    AgentInfo,
    InMemoryAgentRegistry,
    InMemoryKnowledgeRepository,
    InMemoryLogReader,
    InMemoryProjectRepository,
    StaticHealthProvider,
)
from gateway.model_catalog import InMemoryModelCatalogRepository

PASSWORT = "nur-ein-test-passwort"
JETZT = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="session")
def admin_hash() -> str:
    return hash_password(PASSWORT)


@dataclass
class Harness:
    client: TestClient
    deps: AppDependencies
    repo: InMemoryTaskRepository
    csrf: str = field(default="")

    def login(self) -> str:
        antwort = self.client.post("/api/login", json={"password": PASSWORT})
        assert antwort.status_code == 200, antwort.text
        self.csrf = antwort.json()["csrf_token"]
        return self.csrf


def _build(admin_hash: str) -> Harness:
    repo = InMemoryTaskRepository()
    approval_store = InMemoryApprovalRepository()
    audit_store = InMemoryAuditStore()
    settings = ApiSettings(
        session_secret=SecretStr("test-session-geheim-nicht-echt"),
        admin_password_hash=SecretStr(admin_hash),
        cookie_secure=False,
        login_max_attempts=10,
        login_window_seconds=60,
        login_lockout_seconds=120,
    )
    deps = AppDependencies(
        settings=settings,
        tasks=TaskManager(repo, clock=lambda: JETZT),
        task_repository=repo,
        budgets=BudgetManager(InMemoryBudgetRepository(), clock=lambda: JETZT),
        approvals=ApprovalManager(approval_store, clock=lambda: JETZT),
        approval_store=approval_store,
        audit=AuditLogger(audit_store),
        audit_store=audit_store,
        models=InMemoryModelCatalogRepository(),
        projects=InMemoryProjectRepository(),
        knowledge=InMemoryKnowledgeRepository(),
        agents=InMemoryAgentRegistry(
            [
                AgentInfo(name="orchestrator", description="Planung"),
                AgentInfo(name="ceo", description="Strategie"),
                AgentInfo(name="developer", description="Software"),
                AgentInfo(name="research", description="Recherche"),
            ]
        ),
        logs=InMemoryLogReader(["harmlos"]),
        health=StaticHealthProvider({"api": "ok"}),
        settings_dump=lambda: {"database_url": "pos…test"},
        task_classes={"planung", "architektur"},
    )
    return Harness(client=TestClient(create_app(deps)), deps=deps, repo=repo)


@pytest.fixture
def harness(admin_hash: str) -> Harness:
    aufbau = _build(admin_hash)
    try:
        yield aufbau
    finally:
        aufbau.client.close()


def _kette(harness: Harness, *, ziel: str = "Baue eine Anwendung") -> tuple[Task, Task, Task]:
    eltern = harness.deps.tasks.create_task(
        creator="user:test", input_text=ziel, assignee="orchestrator"
    )
    schritt1 = harness.deps.tasks.create_task(
        creator="user:test",
        input_text="Sammle Fakten",
        assignee="research",
        parent_id=eltern.id,
        idempotency_key=f"plan:{eltern.id}:s1",
    )
    schritt2 = harness.deps.tasks.create_task(
        creator="user:test",
        input_text="Baue die Anwendung",
        assignee="developer",
        parent_id=eltern.id,
        idempotency_key=f"plan:{eltern.id}:s2",
    )
    harness.deps.tasks.add_cost(schritt1.id, 0.10)
    harness.deps.tasks.add_cost(schritt2.id, 0.05)
    return eltern, schritt1, schritt2


# -- API -------------------------------------------------------------------
def test_api_liste_zeigt_elternbeziehung(harness: Harness) -> None:
    harness.login()
    eltern, _, schritt = _kette(harness)

    daten = harness.client.get("/api/tasks").json()["tasks"]
    nach_id = {aufgabe["id"]: aufgabe for aufgabe in daten}

    assert nach_id[schritt.id]["parent_id"] == eltern.id
    assert nach_id[eltern.id]["parent_id"] is None


def test_api_detail_listet_schritte_und_gesamtkosten(harness: Harness) -> None:
    harness.login()
    eltern, schritt1, schritt2 = _kette(harness)

    daten = harness.client.get(f"/api/tasks/{eltern.id}").json()

    kinder = {kind["id"]: kind for kind in daten["children"]}
    assert set(kinder) == {schritt1.id, schritt2.id}
    assert kinder[schritt2.id]["assignee"] == "developer"
    assert kinder[schritt2.id]["status"] == "QUEUED"
    assert daten["total_cost_eur"] == "0.15"


# -- Dashboard -------------------------------------------------------------
def test_liste_verlinkt_kind_mit_elternaufgabe(harness: Harness) -> None:
    harness.login()
    eltern, _, schritt = _kette(harness)

    html = harness.client.get("/tasks").text

    assert "Teil von" in html
    assert f'href="/tasks/{eltern.id}"' in html
    assert f'href="/tasks/{schritt.id}"' in html


def test_detailseite_zeigt_schritte_status_agent_und_gesamtkosten(harness: Harness) -> None:
    harness.login()
    eltern, _, _ = _kette(harness)

    html = harness.client.get(f"/tasks/{eltern.id}").text

    assert "Schritte der Kette" in html
    assert "Sammle Fakten" in html
    assert "developer" in html
    assert "0,1000" not in html  # Anzeige ist Euro mit vier Nachkommastellen
    assert "0.1000" in html
    assert "Gesamtkosten" in html
    assert "0.1500" in html


def test_kindseite_verlinkt_zur_elternaufgabe(harness: Harness) -> None:
    harness.login()
    eltern, _, schritt = _kette(harness)

    html = harness.client.get(f"/tasks/{schritt.id}").text

    assert "Teil von" in html
    assert f'href="/tasks/{eltern.id}"' in html


def test_auftragstext_wird_escaped(harness: Harness) -> None:
    harness.login()
    boese = "<script>alert('xss')</script>"
    eltern, _, _ = _kette(harness, ziel=boese)

    liste = harness.client.get("/tasks").text
    detail = harness.client.get(f"/tasks/{eltern.id}").text

    for html in (liste, detail):
        assert "<script>alert" not in html
        assert "&lt;script&gt;" in html


def test_orchestrator_formular_legt_auftrag_an(harness: Harness) -> None:
    csrf = harness.login()

    antwort = harness.client.post(
        "/tasks",
        data={
            "csrf_token": csrf,
            "assignee": "orchestrator",
            "input_text": "Ziel aus dem Formular",
            "success_criteria": "Fertig",
        },
        follow_redirects=False,
    )

    assert antwort.status_code == 303
    aufgabe = harness.repo.get_task(antwort.headers["location"].rsplit("/", 1)[-1])
    assert aufgabe is not None
    assert aufgabe.assignee == "orchestrator"
    assert aufgabe.success_criteria == "Fertig"


def test_orchestrator_formular_bleibt_csrf_pflichtig(harness: Harness) -> None:
    harness.login()

    antwort = harness.client.post(
        "/tasks",
        data={
            "assignee": "orchestrator",
            "input_text": "Ohne Token",
            "success_criteria": "Fertig",
        },
    )

    assert antwort.status_code == 403
    assert harness.repo.list_tasks() == []


def test_seite_bietet_das_orchestrator_formular(harness: Harness) -> None:
    harness.login()

    html = harness.client.get("/tasks").text

    assert "Auftrag an den Orchestrator" in html
    assert 'value="orchestrator"' in html
    assert 'id="orchestrator_ziel"' in html
