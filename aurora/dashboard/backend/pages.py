"""Serverseitig gerenderte Dashboard-Seiten (Etappe E10, T1).

Die Seiten nutzen genau die Abhängigkeiten der JSON-API (``AppDependencies``)
und verändern keine Sicherheitsentscheidungen: Sitzung prüft die Middleware,
jedes Schreibformular prüft zusätzlich das CSRF-Token aus dem Formularkörper.
Alle dynamischen Inhalte laufen durch Jinja-Autoescaping; Logs und
Aufgabentexte werden vorher redigiert. Es gibt keine Inline-Skripte und keine
Inline-Stile, weil die CSP der API nur ``'self'`` erlaubt.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from agents.base import MAX_ERGEBNIS_ZEICHEN
from core.approvals import (
    ApprovalError,
    ApprovalExpiredError,
    ApprovalNotAllowedError,
    ApprovalStatus,
)
from core.dispatcher import normalize_assignee
from core.logging import redact
from core.money import cents_to_eur
from core.states import TaskStatus, is_terminal
from dashboard.backend.auth import LoginRateLimiter, SessionAuth, verify_password
from dashboard.backend.limits import zu_gross
from gateway.model_catalog import load_model_config

if TYPE_CHECKING:  # pragma: no cover – nur für die Typprüfung
    from dashboard.backend.app import AppDependencies

_log = logging.getLogger(__name__)

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
templates = Jinja2Templates(directory=str(FRONTEND / "templates"))


def _eur(cents: int | None) -> str:
    if cents is None:
        return ""
    try:
        wert = cents_to_eur(int(cents))
    except (TypeError, ValueError):
        return ""
    return f"{wert:.2f}".replace(".", ",") + " €"


def _zeit(wert: datetime | None) -> str:
    if wert is None:
        return ""
    try:
        return wert.strftime("%d.%m.%Y %H:%M")
    except AttributeError:
        return str(wert)


def _redigiere(wert: object) -> str:
    return redact("" if wert is None else str(wert))


def _kurz(wert: object, laenge: int = 90) -> str:
    text = "" if wert is None else str(wert)
    return text if len(text) <= laenge else text[: laenge - 1] + "…"


templates.env.filters["eur"] = _eur
templates.env.filters["zeit"] = _zeit
templates.env.filters["redigiere"] = _redigiere
templates.env.filters["kurz"] = _kurz


def _kontext(request: Request, **extra: Any) -> dict[str, Any]:
    sitzung = getattr(request.state, "session", None)
    daten: dict[str, Any] = {
        "csrf_token": sitzung.csrf_token if sitzung else "",
        "identity": sitzung.identity if sitzung else "",
        "fehler": None,
    }
    daten.update(extra)
    return daten


def _seite(
    request: Request,
    name: str,
    *,
    status_code: int = 200,
    **extra: Any,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request, name, _kontext(request, **extra), status_code=status_code
    )


def _fehler(request: Request, status_code: int, meldung: str) -> HTMLResponse:
    return _seite(
        request, "error.html", status_code=status_code, meldung=meldung
    )


def _audit(deps: AppDependencies, actor: str, action: str, **felder: Any) -> None:
    try:
        deps.audit.record(actor, action, **felder)
    except Exception as fehler:  # noqa: BLE001 – Auditfehler kippt keine Anfrage
        _log.warning("Audit fehlgeschlagen: %s", type(fehler).__name__)


async def _formular(request: Request) -> dict[str, str]:
    """Liest ein URL-kodiertes Formular ohne Zusatzpaket.

    Starlette verlangt für ``request.form()`` das Paket ``python-multipart``.
    Das Projekt soll keine weiteren Pakete installieren, und alle Formulare
    sind ``application/x-www-form-urlencoded``; deshalb wird der Körper hier
    selbst und größenbegrenzt ausgewertet.
    """
    try:
        if zu_gross(request, 200_000):
            return {}
        rohdaten = await request.body()
    except Exception:  # noqa: BLE001 – kaputter Körper ist nur ein Fehlversuch
        return {}
    if not rohdaten or len(rohdaten) > 200_000:
        return {}
    content_type = (
        request.headers.get("content-type") or ""
    ).split(";")[0].strip().lower()
    if content_type != "application/x-www-form-urlencoded":
        return {}
    try:
        daten = parse_qs(rohdaten.decode("utf-8"), keep_blank_values=True, max_num_fields=50)
    except ValueError:  # u. a. UnicodeDecodeError, zu viele Felder
        return {}
    return {
        schluessel: werte[0]
        for schluessel, werte in daten.items()
        if werte
    }


async def _csrf_formular(request: Request) -> dict[str, str] | None:
    """Liefert das Formular nur bei gültigem CSRF-Token, sonst ``None``."""
    sitzung = getattr(request.state, "session", None)
    if sitzung is None:
        return None
    formular = await _formular(request)
    token = formular.get("csrf_token")
    if not isinstance(token, str):
        return None
    if not SessionAuth.verify_csrf(sitzung, token):
        return None
    return formular


def _ganzzahl(wert: object, standard: int) -> int:
    try:
        return int(str(wert))
    except (TypeError, ValueError):
        return standard


def _model_calls(deps: AppDependencies) -> list[Any]:
    if deps.model_calls is None:
        return []
    try:
        return list(deps.model_calls())
    except Exception as fehler:  # noqa: BLE001 – Anzeige darf nicht 500 werden
        _log.warning("Modellaufrufe nicht lesbar: %s", type(fehler).__name__)
        return []


def _budget_level_klasse(level: object) -> str:
    return "warnung" if str(level) in {"WARNUNG", "DROSSELN", "GESPERRT", "KILL_SWITCH"} else "ok"


@lru_cache(maxsize=1)
def _klassen_aus_konfiguration() -> frozenset[str]:
    """Klassen aus ``routing.aufgabenklassen`` (einmal gelesen)."""
    try:
        return frozenset(load_model_config().routing.aufgabenklassen)
    except Exception as fehler:  # noqa: BLE001 – Anzeige darf nicht 500 werden
        _log.warning("Aufgabenklassen nicht lesbar: %s", type(fehler).__name__)
        return frozenset()


def verfuegbare_klassen(deps: AppDependencies) -> frozenset[str]:
    """Erlaubte Aufgabenklassen; Tests können sie über ``deps`` setzen."""
    if deps.task_classes is not None:
        return frozenset(deps.task_classes)
    return _klassen_aus_konfiguration()


def _agentennamen(deps: AppDependencies) -> list[str]:
    return sorted(agent.name for agent in deps.agents.list_agents())


def _ergebnis_aus_ereignissen(ereignisse: Any) -> str | None:
    """Letzter gespeicherter Antworttext, erneut redigiert und gekürzt."""
    for ereignis in reversed(list(ereignisse)):
        if ereignis.event_type == "agent_output" and ereignis.detail:
            return redact(ereignis.detail)[:MAX_ERGEBNIS_ZEICHEN]
    return None


def _aufrufe_fuer(deps: AppDependencies, task_id: str) -> list[Any]:
    return [
        aufruf
        for aufruf in _model_calls(deps)
        if getattr(aufruf, "task_id", None) == task_id
    ]


def _aufgabenliste(request: Request, deps: AppDependencies, **extra: Any) -> HTMLResponse:
    status = request.query_params.get("status")
    fehler = extra.pop("fehler", None)
    gefiltert = deps.task_repository.list_tasks()
    if status:
        try:
            gefiltert = deps.task_repository.list_tasks(TaskStatus(status))
        except ValueError:
            fehler = "Unbekannter Statusfilter."
            status = None
    sortiert = sorted(gefiltert, key=lambda aufgabe: aufgabe.updated_at, reverse=True)
    return _seite(
        request,
        "tasks.html",
        aufgaben=sortiert,
        status_filter=status,
        statuswerte=[status_wert.value for status_wert in TaskStatus],
        agenten=_agentennamen(deps),
        klassen=sorted(verfuegbare_klassen(deps)),
        fehler=fehler,
        **extra,
    )


def register_pages(
    app: FastAPI,
    deps: AppDependencies,
    sessions: SessionAuth,
    limiter: LoginRateLimiter,
) -> None:
    """Hängt die HTML-Seiten an die bestehende Anwendung."""
    settings = deps.settings
    app.mount(
        "/static",
        StaticFiles(directory=str(FRONTEND / "static")),
        name="static",
    )

    # -- Anmeldung -----------------------------------------------------
    @app.get("/login")
    def login_seite(request: Request) -> Response:
        if sessions.load(request.cookies.get(settings.cookie_name)) is not None:
            return RedirectResponse("/", status_code=303)
        return _seite(request, "login.html")

    @app.post("/login")
    async def login_formular(request: Request) -> Response:
        key = request.client.host if request.client is not None else "unbekannt"
        wartezeit = limiter.retry_after(key)
        if wartezeit > 0:
            antwort = _seite(
                request,
                "login.html",
                status_code=429,
                fehler="Zu viele Fehlversuche. Bitte später erneut versuchen.",
            )
            antwort.headers["Retry-After"] = str(wartezeit)
            return antwort

        formular = await _formular(request)
        passwort = formular.get("password", "")
        if not isinstance(passwort, str):
            passwort = ""

        hash_wert = settings.admin_password_hash.get_secret_value()
        # Auch ein leeres Passwort durchläuft Argon2 (gleiche Rechenzeit).
        gueltig = verify_password(hash_wert, passwort) and bool(passwort)
        if not gueltig:
            limiter.record_failure(key)
            _audit(deps, "anonymous", "login", result="fehlgeschlagen")
            return _seite(
                request,
                "login.html",
                status_code=401,
                fehler="Anmeldung fehlgeschlagen",
            )

        limiter.reset(key)
        token, _csrf = sessions.create("user:admin")
        _audit(deps, "user:admin", "login", result="erfolgreich")
        antwort = RedirectResponse("/", status_code=303)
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

    @app.post("/logout")
    async def logout_formular(request: Request) -> Response:
        if await _csrf_formular(request) is None:
            return _fehler(request, 403, "CSRF-Token ungültig.")
        ident = str(request.state.identity)
        _audit(deps, ident, "logout")
        antwort = RedirectResponse("/login", status_code=303)
        antwort.delete_cookie(
            key=settings.cookie_name,
            path="/",
            httponly=True,
            samesite="strict",
            secure=settings.cookie_secure,
        )
        return antwort

    # -- Übersicht -----------------------------------------------------
    @app.get("/")
    def uebersicht(request: Request) -> HTMLResponse:
        aufgaben = deps.task_repository.list_tasks()
        nach_status = {status_wert.value: 0 for status_wert in TaskStatus}
        for aufgabe in aufgaben:
            nach_status[aufgabe.status.value] += 1

        aktiv = sum(nach_status[wert] for wert in ("ASSIGNED", "RUNNING", "REVIEW"))
        wartend = sum(
            nach_status[wert]
            for wert in ("CREATED", "QUEUED", "RETRY_PENDING", "BLOCKED")
        )
        fehlgeschlagen = nach_status["FAILED"]

        letzte_aufgaben = sorted(
            aufgaben, key=lambda aufgabe: aufgabe.updated_at, reverse=True
        )[:10]
        ereignisse: list[Any] = []
        for aufgabe in letzte_aufgaben:
            ereignisse.extend(deps.task_repository.list_events(aufgabe.id))
        ereignisse.sort(key=lambda ereignis: ereignis.created_at, reverse=True)

        aufrufe = _model_calls(deps)
        heute = datetime.now(UTC).date()
        aufrufe_heute = [
            aufruf for aufruf in aufrufe if aufruf.created_at.date() == heute
        ]
        kosten_heute = sum(getattr(aufruf, "cost_cents", 0) for aufruf in aufrufe_heute)

        budget = deps.budgets.status()
        offene_freigaben = deps.approval_store.list_approvals(
            status=ApprovalStatus.PENDING
        )
        system = deps.health.snapshot()

        return _seite(
            request,
            "overview.html",
            agenten=deps.agents.list_agents(),
            budget=budget,
            budget_klasse=_budget_level_klasse(budget.level),
            offene_freigaben=offene_freigaben,
            system=system,
            system_ok=all(
                str(wert).lower() in {"ok", "bereit"} for wert in system.values()
            ),
            aufrufe=aufrufe[-5:][::-1],
            aufrufe_gesamt=len(aufrufe),
            aufrufe_heute=len(aufrufe_heute),
            kosten_heute=kosten_heute,
            ereignisse=ereignisse[:12],
            letzte_aufgaben=letzte_aufgaben[:8],
            nach_status=nach_status,
            aktiv=aktiv,
            wartend=wartend,
            fehlgeschlagen=fehlgeschlagen,
        )

    # -- Agenten -------------------------------------------------------
    @app.get("/agents")
    def agenten(request: Request) -> HTMLResponse:
        return _seite(
            request, "agents.html", agenten=deps.agents.list_agents()
        )

    # -- Aufgaben ------------------------------------------------------
    @app.get("/tasks")
    def aufgaben(request: Request) -> HTMLResponse:
        return _aufgabenliste(request, deps)

    @app.get("/tasks/{task_id}")
    def aufgabe_detail(request: Request, task_id: str) -> HTMLResponse:
        aufgabe = deps.task_repository.get_task(task_id)
        if aufgabe is None:
            return _fehler(request, 404, "Aufgabe nicht gefunden.")
        ereignisse = deps.task_repository.list_events(task_id)
        kinder = sorted(
            (
                kind
                for kind in deps.task_repository.list_tasks()
                if kind.parent_id == task_id
            ),
            key=lambda kind: kind.created_at,
        )
        eltern = (
            deps.task_repository.get_task(aufgabe.parent_id)
            if aufgabe.parent_id is not None
            else None
        )
        return _seite(
            request,
            "task_detail.html",
            aufgabe=aufgabe,
            ereignisse=ereignisse,
            ergebnis=_ergebnis_aus_ereignissen(ereignisse),
            aufrufe=_aufrufe_fuer(deps, task_id),
            kinder=kinder,
            eltern=eltern,
            kosten_gesamt=sum(kind.cost_eur for kind in kinder),
            beendet=is_terminal(aufgabe.status),
            fehler="Aktion nicht möglich." if request.query_params.get("fehler") else None,
        )

    @app.post("/tasks")
    async def aufgabe_anlegen(request: Request) -> Response:
        formular = await _csrf_formular(request)
        if formular is None:
            return _fehler(request, 403, "CSRF-Token ungültig.")
        input_text = str(formular.get("input_text") or "").strip()
        erfolgskriterien = str(formular.get("success_criteria") or "").strip()
        if not input_text:
            return _aufgabenliste(
                request, deps, fehler="Der Aufgabentext darf nicht leer sein."
            )
        if len(input_text) > 20_000 or len(erfolgskriterien) > 20_000:
            return _aufgabenliste(
                request, deps, fehler="Der Text ist zu lang (höchstens 20.000 Zeichen)."
            )
        projekt = str(formular.get("project_id") or "").strip() or None
        profil = str(formular.get("model_profile") or "").strip() or None
        zuordnung_roh = str(formular.get("assignee") or "").strip()
        zuordnung = normalize_assignee(zuordnung_roh) if zuordnung_roh else None
        if zuordnung_roh and (
            zuordnung is None or zuordnung not in _agentennamen(deps)
        ):
            return _aufgabenliste(
                request, deps, fehler="Unbekannter Agent."
            )
        klasse = str(formular.get("task_class") or "").strip() or None
        if klasse is not None and klasse not in verfuegbare_klassen(deps):
            return _aufgabenliste(
                request, deps, fehler="Unbekannte Aufgabenklasse."
            )
        ident = str(request.state.identity)
        try:
            aufgabe = deps.tasks.create_task(
                creator=ident,
                input_text=input_text,
                success_criteria=erfolgskriterien,
                priority=_ganzzahl(formular.get("priority"), 0),
                project_id=projekt,
                assignee=zuordnung,
                model_profile=profil,
                task_class=klasse,
                actor=ident,
            )
        except (ValueError, KeyError):
            return _aufgabenliste(
                request, deps, fehler="Aufgabe konnte nicht angelegt werden."
            )
        _audit(
            deps,
            ident,
            "task_create",
            target=aufgabe.id,
            result="angelegt",
        )
        return RedirectResponse(f"/tasks/{aufgabe.id}", status_code=303)

    @app.post("/tasks/{task_id}/cancel")
    async def aufgabe_abbrechen(request: Request, task_id: str) -> Response:
        formular = await _csrf_formular(request)
        if formular is None:
            return _fehler(request, 403, "CSRF-Token ungültig.")
        grund = str(formular.get("reason") or "").strip()
        ident = str(request.state.identity)
        try:
            aufgabe = deps.tasks.cancel(task_id, reason=grund, actor=ident)
        except KeyError:
            return _fehler(request, 404, "Aufgabe nicht gefunden.")
        except Exception as fehler:  # noqa: BLE001 – Statusfehler generisch
            _log.info("Abbruch abgelehnt: %s", type(fehler).__name__)
            return RedirectResponse(f"/tasks/{task_id}?fehler=1", status_code=303)
        _audit(
            deps,
            ident,
            "task_cancel",
            target=task_id,
            result=aufgabe.status.value,
        )
        return RedirectResponse(f"/tasks/{task_id}", status_code=303)

    # -- Projekte, Modelle, Kosten, Wissen ----------------------------
    @app.get("/projects")
    def projekte(request: Request) -> HTMLResponse:
        return _seite(
            request, "projects.html", projekte=deps.projects.list_projects()
        )

    @app.get("/models")
    def modelle(request: Request) -> HTMLResponse:
        return _seite(request, "models.html", modelle=deps.models.list_models())

    @app.get("/costs")
    def kosten(request: Request) -> HTMLResponse:
        budget = deps.budgets.status()
        aufrufe = sorted(
            _model_calls(deps),
            key=lambda aufruf: aufruf.created_at,
            reverse=True,
        )
        return _seite(
            request,
            "costs.html",
            budget=budget,
            budget_klasse=_budget_level_klasse(budget.level),
            aufrufe=aufrufe[:100],
            kosten_gesamt=sum(
                getattr(aufruf, "cost_cents", 0) for aufruf in aufrufe
            ),
        )

    @app.get("/knowledge")
    def wissen(request: Request) -> HTMLResponse:
        return _seite(
            request,
            "knowledge.html",
            eintraege=deps.knowledge.list_entries(limit=100),
        )

    # -- Freigaben -----------------------------------------------------
    @app.get("/approvals")
    def freigaben(request: Request) -> HTMLResponse:
        alle = deps.approval_store.list_approvals()
        sortiert = sorted(
            alle,
            key=lambda freigabe: (
                freigabe.status is not ApprovalStatus.PENDING,
                -freigabe.created_at.timestamp(),
            ),
        )
        return _seite(
            request,
            "approvals.html",
            freigaben=sortiert,
            fehler=(
                "Freigabe konnte nicht entschieden werden."
                if request.query_params.get("fehler")
                else None
            ),
        )

    @app.post("/approvals/{approval_id}/decision")
    async def freigabe_entscheiden(request: Request, approval_id: str) -> Response:
        formular = await _csrf_formular(request)
        if formular is None:
            return _fehler(request, 403, "CSRF-Token ungültig.")
        wert = str(formular.get("approve") or "").strip().lower()
        if wert not in {"true", "false"}:
            return RedirectResponse("/approvals?fehler=1", status_code=303)
        grund = str(formular.get("reason") or "").strip() or None
        ident = str(request.state.identity)
        try:
            freigabe = deps.approvals.decide(
                approval_id,
                decided_by=ident,
                approve=wert == "true",
                reason=grund,
            )
        except KeyError:
            return _fehler(request, 404, "Freigabe nicht gefunden.")
        except ApprovalExpiredError:
            return RedirectResponse("/approvals?fehler=1", status_code=303)
        except ApprovalNotAllowedError:
            return _fehler(request, 403, "Nicht erlaubt.")
        except (ApprovalError, ValueError):
            return RedirectResponse("/approvals?fehler=1", status_code=303)
        _audit(
            deps,
            ident,
            "approval_decision",
            target=approval_id,
            result=freigabe.status.value,
            detail={"approve": wert == "true"},
        )
        return RedirectResponse("/approvals", status_code=303)

    # -- Logs und Einstellungen ---------------------------------------
    @app.get("/logs")
    def logs(request: Request) -> HTMLResponse:
        return _seite(request, "logs.html", zeilen=deps.logs.read(200))

    @app.get("/settings")
    def einstellungen(request: Request) -> HTMLResponse:
        from core.config import Settings

        sicher = (
            dict(deps.settings_dump())
            if deps.settings_dump is not None
            else Settings().safe_dump()
        )
        api = {
            "host": settings.host,
            "port": settings.port,
            "cookie_secure": settings.cookie_secure,
            "session_max_age_seconds": settings.session_max_age_seconds,
            "login_max_attempts": settings.login_max_attempts,
            "login_window_seconds": settings.login_window_seconds,
            "login_lockout_seconds": settings.login_lockout_seconds,
            "container_mode": settings.container_mode,
        }
        return _seite(request, "settings.html", app_einstellungen=sicher, api=api)
