"""Worker-Schleife: Parallelität, Limits, Shutdown (Etappe E6, T3).

Fake-Agent und simulierte Zeit; der Test wartet nie im Leerlauf.
"""

from __future__ import annotations

import signal
import threading
from datetime import UTC, datetime, timedelta

from core.main import (
    AgentOutcome,
    WorkerLoop,
    WorkerSettings,
    install_signal_handlers,
)
from core.recovery import RecoveryManager
from core.repository import InMemoryTaskRepository, Task, TaskRepository
from core.states import TaskStatus
from core.task_manager import TaskManager


class FakeClock:
    def __init__(self) -> None:
        self._now = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


class FakeRunner:
    """Antwortet erfolgreich; optional blockiert er an einem Tor."""

    def __init__(self, gate: threading.Event | None = None) -> None:
        self.gate = gate
        self.lock = threading.Lock()
        self.aktiv = 0
        self.max_aktiv = 0
        self.gesehen: list[str] = []
        self.outcome = AgentOutcome(success=True, detail="fertig", result_ref="out/1")
        self.fehler: Exception | None = None

    def run(self, task: Task) -> AgentOutcome:
        with self.lock:
            self.aktiv += 1
            self.max_aktiv = max(self.max_aktiv, self.aktiv)
            self.gesehen.append(task.id)
        try:
            if self.gate is not None:
                self.gate.wait(timeout=5)
            if self.fehler is not None:
                raise self.fehler
            return self.outcome
        finally:
            with self.lock:
                self.aktiv -= 1


def _loop(
    repo: TaskRepository,
    runner: FakeRunner,
    *,
    settings: WorkerSettings | None = None,
    clock: FakeClock | None = None,
    wait=None,
) -> tuple[WorkerLoop, TaskManager, RecoveryManager, FakeClock]:
    clock = clock or FakeClock()
    manager = TaskManager(repo, clock=clock)
    recovery = RecoveryManager(repo, manager, clock=clock)
    loop = WorkerLoop(
        repo,
        manager,
        runner,
        recovery=recovery,
        settings=settings or WorkerSettings(agent_name="worker"),
        clock=clock,
        wait=wait,
    )
    return loop, manager, recovery, clock


def _aufgabe(manager: TaskManager, text: str = "Auftrag", **kwargs) -> Task:
    return manager.create_task(creator="ceo", input_text=text, **kwargs)


def test_erfolgreiche_aufgabe_wird_abgeschlossen() -> None:
    repo = InMemoryTaskRepository()
    runner = FakeRunner()
    loop, manager, recovery, _ = _loop(repo, runner)
    task = _aufgabe(manager)

    assert loop.run_once() == 1
    loop.join(timeout=5)

    fertig = repo.get_task(task.id)
    assert fertig is not None
    assert fertig.status is TaskStatus.COMPLETED
    assert fertig.result_ref == "out/1"
    assert loop.active_count == 0


def test_agentenfehler_geht_in_retry() -> None:
    repo = InMemoryTaskRepository()
    runner = FakeRunner()
    runner.fehler = RuntimeError("agent kaputt")
    loop, manager, recovery, _ = _loop(repo, runner)
    task = _aufgabe(manager)

    loop.run_once()
    loop.join(timeout=5)

    danach = repo.get_task(task.id)
    assert danach is not None
    assert danach.status is TaskStatus.RETRY_PENDING
    assert danach.retry_count == 1
    assert len(loop.errors) == 1


def test_maximal_zwei_komplexe_aufgaben_gleichzeitig() -> None:
    repo = InMemoryTaskRepository()
    tor = threading.Event()
    runner = FakeRunner(gate=tor)
    settings = WorkerSettings(
        agent_name="worker",
        max_parallel_complex=2,
        max_parallel_simple=1,
        complex_profiles=frozenset({"free_reasoning"}),
    )
    loop, manager, _, _ = _loop(repo, runner, settings=settings)
    aufgaben = [
        _aufgabe(manager, f"komplex {nummer}", model_profile="free_reasoning")
        for nummer in range(3)
    ]

    assert loop.run_once() == 2
    assert runner.max_aktiv == 2
    assert loop.active_count == 2

    tor.set()
    loop.join(timeout=5)
    assert runner.max_aktiv == 2

    assert loop.run_once() == 1
    loop.join(timeout=5)

    assert runner.max_aktiv == 2
    for aufgabe in aufgaben:
        assert repo.get_task(aufgabe.id).status is TaskStatus.COMPLETED  # type: ignore[union-attr]


def test_einfache_aufgaben_haben_eigenes_limit() -> None:
    repo = InMemoryTaskRepository()
    tor = threading.Event()
    runner = FakeRunner(gate=tor)
    settings = WorkerSettings(
        agent_name="worker",
        max_parallel_complex=2,
        max_parallel_simple=1,
        complex_profiles=frozenset({"free_reasoning"}),
    )
    loop, manager, _, _ = _loop(repo, runner, settings=settings)
    _aufgabe(manager, "komplex", model_profile="free_reasoning")
    _aufgabe(manager, "einfach")

    assert loop.run_once() == 2
    tor.set()
    loop.join(timeout=5)


def test_laufende_aufgabe_wird_beim_shutdown_zurueckgestellt() -> None:
    repo = InMemoryTaskRepository()
    tor = threading.Event()
    runner = FakeRunner(gate=tor)
    settings = WorkerSettings(agent_name="worker", shutdown_timeout_s=0.05)
    loop, manager, _, _ = _loop(repo, runner, settings=settings)
    task = _aufgabe(manager)

    loop.run_once()
    assert repo.get_task(task.id).status is TaskStatus.RUNNING  # type: ignore[union-attr]

    loop.shutdown()

    assert repo.get_task(task.id).status is TaskStatus.RETRY_PENDING  # type: ignore[union-attr]
    tor.set()
    loop.join(timeout=5)


def test_kein_polling_im_leerlauf() -> None:
    repo = InMemoryTaskRepository()
    runner = FakeRunner()
    waits: list[float | None] = []

    def warten(timeout: float | None) -> bool:
        waits.append(timeout)
        loop.request_stop()
        return False

    loop, _, _, _ = _loop(repo, runner, wait=warten)

    loop.run_until_stopped()

    assert waits == [None]
    assert loop.stopped


def test_wartezeit_folgt_dem_scheduler() -> None:
    from core.scheduler import Scheduler

    repo = InMemoryTaskRepository()
    clock = FakeClock()
    waits: list[float | None] = []

    def warten(timeout: float | None) -> bool:
        waits.append(timeout)
        loop.request_stop()
        return False

    scheduler = Scheduler(clock=clock)
    scheduler.every("health", 60, lambda: None)
    manager = TaskManager(repo, clock=clock)
    loop = WorkerLoop(
        repo,
        manager,
        FakeRunner(),
        scheduler=scheduler,
        settings=WorkerSettings(agent_name="worker"),
        clock=clock,
        wait=warten,
    )

    loop.run_until_stopped()

    assert waits == [60.0]


def test_runner_bekommt_claim_und_hook_mit_bus() -> None:
    from core.event_bus import EventBus

    repo = InMemoryTaskRepository()
    bus = EventBus(repo)
    gesehen: list[str] = []
    bus.subscribe("status_change", lambda event: gesehen.append(event.to_status or ""))
    manager = TaskManager(repo, on_event=bus.notify)
    loop = WorkerLoop(repo, manager, FakeRunner(), bus=bus)
    _aufgabe(manager)

    loop.run_once()
    loop.join(timeout=5)

    assert "ASSIGNED" in gesehen
    assert "RUNNING" in gesehen
    assert "COMPLETED" in gesehen
    bus.close()


def test_signalhandler_stoppt_schleife(monkeypatch) -> None:
    repo = InMemoryTaskRepository()
    loop, _, _, _ = _loop(repo, FakeRunner())
    installiert: dict[int, object] = {}

    monkeypatch.setattr(
        signal, "signal", lambda nummer, handler: installiert.__setitem__(nummer, handler)
    )
    install_signal_handlers(loop)

    assert signal.SIGINT in installiert
    assert signal.SIGTERM in installiert
    handler = installiert[signal.SIGTERM]
    assert callable(handler)
    handler(signal.SIGTERM, None)
    assert loop.stopped
