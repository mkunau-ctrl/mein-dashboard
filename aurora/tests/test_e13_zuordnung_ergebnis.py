"""API und Dashboard: Zuordnung, Ergebnis und Kosten (Etappe E13, T4).

Kein Netzwerk, keine Datenbank: alle Speicher sind In-Memory. Der Antworttext
stammt aus einem Ereignis und muss in HTML escaped und in der API redigiert
erscheinen.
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
from core.budget_repository import InMemoryBudgetRepository, ModelCall
from core.repository import InMemoryTaskRepository, TaskEvent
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
    budget_store: InMemoryBudgetRepository
    csrf: str = field(default="")

    def login(self) -> str:
        antwort = self.client.post("/api/login", json={"password": PASSWORT})
        assert antwort.status_code == 200, antwort.text
        self.csrf = antwort.json()["csrf_token"]
        return self.csrf


def _build(admin_hash: str) -> Harness:
    repo = InMemoryTaskRepository()
    budget_store = InMemoryBudgetRepository()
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
                AgentInfo(name="ceo", description="Strategie"),
                AgentInfo(name="developer", description="Software"),
                AgentInfo(name="monitor", description="Betrieb"),
            ]
        ),
        logs=InMemoryLogReader(["harmlos"]),
        health=StaticHealthProvider({"api": "ok"}),
        settings_dump=lambda: {"database_url": "pos…test"},
        model_calls=budget_store.list_model_calls,
        task_classes={"architektur", "klassifizierung"},
    )
    return Harness(client=TestClient(create_app(deps)), deps=deps, repo=repo, budget_store=budget_store)


@pytest.fixture
def harness(admin_hash: str) -> Harness:
    aufbau = _build(admin_hash)
    try:
        yield aufbau
    finally:
        aufbau.client.close()


def _aufgabe_mit_ausgabe(
    harness: Harness, text: str, *, event_detail: str | None = None
) -> str:
    aufgabe = harness.deps.tasks.create_task(
        creator="user:test", input_text=text, assignee="ceo"
    )
    if event_detail is not None:
        harness.repo.add_event(
            TaskEvent(
                task_id=aufgabe.id,
                event_type="agent_output",
                actor="agent:ceo",
                detail=event_detail,
                created_at=JETZT,
            )
        )
    return aufgabe.id


# -- API -------------------------------------------------------------------
def test_api_nimmt_assignee_und_task_class(harness: Harness) -> None:
    csrf = harness.login()

    antwort = harness.client.post(
        "/api/tasks",
        json={
            "input_text": "Prüfe die Anmeldung",
            "assignee": "agent:developer",
            "task_class": "klassifizierung",
        },
        headers={"X-CSRF-Token": csrf},
    )

    assert antwort.status_code == 201, antwort.text
    daten = antwort.json()
    assert daten["assignee"] == "developer"
    assert daten["task_class"] == "klassifizierung"
    gespeichert = harness.repo.get_task(daten["id"])
    assert gespeichert is not None
    assert gespeichert.assignee == "developer"


def test_claim_behaelt_den_gewaehlten_agenten(harness: Harness) -> None:
    aufgabe = harness.deps.tasks.create_task(
        creator="user:test", input_text="Auftrag", assignee="ceo"
    )

    reserviert = harness.deps.tasks.claim_next("worker")

    assert reserviert is not None
    assert reserviert.id == aufgabe.id
    assert reserviert.assignee == "ceo"
    assert reserviert.status.value == "ASSIGNED"


def test_api_lehnt_unbekannten_agenten_ab(harness: Harness) -> None:
    csrf = harness.login()

    antwort = harness.client.post(
        "/api/tasks",
        json={"input_text": "Text", "assignee": "hacker"},
        headers={"X-CSRF-Token": csrf},
    )

    assert antwort.status_code == 422
    assert harness.repo.list_tasks() == []


def test_api_lehnt_unbekannte_klasse_ab(harness: Harness) -> None:
    csrf = harness.login()

    antwort = harness.client.post(
        "/api/tasks",
        json={"input_text": "Text", "task_class": "gibtsnicht"},
        headers={"X-CSRF-Token": csrf},
    )

    assert antwort.status_code == 422
    assert harness.repo.list_tasks() == []


def test_api_schreiben_bleibt_csrf_pflichtig(harness: Harness) -> None:
    harness.login()

    antwort = harness.client.post(
        "/api/tasks", json={"input_text": "Text", "assignee": "ceo"}
    )

    assert antwort.status_code == 403
    assert harness.repo.list_tasks() == []


def test_api_detail_zeigt_ergebnis_redigiert_und_kosten(harness: Harness) -> None:
    harness.login()
    task_id = _aufgabe_mit_ausgabe(
        harness,
        "Frage",
        event_detail="Antwort mit api_key=sk-geheim-1234 und Inhalt",
    )
    harness.budget_store.add_model_call(
        ModelCall(
            provider="openrouter",
            model_id="free-modell",
            task_id=task_id,
            tokens_in=10,
            tokens_out=5,
            cost_cents=7,
            task_class="architektur",
            created_at=JETZT,
        )
    )

    antwort = harness.client.get(f"/api/tasks/{task_id}")

    assert antwort.status_code == 200
    daten = antwort.json()
    assert daten["result"] is not None
    assert "Antwort mit" in daten["result"]
    assert "sk-geheim" not in daten["result"]
    assert daten["model_calls"][0]["model_id"] == "free-modell"
    assert daten["model_calls"][0]["tokens_in"] == 10
    assert daten["model_calls"][0]["cost_eur"] == "0.07"


# -- Dashboard -------------------------------------------------------------
def test_detailseite_zeigt_ergebnis_und_kosten(harness: Harness) -> None:
    harness.login()
    task_id = _aufgabe_mit_ausgabe(
        harness, "Frage", event_detail="Die Antwort steht hier."
    )
    harness.budget_store.add_model_call(
        ModelCall(
            provider="openrouter",
            model_id="free-modell",
            task_id=task_id,
            tokens_in=10,
            tokens_out=5,
            cost_cents=7,
            created_at=JETZT,
        )
    )

    html = harness.client.get(f"/tasks/{task_id}").text

    assert "Die Antwort steht hier." in html
    assert "free-modell" in html
    assert "0,07 €" in html


def test_detailseite_escaped_skript_im_ergebnis(harness: Harness) -> None:
    harness.login()
    task_id = _aufgabe_mit_ausgabe(
        harness, "Frage", event_detail="<script>alert('xss')</script>"
    )

    html = harness.client.get(f"/tasks/{task_id}").text

    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_formular_nimmt_agent_und_klasse(harness: Harness) -> None:
    csrf = harness.login()

    antwort = harness.client.post(
        "/tasks",
        data={
            "csrf_token": csrf,
            "input_text": "Formularaufgabe",
            "assignee": "developer",
            "task_class": "architektur",
        },
        follow_redirects=False,
    )

    assert antwort.status_code == 303
    task_id = antwort.headers["location"].rsplit("/", 1)[-1]
    aufgabe = harness.repo.get_task(task_id)
    assert aufgabe is not None
    assert aufgabe.assignee == "developer"
    assert aufgabe.task_class == "architektur"


def test_formular_lehnt_unbekannten_agenten_ab(harness: Harness) -> None:
    csrf = harness.login()

    antwort = harness.client.post(
        "/tasks",
        data={"csrf_token": csrf, "input_text": "Text", "assignee": "hacker"},
    )

    assert antwort.status_code == 200
    assert "Unbekannter Agent." in antwort.text
    assert harness.repo.list_tasks() == []


def test_formular_bietet_die_agenten_an(harness: Harness) -> None:
    harness.login()

    html = harness.client.get("/tasks").text

    assert '<option value="ceo">ceo</option>' in html
    assert '<option value="monitor">monitor</option>' in html
    assert '<option value="architektur">architektur</option>' in html


def test_formular_bleibt_csrf_pflichtig(harness: Harness) -> None:
    harness.login()

    antwort = harness.client.post(
        "/tasks", data={"input_text": "Ohne Token", "assignee": "ceo"}
    )

    assert antwort.status_code == 403
    assert harness.repo.list_tasks() == []
