"""API-Endpunkte mit ``TestClient`` und reinen In-Memory-Abhängigkeiten (E9, T1).

Kein Netzwerk, keine Datenbank, keine echten Schlüssel: alle Bausteine werden
injiziert. Geprüft werden Anmeldung, Sitzung, CSRF, Rechte und Redaction.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from core.approvals import ApprovalManager, ApprovalStatus, InMemoryApprovalRepository
from core.audit import AuditLogger, InMemoryAuditStore
from core.budget_manager import BudgetManager
from core.budget_repository import InMemoryBudgetRepository
from core.repository import InMemoryTaskRepository
from core.task_manager import TaskManager
from dashboard.backend.app import AppDependencies, create_app
from dashboard.backend.auth import hash_password
from dashboard.backend.settings import ApiSettings
from dashboard.backend.stores import (
    AgentInfo,
    FileLogReader,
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


@pytest.fixture(scope="session")
def admin_hash() -> str:
    return hash_password(GUTES_PASSWORT)


@dataclass
class Harness:
    client: TestClient
    deps: AppDependencies
    task_repo: InMemoryTaskRepository = field(default_factory=InMemoryTaskRepository)
    approvals: ApprovalManager | None = None
    approval_store: InMemoryApprovalRepository | None = None

    def login(self) -> str:
        antwort = self.client.post("/api/login", json={"password": GUTES_PASSWORT})
        assert antwort.status_code == 200, antwort.text
        return antwort.json()["csrf_token"]

    def headers(self, csrf: str) -> dict[str, str]:
        return {"X-CSRF-Token": csrf}


def _build(
    admin_hash: str,
    *,
    cookie_secure: bool = False,
    login_max_attempts: int = 5,
    logs: list[str] | None = None,
) -> Harness:
    task_repo = InMemoryTaskRepository()
    tasks = TaskManager(task_repo)
    budgets = BudgetManager(InMemoryBudgetRepository())
    approval_store = InMemoryApprovalRepository()
    approvals = ApprovalManager(approval_store)
    audit_store = InMemoryAuditStore()
    audit = AuditLogger(audit_store)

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
    projekte = InMemoryProjectRepository(
        [
            Project(
                id="11111111-1111-1111-1111-111111111111",
                name="Beispielprojekt",
                path="projects/beispiel",
                status="active",
                description="Nur Testdaten",
            )
        ]
    )
    wissen = InMemoryKnowledgeRepository(
        [
            KnowledgeEntry(
                id="22222222-2222-2222-2222-222222222222",
                title="Beispielwissen",
                content="Inhalt ohne Geheimnis",
                source="test",
                tags=["test"],
            )
        ]
    )
    agenten = InMemoryAgentRegistry(
        [
            AgentInfo(
                name="ceo",
                description="Strategie",
                task_class="architektur",
                complex_task=False,
                limits={"max_calls_per_run": 1},
            )
        ]
    )
    health = StaticHealthProvider({"api": "ok", "postgres": "ok"})

    settings = ApiSettings(
        session_secret=SecretStr("test-session-geheim-nicht-echt"),
        admin_password_hash=SecretStr(admin_hash),
        cookie_secure=cookie_secure,
        login_max_attempts=login_max_attempts,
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
        audit=audit,
        audit_store=audit_store,
        models=modelle,
        projects=projekte,
        knowledge=wissen,
        agents=agenten,
        logs=InMemoryLogReader(
            logs
            if logs is not None
            else [
                '{"message": "Anmeldung mit sk-test-1234567890"}',
                '{"message": "password=supergeheim"}',
                '{"message": "harmlos"}',
            ]
        ),
        health=health,
        settings_dump=lambda: {
            "database_url": "pos…test",
            "openrouter_api_key": "sk-…1234",
            "aurora_budget_eur": 25.0,
        },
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


# -- Health und Sicherheits-Header -----------------------------------------
def test_health_ohne_login_und_mit_sicherheits_headern(harness: Harness) -> None:
    antwort = harness.client.get("/health")

    assert antwort.status_code == 200
    assert antwort.json() == {"status": "ok"}
    assert "postgres" not in antwort.text  # keine Details ohne Anmeldung
    kopf = {k.lower(): v for k, v in antwort.headers.items()}
    assert kopf["x-content-type-options"] == "nosniff"
    assert kopf["x-frame-options"] == "DENY"
    assert kopf["referrer-policy"] == "no-referrer"
    assert "default-src 'self'" in kopf["content-security-policy"]
    assert kopf["cache-control"] == "no-store"


@pytest.mark.parametrize(
    ("methode", "pfad"),
    [
        ("GET", "/api/overview"),
        ("GET", "/api/agents"),
        ("GET", "/api/tasks"),
        ("GET", "/api/projects"),
        ("GET", "/api/models"),
        ("GET", "/api/costs"),
        ("GET", "/api/knowledge"),
        ("GET", "/api/approvals"),
        ("GET", "/api/logs"),
        ("GET", "/api/settings"),
        ("POST", "/api/tasks"),
        ("POST", "/api/logout"),
    ],
)
def test_alle_endpunkte_ausser_login_und_health_brauchen_sitzung(
    harness: Harness, methode: str, pfad: str
) -> None:
    antwort = harness.client.request(methode, pfad, json={})

    assert antwort.status_code == 401
    assert antwort.json() == {"detail": "Nicht angemeldet"}
    assert antwort.headers["cache-control"] == "no-store"


# -- Login -----------------------------------------------------------------
def test_login_falsches_passwort_ohne_details(harness: Harness) -> None:
    antwort = harness.client.post("/api/login", json={"password": FALSCHES_PASSWORT})

    assert antwort.status_code == 401
    assert antwort.json() == {"detail": "Anmeldung fehlgeschlagen"}
    assert "argon2" not in antwort.text.lower()
    assert FALSCHES_PASSWORT not in antwort.text
    assert "set-cookie" not in antwort.headers


def test_login_sperre_nach_wiederholten_fehlversuchen(admin_hash: str) -> None:
    aufbau = _build(admin_hash, login_max_attempts=3)
    try:
        for _ in range(3):
            assert (
                aufbau.client.post(
                    "/api/login", json={"password": FALSCHES_PASSWORT}
                ).status_code
                == 401
            )
        gesperrt = aufbau.client.post("/api/login", json={"password": GUTES_PASSWORT})
        assert gesperrt.status_code == 429
        assert int(gesperrt.headers["retry-after"]) > 0
        assert "nicht-echt" not in gesperrt.text
    finally:
        aufbau.client.close()


def test_login_setzt_httponly_samesite_strict_cookie(admin_hash: str) -> None:
    aufbau = _build(admin_hash, cookie_secure=False)
    try:
        antwort = aufbau.client.post("/api/login", json={"password": GUTES_PASSWORT})

        assert antwort.status_code == 200
        cookie = antwort.headers["set-cookie"].lower()
        assert "httponly" in cookie
        assert "samesite=strict" in cookie
        assert "path=/" in cookie
        assert "secure" not in cookie  # Secure ist konfigurierbar (hier aus)
        assert antwort.json()["csrf_token"]
        assert GUTES_PASSWORT not in antwort.text
    finally:
        aufbau.client.close()


def test_secure_flag_ist_konfigurierbar(admin_hash: str) -> None:
    aufbau = _build(admin_hash, cookie_secure=True)
    try:
        antwort = aufbau.client.post("/api/login", json={"password": GUTES_PASSWORT})

        assert "secure" in antwort.headers["set-cookie"].lower()
    finally:
        aufbau.client.close()


def test_login_akzeptiert_auch_formular_encoded(harness: Harness) -> None:
    antwort = harness.client.post(
        "/api/login",
        content=f"password={GUTES_PASSWORT}".encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    assert antwort.status_code == 200


def test_manipulierte_sitzung_wird_abgelehnt(harness: Harness) -> None:
    harness.login()
    harness.client.cookies.set("aurora_session", "manipuliert")

    antwort = harness.client.get("/api/overview")

    assert antwort.status_code == 401


# -- CSRF ------------------------------------------------------------------
def test_schreibzugriff_ohne_csrf_wird_abgelehnt(harness: Harness) -> None:
    harness.login()

    ohne = harness.client.post("/api/tasks", json={"input_text": "Test"})
    falsch = harness.client.post(
        "/api/tasks", json={"input_text": "Test"}, headers={"X-CSRF-Token": "falsch"}
    )

    assert ohne.status_code == 403
    assert falsch.status_code == 403
    assert ohne.json() == {"detail": "CSRF-Token ungültig"}


def test_lesen_braucht_kein_csrf(harness: Harness) -> None:
    harness.login()

    assert harness.client.get("/api/tasks").status_code == 200


# -- Aufgaben --------------------------------------------------------------
def test_aufgabe_anlegen_und_abbrechen(harness: Harness) -> None:
    csrf = harness.login()

    angelegt = harness.client.post(
        "/api/tasks",
        json={
            "input_text": "Prüfe die Anmeldung",
            "success_criteria": "Tests grün",
            "priority": 3,
        },
        headers=harness.headers(csrf),
    )
    assert angelegt.status_code == 201
    daten = angelegt.json()
    assert daten["creator"] == "user:admin"
    assert daten["status"] == "QUEUED"

    liste = harness.client.get("/api/tasks")
    assert liste.status_code == 200
    assert any(eintrag["id"] == daten["id"] for eintrag in liste.json()["tasks"])

    detail = harness.client.get(f"/api/tasks/{daten['id']}")
    assert detail.status_code == 200
    assert detail.json()["id"] == daten["id"]

    abgebrochen = harness.client.post(
        f"/api/tasks/{daten['id']}/cancel",
        json={"reason": "Test"},
        headers=harness.headers(csrf),
    )
    assert abgebrochen.status_code == 200
    assert abgebrochen.json()["status"] == "CANCELLED"

    verlauf = harness.task_repo.list_events(daten["id"])
    assert any(event.actor == "user:admin" for event in verlauf)


def test_unbekannte_aufgabe_ohne_details(harness: Harness) -> None:
    harness.login()

    antwort = harness.client.get("/api/tasks/33333333-3333-3333-3333-333333333333")

    assert antwort.status_code == 404
    assert antwort.json() == {"detail": "Nicht gefunden"}


def test_aufgabentext_wird_laengenbegrenzt(harness: Harness) -> None:
    csrf = harness.login()

    antwort = harness.client.post(
        "/api/tasks",
        json={"input_text": "x" * 20_001},
        headers=harness.headers(csrf),
    )

    assert antwort.status_code == 422


# -- Freigaben -------------------------------------------------------------
def _offene_freigabe(harness: Harness) -> str:
    assert harness.approvals is not None
    freigabe = harness.approvals.request("agent:ceo", "external", task_id=None)
    return freigabe.id


def test_freigabe_ohne_sitzung_und_mit_agent_token_wird_abgelehnt(
    harness: Harness,
) -> None:
    freigabe_id = _offene_freigabe(harness)

    agent_headers = {
        "Authorization": "Bearer sk-test-agent-token",
        "X-Aurora-Identity": "agent:ceo",
    }
    ohne = harness.client.post(
        f"/api/approvals/{freigabe_id}/decision", json={"approve": True}
    )
    mit_token = harness.client.post(
        f"/api/approvals/{freigabe_id}/decision",
        json={"approve": True},
        headers=agent_headers,
    )

    assert ohne.status_code == 401
    assert mit_token.status_code == 401
    assert harness.approvals is not None
    assert harness.approvals.get(freigabe_id).status is ApprovalStatus.PENDING


def test_freigabe_entscheidet_nur_die_nutzer_sitzung(harness: Harness) -> None:
    freigabe_id = _offene_freigabe(harness)
    csrf = harness.login()

    versuch = harness.client.post(
        f"/api/approvals/{freigabe_id}/decision",
        json={"approve": True, "decided_by": "agent:ceo"},
        headers=harness.headers(csrf),
    )
    assert versuch.status_code == 422  # Identität ist nicht Teil des Aufrufs

    entschieden = harness.client.post(
        f"/api/approvals/{freigabe_id}/decision",
        json={"approve": True, "reason": "Geprüft"},
        headers=harness.headers(csrf),
    )
    assert entschieden.status_code == 200
    assert entschieden.json()["status"] == "APPROVED"
    assert entschieden.json()["decided_by"] == "user:admin"

    assert harness.approvals is not None
    gespeichert = harness.approvals.get(freigabe_id)
    assert gespeichert.status is ApprovalStatus.APPROVED
    assert gespeichert.decided_by == "user:admin"


def test_zweite_entscheidung_wird_abgelehnt(harness: Harness) -> None:
    freigabe_id = _offene_freigabe(harness)
    csrf = harness.login()
    kopf = harness.headers(csrf)

    erste = harness.client.post(
        f"/api/approvals/{freigabe_id}/decision", json={"approve": True}, headers=kopf
    )
    zweite = harness.client.post(
        f"/api/approvals/{freigabe_id}/decision", json={"approve": False}, headers=kopf
    )

    assert erste.status_code == 200
    assert zweite.status_code == 409
    assert zweite.json() == {"detail": "Bereits entschieden"}


def test_freigabe_liste_ohne_bearbeiten(harness: Harness) -> None:
    freigabe_id = _offene_freigabe(harness)
    csrf = harness.login()

    liste = harness.client.get("/api/approvals", params={"status": "PENDING"})
    assert liste.status_code == 200
    assert [eintrag["id"] for eintrag in liste.json()["approvals"]] == [freigabe_id]

    loeschen = harness.client.delete(
        f"/api/approvals/{freigabe_id}", headers=harness.headers(csrf)
    )
    # Es gibt keinen Löschweg für Freigaben (weder 200 noch 204).
    assert loeschen.status_code in {404, 405}


# -- Logs und Einstellungen ------------------------------------------------
def test_logs_nur_redigiert(harness: Harness) -> None:
    harness.login()

    antwort = harness.client.get("/api/logs", params={"limit": 10})

    assert antwort.status_code == 200
    text = antwort.text
    assert "sk-test-1234567890" not in text
    assert "supergeheim" not in text
    assert "[REDACTED]" in text
    assert "harmlos" in text


def test_datei_logleser_redigiert_und_begrenzt(tmp_path) -> None:
    logdatei = tmp_path / "aurora.log"
    logdatei.write_text(
        '{"message": "erste Zeile"}\n'
        '{"api_key": "sk-test-abcdef"}\n'
        '{"message": "Bearer abcdef123456"}\n',
        encoding="utf-8",
    )
    zeilen = FileLogReader(logdatei).read(2)

    assert len(zeilen) == 2
    assert "sk-test-abcdef" not in "\n".join(zeilen)
    assert "abcdef123456" not in "\n".join(zeilen)
    assert "[REDACTED]" in "\n".join(zeilen)


def test_einstellungen_nur_lesen_und_ohne_geheimnisse(harness: Harness) -> None:
    csrf = harness.login()

    antwort = harness.client.get("/api/settings")

    assert antwort.status_code == 200
    text = antwort.text
    assert "test-session-geheim-nicht-echt" not in text
    assert "argon2" not in text
    assert GUTES_PASSWORT not in text
    assert antwort.json()["api"]["host"] == "127.0.0.1"
    assert antwort.json()["api"]["cookie_secure"] is False

    schreiben = harness.client.post(
        "/api/settings", json={"host": "0.0.0.0"}, headers=harness.headers(csrf)
    )
    assert schreiben.status_code == 405


# -- Übersicht und Listen --------------------------------------------------
def test_uebersicht_enthaelt_budget_und_aufgaben(harness: Harness) -> None:
    csrf = harness.login()
    harness.client.post(
        "/api/tasks", json={"input_text": "Übersicht"}, headers=harness.headers(csrf)
    )

    antwort = harness.client.get("/api/overview")

    assert antwort.status_code == 200
    daten = antwort.json()
    assert daten["tasks"]["total"] == 1
    assert daten["budget"]["level"] == "OK"
    assert daten["budget"]["limit_eur"] == "25.00"
    assert daten["system"]["status"] == "ok"
    assert daten["agents"]["total"] == 1


def test_lesende_listen_endpunkte(harness: Harness) -> None:
    harness.login()

    agenten = harness.client.get("/api/agents").json()
    assert agenten["agents"][0]["name"] == "ceo"
    assert "system_prompt" not in agenten["agents"][0]

    projekte = harness.client.get("/api/projects").json()
    assert projekte["projects"][0]["name"] == "Beispielprojekt"

    modelle = harness.client.get("/api/models").json()
    assert modelle["models"][0]["id"] == "test/modell-kostenlos"
    assert modelle["models"][0]["is_free"] is True

    wissen = harness.client.get("/api/knowledge").json()
    assert wissen["knowledge"][0]["title"] == "Beispielwissen"

    kosten = harness.client.get("/api/costs").json()
    assert kosten["budget"]["limit_eur"] == "25.00"
    assert kosten["budget"]["spent_eur"] == "0.00"


def test_anmeldung_und_abmeldung_setzen_cookie(harness: Harness) -> None:
    csrf = harness.login()

    abmeldung = harness.client.post("/api/logout", headers=harness.headers(csrf))

    assert abmeldung.status_code == 200
    assert "aurora_session=" in abmeldung.headers["set-cookie"].lower()
    assert harness.client.get("/api/overview").status_code == 401


def test_audit_enthaelt_anmeldung_und_freigabe(harness: Harness) -> None:
    freigabe_id = _offene_freigabe(harness)
    csrf = harness.login()
    harness.client.post(
        f"/api/approvals/{freigabe_id}/decision",
        json={"approve": False},
        headers=harness.headers(csrf),
    )

    ereignisse = harness.deps.audit_store.list_events(limit=20)
    aktionen = {ereignis.action for ereignis in ereignisse}
    assert "login" in aktionen
    assert "approval_decision" in aktionen
    for ereignis in ereignisse:
        assert "test-passwort" not in str(ereignis.detail)


def test_pydantic_zeitstempel_sind_json_tauglich(harness: Harness) -> None:
    """Die API liefert Zeiten als ISO-Text, nicht als Python-Objekte."""
    csrf = harness.login()
    angelegt = harness.client.post(
        "/api/tasks", json={"input_text": "Zeit"}, headers=harness.headers(csrf)
    ).json()

    assert isinstance(angelegt["created_at"], str)
    assert angelegt["created_at"].endswith("+00:00") or angelegt["created_at"].endswith("Z")


def test_abgelaufene_freigabe_wird_als_410_gemeldet(harness: Harness) -> None:
    assert harness.approvals is not None
    freigabe = harness.approvals.request(
        "agent:ceo", "external", ttl=timedelta(minutes=1)
    )
    csrf = harness.login()

    # Zeit der Anwendung künstlich nach vorn schieben: neuer Manager mit fester Uhr.
    vergangenheit = datetime.now(UTC) + timedelta(minutes=5)
    assert harness.approval_store is not None
    harness.deps.approvals = ApprovalManager(
        harness.approval_store,
        default_ttl=timedelta(hours=1),
        clock=lambda: vergangenheit,
    )

    antwort = harness.client.post(
        f"/api/approvals/{freigabe.id}/decision",
        json={"approve": True},
        headers=harness.headers(csrf),
    )

    assert antwort.status_code == 410
    assert antwort.json() == {"detail": "Abgelaufen"}
