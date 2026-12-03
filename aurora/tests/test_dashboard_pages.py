"""Serverseitig gerenderte Oberfläche mit ``TestClient`` (Etappe E10, T1).

Kein Netzwerk, keine Datenbank, keine echten Schlüssel: alle Bausteine werden
injiziert. Geprüft werden Anmeldung, Weiterleitung, Autoescaping (XSS),
CSRF-Pflicht aller Schreibformulare und Redaction der Ausgabe.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from core.approvals import ApprovalManager, ApprovalStatus, InMemoryApprovalRepository
from core.audit import AuditLogger, InMemoryAuditStore
from core.budget_manager import BudgetManager
from core.budget_repository import InMemoryBudgetRepository, ModelCall
from core.repository import InMemoryTaskRepository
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
    KnowledgeEntry,
    Project,
    StaticHealthProvider,
)
from gateway.model_catalog import CatalogModel, InMemoryModelCatalogRepository

GUTES_PASSWORT = "nur-ein-test-passwort"
FALSCHES_PASSWORT = "falsches-test-passwort"
GEHEIMNIS_LOG = "sk-test-1234567890"
GEHEIMNIS_PASSWORT = "password=supergeheim"


@pytest.fixture(scope="session")
def admin_hash() -> str:
    return hash_password(GUTES_PASSWORT)


@dataclass
class Harness:
    client: TestClient
    deps: AppDependencies
    task_repo: InMemoryTaskRepository
    approvals: ApprovalManager
    approval_store: InMemoryApprovalRepository = field(
        default_factory=InMemoryApprovalRepository
    )

    def login(self) -> str:
        antwort = self.client.post("/api/login", json={"password": GUTES_PASSWORT})
        assert antwort.status_code == 200, antwort.text
        return antwort.json()["csrf_token"]

    def aufgabe(self, text: str = "Testaufgabe") -> str:
        aufgabe = self.deps.tasks.create_task(
            creator="agent:ceo", input_text=text, actor="agent:ceo"
        )
        return aufgabe.id


def _build(admin_hash: str) -> Harness:
    task_repo = InMemoryTaskRepository()
    tasks = TaskManager(task_repo)
    budget_store = InMemoryBudgetRepository()
    budget_store.add_model_call(
        ModelCall(
            provider="test-anbieter",
            model_id="test/modell-kostenlos",
            tokens_in=10,
            tokens_out=5,
            cost_cents=0,
            task_class="einfach",
        )
    )
    budgets = BudgetManager(budget_store)
    approval_store = InMemoryApprovalRepository()
    approvals = ApprovalManager(approval_store)
    audit_store = InMemoryAuditStore()

    modelle = InMemoryModelCatalogRepository()
    modelle.upsert_model(
        CatalogModel(
            id="test/modell-kostenlos",
            provider="openrouter",
            is_free=True,
            context_window=8192,
            max_output_tokens=1024,
            supports_json=True,
        )
    )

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
        tasks=tasks,
        task_repository=task_repo,
        budgets=budgets,
        approvals=approvals,
        approval_store=approval_store,
        audit=AuditLogger(audit_store),
        audit_store=audit_store,
        models=modelle,
        projects=InMemoryProjectRepository(
            [
                Project(
                    id="11111111-1111-1111-1111-111111111111",
                    name="Beispielprojekt",
                    path="projects/beispiel",
                    status="active",
                    description="Nur Testdaten",
                )
            ]
        ),
        knowledge=InMemoryKnowledgeRepository(
            [
                KnowledgeEntry(
                    id="22222222-2222-2222-2222-222222222222",
                    title="Beispielwissen",
                    content="Inhalt ohne Geheimnis",
                    source="test",
                    tags=["test"],
                )
            ]
        ),
        agents=InMemoryAgentRegistry(
            [
                AgentInfo(
                    name="ceo",
                    description="Strategie",
                    task_class="architektur",
                    limits={"max_calls_per_run": 1},
                )
            ]
        ),
        logs=InMemoryLogReader(
            [
                f'{{"message": "Anmeldung mit {GEHEIMNIS_LOG}"}}',
                f'{{"message": "{GEHEIMNIS_PASSWORT}"}}',
                "{\"message\": \"<script>alert('log-xss')</script>\"}",
                '{"message": "harmlos"}',
            ]
        ),
        health=StaticHealthProvider({"api": "ok", "postgres": "ok"}),
        settings_dump=lambda: {
            "database_url": "pos…test",
            "openrouter_api_key": "sk-…1234",
            "aurora_budget_eur": 25.0,
        },
        model_calls=budget_store.list_model_calls,
    )
    client = TestClient(create_app(deps))
    return Harness(
        client=client,
        deps=deps,
        task_repo=task_repo,
        approvals=approvals,
        approval_store=approval_store,
    )


@pytest.fixture
def harness(admin_hash: str) -> Iterator[Harness]:
    aufbau = _build(admin_hash)
    try:
        yield aufbau
    finally:
        aufbau.client.close()


SEITEN = [
    "/",
    "/agents",
    "/tasks",
    "/projects",
    "/models",
    "/costs",
    "/knowledge",
    "/approvals",
    "/logs",
    "/settings",
]


# -- Anmeldung über die Seite ----------------------------------------------
def test_login_seite_ist_ohne_sitzung_erreichbar(harness: Harness) -> None:
    antwort = harness.client.get("/login")

    assert antwort.status_code == 200
    assert "Anmelden" in antwort.text
    assert "/static/app.css" in antwort.text
    assert "password" in antwort.text


def test_login_formular_meldet_an(harness: Harness) -> None:
    antwort = harness.client.post(
        "/login", data={"password": GUTES_PASSWORT}, follow_redirects=False
    )

    assert antwort.status_code == 303
    assert antwort.headers["location"] == "/"
    assert "httponly" in antwort.headers["set-cookie"].lower()
    assert harness.client.get("/").status_code == 200


def test_login_formular_mit_falschem_passwort(harness: Harness) -> None:
    antwort = harness.client.post("/login", data={"password": FALSCHES_PASSWORT})

    assert antwort.status_code == 401
    assert "Anmeldung fehlgeschlagen" in antwort.text
    assert "argon2" not in antwort.text.lower()
    assert FALSCHES_PASSWORT not in antwort.text


# -- Zugriffsschutz --------------------------------------------------------
@pytest.mark.parametrize("pfad", SEITEN)
def test_seiten_ohne_login_leiten_auf_login(harness: Harness, pfad: str) -> None:
    antwort = harness.client.get(pfad, follow_redirects=False)

    assert antwort.status_code == 303
    assert antwort.headers["location"] == "/login"


def test_aufgabendetail_ohne_login_leitet_auf_login(harness: Harness) -> None:
    task_id = harness.aufgabe()

    antwort = harness.client.get(f"/tasks/{task_id}", follow_redirects=False)

    assert antwort.status_code == 303
    assert antwort.headers["location"] == "/login"


@pytest.mark.parametrize("pfad", SEITEN)
def test_jede_seite_ist_nach_login_erreichbar(harness: Harness, pfad: str) -> None:
    harness.login()

    antwort = harness.client.get(pfad)

    assert antwort.status_code == 200, antwort.text
    assert "AURORA" in antwort.text


def test_aufgabendetail_nach_login(harness: Harness) -> None:
    task_id = harness.aufgabe("Detailansicht")
    harness.login()

    antwort = harness.client.get(f"/tasks/{task_id}")

    assert antwort.status_code == 200
    assert "Detailansicht" in antwort.text
    assert task_id in antwort.text


def test_unbekannte_aufgabe_ist_404(harness: Harness) -> None:
    harness.login()

    antwort = harness.client.get("/tasks/33333333-3333-3333-3333-333333333333")

    assert antwort.status_code == 404


# -- Geheimnisse und XSS ---------------------------------------------------
def test_keine_geheimnisse_im_html(harness: Harness) -> None:
    harness.login()

    html = "\n".join(harness.client.get(pfad).text for pfad in SEITEN)

    assert GEHEIMNIS_LOG not in html
    assert "supergeheim" not in html
    assert GUTES_PASSWORT not in html
    assert "argon2" not in html.lower()
    assert "[REDACTED]" in harness.client.get("/logs").text


def test_aufgabentext_wird_escaped(harness: Harness) -> None:
    csrf = harness.login()
    boese = "<script>alert('xss')</script>"

    angelegt = harness.client.post(
        "/tasks",
        data={"csrf_token": csrf, "input_text": boese},
        follow_redirects=False,
    )
    assert angelegt.status_code == 303
    detail = harness.client.get(angelegt.headers["location"]).text
    liste = harness.client.get("/tasks").text

    for html in (detail, liste):
        assert "&lt;script&gt;" in html
        assert boese not in html
        assert "<script>alert" not in html


def test_logzeilen_werden_escaped(harness: Harness) -> None:
    harness.login()

    html = harness.client.get("/logs").text

    assert "&lt;script&gt;alert(" in html
    assert "<script>alert('log-xss')</script>" not in html


# -- CSRF-Pflicht aller Schreibformulare -----------------------------------
def test_schreibformulare_ohne_csrf_abgelehnt(harness: Harness) -> None:
    harness.login()
    task_id = harness.aufgabe()
    freigabe = harness.approvals.request("agent:ceo", "external")

    ziele = [
        ("/tasks", {"input_text": "Ohne Token"}),
        (f"/tasks/{task_id}/cancel", {"reason": "Test"}),
        (f"/approvals/{freigabe.id}/decision", {"approve": "true"}),
        ("/logout", {}),
    ]
    for pfad, daten in ziele:
        ohne = harness.client.post(pfad, data=daten)
        falsch = harness.client.post(pfad, data={**daten, "csrf_token": "falsch"})

        assert ohne.status_code == 403, pfad
        assert falsch.status_code == 403, pfad

    assert harness.approvals.get(freigabe.id).status is ApprovalStatus.PENDING
    assert harness.task_repo.get_task(task_id).status.value == "QUEUED"


def test_csrf_token_wird_in_formularen_ausgegeben(harness: Harness) -> None:
    csrf = harness.login()

    html = harness.client.get("/tasks").text

    assert f'name="csrf_token" value="{csrf}"' in html


# -- Schreibende Aktionen über Formulare -----------------------------------
def test_aufgabe_ueber_formular_anlegen(harness: Harness) -> None:
    csrf = harness.login()

    antwort = harness.client.post(
        "/tasks",
        data={
            "csrf_token": csrf,
            "input_text": "Formularaufgabe",
            "success_criteria": "Grün",
            "priority": "2",
        },
        follow_redirects=False,
    )

    assert antwort.status_code == 303
    assert antwort.headers["location"].startswith("/tasks/")
    task_id = antwort.headers["location"].rsplit("/", 1)[-1]
    aufgabe = harness.task_repo.get_task(task_id)
    assert aufgabe is not None
    assert aufgabe.input_text == "Formularaufgabe"
    assert aufgabe.status.value == "QUEUED"
    assert aufgabe.creator == "user:admin"


def test_aufgabe_ueber_formular_abbrechen(harness: Harness) -> None:
    task_id = harness.aufgabe()
    csrf = harness.login()

    antwort = harness.client.post(
        f"/tasks/{task_id}/cancel",
        data={"csrf_token": csrf, "reason": "Nicht mehr nötig"},
        follow_redirects=False,
    )

    assert antwort.status_code == 303
    assert harness.task_repo.get_task(task_id).status.value == "CANCELLED"


def test_freigabe_ueber_formular_genehmigen_und_ablehnen(harness: Harness) -> None:
    csrf = harness.login()
    erste = harness.approvals.request("agent:ceo", "external")
    zweite = harness.approvals.request("agent:developer", "irreversible")

    genehmigt = harness.client.post(
        f"/approvals/{erste.id}/decision",
        data={"csrf_token": csrf, "approve": "true", "reason": "Geprüft"},
        follow_redirects=False,
    )
    abgelehnt = harness.client.post(
        f"/approvals/{zweite.id}/decision",
        data={"csrf_token": csrf, "approve": "false", "reason": "Zu riskant"},
        follow_redirects=False,
    )

    assert genehmigt.status_code == 303
    assert abgelehnt.status_code == 303
    gespeichert = harness.approvals.get(erste.id)
    assert gespeichert.status is ApprovalStatus.APPROVED
    assert gespeichert.decided_by == "user:admin"
    assert harness.approvals.get(zweite.id).status is ApprovalStatus.DENIED


def test_abmelden_ueber_formular(harness: Harness) -> None:
    csrf = harness.login()

    antwort = harness.client.post(
        "/logout", data={"csrf_token": csrf}, follow_redirects=False
    )

    assert antwort.status_code == 303
    assert antwort.headers["location"] == "/login"
    assert harness.client.get("/", follow_redirects=False).status_code == 303


# -- Inhalte und statische Dateien -----------------------------------------
def test_uebersicht_zeigt_status_budget_und_freigaben(harness: Harness) -> None:
    csrf = harness.login()
    harness.aufgabe("Offene Arbeit")
    abgebrochen = harness.aufgabe("Erledigt")
    harness.client.post(
        f"/tasks/{abgebrochen}/cancel",
        data={"csrf_token": csrf, "reason": "fertig"},
    )
    harness.approvals.request("agent:ceo", "external")

    html = harness.client.get("/").text

    assert "ceo" in html
    assert "25,00" in html
    assert "Offene Arbeit" in html or "Testaufgabe" in html or "Erledigt" in html
    assert "Freigabe" in html
    assert "System" in html
    assert "test/modell-kostenlos" in html


def test_statische_dateien_ohne_login(harness: Harness) -> None:
    css = harness.client.get("/static/app.css")
    js = harness.client.get("/static/app.js")

    assert css.status_code == 200
    assert css.headers["content-type"].startswith("text/css")
    assert "#1F6F5C" in css.text or "#1f6f5c" in css.text.lower()
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]


def test_seiten_haben_keine_inline_skripte_oder_stile(harness: Harness) -> None:
    harness.login()

    for pfad in SEITEN:
        antwort = harness.client.get(pfad)
        html = antwort.text
        assert "style=" not in html, pfad
        assert "<style" not in html, pfad
        assert 'src="/static/app.js"' in html, pfad
        assert "script-src 'self'" in antwort.headers["content-security-policy"]


def test_einstellungen_sind_nur_lesbar(harness: Harness) -> None:
    csrf = harness.login()

    lesen = harness.client.get("/settings")
    schreiben = harness.client.post(
        "/settings",
        data={"csrf_token": csrf, "host": "0.0.0.0"},
        headers={"X-CSRF-Token": csrf},
    )

    assert lesen.status_code == 200
    assert "127.0.0.1" in lesen.text
    assert schreiben.status_code == 405
