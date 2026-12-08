"""Deterministischer Worker-Zyklus aus E9/T2 (ohne Datenbank, ohne Modell)."""

from __future__ import annotations

from datetime import UTC, datetime

from core.approvals import ApprovalManager, InMemoryApprovalRepository
from core.budget_manager import BudgetManager
from core.budget_repository import InMemoryBudgetRepository
from core.recovery import RecoveryManager
from core.repository import InMemoryTaskRepository
from core.task_manager import TaskManager
from scripts.worker_runtime import WorkerDependencies, run_cycle

JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


def test_worker_zyklus_schreibt_heartbeat_und_ruft_kein_modell(tmp_path) -> None:
    repository = InMemoryTaskRepository()
    manager = TaskManager(repository, clock=lambda: JETZT)
    approvals = ApprovalManager(InMemoryApprovalRepository(), clock=lambda: JETZT)
    offene = approvals.request("agent:ceo", "external", now=JETZT)

    deps = WorkerDependencies(
        repository=repository,
        manager=manager,
        recovery=RecoveryManager(repository, manager, clock=lambda: JETZT),
        approvals=approvals,
        budget=BudgetManager(InMemoryBudgetRepository(), clock=lambda: JETZT),
        heartbeat=tmp_path / "worker.heartbeat",
        clock=lambda: JETZT,
    )

    ergebnis = run_cycle(deps)

    assert ergebnis["recovered"] == 0
    assert ergebnis["expired_approvals"] == 0
    assert ergebnis["budget_level"] == "OK"
    assert deps.heartbeat is not None and deps.heartbeat.is_file()
    assert approvals.get(offene.id, now=JETZT).status.value == "PENDING"


def test_agentenschleife_fragt_in_begrenztem_abstand_nach_aufgaben() -> None:
    """Die API legt Aufgaben in einem anderen Prozess an; ohne Intervall würde die Schleife nie aufwachen
    (im echten Lauf beobachtet: Aufgabe blieb 120 s in QUEUED)."""
    from scripts.worker_runtime import agenten_poll_sekunden

    assert agenten_poll_sekunden({}) == 5.0
    assert agenten_poll_sekunden({"AURORA_AGENTS_POLL_S": "10"}) == 10.0
    assert agenten_poll_sekunden({"AURORA_AGENTS_POLL_S": "0"}) == 1.0  # nicht zu schnell
    assert agenten_poll_sekunden({"AURORA_AGENTS_POLL_S": "99999"}) == 300.0
    assert agenten_poll_sekunden({"AURORA_AGENTS_POLL_S": "abc"}) == 5.0


def test_gebaute_schleife_hat_ein_abfrageintervall() -> None:
    import scripts.worker_runtime as wr

    quellcode = open(wr.__file__, encoding="utf-8").read()
    assert "idle_timeout_s=agenten_poll_sekunden(" in quellcode
