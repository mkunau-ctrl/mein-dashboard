"""Zeitgesteuerte Jobs ohne Leerlauf-Polling (Etappe E6, T1).

Der Scheduler schläft selbst nie. Er sagt der Worker-Schleife nur, wie lange
bis zum nächsten Termin gewartet werden darf (``seconds_until_next``); die
Schleife wartet dann auf Ereignis oder Timer. Die Uhr ist injizierbar, damit
Tests mit simulierter Zeit laufen und nicht wirklich warten.

Verpasste Läufe werden nicht nachgeholt: Nach einem Lauf wird der nächste
Termin vom aktuellen Zeitpunkt aus geplant (kein Burst nach Standby).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from core.repository import utc_now

JobFunc = Callable[[], None]
ErrorFunc = Callable[[str, BaseException], None]


@dataclass(frozen=True, slots=True)
class Job:
    """Ein wiederkehrender Job."""

    name: str
    interval_s: float
    func: JobFunc
    run_immediately: bool = False


class Scheduler:
    """Verwaltet wiederkehrende Jobs und ihre nächsten Termine."""

    def __init__(
        self,
        clock: Callable[[], datetime] = utc_now,
        *,
        on_error: ErrorFunc | None = None,
    ) -> None:
        self._clock = clock
        self._on_error = on_error
        self._jobs: dict[str, Job] = {}
        self._next: dict[str, datetime] = {}
        #: Fehler der letzten Läufe als ``(job_name, fehler)``.
        self.errors: list[tuple[str, BaseException]] = []

    # -- Verwaltung ----------------------------------------------------
    def every(
        self,
        name: str,
        interval_s: float,
        func: JobFunc,
        *,
        run_immediately: bool = False,
    ) -> Job:
        """Registriert einen Job im festen Abstand ``interval_s``."""
        if not name:
            raise ValueError("Job-Name darf nicht leer sein")
        if interval_s <= 0:
            raise ValueError("Intervall muss positiv sein")
        if name in self._jobs:
            raise ValueError(f"Job {name!r} existiert bereits")
        job = Job(name, interval_s, func, run_immediately)
        self._jobs[name] = job
        jetzt = self._clock()
        self._next[name] = (
            jetzt if run_immediately else jetzt + timedelta(seconds=interval_s)
        )
        return job

    def remove(self, name: str) -> bool:
        """Entfernt einen Job; ``False``, wenn er nicht existierte."""
        self._next.pop(name, None)
        return self._jobs.pop(name, None) is not None

    def next_run_at(self) -> datetime | None:
        """Frühester anstehender Termin oder ``None`` ohne Jobs."""
        return min(self._next.values()) if self._next else None

    def seconds_until_next(self, now: datetime | None = None) -> float | None:
        """Sekunden bis zum nächsten Termin (0.0 = sofort, ``None`` = nie)."""
        naechster = self.next_run_at()
        if naechster is None:
            return None
        jetzt = now if now is not None else self._clock()
        return max(0.0, (naechster - jetzt).total_seconds())

    # -- Ausführen -----------------------------------------------------
    def run_due(self, now: datetime | None = None) -> list[str]:
        """Führt alle fälligen Jobs aus und liefert ihre Namen in Reihenfolge."""
        jetzt = now if now is not None else self._clock()
        faellig = [
            job for name, job in self._jobs.items() if self._next[name] <= jetzt
        ]
        ausgefuehrt: list[str] = []
        for job in faellig:
            self._next[job.name] = jetzt + timedelta(seconds=job.interval_s)
            ausgefuehrt.append(job.name)
            try:
                job.func()
            except Exception as exc:  # noqa: BLE001 – ein Job darf den Dienst nicht kippen
                self.errors.append((job.name, exc))
                if self._on_error is not None:
                    self._on_error(job.name, exc)
        return ausgefuehrt
