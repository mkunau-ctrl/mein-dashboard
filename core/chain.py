"""Kette: Plan → Schritte → Zusammenfassung (Etappe E14, T2).

Der Dispatcher reicht jede Aufgabe durch diese Klasse. Sie

* expandiert das Ergebnis des Orchestrators über den Plan-Prüfer,
* reicht Ergebnisse direkter Vorgänger als ``wrap_untrusted``-Daten weiter,
* summiert die Kosten aller Schritte und stoppt die Kette über der Grenze,
* blockiert abhängige Schritte, wenn ein Schritt scheitert,
* übernimmt am Ende die Zusammenfassung als Ergebnis der Elternaufgabe.

Die Elternaufgabe bleibt nach dem Anlegen des Plans ``RUNNING``. Erst wenn
alle Schritte beendet sind, wird sie ``COMPLETED`` oder ``FAILED``. Die
Worker-Schleife meldet jeden abgeschlossenen Statuswechsel über
``on_task_finished``.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from core.dispatcher import normalize_assignee
from core.main import AgentOutcome
from core.plan_expander import (
    ZUSAMMENFASSUNG_AGENT,
    ZUSAMMENFASSUNG_ID,
    PlanExpander,
    PlanRejectedError,
    plan_max_cost_eur,
)
from core.repository import Task, TaskEvent, TaskRepository, utc_now
from core.states import TaskStatus, is_terminal
from core.task_manager import TaskManager
from core.untrusted import wrap_untrusted

ORCHESTRATOR = "orchestrator"
MAX_VORGAENGER_ZEICHEN = 12000  # Echtlauf: 6000 schnitt Ergebnisse ab, QA meldete "abgeschnitten"
MAX_BERICHT_ZEICHEN = 4000
_DEFEKT = frozenset(
    {TaskStatus.FAILED, TaskStatus.BLOCKED, TaskStatus.CANCELLED}
)

_log = logging.getLogger("aurora.chain")


def _kuerze(text: str) -> str:
    """Kürzt ein Vorgänger-Ergebnis sichtbar (der Leser darf nie unbemerkt Abgeschnittenes bekommen)."""
    if len(text) <= MAX_VORGAENGER_ZEICHEN:
        return text
    fehlt = len(text) - MAX_VORGAENGER_ZEICHEN
    return text[:MAX_VORGAENGER_ZEICHEN] + f"\n[... gekürzt: {fehlt} weitere Zeichen ausgelassen]"


def _letztes_ergebnis(
    repository: TaskRepository, task_id: str
) -> str | None:
    """Letzter gespeicherter Agenten-Antworttext einer Aufgabe."""
    for ereignis in reversed(repository.list_events(task_id)):
        if ereignis.event_type == "agent_output" and ereignis.detail:
            return ereignis.detail
    return None


def _schritt_id(task: Task | None) -> str:
    if task is None:
        return "unbekannt"
    schluessel = task.idempotency_key or ""
    if schluessel.startswith("plan:"):
        return schluessel.rsplit(":", 1)[-1]
    return task.id


class PlanChain:
    """Verwaltet die Teilaufgaben eines Orchestrator-Plans."""

    def __init__(
        self,
        *,
        repository: TaskRepository,
        task_manager: TaskManager,
        expander: PlanExpander,
        run_agent: Callable[[Task], AgentOutcome],
        max_cost_eur: float | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._repo = repository
        self._tasks = task_manager
        self._expander = expander
        self._run_agent = run_agent
        self._max_cost_eur = (
            max_cost_eur if max_cost_eur is not None else plan_max_cost_eur()
        )
        self._clock = clock
        self._lock = threading.RLock()

    # -- AgentRunner ---------------------------------------------------
    def run(self, task: Task) -> AgentOutcome:
        """Führt eine Aufgabe aus; Elternaufgaben starten ihre Kette."""
        if task.parent_id is not None:
            sperre = self._kettenkosten_sperre(task)
            if sperre is not None:
                return sperre
            angereichert = self._eingabe_mit_vorgaengern(task)
            return self._run_agent(angereichert)
        if normalize_assignee(task.assignee) == ORCHESTRATOR:
            return self._starte_plan(task)
        return self._run_agent(task)

    # -- Plan starten --------------------------------------------------
    def _starte_plan(self, task: Task) -> AgentOutcome:
        ergebnis = self._run_agent(task)
        if not ergebnis.success or ergebnis.blocked:
            return ergebnis

        plan_text = _letztes_ergebnis(self._repo, task.id)
        if not plan_text:
            self._tasks.fail_final(
                task.id,
                reason="Plan fehlt: der Orchestrator lieferte keinen Text",
                actor="plan_expander",
            )
            return self._verwaltet(
                ergebnis,
                success=False,
                detail="Plan fehlt: keine Orchestrator-Ausgabe",
            )

        try:
            expansion = self._expander.expand(task, plan_text)
        except PlanRejectedError as fehler:
            if fehler.blocked:
                self._tasks.block(task.id, reason=fehler.grund, actor="plan_expander")
                return self._verwaltet(
                    ergebnis, success=False, blocked=True, detail=fehler.grund
                )
            self._tasks.fail_final(
                task.id, reason=fehler.grund, actor="plan_expander"
            )
            return self._verwaltet(ergebnis, success=False, detail=fehler.grund)

        schritte = len(expansion.tasks) - 1
        return self._verwaltet(
            ergebnis, success=True, detail=f"Plan angelegt: {schritte} Schritte"
        )

    @staticmethod
    def _verwaltet(
        ergebnis: AgentOutcome,
        *,
        success: bool,
        detail: str,
        blocked: bool = False,
    ) -> AgentOutcome:
        return AgentOutcome(
            success=success,
            detail=detail,
            tokens=ergebnis.tokens,
            cost_eur=ergebnis.cost_eur,
            blocked=blocked,
            managed=True,
        )

    # -- Ergebnisübergabe ---------------------------------------------
    def _eingabe_mit_vorgaengern(self, task: Task) -> Task:
        """Auftrag plus untrusted-gehüllte Ergebnisse direkter Vorgänger."""
        teile = [task.input_text.strip()]
        for vorgaenger_id in self._repo.list_dependencies(task.id):
            ergebnis = _letztes_ergebnis(self._repo, vorgaenger_id)
            if not ergebnis:
                continue
            vorgaenger = self._repo.get_task(vorgaenger_id)
            quelle = f"ergebnis:{_schritt_id(vorgaenger)}"
            teile.append(
                wrap_untrusted(_kuerze(ergebnis), quelle=quelle)
            )
        return replace(task, input_text="\n\n".join(teile))

    # -- Kostenschutz --------------------------------------------------
    def _kettenkosten_sperre(self, task: Task) -> AgentOutcome | None:
        if task.parent_id is None:
            return None
        kinder = self._kinder(task.parent_id)
        summe = sum(kind.cost_eur for kind in kinder)
        if summe > self._max_cost_eur:
            return AgentOutcome(
                success=False,
                blocked=True,
                detail=(
                    f"COST_LIMIT: Kette {summe:.2f} EUR über Grenze "
                    f"{self._max_cost_eur:.2f} EUR"
                ),
            )
        return None

    # -- Abschluss -----------------------------------------------------
    def on_task_finished(self, task: Task, outcome: AgentOutcome) -> None:
        """Worker-Haken nach jedem Statuswechsel; prüft die Elternaufgabe."""
        if task.parent_id is None:
            return
        with self._lock:
            self._pruefe_eltern(task.parent_id)

    def _pruefe_eltern(self, parent_id: str) -> None:
        eltern = self._repo.get_task(parent_id)
        if eltern is None:
            return
        kinder = self._kinder(parent_id)
        if not kinder:
            return

        defekt = [kind for kind in kinder if kind.status in _DEFEKT]
        if defekt:
            self._blockiere_offene(kinder)
            self._beende_gescheitert(eltern, kinder, defekt[0])
            return

        if all(kind.status is TaskStatus.COMPLETED for kind in kinder):
            self._beende_erfolgreich(eltern, kinder)

    def _kinder(self, parent_id: str) -> list[Task]:
        return [
            aufgabe
            for aufgabe in self._repo.list_tasks()
            if aufgabe.parent_id == parent_id
        ]

    def _blockiere_offene(self, kinder: list[Task]) -> None:
        for kind in kinder:
            if is_terminal(kind.status) or kind.status in _DEFEKT:
                continue
            try:
                self._tasks.block(
                    kind.id, reason="DEPENDENCY_FAILED", actor="plan_chain"
                )
            except Exception as fehler:  # noqa: BLE001 – Statuslage entscheidet
                _log.info(
                    "Schritt %s nicht blockierbar: %s",
                    kind.id,
                    type(fehler).__name__,
                )

    def _beende_gescheitert(
        self, eltern: Task, kinder: list[Task], defekt: Task
    ) -> None:
        if is_terminal(eltern.status):
            return
        bericht = self._bericht(kinder)
        self._ereignis(eltern, "plan_summary", bericht)
        try:
            self._tasks.fail_final(
                eltern.id,
                reason=(
                    f"DEPENDENCY_FAILED: Schritt {_schritt_id(defekt)} "
                    f"{defekt.status.value}"
                ),
                actor="plan_chain",
            )
        except Exception as fehler:  # noqa: BLE001 – bereits beendet?
            _log.info(
                "Elternaufgabe %s nicht beendbar: %s",
                eltern.id,
                type(fehler).__name__,
            )

    def _beende_erfolgreich(self, eltern: Task, kinder: list[Task]) -> None:
        if is_terminal(eltern.status):
            return
        zusammenfassung = next(
            (kind for kind in kinder if _schritt_id(kind) == ZUSAMMENFASSUNG_ID),
            None,
        )
        text = (
            _letztes_ergebnis(self._repo, zusammenfassung.id)
            if zusammenfassung is not None
            else None
        )
        if text:
            self._ereignis(
                eltern, "agent_output", text, actor=f"agent:{ZUSAMMENFASSUNG_AGENT}"
            )
        try:
            self._tasks.to_review(eltern.id, actor="plan_chain")
            self._tasks.complete(
                eltern.id,
                result_ref=(
                    zusammenfassung.result_ref if zusammenfassung is not None else None
                ),
                actor="plan_chain",
            )
        except Exception as fehler:  # noqa: BLE001 – bereits beendet?
            _log.info(
                "Elternaufgabe %s nicht abschließbar: %s",
                eltern.id,
                type(fehler).__name__,
            )

    # -- intern --------------------------------------------------------
    def _bericht(self, kinder: list[Task]) -> str:
        zeilen = ["Schritte der Kette:"]
        for kind in sorted(kinder, key=_schritt_id):
            zeilen.append(
                f"- {_schritt_id(kind)}: {kind.status.value} "
                f"({kind.cost_eur:.4f} EUR)"
            )
        return "\n".join(zeilen)[:MAX_BERICHT_ZEICHEN]

    def _ereignis(
        self,
        task: Task,
        event_type: str,
        detail: str,
        *,
        actor: str = "plan_chain",
    ) -> None:
        try:
            self._repo.add_event(
                TaskEvent(
                    task_id=task.id,
                    event_type=event_type,
                    actor=actor,
                    detail=detail,
                    created_at=self._clock(),
                )
            )
        except Exception as fehler:  # noqa: BLE001 – Ereignis kippt nichts
            _log.warning(
                "Ereignis für %s gescheitert: %s", task.id, type(fehler).__name__
            )


__all__ = [
    "MAX_VORGAENGER_ZEICHEN",
    "ORCHESTRATOR",
    "PlanChain",
]
