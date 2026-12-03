"""Dauerbetrieb-Supervisor des ``aurora-worker`` (Etappe E9, T2).

Der Dienst räumt deterministisch auf, ohne ein Modell aufzurufen:

* hängende ``RUNNING``-Aufgaben über die Recovery zurückstellen,
* abgelaufene Freigaben als ``EXPIRED`` markieren,
* den Budgetzustand für das Log abfragen,
* einen Heartbeat für den Docker-Healthcheck schreiben.

Seit E13 gibt es zusätzlich den Agentenmodus, standardmäßig **aus**:

* ``AURORA_AGENTS_ENABLED=1`` (nur ``1``/``true``) startet die Worker-Schleife
  in einem eigenen Thread; ohne den Schalter wird nie ein Modell aufgerufen.
* ``AURORA_AGENTS_MAX_PARALLEL`` begrenzt gleichzeitige Agentenläufe (Standard 1).

Die Aufräumzyklen (Recovery, Freigaben, Budget, Heartbeat) laufen in beiden
Fällen weiter. Ein Fehler im Agenten beendet den Dienst nicht.
"""

from __future__ import annotations

import logging
import os
import signal
import threading
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from core.approvals import ApprovalManager
from core.budget_manager import BudgetManager
from core.config import Settings
from core.dashboard_sync import (
    DATABASE_URL_ENV,
    MAX_INTERVALL,
    MIN_INTERVALL,
    SYNC_INTERVAL_ENV,
    USER_ID_ENV,
    DashboardSync,
    LocalSource,
    PostgresRemoteStore,
)
from core.dashboard_sync import (
    STANDARD_INTERVALL as DASHBOARD_STANDARD_INTERVALL,
)
from core.logging import redact, setup_logging
from core.main import WorkerLoop, WorkerSettings
from core.plan_expander import max_open_tasks
from core.postgres_approval_repository import PostgresApprovalRepository
from core.postgres_budget_repository import PostgresBudgetRepository
from core.postgres_repository import PostgresTaskRepository
from core.recovery import RecoveryManager
from core.repository import TaskRepository, utc_now
from core.runtime import build_agent_runtime
from core.sandbox_client import SandboxClient
from core.task_manager import TaskManager

_log = logging.getLogger("aurora.worker")

STANDARD_HEARTBEAT = "/tmp/aurora-worker.heartbeat"
STANDARD_INTERVALL = 30.0
AGENTS_ENABLED_ENV = "AURORA_AGENTS_ENABLED"
AGENTS_PARALLEL_ENV = "AURORA_AGENTS_MAX_PARALLEL"
AGENTS_POLL_ENV = "AURORA_AGENTS_POLL_S"
#: Aufgaben legt die API in einem ANDEREN Prozess an; deren Ereignisse erreichen den
#: Ereignis-Bus des Workers nie. Die Schleife fragt deshalb in begrenztem Abstand nach.
STANDARD_POLL_S = 5.0
STANDARD_PARALLEL = 1
LOOP_JOIN_S = 10.0


@dataclass
class WorkerDependencies:
    """Injectierbare Bausteine; Tests nutzen In-Memory-Implementierungen."""

    repository: TaskRepository
    manager: TaskManager
    recovery: RecoveryManager
    approvals: ApprovalManager
    budget: BudgetManager
    #: Optionaler Modellaufruf-Speicher für die Dashboard-Kennzahlen (heute/Agent).
    budget_store: Any | None = None
    heartbeat: Path | None = None
    clock: Callable[[], datetime] = utc_now


def run_cycle(deps: WorkerDependencies) -> dict[str, object]:
    """Ein deterministischer Aufräumzyklus (kein Modellaufruf)."""
    zurueckgestellt = deps.recovery.recover_stuck()
    abgelaufen = deps.approvals.expire_stale()
    budget = deps.budget.status()
    if deps.heartbeat is not None:
        try:
            deps.heartbeat.parent.mkdir(parents=True, exist_ok=True)
            deps.heartbeat.write_text(
                deps.clock().isoformat(timespec="seconds"), encoding="utf-8"
            )
        except OSError as fehler:
            _log.warning("Heartbeat nicht schreibbar: %s", type(fehler).__name__)
    ergebnis: dict[str, object] = {
        "recovered": len(zurueckgestellt),
        "expired_approvals": abgelaufen,
        "budget_level": budget.level.value,
    }
    _log.info("Worker-Zyklus: %s", ergebnis)
    return ergebnis


def build_dependencies_from_env() -> WorkerDependencies:
    """Baut den Supervisor aus Umgebung und Datenbank."""
    settings = Settings()
    dsn = settings.database_url.get_secret_value()
    if not dsn:
        raise RuntimeError("DATABASE_URL fehlt; der Worker startet nicht ohne Datenbank")

    repository = PostgresTaskRepository(dsn)
    manager = TaskManager(repository)
    budget_store = PostgresBudgetRepository(dsn)
    heartbeat = Path(os.environ.get("AURORA_WORKER_HEARTBEAT", STANDARD_HEARTBEAT))
    return WorkerDependencies(
        repository=repository,
        manager=manager,
        recovery=RecoveryManager(repository, manager),
        approvals=ApprovalManager(PostgresApprovalRepository(dsn)),
        budget=BudgetManager(budget_store),
        budget_store=budget_store,
        heartbeat=heartbeat,
    )


def _intervall() -> float:
    roh = os.environ.get("AURORA_WORKER_INTERVAL_S", str(STANDARD_INTERVALL))
    try:
        wert = float(roh)
    except ValueError as fehler:
        raise ValueError("AURORA_WORKER_INTERVAL_S muss eine Zahl sein") from fehler
    return max(5.0, min(wert, 3600.0))


def agenten_aktiv(env: Mapping[str, str] | None = None) -> bool:
    """Nur ``1`` oder ``true`` aktiviert die Agentenausführung (Standard: aus)."""
    quelle = env if env is not None else os.environ
    wert = str(quelle.get(AGENTS_ENABLED_ENV, "")).strip().lower()
    return wert in {"1", "true"}


def agenten_parallel(env: Mapping[str, str] | None = None) -> int:
    """Gleichzeitige Agentenläufe; ungültige Werte fallen auf 1 zurück."""
    quelle = env if env is not None else os.environ
    roh = str(quelle.get(AGENTS_PARALLEL_ENV, STANDARD_PARALLEL)).strip()
    try:
        wert = int(roh)
    except ValueError:
        _log.warning("%s ist keine Zahl; verwende 1", AGENTS_PARALLEL_ENV)
        return STANDARD_PARALLEL
    return max(STANDARD_PARALLEL, min(wert, 32))


def agenten_poll_sekunden(env: Mapping[str, str] | None = None) -> float:
    """Abfrageintervall der Agentenschleife; ungültig/zu klein fällt auf den Standard zurück."""
    quelle = env if env is not None else os.environ
    roh = str(quelle.get(AGENTS_POLL_ENV, STANDARD_POLL_S)).strip()
    try:
        wert = float(roh)
    except ValueError:
        _log.warning("%s ist keine Zahl; verwende %s", AGENTS_POLL_ENV, STANDARD_POLL_S)
        return STANDARD_POLL_S
    return max(1.0, min(wert, 300.0))


def dashboard_sync_sekunden(env: Mapping[str, str] | None = None) -> float:
    """Intervall der Dashboard-Schleife (Standard 4 s, Grenzen 2–60 s)."""
    quelle = env if env is not None else os.environ
    roh = str(quelle.get(SYNC_INTERVAL_ENV, DASHBOARD_STANDARD_INTERVALL)).strip()
    try:
        wert = float(roh)
    except ValueError:
        _log.warning("%s ist keine Zahl; verwende 4", SYNC_INTERVAL_ENV)
        return DASHBOARD_STANDARD_INTERVALL
    return max(MIN_INTERVALL, min(wert, MAX_INTERVALL))


def dashboard_sync_aktiv(env: Mapping[str, str] | None = None) -> bool:
    """Nur mit Datenbank-URL **und** gültiger Nutzer-UUID aktiv (sonst aus)."""
    quelle = env if env is not None else os.environ
    url = str(quelle.get(DATABASE_URL_ENV, "")).strip()
    user = str(quelle.get(USER_ID_ENV, "")).strip()
    if not url or not user:
        return False
    try:
        uuid.UUID(user)
    except ValueError:
        # Wert nie loggen; nur der Feldname.
        _log.warning("%s ist keine UUID; Dashboard-Sync bleibt aus", USER_ID_ENV)
        return False
    return True


def build_dashboard_sync(
    deps: WorkerDependencies,
    *,
    env: Mapping[str, str] | None = None,
    remote_factory: Callable[[str], Any] | None = None,
    sandbox_laeuft: Callable[[], bool] | None = None,
    agents_root: str | Path = "agents",
) -> DashboardSync | None:
    """Baut den Sync-Dienst, wenn die Variablen gesetzt sind (sonst ``None``)."""
    quelle = env if env is not None else os.environ
    if not dashboard_sync_aktiv(quelle):
        return None
    url = str(quelle[DATABASE_URL_ENV]).strip()
    user_id = str(quelle[USER_ID_ENV]).strip()
    fabrik = remote_factory or PostgresRemoteStore
    remote = fabrik(url)
    sandbox = sandbox_laeuft or (
        lambda: SandboxClient.aus_umgebung(quelle).laeuft()
    )
    local = LocalSource(
        repository=deps.repository,
        manager=deps.manager,
        budget=deps.budget,
        budget_store=deps.budget_store,
        sandbox_laeuft=sandbox,
        agenten_aktiv=lambda: agenten_aktiv(quelle),
        agents_root=agents_root,
        clock=deps.clock,
    )
    return DashboardSync(
        user_id=user_id,
        remote=remote,
        local=local,
        interval=dashboard_sync_sekunden(quelle),
        clock=deps.clock,
        max_open_tasks=max_open_tasks(quelle),
    )


def build_agent_loop(
    deps: WorkerDependencies,
    *,
    env: Mapping[str, str] | None = None,
    settings: Any = None,
    runtime_factory: Callable[..., Any] | None = None,
) -> WorkerLoop | None:
    """Baut die Agenten-Schleife, wenn der Schalter an ist (sonst ``None``)."""
    quelle = env if env is not None else os.environ
    if not agenten_aktiv(quelle):
        return None
    if settings is None:
        settings = Settings()
    fabrik = runtime_factory or build_agent_runtime
    runtime = fabrik(
        settings,
        quelle,
        repository=deps.repository,
        task_manager=deps.manager,
        clock=deps.clock,
    )
    parallel = agenten_parallel(quelle)
    _log.info("Agentenmodus aktiv (max_parallel=%s)", parallel)
    return WorkerLoop(
        deps.repository,
        deps.manager,
        runtime.dispatcher,
        recovery=deps.recovery,
        settings=WorkerSettings(
            max_parallel_complex=parallel,
            max_parallel_simple=parallel,
            idle_timeout_s=agenten_poll_sekunden(quelle),
        ),
        clock=deps.clock,
        after_task=getattr(getattr(runtime, "chain", None), "on_task_finished", None),
    )


def run_service(
    deps: WorkerDependencies,
    *,
    loop: WorkerLoop | None = None,
    dashboard: DashboardSync | None = None,
    stop: threading.Event | None = None,
    interval: float | None = None,
    max_cycles: int | None = None,
) -> None:
    """Aufräumzyklen, optionaler Agenten- und Dashboard-Thread bis zum Stoppsignal."""
    stopp = stop if stop is not None else threading.Event()
    intervall = interval if interval is not None else _intervall()
    thread: threading.Thread | None = None
    dashboard_thread: threading.Thread | None = None
    if dashboard is not None:
        dashboard_thread = threading.Thread(
            target=dashboard.run_until_stopped,
            name="aurora-dashboard-sync",
            daemon=True,
        )
        dashboard_thread.start()
    if loop is not None:
        thread = threading.Thread(
            target=loop.run_until_stopped,
            name="aurora-agenten",
            daemon=True,
        )
        thread.start()

    try:
        zyklen = 0
        while not stopp.is_set():
            try:
                run_cycle(deps)
            except Exception as fehler:  # noqa: BLE001 – Dienst bleibt stehen
                _log.warning("Worker-Zyklus gescheitert: %s", type(fehler).__name__)
            zyklen += 1
            if max_cycles is not None and zyklen >= max_cycles:
                break
            stopp.wait(intervall)
    finally:
        if dashboard is not None:
            dashboard.request_stop()
            if dashboard_thread is not None:
                dashboard_thread.join(LOOP_JOIN_S)
        if loop is not None:
            loop.request_stop()
            if thread is not None:
                thread.join(LOOP_JOIN_S)


def main() -> None:
    setup_logging()
    deps = build_dependencies_from_env()
    stopp = threading.Event()

    def beenden(signum: int, frame: object) -> None:
        _log.info("Signal %s: Worker fährt herunter", signum)
        stopp.set()

    for nummer in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(nummer, beenden)
        except (ValueError, OSError):  # pragma: no cover – z. B. nicht Hauptthread
            _log.warning("Signal %s konnte nicht gesetzt werden", nummer)

    loop: WorkerLoop | None = None
    if agenten_aktiv():
        try:
            loop = build_agent_loop(deps)
        except Exception as fehler:  # noqa: BLE001 – Dienst läuft ohne Agenten weiter
            # Meldung enthält nur Feldnamen, nie Schlüsselwerte.
            _log.warning("Agentenmodus startet nicht: %s", redact(str(fehler)))
    dashboard: DashboardSync | None = None
    if dashboard_sync_aktiv():
        try:
            dashboard = build_dashboard_sync(deps)
        except Exception as fehler:  # noqa: BLE001 – Dienst läuft ohne Dashboard weiter
            # Nur die Fehlerart, nie Werte (die URL ist ein Geheimnis).
            _log.warning(
                "Dashboard-Sync startet nicht: %s", type(fehler).__name__
            )
    run_service(deps, loop=loop, dashboard=dashboard, stop=stopp)


if __name__ == "__main__":  # pragma: no cover – Startpunkt im Container
    main()
