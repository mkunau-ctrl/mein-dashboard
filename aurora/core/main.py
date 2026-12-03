"""Worker-Schleife des AURORA-Core (Etappe E6, T3).

Die Schleife reserviert Aufgaben, startet höchstens zwei komplexe Aufgaben
gleichzeitig, prüft Limits über die Recovery und wartet im Leerlauf auf
Ereignis, Timer oder Abschluss – sie pollt nicht. Beenden per Signal setzt
``request_stop``; laufende Aufgaben werden danach über die Recovery sicher
zurückgestellt.

Ein Agent ist ein injizierbarer ``AgentRunner``. Die echten Agenten folgen in
Etappe E7; Tests nutzen einen Fake-Agenten mit simulierter Zeit.
"""

from __future__ import annotations

import logging
import signal
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from core.event_bus import EventBus
from core.recovery import RecoveryManager
from core.repository import Task, TaskRepository, utc_now
from core.scheduler import Scheduler
from core.task_manager import TaskManager

WaitFunc = Callable[[float | None], bool]
_log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class AgentOutcome:
    """Ergebnis eines Agentenlaufs."""

    success: bool
    detail: str = ""
    result_ref: str | None = None
    tokens: int = 0
    cost_eur: float = 0.0
    #: Die Aufgabe darf nicht ausgeführt werden (z. B. Kostengrenze) und wird
    #: statt eines Fehlversuchs als ``BLOCKED`` abgelegt.
    blocked: bool = False
    #: Der Runner hat den Status der Aufgabe bereits selbst gesetzt (E14-Kette:
    #: Elternaufgabe bleibt offen, bis alle Schritte fertig sind).
    managed: bool = False


class AgentRunner(Protocol):
    """Führt genau eine reservierte Aufgabe aus (Fake in Tests, Agent in E7)."""

    def run(self, task: Task) -> AgentOutcome: ...


@dataclass(frozen=True, slots=True)
class WorkerSettings:
    """Parallelität, Komplexität und Wartezeiten der Schleife."""

    agent_name: str = "worker"
    max_parallel_complex: int = 2
    max_parallel_simple: int = 2
    complex_profiles: frozenset[str] = frozenset()
    idle_timeout_s: float | None = None
    shutdown_timeout_s: float | None = 5.0

    def __post_init__(self) -> None:
        if not self.agent_name:
            raise ValueError("agent_name darf nicht leer sein")
        if self.max_parallel_complex < 1 or self.max_parallel_simple < 1:
            raise ValueError("Parallelität muss mindestens 1 sein")
        if self.idle_timeout_s is not None and self.idle_timeout_s <= 0:
            raise ValueError("idle_timeout_s muss positiv sein")
        if self.shutdown_timeout_s is not None and self.shutdown_timeout_s < 0:
            raise ValueError("shutdown_timeout_s darf nicht negativ sein")


class WorkerLoop:
    """Reserviert Aufgaben, führt sie aus und beendet sie sauber."""

    def __init__(
        self,
        repository: TaskRepository,
        task_manager: TaskManager,
        runner: AgentRunner,
        *,
        bus: EventBus | None = None,
        scheduler: Scheduler | None = None,
        recovery: RecoveryManager | None = None,
        settings: WorkerSettings | None = None,
        clock: Callable[[], datetime] = utc_now,
        wait: WaitFunc | None = None,
        after_task: Callable[[Task, AgentOutcome], None] | None = None,
    ) -> None:
        self._repo = repository
        self._tasks = task_manager
        self._runner = runner
        self._bus = bus
        self._scheduler = scheduler
        self._recovery = recovery
        self._settings = settings or WorkerSettings()
        self._clock = clock
        self._wait_fn = wait
        self._after_task = after_task
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._condition = threading.Condition()
        self._anlass = 0
        self._threads: dict[str, threading.Thread] = {}
        self._komplex_aktiv = 0
        self._einfach_aktiv = 0
        self._wartend: deque[Task] = deque()
        self._abmelden: Callable[[], None] | None = (
            bus.subscribe(None, self._bus_meldet) if bus is not None else None
        )
        #: Unerwartete Fehler (Agent, Speicher, Übergang); die Schleife läuft weiter.
        self.errors: list[BaseException] = []

    # -- Zustand -------------------------------------------------------
    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    @property
    def active_count(self) -> int:
        with self._lock:
            return len(self._threads)

    def request_stop(self) -> None:
        """Bittet die Schleife, nach dem aktuellen Lauf zu beenden."""
        self._stop.set()
        self._wecken()

    # -- Schleife ------------------------------------------------------
    def run_until_stopped(self) -> None:
        """Läuft bis ``request_stop`` und stellt danach laufende Aufgaben zurück."""
        try:
            while not self._stop.is_set():
                try:
                    self.run_once()
                except Exception as exc:  # noqa: BLE001 – Dienst soll weiterlaufen
                    self.errors.append(exc)
                    _log.warning("Worker-Durchlauf gescheitert: %s", type(exc).__name__)
                if self._stop.is_set():
                    break
                self._warten(self._wartezeit())
        finally:
            self.shutdown()

    def run_once(self, now: datetime | None = None) -> int:
        """Ein Durchlauf: Recovery, fällige Jobs, reservieren und starten."""
        jetzt = now if now is not None else self._clock()
        if self._recovery is not None:
            try:
                self._recovery.recover_stuck(jetzt)
            except Exception as exc:  # noqa: BLE001
                self.errors.append(exc)
        if self._scheduler is not None:
            self._scheduler.run_due(jetzt)

        gestartet = self._starte_wartende()
        diese_runde: set[str] = set()
        while not self._stop.is_set() and self.active_count < self._gesamtlimit():
            task = self._tasks.claim_next(self._settings.agent_name)
            if task is None:
                break
            if task.id in diese_runde:
                # In dieser Runde bereits gelaufen (schneller Fehlschlag): nicht
                # sofort erneut starten, sondern für den nächsten Durchlauf zurück.
                try:
                    self._tasks.retry_pending(
                        task.id,
                        reason="wartet auf nächsten Durchlauf",
                        actor=self._settings.agent_name,
                    )
                except Exception as exc:  # noqa: BLE001
                    self.errors.append(exc)
                break
            if not self._kapazitaet_frei(task):
                self._wartend.append(task)
                break
            if self._starte(task):
                diese_runde.add(task.id)
                gestartet += 1
        return gestartet

    def join(self, timeout: float | None = None) -> None:
        """Wartet auf die aktuell laufenden Agenten-Threads."""
        with self._lock:
            threads = list(self._threads.values())
        aktuell = threading.current_thread()
        for thread in threads:
            if thread is not aktuell:
                thread.join(timeout)

    def shutdown(self) -> None:
        """Stoppt die Annahme, wartet kurz und stellt Restaufgaben zurück."""
        self._stop.set()
        self._wecken()
        with self._lock:
            threads = list(self._threads.values())
        for thread in threads:
            if thread is not threading.current_thread():
                thread.join(self._settings.shutdown_timeout_s)

        if self._recovery is not None:
            try:
                self._recovery.mark_shutdown()
            except Exception as exc:  # noqa: BLE001
                self.errors.append(exc)
        self._wartend.clear()
        if self._abmelden is not None:
            self._abmelden()
            self._abmelden = None

    # -- Starten -------------------------------------------------------
    def _gesamtlimit(self) -> int:
        return self._settings.max_parallel_complex + self._settings.max_parallel_simple

    def _ist_komplex(self, task: Task) -> bool:
        return task.model_profile in self._settings.complex_profiles

    def _kapazitaet_frei(self, task: Task) -> bool:
        with self._lock:
            if self._ist_komplex(task):
                return self._komplex_aktiv < self._settings.max_parallel_complex
            return self._einfach_aktiv < self._settings.max_parallel_simple

    def _starte_wartende(self) -> int:
        gestartet = 0
        while self._wartend and not self._stop.is_set():
            naechste = self._wartend[0]
            if not self._kapazitaet_frei(naechste):
                break
            self._wartend.popleft()
            if self._starte(naechste):
                gestartet += 1
        return gestartet

    def _starte(self, task: Task) -> bool:
        with self._lock:
            if self._ist_komplex(task):
                if self._komplex_aktiv >= self._settings.max_parallel_complex:
                    return False
                self._komplex_aktiv += 1
            else:
                if self._einfach_aktiv >= self._settings.max_parallel_simple:
                    return False
                self._einfach_aktiv += 1
        try:
            self._tasks.start(task.id, actor=self._settings.agent_name)
        except Exception as exc:  # noqa: BLE001 – z. B. inzwischen abgebrochen
            self._gib_platz_frei(task)
            self.errors.append(exc)
            return False

        thread = threading.Thread(
            target=self._arbeite,
            args=(task,),
            name=f"aurora-task-{task.id[:8]}",
            daemon=True,
        )
        with self._lock:
            self._threads[task.id] = thread
        thread.start()
        return True

    # -- Arbeit --------------------------------------------------------
    def _arbeite(self, task: Task) -> None:
        try:
            ergebnis = self._runner.run(task)
            if self._stop.is_set():
                return
            self._verbuche(task, ergebnis)
        except Exception as exc:  # noqa: BLE001 – Agent oder Übergang gescheitert
            self.errors.append(exc)
            _log.warning("Aufgabe %s gescheitert: %s", task.id, type(exc).__name__)
            if not self._stop.is_set():
                try:
                    self._tasks.fail(
                        task.id,
                        reason=f"Agentenfehler: {type(exc).__name__}",
                        actor=self._settings.agent_name,
                    )
                except Exception as inner:  # noqa: BLE001
                    self.errors.append(inner)
        finally:
            self._beende(task)

    def _verbuche(self, task: Task, ergebnis: AgentOutcome) -> None:
        if ergebnis.tokens and self._recovery is not None:
            self._recovery.record_tokens(task.id, ergebnis.tokens)
        if ergebnis.cost_eur:
            self._tasks.add_cost(
                task.id, ergebnis.cost_eur, actor=self._settings.agent_name
            )
        if ergebnis.managed:
            # Der Runner (z. B. die E14-Kette) hat den Status selbst gesetzt.
            self._nachher(task, ergebnis)
            return
        if ergebnis.blocked:
            # Kontrollierte Sperre (z. B. Kostengrenze): kein Fehlversuch, kein Retry.
            self._tasks.block(
                task.id,
                reason=ergebnis.detail or "BLOCKED",
                actor=self._settings.agent_name,
            )
            self._nachher(task, ergebnis)
            return
        if self._recovery is not None and self._recovery.enforce(task.id) is not None:
            self._nachher(task, ergebnis)
            return
        if not ergebnis.success:
            self._tasks.fail(
                task.id,
                reason=ergebnis.detail or "Agent meldet Fehler",
                actor=self._settings.agent_name,
            )
            self._nachher(task, ergebnis)
            return
        self._tasks.to_review(task.id, actor=self._settings.agent_name)
        self._tasks.complete(
            task.id, result_ref=ergebnis.result_ref, actor=self._settings.agent_name
        )
        self._nachher(task, ergebnis)

    def _nachher(self, task: Task, ergebnis: AgentOutcome) -> None:
        """Meldet den abgeschlossenen Statuswechsel (Kette prüft die Eltern)."""
        if self._after_task is None:
            return
        try:
            self._after_task(task, ergebnis)
        except Exception as exc:  # noqa: BLE001 – Haken darf die Schleife nicht kippen
            self.errors.append(exc)
            _log.warning("Aufgabe-Haken gescheitert: %s", type(exc).__name__)

    def _beende(self, task: Task) -> None:
        with self._lock:
            self._threads.pop(task.id, None)
        self._gib_platz_frei(task)
        self._wecken()

    def _gib_platz_frei(self, task: Task) -> None:
        with self._lock:
            if self._ist_komplex(task):
                self._komplex_aktiv = max(0, self._komplex_aktiv - 1)
            else:
                self._einfach_aktiv = max(0, self._einfach_aktiv - 1)

    # -- Warten --------------------------------------------------------
    def _wartezeit(self) -> float | None:
        if self._scheduler is not None:
            return self._scheduler.seconds_until_next()
        return self._settings.idle_timeout_s

    def _warten(self, timeout: float | None) -> bool:
        """Wartet auf Ereignis, Timer, Abschluss oder Stop (kein Polling)."""
        if self._wait_fn is not None:
            return self._wait_fn(timeout)
        with self._condition:
            if self._anlass:
                self._anlass -= 1
                return True
            self._condition.wait(timeout)
            if self._anlass:
                self._anlass -= 1
                return True
            return False

    def _wecken(self) -> None:
        with self._condition:
            self._anlass += 1
            self._condition.notify_all()

    def _bus_meldet(self, event: object) -> None:
        self._wecken()


def install_signal_handlers(
    loop: WorkerLoop, signals: tuple[int, ...] = (signal.SIGINT, signal.SIGTERM)
) -> Callable[[int, object], None]:
    """Beendet die Schleife sauber bei SIGINT/SIGTERM (nur im Hauptthread)."""

    def handler(signum: int, frame: object) -> None:
        _log.info("Signal %s: Worker fährt herunter", signum)
        loop.request_stop()

    for nummer in signals:
        try:
            signal.signal(nummer, handler)
        except (ValueError, OSError):  # pragma: no cover – z. B. nicht Hauptthread
            _log.warning("Signal %s konnte nicht gesetzt werden", nummer)
    return handler


def main(
    runner: AgentRunner,
    repository: TaskRepository,
    *,
    bus: EventBus | None = None,
    scheduler: Scheduler | None = None,
    recovery: RecoveryManager | None = None,
    settings: WorkerSettings | None = None,
) -> None:
    """Baut die Schleife, installiert Signalhaken und läuft bis zum Stop."""
    manager = TaskManager(
        repository, on_event=bus.notify if bus is not None else None
    )
    recovery = recovery or RecoveryManager(repository, manager)
    loop = WorkerLoop(
        repository,
        manager,
        runner,
        bus=bus,
        scheduler=scheduler,
        recovery=recovery,
        settings=settings,
    )
    install_signal_handlers(loop)
    loop.run_until_stopped()
