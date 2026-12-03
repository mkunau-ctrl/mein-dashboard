"""Recovery und Aufgabenlimits (Etappe E6, T2).

Zeit ist injiziert (FakeClock), es wird nie wirklich gewartet. Die Tests laufen
gegen In-Memory und – nur für den Chef – gegen Postgres.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from core.recovery import LimitKind, RecoveryManager, TaskLimits
from core.repository import Task, TaskRepository
from core.states import TaskStatus
from core.task_manager import TaskManager


class FakeClock:
    def __init__(self) -> None:
        self._now = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


def _umgebung(
    repo: TaskRepository,
    *,
    time_limit_s: float = 60,
    max_tokens: int = 100,
    max_cost_eur: float = 1.0,
    max_retries: int = 2,
) -> tuple[FakeClock, TaskManager, RecoveryManager, Task]:
    clock = FakeClock()
    manager = TaskManager(repo, clock=clock)
    recovery = RecoveryManager(
        repo,
        manager,
        clock=clock,
        limits=TaskLimits(
            time_limit_s=time_limit_s,
            max_tokens=max_tokens,
            max_cost_eur=max_cost_eur,
        ),
    )
    manager.create_task(creator="ceo", input_text="Bericht", max_retries=max_retries)
    claimed = manager.claim_next("worker")
    assert claimed is not None
    laufend = manager.start(claimed.id, actor="worker")
    return clock, manager, recovery, laufend


def _task(repo: TaskRepository, task_id: str) -> Task:
    task = repo.get_task(task_id)
    assert task is not None
    return task


def _status(repo: TaskRepository, task_id: str) -> TaskStatus:
    return _task(repo, task_id).status


def test_start_setzt_running(repo: TaskRepository) -> None:
    _, _, _, laufend = _umgebung(repo)

    assert laufend.status is TaskStatus.RUNNING
    assert _status(repo, laufend.id) is TaskStatus.RUNNING


def test_haengende_aufgabe_geht_nach_retry_pending(repo: TaskRepository) -> None:
    clock, manager, recovery, laufend = _umgebung(repo)
    clock.advance(61)

    geaendert = recovery.recover_stuck()

    assert [task.id for task in geaendert] == [laufend.id]
    assert _status(repo, laufend.id) is TaskStatus.RETRY_PENDING
    assert _task(repo, laufend.id).retry_count == 1


def test_frische_aufgabe_bleibt_running(repo: TaskRepository) -> None:
    clock, _, recovery, laufend = _umgebung(repo)
    clock.advance(30)

    assert recovery.recover_stuck() == []
    assert _status(repo, laufend.id) is TaskStatus.RUNNING


def test_zeitlimit_mit_erschoepften_retries_wird_failed(
    repo: TaskRepository,
) -> None:
    clock, _, recovery, laufend = _umgebung(repo, max_retries=0)
    clock.advance(61)

    recovery.recover_stuck()

    assert _status(repo, laufend.id) is TaskStatus.FAILED


def test_tokenlimit_wird_erzwungen(repo: TaskRepository) -> None:
    clock, _, recovery, laufend = _umgebung(repo, max_tokens=100)
    recovery.record_tokens(laufend.id, 101)
    clock.advance(1)

    recovery.recover_stuck()

    assert _status(repo, laufend.id) is TaskStatus.RETRY_PENDING
    assert recovery.tokens_used(laufend.id) == 101


def test_kostenlimit_wird_erzwungen(repo: TaskRepository) -> None:
    clock, manager, recovery, laufend = _umgebung(repo, max_cost_eur=1.0)
    manager.add_cost(laufend.id, 1.5)
    clock.advance(1)

    recovery.recover_stuck()

    assert _status(repo, laufend.id) is TaskStatus.RETRY_PENDING


def test_retry_limit_wird_erzwungen(repo: TaskRepository) -> None:
    clock, _, recovery, laufend = _umgebung(repo, max_retries=1)
    repo.update_task(
        replace(_task(repo, laufend.id), status=TaskStatus.RETRY_PENDING, retry_count=5)
    )
    clock.advance(1)

    geaendert = recovery.recover_stuck()

    assert [task.status for task in geaendert] == [TaskStatus.FAILED]
    assert _status(repo, laufend.id) is TaskStatus.FAILED


def test_check_ist_bei_normalem_lauf_leer(repo: TaskRepository) -> None:
    clock, _, recovery, laufend = _umgebung(repo)
    clock.advance(10)

    assert recovery.check(_task(repo, laufend.id)) is None
    assert recovery.tokens_used(laufend.id) == 0


def test_shutdown_markiert_running_und_assigned(repo: TaskRepository) -> None:
    clock = FakeClock()
    manager = TaskManager(repo, clock=clock)
    recovery = RecoveryManager(repo, manager, clock=clock)
    running = manager.create_task(creator="ceo", input_text="laeuft")
    zugewiesen = manager.claim_next("worker-a")
    assert zugewiesen is not None and zugewiesen.id == running.id
    manager.start(zugewiesen.id, actor="worker-a")
    wartend = manager.create_task(creator="ceo", input_text="wartet")
    warteend = manager.claim_next("worker-b")
    assert warteend is not None and warteend.id == wartend.id

    geaendert = recovery.mark_shutdown()

    assert {task.id for task in geaendert} == {running.id, wartend.id}
    assert _status(repo, running.id) is TaskStatus.RETRY_PENDING
    assert _status(repo, wartend.id) is TaskStatus.RETRY_PENDING
    assert manager._require(running.id).retry_count == 0
    assert recovery.mark_shutdown() == []


def test_limit_arten_sind_stabil() -> None:
    assert {kind.value for kind in LimitKind} == {"time", "tokens", "retry", "cost"}
