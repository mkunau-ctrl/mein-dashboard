"""Tests für Backoff, Free-Zähler und bezahlte Parallelität (Etappe E5, T3)."""

from __future__ import annotations

import threading
import time
from datetime import UTC, datetime, timedelta

import pytest

from gateway.fallback import (
    BackoffPolicy,
    FreeCallLimiter,
    PaidCallGate,
    ist_wiederholbar,
)
from gateway.providers import (
    ProviderAuthError,
    ProviderError,
    ProviderProtocolError,
    ProviderRateLimitError,
    ProviderServerError,
    ProviderTimeoutError,
)


def test_backoff_waechst_bis_zur_obergrenze() -> None:
    policy = BackoffPolicy(
        basis_s=0.5, maximum_s=2.0, attempts=6, jitter=0.0, random_func=lambda: 0.5
    )
    delays = [policy.delay(versuch) for versuch in range(1, 7)]
    assert delays[0] == pytest.approx(0.5)
    assert delays[1] == pytest.approx(1.0)
    assert delays[2] == pytest.approx(2.0)
    assert all(delay <= 2.0 for delay in delays)


def test_jitter_bleibt_innerhalb_der_grenzen() -> None:
    policy = BackoffPolicy(
        basis_s=1.0, maximum_s=1.0, attempts=2, jitter=0.5, random_func=lambda: 1.0
    )
    assert policy.delay(1) == pytest.approx(1.0)
    assert policy.delay(2) == pytest.approx(1.0)


def test_ungueltige_backoff_werte_werden_abgelehnt() -> None:
    with pytest.raises(ValueError):
        BackoffPolicy(basis_s=1.0, maximum_s=0.5, attempts=2)
    with pytest.raises(ValueError):
        BackoffPolicy(basis_s=1.0, maximum_s=2.0, attempts=0)
    with pytest.raises(ValueError):
        BackoffPolicy(basis_s=1.0, maximum_s=2.0, attempts=2, jitter=1.5)


def test_free_zaehler_pro_minute_und_tag() -> None:
    start = datetime(2026, 11, 20, 10, 0, tzinfo=UTC)
    jetzt = [start]
    limiter = FreeCallLimiter(2, 3, clock=lambda: jetzt[0])

    assert limiter.try_acquire() is True
    assert limiter.try_acquire() is True
    assert limiter.try_acquire() is False

    jetzt[0] = start + timedelta(minutes=1)
    assert limiter.try_acquire() is True  # neue Minute, Tageszähler bei 3
    assert limiter.try_acquire() is False  # Tageslimit erreicht

    jetzt[0] = start + timedelta(days=1)
    assert limiter.try_acquire() is True


def test_free_zaehler_ist_threadsicher() -> None:
    limiter = FreeCallLimiter(20, 100)
    ergebnisse: list[bool] = []
    sperre = threading.Lock()

    def arbeiter() -> None:
        ergebnis = limiter.try_acquire()
        with sperre:
            ergebnisse.append(ergebnis)

    threads = [threading.Thread(target=arbeiter) for _ in range(40)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sum(ergebnisse) == 20


def test_bezahlte_parallelitaet_ist_begrenzt() -> None:
    gate = PaidCallGate(2)
    aktiv = 0
    maximum = 0
    sperre = threading.Lock()

    def arbeit() -> None:
        nonlocal aktiv, maximum
        with gate.slot():
            with sperre:
                aktiv += 1
                maximum = max(maximum, aktiv)
            time.sleep(0.02)
            with sperre:
                aktiv -= 1

    threads = [threading.Thread(target=arbeit) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert maximum == 2


def test_fehlerklassifikation() -> None:
    assert ist_wiederholbar(ProviderRateLimitError("429"))
    assert ist_wiederholbar(ProviderServerError("503", status_code=503))
    assert ist_wiederholbar(ProviderTimeoutError("timeout"))
    assert ist_wiederholbar(ProviderError("netzwerk"))
    assert not ist_wiederholbar(ProviderAuthError("401"))
    assert not ist_wiederholbar(ProviderProtocolError("json"))
