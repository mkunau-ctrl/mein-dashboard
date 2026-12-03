"""FastAPI-Anwendung des AURORA-Dashboards (Etappe E9, T1).

Alle Abhängigkeiten werden injiziert; Tests verwenden ausschließlich
In-Memory-Bausteine. Sicherheit ist hier zentral und nicht optional:

* jede Route außer ``/health`` und ``/api/login`` verlangt eine Sitzung,
* jeder Schreibaufruf verlangt zusätzlich ein CSRF-Token,
* Freigaben entscheidet ausschließlich die ``user:``-Identität der Sitzung,
* Logs werden nur redigiert ausgegeben,
* Fehlerantworten enthalten keine Details.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from agents.base import MAX_ERGEBNIS_ZEICHEN
from core.approvals import (
    Approval,
    ApprovalError,
    ApprovalExpiredError,
    ApprovalManager,
    ApprovalNotAllowedError,
    ApprovalRepository,
    ApprovalStatus,
)
from core.audit import AuditLogger, AuditStore
from core.budget_manager import BudgetManager, BudgetStatus
from core.budget_repository import utc_now
from core.dispatcher import normalize_assignee
from core.logging import redact
from core.money import cents_to_eur
from core.repository import Task, TaskRepository
from core.states import TaskStatus, is_terminal
from core.task_manager import TaskManager
from dashboard.backend.auth import LoginRateLimiter, SessionAuth, verify_password
from dashboard.backend.limits import zu_gross
from dashboard.backend.pages import register_pages, verfuegbare_klassen
from dashboard.backend.settings import ApiSettings
from dashboard.backend.stores import (
    AgentRegistry,
    HealthProvider,
    KnowledgeRepository,
    LogReader,
    ProjectRepository,
)
from gateway.model_catalog import ModelCatalogRepository

_log = logging.getLogger(__name__)

EXEMPT_PATHS = frozenset({"/health", "/api/login", "/login"})
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _ist_frei(pfad: str) -> bool:
    """Health, Anmeldung und statische Dateien brauchen keine Sitzung."""
    return pfad in EXEMPT_PATHS or pfad.startswith("/static/")


def _ist_formularpfad(pfad: str) -> bool:
    """HTML-Formulare prüfen das CSRF-Token selbst aus dem Formularkörper.

    Ein ``X-CSRF-Token``-Header kann bei einem normalen Formular nicht gesetzt
    werden. Deshalb übernimmt die Route die Prüfung; sie ist in ``pages.py``
    für jeden Schreibweg verpflichtend.
    """
    return (
        pfad == "/logout"
        or pfad == "/tasks"
        or pfad.startswith("/tasks/")
        or pfad.startswith("/approvals/")
    )

CSP = (
    "default-src 'self'; "
    "img-src 'self' data:; "
    "style-src 'self'; "
    "script-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


@dataclass
class AppDependencies:
    """Vollständig injizierte Abhängigkeiten der API."""

    settings: ApiSettings
    tasks: TaskManager
    task_repository: TaskRepository
    budgets: BudgetManager
    approvals: ApprovalManager
    approval_store: ApprovalRepository
    audit: AuditLogger
    audit_store: AuditStore
    models: ModelCatalogRepository
    projects: ProjectRepository
    knowledge: KnowledgeRepository
    agents: AgentRegistry
    logs: LogReader
    health: HealthProvider
    settings_dump: Callable[[], Mapping[str, Any]] | None = None
    model_calls: Callable[[], list[Any]] | None = None
    #: Erlaubte Aufgabenklassen; ``None`` liest ``config/models.yaml``.
    task_classes: Collection[str] | None = None
    clock: Callable[[], datetime] = utc_now


# -- Anfrage-Modelle -------------------------------------------------------
class LoginBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str = Field(min_length=1, max_length=4096)


class TaskCreateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_text: str = Field(min_length=1, max_length=20_000)
    success_criteria: str = Field(default="", max_length=20_000)
    priority: int = Field(default=0, ge=-1000, le=1000)
    project_id: str | None = Field(default=None, max_length=64)
    assignee: str | None = Field(default=None, max_length=64)
    model_profile: str | None = Field(default=None, max_length=128)
    task_class: str | None = Field(default=None, max_length=128)


class TaskCancelBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(default="", max_length=2000)


class ApprovalDecisionBody(BaseModel):
    """Die Identität ist bewusst kein Feld: sie kommt nur aus der Sitzung."""

    model_config = ConfigDict(extra="forbid")

    approve: bool
    reason: str | None = Field(default=None, max_length=2000)


# -- Serialisierung --------------------------------------------------------
def _iso(wert: datetime | None) -> str | None:
    return wert.isoformat() if wert is not None else None


def _eur(cents: int) -> str:
    return str(cents_to_eur(cents))


def _task_json(task: Task) -> dict[str, Any]:
    return {
        "id": task.id,
        "creator": task.creator,
        "assignee": task.assignee,
        "parent_id": task.parent_id,
        "project_id": task.project_id,
        "priority": task.priority,
        "status": task.status.value,
        "input_text": redact(task.input_text),
        "success_criteria": redact(task.success_criteria),
        "model_profile": task.model_profile,
        "task_class": task.task_class,
        "retry_count": task.retry_count,
        "max_retries": task.max_retries,
        "created_at": _iso(task.created_at),
        "updated_at": _iso(task.updated_at),
    }


def _event_json(event: Any) -> dict[str, Any]:
    return {
        "id": event.id,
        "task_id": event.task_id,
        "event_type": event.event_type,
        "from_status": event.from_status,
        "to_status": event.to_status,
        "actor": redact(event.actor) if event.actor else None,
        "detail": redact(event.detail) if event.detail else None,
        "created_at": _iso(event.created_at),
    }


def _task_ergebnis(repository: TaskRepository, task_id: str) -> str | None:
    """Letzter gespeicherter Antworttext, redigiert und gekürzt."""
    for event in reversed(repository.list_events(task_id)):
        if event.event_type == "agent_output" and event.detail:
            return redact(event.detail)[:MAX_ERGEBNIS_ZEICHEN]
    return None


def _kinder(deps: AppDependencies, parent_id: str) -> list[Task]:
    """Teilaufgaben einer Elternaufgabe, in Anlegereihenfolge."""
    return sorted(
        (
            aufgabe
            for aufgabe in deps.task_repository.list_tasks()
            if aufgabe.parent_id == parent_id
        ),
        key=lambda aufgabe: aufgabe.created_at,
    )


def _kosten_cent(aufgaben: list[Task]) -> int:
    return sum(int(round(aufgabe.cost_eur * 100)) for aufgabe in aufgaben)


def _kind_json(aufgabe: Task) -> dict[str, Any]:
    kosten = int(round(aufgabe.cost_eur * 100))
    return {
        "id": aufgabe.id,
        "status": aufgabe.status.value,
        "assignee": aufgabe.assignee,
        "cost_eur": _eur(kosten),
        "input_text": redact(aufgabe.input_text),
    }


def _task_aufrufe(deps: AppDependencies, task_id: str) -> list[Any]:
    if deps.model_calls is None:
        return []
    try:
        aufrufe = list(deps.model_calls())
    except Exception as fehler:  # noqa: BLE001 – Anzeige darf nicht 500 werden
        _log.warning("Modellaufrufe nicht lesbar: %s", type(fehler).__name__)
        return []
    return [aufruf for aufruf in aufrufe if getattr(aufruf, "task_id", None) == task_id]


def _model_call_json(aufruf: Any) -> dict[str, Any]:
    kosten = int(getattr(aufruf, "cost_cents", 0) or 0)
    return {
        "provider": getattr(aufruf, "provider", ""),
        "model_id": getattr(aufruf, "model_id", None),
        "tokens_in": getattr(aufruf, "tokens_in", 0),
        "tokens_out": getattr(aufruf, "tokens_out", 0),
        "tokens_cache": getattr(aufruf, "tokens_cache", 0),
        "cost_cents": kosten,
        "cost_eur": _eur(kosten),
        "task_class": getattr(aufruf, "task_class", None),
        "created_at": _iso(getattr(aufruf, "created_at", None)),
    }


def _approval_json(freigabe: Approval) -> dict[str, Any]:
    return {
        "id": freigabe.id,
        "task_id": freigabe.task_id,
        "requested_by": freigabe.requested_by,
        "action_class": freigabe.action_class,
        "status": freigabe.status.value,
        "decided_by": freigabe.decided_by,
        "decision_reason": redact(freigabe.decision_reason)
        if freigabe.decision_reason
        else None,
        "expires_at": _iso(freigabe.expires_at),
        "decided_at": _iso(freigabe.decided_at),
        "created_at": _iso(freigabe.created_at),
    }


def _budget_json(status: BudgetStatus) -> dict[str, Any]:
    return {
        "month": status.month.isoformat(),
        "level": status.level.value,
        "kill_switch": status.kill_switch,
        "limit_eur": _eur(status.limit_cents),
        "spent_eur": _eur(status.spent_cents),
        "reserved_eur": _eur(status.reserved_cents),
        "available_eur": _eur(status.available_cents),
        "safety_reserve_eur": _eur(status.safety_reserve_cents),
        "thresholds_eur": {
            "warn": _eur(status.warn_cents),
            "throttle": _eur(status.throttle_cents),
            "block": _eur(status.block_cents),
            "kill": _eur(status.kill_cents),
        },
    }


def _model_json(model: Any) -> dict[str, Any]:
    return {
        "id": model.id,
        "provider": model.provider,
        "is_free": model.is_free,
        "context_window": model.context_window,
        "max_output_tokens": model.max_output_tokens,
        "supports_tools": model.supports_tools,
        "supports_json": model.supports_json,
        "supports_vision": model.supports_vision,
        "supports_streaming": model.supports_streaming,
        "minimaltest_ok": model.minimaltest_ok,
        "platzhalter": model.platzhalter,
        "geprueft_am": model.geprueft_am,
        "price_in_usd": _decimal_text(model.price_in_usd),
        "price_out_usd": _decimal_text(model.price_out_usd),
        "price_cache_usd": _decimal_text(model.price_cache_usd),
    }


def _decimal_text(wert: Decimal | None) -> str | None:
    return str(wert) if wert is not None else None


def _overall(health: HealthProvider) -> str:
    werte = {str(wert).lower() for wert in health.snapshot().values()}
    return "ok" if werte <= {"ok", "bereit"} else "degraded"


def _client_key(request: Request) -> str:
    return request.client.host if request.client is not None else "unbekannt"


async def _password_aus_anfrage(request: Request) -> str:
    """Liest das Passwort aus JSON oder Formular; begrenzt die Größe."""
    try:
        if zu_gross(request, 8192):
            return ""
        rohdaten = await request.body()
    except Exception:  # noqa: BLE001 – kaputter Body ist nur ein Fehlversuch
        return ""
    if not rohdaten or len(rohdaten) > 8192:
        return ""
    content_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if content_type == "application/json":
        try:
            daten = json.loads(rohdaten)
        except (ValueError, UnicodeDecodeError):
            return ""
        if not isinstance(daten, dict):
            return ""
        wert = daten.get("password", "")
        return wert if isinstance(wert, str) else ""
    try:
        daten = parse_qs(rohdaten.decode("utf-8"), keep_blank_values=True, max_num_fields=50)
    except ValueError:  # u. a. UnicodeDecodeError, zu viele Felder
        return ""
    werte = daten.get("password", [])
    return werte[0] if werte and isinstance(werte[0], str) else ""


def _sicherheits_header(antwort: Response) -> Response:
    kopf = antwort.headers
    kopf.setdefault("Content-Security-Policy", CSP)
    kopf.setdefault("X-Frame-Options", "DENY")
    kopf.setdefault("X-Content-Type-Options", "nosniff")
    kopf.setdefault("Referrer-Policy", "no-referrer")
    kopf.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    kopf.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    kopf.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    kopf.setdefault("Cache-Control", "no-store")
    return antwort


def create_app(deps: AppDependencies) -> FastAPI:
    """Baut die Anwendung um vollständig injizierte Abhängigkeiten."""
    settings = deps.settings
    sessions = SessionAuth(
        settings.session_secret.get_secret_value(),
        max_age=settings.session_max_age_seconds,
    )
    limiter = LoginRateLimiter(
        max_attempts=settings.login_max_attempts,
        window_seconds=settings.login_window_seconds,
        lockout_seconds=settings.login_lockout_seconds,
    )

    app = FastAPI(
        title="AURORA API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.middleware("http")
    async def sicherheit(request: Request, call_next):  # type: ignore[no-untyped-def]
        pfad = request.url.path
        if not _ist_frei(pfad):
            sitzung = sessions.load(request.cookies.get(settings.cookie_name))
            if sitzung is None:
                if pfad.startswith("/api/"):
                    return _sicherheits_header(
                        JSONResponse({"detail": "Nicht angemeldet"}, status_code=401)
                    )
                # HTML-Seiten führen zur Anmeldung statt JSON zu zeigen.
                return _sicherheits_header(
                    RedirectResponse("/login", status_code=303)
                )
            if request.method.upper() in UNSAFE_METHODS:
                token = request.headers.get(settings.csrf_header)
                if token is not None:
                    if not SessionAuth.verify_csrf(sitzung, token):
                        return _sicherheits_header(
                            JSONResponse(
                                {"detail": "CSRF-Token ungültig"}, status_code=403
                            )
                        )
                elif not _ist_formularpfad(pfad):
                    return _sicherheits_header(
                        JSONResponse(
                            {"detail": "CSRF-Token ungültig"}, status_code=403
                        )
                    )
            request.state.session = sitzung
            request.state.identity = sitzung.identity
        antwort = await call_next(request)
        return _sicherheits_header(antwort)

    @app.exception_handler(Exception)
    async def unerwarteter_fehler(request: Request, exc: Exception) -> JSONResponse:
        # Keine Details nach außen; nur Typ und Pfad im internen Log.
        _log.warning(
            "API-Fehler %s bei %s", type(exc).__name__, request.url.path
        )
        return _sicherheits_header(
            JSONResponse({"detail": "Interner Fehler"}, status_code=500)
        )

    def identitaet(request: Request) -> str:
        return str(request.state.identity)

    def audit(
        request: Request,
        actor: str,
        action: str,
        *,
        target: str | None = None,
        result: str | None = None,
        detail: dict[str, Any] | None = None,
    ) -> None:
        try:
            deps.audit.record(actor, action, target=target, result=result, detail=detail)
        except Exception as fehler:  # noqa: BLE001 – Auditfehler kippt keine Anfrage
            _log.warning("Audit fehlgeschlagen: %s", type(fehler).__name__)

    # -- Health und Anmeldung -----------------------------------------
    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": _overall(deps.health)}

    @app.post("/api/login")
    async def login(request: Request) -> Response:
        key = _client_key(request)
        wartezeit = limiter.retry_after(key)
        if wartezeit > 0:
            antwort = JSONResponse(
                {"detail": "Zu viele Fehlversuche"}, status_code=429
            )
            antwort.headers["Retry-After"] = str(wartezeit)
            return antwort

        passwort = await _password_aus_anfrage(request)
        hash_wert = settings.admin_password_hash.get_secret_value()
        # Auch bei leerem Passwort wird Argon2 gerechnet (gleiche Rechenzeit).
        gueltig = verify_password(hash_wert, passwort) and bool(passwort)
        if not gueltig:
            limiter.record_failure(key)
            audit(request, "anonymous", "login", result="fehlgeschlagen")
            return JSONResponse({"detail": "Anmeldung fehlgeschlagen"}, status_code=401)

        limiter.reset(key)
        token, csrf_token = sessions.create("user:admin")
        audit(request, "user:admin", "login", result="erfolgreich")
        antwort = JSONResponse({"status": "ok", "csrf_token": csrf_token})
        antwort.set_cookie(
            key=settings.cookie_name,
            value=token,
            max_age=settings.session_max_age_seconds,
            path="/",
            httponly=True,
            samesite="strict",
            secure=settings.cookie_secure,
        )
        return antwort

    @app.post("/api/logout")
    def logout(request: Request) -> Response:
        audit(request, identitaet(request), "logout")
        antwort = JSONResponse({"status": "ok"})
        antwort.delete_cookie(
            key=settings.cookie_name,
            path="/",
            httponly=True,
            samesite="strict",
            secure=settings.cookie_secure,
        )
        return antwort

    # -- Übersicht und Listen ------------------------------------------
    @app.get("/api/overview")
    def overview(request: Request) -> dict[str, Any]:
        aufgaben = deps.task_repository.list_tasks()
        nach_status = {status.value: 0 for status in TaskStatus}
        for aufgabe in aufgaben:
            nach_status[aufgabe.status.value] += 1

        offene = deps.approval_store.list_approvals(status=ApprovalStatus.PENDING)
        agenten = deps.agents.list_agents()

        letzte_aufgaben = sorted(
            aufgaben, key=lambda aufgabe: aufgabe.updated_at, reverse=True
        )[:20]
        ereignisse: list[dict[str, Any]] = []
        for aufgabe in letzte_aufgaben:
            ereignisse.extend(
                _event_json(event)
                for event in deps.task_repository.list_events(aufgabe.id)
            )
        ereignisse.sort(key=lambda event: event["created_at"] or "", reverse=True)

        return {
            "tasks": {
                "total": len(aufgaben),
                "by_status": nach_status,
                "terminal": sum(
                    1 for aufgabe in aufgaben if is_terminal(aufgabe.status)
                ),
            },
            "budget": _budget_json(deps.budgets.status()),
            "approvals": {"pending": len(offene)},
            "agents": {
                "total": len(agenten),
                "names": [agent.name for agent in agenten],
            },
            "system": {
                "status": _overall(deps.health),
                "components": deps.health.snapshot(),
            },
            "recent_events": ereignisse[:20],
        }

    @app.get("/api/agents")
    def agents() -> dict[str, Any]:
        return {
            "agents": [
                {
                    "name": agent.name,
                    "description": agent.description,
                    "task_class": agent.task_class,
                    "complex_task": agent.complex_task,
                    "limits": agent.limits,
                    "status": agent.status,
                }
                for agent in deps.agents.list_agents()
            ]
        }

    @app.get("/api/tasks")
    def tasks(request: Request, status: str | None = None) -> Response:
        gefiltert: list[Task]
        if status is None:
            gefiltert = deps.task_repository.list_tasks()
        else:
            try:
                gefiltert = deps.task_repository.list_tasks(TaskStatus(status))
            except ValueError:
                return JSONResponse({"detail": "Ungültiger Status"}, status_code=400)
        return JSONResponse({"tasks": [_task_json(aufgabe) for aufgabe in gefiltert]})

    @app.get("/api/tasks/{task_id}")
    def task_detail(request: Request, task_id: str) -> Response:
        aufgabe = deps.task_repository.get_task(task_id)
        if aufgabe is None:
            return JSONResponse({"detail": "Nicht gefunden"}, status_code=404)
        daten = _task_json(aufgabe)
        daten["events"] = [
            _event_json(event) for event in deps.task_repository.list_events(task_id)
        ]
        daten["result"] = _task_ergebnis(deps.task_repository, task_id)
        daten["model_calls"] = [
            _model_call_json(aufruf) for aufruf in _task_aufrufe(deps, task_id)
        ]
        kinder = _kinder(deps, task_id)
        daten["children"] = [_kind_json(kind) for kind in kinder]
        daten["total_cost_eur"] = _eur(_kosten_cent(kinder))
        return JSONResponse(daten)

    @app.post("/api/tasks", status_code=201)
    def task_anlegen(request: Request, body: TaskCreateBody) -> Response:
        ident = identitaet(request)
        agenten = {agent.name for agent in deps.agents.list_agents()}
        zuordnung: str | None = None
        if body.assignee is not None:
            zuordnung = normalize_assignee(body.assignee)
            if zuordnung is None or zuordnung not in agenten:
                return JSONResponse(
                    {"detail": "Unbekannter Agent"}, status_code=422
                )
        klasse: str | None = None
        if body.task_class is not None and body.task_class.strip():
            klasse = body.task_class.strip()
            if klasse not in verfuegbare_klassen(deps):
                return JSONResponse(
                    {"detail": "Unbekannte Aufgabenklasse"}, status_code=422
                )
        try:
            aufgabe = deps.tasks.create_task(
                creator=ident,
                input_text=body.input_text,
                success_criteria=body.success_criteria,
                priority=body.priority,
                project_id=body.project_id,
                assignee=zuordnung,
                model_profile=body.model_profile,
                task_class=klasse,
                actor=ident,
            )
        except (ValueError, KeyError):
            return JSONResponse({"detail": "Aufgabe konnte nicht angelegt werden"}, status_code=400)
        audit(request, ident, "task_create", target=aufgabe.id, result="angelegt")
        return JSONResponse(_task_json(aufgabe), status_code=201)

    @app.post("/api/tasks/{task_id}/cancel")
    def task_abbrechen(request: Request, task_id: str, body: TaskCancelBody) -> Response:
        ident = identitaet(request)
        try:
            aufgabe = deps.tasks.cancel(task_id, reason=body.reason, actor=ident)
        except KeyError:
            return JSONResponse({"detail": "Nicht gefunden"}, status_code=404)
        except Exception as fehler:  # noqa: BLE001 – Statusfehler generisch
            _log.info("Abbruch abgelehnt: %s", type(fehler).__name__)
            return JSONResponse({"detail": "Abbruch nicht möglich"}, status_code=409)
        audit(request, ident, "task_cancel", target=task_id, result=aufgabe.status.value)
        return JSONResponse(_task_json(aufgabe))

    @app.get("/api/projects")
    def projects() -> dict[str, Any]:
        return {
            "projects": [
                {
                    "id": projekt.id,
                    "name": projekt.name,
                    "path": projekt.path,
                    "status": projekt.status,
                    "description": projekt.description,
                    "created_at": _iso(projekt.created_at),
                }
                for projekt in deps.projects.list_projects()
            ]
        }

    @app.get("/api/models")
    def models() -> dict[str, Any]:
        return {"models": [_model_json(model) for model in deps.models.list_models()]}

    @app.get("/api/costs")
    def costs() -> dict[str, Any]:
        return {"budget": _budget_json(deps.budgets.status())}

    @app.get("/api/knowledge")
    def knowledge(request: Request, limit: int = 100) -> Response:
        begrenzt = max(1, min(limit, 500))
        return JSONResponse(
            {
                "knowledge": [
                    {
                        "id": eintrag.id,
                        "title": eintrag.title,
                        "content": eintrag.content,
                        "source": eintrag.source,
                        "tags": eintrag.tags,
                        "created_at": _iso(eintrag.created_at),
                    }
                    for eintrag in deps.knowledge.list_entries(limit=begrenzt)
                ]
            }
        )

    @app.get("/api/approvals")
    def approvals(request: Request, status: str | None = None) -> Response:
        filter_status: ApprovalStatus | None = None
        if status is not None:
            try:
                filter_status = ApprovalStatus(status)
            except ValueError:
                return JSONResponse({"detail": "Ungültiger Status"}, status_code=400)
        return JSONResponse(
            {
                "approvals": [
                    _approval_json(freigabe)
                    for freigabe in deps.approval_store.list_approvals(status=filter_status)
                ]
            }
        )

    @app.post("/api/approvals/{approval_id}/decision")
    def approval_entscheiden(
        request: Request, approval_id: str, body: ApprovalDecisionBody
    ) -> Response:
        ident = identitaet(request)
        try:
            freigabe = deps.approvals.decide(
                approval_id,
                decided_by=ident,
                approve=body.approve,
                reason=body.reason,
            )
        except KeyError:
            return JSONResponse({"detail": "Nicht gefunden"}, status_code=404)
        except ApprovalExpiredError:
            return JSONResponse({"detail": "Abgelaufen"}, status_code=410)
        except ApprovalNotAllowedError:
            return JSONResponse({"detail": "Nicht erlaubt"}, status_code=403)
        except ApprovalError:
            return JSONResponse({"detail": "Bereits entschieden"}, status_code=409)
        except ValueError:
            return JSONResponse({"detail": "Ungültige Anfrage"}, status_code=400)
        audit(
            request,
            ident,
            "approval_decision",
            target=approval_id,
            result=freigabe.status.value,
            detail={"approve": body.approve},
        )
        return JSONResponse(_approval_json(freigabe))

    @app.get("/api/logs")
    def logs(request: Request, limit: int = 100) -> dict[str, Any]:
        begrenzt = max(1, min(limit, 500))
        # Der Reader redigiert bereits; hier noch einmal als letzte Barriere.
        return {"lines": [redact(zeile) for zeile in deps.logs.read(begrenzt)]}

    @app.get("/api/settings")
    def settings_lesen() -> dict[str, Any]:
        from core.config import Settings

        sicher = dict(deps.settings_dump()) if deps.settings_dump else Settings().safe_dump()
        return {
            "app": sicher,
            "api": {
                "host": settings.host,
                "port": settings.port,
                "cookie_secure": settings.cookie_secure,
                "session_max_age_seconds": settings.session_max_age_seconds,
                "login_max_attempts": settings.login_max_attempts,
                "login_window_seconds": settings.login_window_seconds,
                "login_lockout_seconds": settings.login_lockout_seconds,
                "container_mode": settings.container_mode,
            },
        }

    # Serverseitig gerenderte Oberfläche (Etappe E10); nutzt dieselben
    # Abhängigkeiten, Sitzungen und die Login-Sperre wie die JSON-API.
    register_pages(app, deps, sessions, limiter)

    return app
