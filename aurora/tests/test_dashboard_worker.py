"""Worker-Anbindung des Dashboard-Syncs (E16-T4), ohne Netz und ohne Datenbank."""

from __future__ import annotations

import logging
import threading
from datetime import UTC, datetime

from fake_dashboard import FakeRemoteStore

import scripts.worker_runtime as wr
from core.approvals import ApprovalManager, InMemoryApprovalRepository
from core.budget_manager import BudgetManager
from core.budget_repository import InMemoryBudgetRepository
from core.dashboard_sync import DashboardSync, LocalSource
from core.recovery import RecoveryManager
from core.repository import InMemoryTaskRepository
from core.task_manager import TaskManager

JETZT = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)
USER = "df0b24a6-6a74-4830-995c-84015161dcc3"
URL = "postgresql://aurora_sync:streng-geheim@127.0.0.1:6543/postgres"


def _deps() -> wr.WorkerDependencies:
    repository = InMemoryTaskRepository()
    manager = TaskManager(repository, clock=lambda: JETZT)
    budget_store = InMemoryBudgetRepository()
    return wr.WorkerDependencies(
        repository=repository,
        manager=manager,
        recovery=RecoveryManager(repository, manager, clock=lambda: JETZT),
        approvals=ApprovalManager(InMemoryApprovalRepository(), clock=lambda: JETZT),
        budget=BudgetManager(budget_store, clock=lambda: JETZT),
        budget_store=budget_store,
        heartbeat=None,
        clock=lambda: JETZT,
    )


def _env(**werte: str) -> dict[str, str]:
    return werte


def test_dashboard_sync_aktiv_braucht_url_und_uuid() -> None:
    assert wr.dashboard_sync_aktiv({}) is False
    assert wr.dashboard_sync_aktiv(_env(AURORA_DASHBOARD_DATABASE_URL=URL)) is False
    assert wr.dashboard_sync_aktiv(_env(AURORA_DASHBOARD_USER_ID=USER)) is False
    assert (
        wr.dashboard_sync_aktiv(
            _env(
                AURORA_DASHBOARD_DATABASE_URL=URL,
                AURORA_DASHBOARD_USER_ID="keine-uuid",
            )
        )
        is False
    )
    assert (
        wr.dashboard_sync_aktiv(
            _env(AURORA_DASHBOARD_DATABASE_URL=URL, AURORA_DASHBOARD_USER_ID=USER)
        )
        is True
    )


def test_dashboard_sync_intervall_wird_begrenzt() -> None:
    assert wr.dashboard_sync_sekunden({}) == 4.0
    assert wr.dashboard_sync_sekunden(_env(AURORA_DASHBOARD_SYNC_S="10")) == 10.0
    assert wr.dashboard_sync_sekunden(_env(AURORA_DASHBOARD_SYNC_S="0")) == 2.0
    assert wr.dashboard_sync_sekunden(_env(AURORA_DASHBOARD_SYNC_S="999")) == 60.0
    assert wr.dashboard_sync_sekunden(_env(AURORA_DASHBOARD_SYNC_S="abc")) == 4.0


def test_ohne_variablen_wird_kein_dienst_gebaut() -> None:
    assert wr.build_dashboard_sync(_deps(), env={}) is None


def test_mit_variablen_wird_der_dienst_mit_fake_gebaut() -> None:
    remote = FakeRemoteStore()
    gesehen: list[str] = []

    def fabrik(url: str):
        gesehen.append(url)
        return remote

    sync = wr.build_dashboard_sync(
        _deps(),
        env=_env(
            AURORA_DASHBOARD_DATABASE_URL=URL,
            AURORA_DASHBOARD_USER_ID=USER,
            AURORA_DASHBOARD_SYNC_S="6",
        ),
        remote_factory=fabrik,
        sandbox_laeuft=lambda: True,
        agents_root="agents",
    )

    assert isinstance(sync, DashboardSync)
    assert gesehen == [URL]
    sync.run_cycle()
    assert remote.status[USER].gesundheit["sandbox"] == "ok"


def test_remote_fehler_beendet_worker_nicht_und_loest_backoff_aus() -> None:
    deps = _deps()
    local = LocalSource(
        repository=deps.repository,
        manager=deps.manager,
        budget=deps.budget,
        budget_store=deps.budget_store,
        sandbox_laeuft=lambda: True,
        agenten_aktiv=lambda: True,
        agents_root="agents",
        clock=deps.clock,
    )
    remote = FakeRemoteStore()
    remote.fehler = RuntimeError("Netz weg")
    wartezeiten: list[float] = []

    def warten(sekunden: float) -> bool:
        wartezeiten.append(sekunden)
        return len(wartezeiten) >= 3

    sync = DashboardSync(
        user_id=USER,
        remote=remote,
        local=local,
        interval=4.0,
        clock=deps.clock,
        warten=warten,
    )

    sync.run_until_stopped()

    assert wartezeiten == [4.0, 8.0, 16.0]


class _FakeSync:
    def __init__(self) -> None:
        self.gestartet = False
        self.gestoppt = False
        self._stop = threading.Event()

    def run_until_stopped(self) -> None:
        self.gestartet = True
        self._stop.wait(5)

    def request_stop(self) -> None:
        self.gestoppt = True
        self._stop.set()


def test_run_service_startet_und_stoppt_dashboard_thread() -> None:
    sync = _FakeSync()

    wr.run_service(
        _deps(),
        dashboard=sync,
        interval=0.01,
        max_cycles=1,
        stop=threading.Event(),
    )

    assert sync.gestartet is True
    assert sync.gestoppt is True


def test_main_warnung_ohne_werte_wenn_bau_scheitert(monkeypatch, caplog) -> None:
    deps = _deps()
    aufrufe: dict[str, object] = {}

    def kaputt(_deps, **_kwargs):
        raise RuntimeError("streng geheim")

    def run_service(_deps, **kwargs):
        aufrufe.update(kwargs)

    monkeypatch.setattr(wr, "setup_logging", lambda: None)
    monkeypatch.setattr(wr, "build_dependencies_from_env", lambda: deps)
    monkeypatch.setattr(wr, "agenten_aktiv", lambda *_args, **_kwargs: False)
    monkeypatch.setattr(wr, "dashboard_sync_aktiv", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(wr, "build_dashboard_sync", kaputt)
    monkeypatch.setattr(wr, "run_service", run_service)
    caplog.set_level(logging.WARNING, logger="aurora.worker")

    wr.main()

    assert aufrufe["dashboard"] is None
    assert "Dashboard-Sync startet nicht" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "streng geheim" not in caplog.text
