"""Zeitgesteuerte Jobs ohne Leerlauf-Polling (Etappe E6, T1).

Die Zeit ist vollständig injiziert; die Tests schlafen nie.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from core.scheduler import Scheduler


class FakeClock:
    def __init__(self) -> None:
        self._now = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


def test_job_laeuft_erst_wenn_faellig() -> None:
    clock = FakeClock()
    scheduler = Scheduler(clock=clock)
    aufrufe: list[int] = []
    scheduler.every("pruefung", 10, lambda: aufrufe.append(1))

    assert scheduler.run_due() == []
    assert aufrufe == []
    assert scheduler.seconds_until_next() == 10.0

    clock.advance(10)
    assert scheduler.run_due() == ["pruefung"]
    assert aufrufe == [1]
    assert scheduler.run_due() == []
    assert scheduler.seconds_until_next() == 10.0


def test_run_immediately_fuehrt_sofort_aus() -> None:
    scheduler = Scheduler(clock=FakeClock())
    aufrufe: list[int] = []
    scheduler.every("sofort", 30, lambda: aufrufe.append(1), run_immediately=True)

    assert scheduler.seconds_until_next() == 0.0
    assert scheduler.run_due() == ["sofort"]
    assert aufrufe == [1]


def test_verpasste_laeufe_werden_nicht_nachgeholt() -> None:
    clock = FakeClock()
    scheduler = Scheduler(clock=clock)
    aufrufe: list[int] = []
    scheduler.every("job", 10, lambda: aufrufe.append(1))

    clock.advance(95)
    assert scheduler.run_due() == ["job"]
    assert aufrufe == [1]
    assert scheduler.seconds_until_next() == 10.0


def test_fehler_eines_jobs_stoppt_die_anderen_nicht() -> None:
    clock = FakeClock()
    fehler: list[tuple[str, BaseException]] = []
    scheduler = Scheduler(clock=clock, on_error=lambda name, exc: fehler.append((name, exc)))
    aufrufe: list[str] = []

    def kaputt() -> None:
        raise RuntimeError("job kaputt")

    scheduler.every("kaputt", 10, kaputt)
    scheduler.every("ok", 10, lambda: aufrufe.append("ok"))

    clock.advance(10)
    assert scheduler.run_due() == ["kaputt", "ok"]
    assert aufrufe == ["ok"]
    assert [(name, type(exc).__name__) for name, exc in fehler] == [
        ("kaputt", "RuntimeError")
    ]
    assert scheduler.seconds_until_next() == 10.0


def test_ohne_jobs_wartet_man_unbegrenzt() -> None:
    scheduler = Scheduler(clock=FakeClock())

    assert scheduler.seconds_until_next() is None
    assert scheduler.run_due() == []


def test_entfernen_und_validierung() -> None:
    scheduler = Scheduler(clock=FakeClock())
    scheduler.every("job", 5, lambda: None)

    assert scheduler.remove("job") is True
    assert scheduler.remove("job") is False
    with pytest.raises(ValueError):
        scheduler.every("job", 0, lambda: None)
    with pytest.raises(ValueError):
        scheduler.every("anderer", 5, lambda: None)
        scheduler.every("anderer", 5, lambda: None)


def test_naechster_termin_wird_geliefert() -> None:
    clock = FakeClock()
    scheduler = Scheduler(clock=clock)
    scheduler.every("job", 10, lambda: None)

    assert scheduler.next_run_at() == clock() + timedelta(seconds=10)
