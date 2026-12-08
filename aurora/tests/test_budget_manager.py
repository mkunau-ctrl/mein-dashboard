"""Vertragstests für BudgetStore + BudgetManager (Etappe E3, T2/T3).

Die Tests laufen gegen jede Store-Implementierung (Fixture ``budget_store``);
die Postgres-Parameter tragen ``db`` und werden ohne ``AURORA_TEST_DB_URL``
übersprungen. Beträge sind EUR als ``Decimal`` (nie ``float``).

Gemeinsame Tests übergeben ``task_id=None``: In Postgres ist ``task_id`` ein
Fremdschlüssel auf ``tasks``; beliebige Testnamen wären dort ungültig. Die
Zuordnung einer echten Aufgaben-ID prüft ein reiner In-Memory-Test.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from core.budget_manager import (
    BudgetBlockedError,
    BudgetKillSwitchError,
    BudgetLevel,
    BudgetManager,
    BudgetThrottledError,
)
from core.budget_repository import (
    BudgetRepository,
    InMemoryBudgetRepository,
    Reservation,
    ReservationState,
)


class FakeClock:
    def __init__(self, now: datetime | None = None) -> None:
        self.now = now or datetime(2026, 1, 15, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


def _manager(store: BudgetRepository, clock: FakeClock | None = None, **kwargs) -> BudgetManager:
    return BudgetManager(store, clock=clock or FakeClock(), **kwargs)


def _ausgeben(manager: BudgetManager, store: BudgetRepository, betrag: str) -> Reservation:
    """Bucht ``betrag`` als ausgegeben (Reservierung + Abrechnung)."""
    reservation = manager.reserve(None, Decimal(betrag), dringend=True)
    return manager.settle(reservation, Decimal(betrag))


def test_implementierungen_erfuellen_das_protokoll(budget_store: BudgetRepository) -> None:
    assert isinstance(budget_store, BudgetRepository)


def test_leeres_budget_haelt_sicherheitsreserve_zurueck(budget_store: BudgetRepository) -> None:
    status = _manager(budget_store).status()
    assert status.month == date(2026, 1, 1)
    assert status.limit_cents == 2500
    assert status.spent_cents == 0
    assert status.reserved_cents == 0
    assert status.safety_reserve_cents == 300
    # 25 EUR Limit minus 3 EUR Sicherheitsreserve
    assert status.available_cents == 2200
    assert status.level is BudgetLevel.OK
    assert status.kill_switch is False


def test_reservieren_und_abrechnen(budget_store: BudgetRepository) -> None:
    manager = _manager(budget_store)
    reservation = manager.reserve(None, Decimal("5.00"))
    assert reservation.state is ReservationState.RESERVED
    assert reservation.amount_cents == 500
    assert reservation.amount_eur == Decimal("5.00")
    assert manager.status().reserved_cents == 500

    abgerechnet = manager.settle(reservation, Decimal("3.20"))
    assert abgerechnet.state is ReservationState.SETTLED
    assert abgerechnet.settled_at is not None
    status = manager.status()
    assert status.reserved_cents == 0
    assert status.spent_cents == 320
    assert status.available_cents == 2500 - 320 - 300


def test_release_gibt_budget_frei(budget_store: BudgetRepository) -> None:
    manager = _manager(budget_store)
    reservation = manager.reserve(None, Decimal("5.00"))
    freigegeben = manager.release(reservation)
    assert freigegeben.state is ReservationState.RELEASED
    status = manager.status()
    assert status.reserved_cents == 0
    assert status.spent_cents == 0
    assert status.available_cents == 2200


def test_reservation_kann_nur_einmal_abgeschlossen_werden(
    budget_store: BudgetRepository,
) -> None:
    manager = _manager(budget_store)
    reservation = manager.reserve(None, Decimal("1.00"))
    manager.settle(reservation, Decimal("1.00"))
    with pytest.raises(ValueError):
        manager.settle(reservation, Decimal("1.00"))
    with pytest.raises(ValueError):
        manager.release(reservation)


def test_unbekannte_reservation_wird_abgelehnt(budget_store: BudgetRepository) -> None:
    manager = _manager(budget_store)
    with pytest.raises(KeyError):
        manager.release(Reservation(
            id="00000000-0000-0000-0000-000000000000",
            month=date(2026, 1, 1),
            task_id=None,
            amount_cents=100,
            created_at=datetime(2026, 1, 15, tzinfo=UTC),
        ))


def test_sicherheitsreserve_wird_nicht_automatisch_verbraucht(
    budget_store: BudgetRepository,
) -> None:
    # Schwellen hoch setzen, damit hier allein die 22-EUR-Grenze wirkt.
    manager = _manager(
        budget_store, warn_eur=Decimal("24"), throttle_eur=Decimal("24"),
        block_eur=Decimal("24"), kill_eur=Decimal("25"),
    )
    _ausgeben(manager, budget_store, "20.00")
    # 20 + 3 > 22: greift in die Sicherheitsreserve, also gesperrt.
    with pytest.raises(BudgetBlockedError):
        manager.reserve(None, Decimal("3.00"))
    # Ausdrücklich dringend darf die Reserve antasten (bis zum harten Limit).
    dringend = manager.reserve(None, Decimal("3.00"), dringend=True)
    assert dringend.amount_cents == 300


def test_kill_switch_sperrt_alles(budget_store: BudgetRepository) -> None:
    manager = _manager(budget_store)
    _ausgeben(manager, budget_store, "20.00")
    rest = manager.reserve(None, Decimal("5.00"), dringend=True)
    manager.settle(rest, Decimal("5.00"))
    status = manager.status()
    assert status.spent_cents == 2500
    assert status.level is BudgetLevel.KILL_SWITCH
    assert status.kill_switch is True
    assert status.available_cents == 0
    with pytest.raises(BudgetKillSwitchError):
        manager.reserve(None, Decimal("0.01"), dringend=True)


def test_schwellen_15_20_22_25(budget_store: BudgetRepository) -> None:
    manager = _manager(budget_store)

    _ausgeben(manager, budget_store, "15.00")
    assert manager.status().level is BudgetLevel.WARNUNG
    # Warnung drosselt noch nicht.
    warn_reservation = manager.reserve(None, Decimal("1.00"))
    manager.release(warn_reservation)

    _ausgeben(manager, budget_store, "5.00")
    assert manager.status().level is BudgetLevel.DROSSELN
    with pytest.raises(BudgetThrottledError):
        manager.reserve(None, Decimal("1.00"))
    gedrosselt = manager.reserve(None, Decimal("1.00"), dringend=True)
    manager.release(gedrosselt)

    _ausgeben(manager, budget_store, "2.00")
    assert manager.status().level is BudgetLevel.GESPERRT
    with pytest.raises(BudgetBlockedError):
        manager.reserve(None, Decimal("1.00"))
    gesperrt = manager.reserve(None, Decimal("1.00"), dringend=True)
    manager.release(gesperrt)

    _ausgeben(manager, budget_store, "3.00")
    assert manager.status().level is BudgetLevel.KILL_SWITCH
    with pytest.raises(BudgetKillSwitchError):
        manager.reserve(None, Decimal("1.00"), dringend=True)


def test_monatswechsel_startet_neues_budget(budget_store: BudgetRepository) -> None:
    clock = FakeClock(datetime(2026, 1, 31, 23, 59, tzinfo=UTC))
    manager = _manager(budget_store, clock=clock)
    _ausgeben(manager, budget_store, "10.00")
    offen = manager.reserve(None, Decimal("2.00"), dringend=True)

    clock.now = datetime(2026, 2, 1, 0, 0, tzinfo=UTC)
    februar = manager.status()
    assert februar.month == date(2026, 2, 1)
    assert februar.spent_cents == 0
    assert februar.reserved_cents == 0
    assert februar.available_cents == 2200

    # Die offene Januar-Reservierung wird weiterhin dem Januar zugeordnet.
    manager.settle(offen, Decimal("2.00"))
    januar = budget_store.get_budget(date(2026, 1, 1))
    assert januar is not None
    assert januar.spent_cents == 1200
    assert januar.reserved_cents == 0
    assert manager.status().spent_cents == 0


def test_parallele_reservierungen_ueberschreiten_die_grenze_nicht(
    budget_store: BudgetRepository,
) -> None:
    # Schwellen hoch, damit hier allein die Kapazitätsgrenze wirkt.
    manager = _manager(
        budget_store, warn_eur=Decimal("24"), throttle_eur=Decimal("24"),
        block_eur=Decimal("24"), kill_eur=Decimal("25"),
    )
    start = threading.Barrier(20)

    def reservieren() -> Reservation | None:
        start.wait()
        try:
            return manager.reserve(None, Decimal("5.00"))
        except BudgetBlockedError:
            return None

    with ThreadPoolExecutor(max_workers=20) as pool:
        ergebnisse = list(pool.map(lambda _: reservieren(), range(20)))

    erfolgreich = [r for r in ergebnisse if r is not None]
    # 4 * 5 EUR = 20 EUR; die fünfte Reservierung überschritte die 22-EUR-Grenze.
    assert len(erfolgreich) == 4
    status = manager.status()
    assert status.reserved_cents == 2000
    assert status.reserved_cents + status.spent_cents <= 2200


def test_task_id_wird_im_speicher_abgelegt() -> None:
    """Nur In-Memory: Postgres verlangt eine existierende Aufgaben-UUID."""
    store = InMemoryBudgetRepository()
    reservation = BudgetManager(store).reserve("task-1", Decimal("1.00"))
    gespeichert = store.get_reservation(reservation.id)
    assert gespeichert is not None
    assert gespeichert.task_id == "task-1"


def test_betraege_als_float_werden_abgelehnt(budget_store: BudgetRepository) -> None:
    manager = _manager(budget_store)
    with pytest.raises(TypeError):
        manager.reserve(None, 1.5)  # type: ignore[arg-type]
    reservation = manager.reserve(None, Decimal("1.00"))
    with pytest.raises(TypeError):
        manager.settle(reservation, 0.5)  # type: ignore[arg-type]


def test_negative_betraege_werden_abgelehnt(budget_store: BudgetRepository) -> None:
    manager = _manager(budget_store)
    with pytest.raises(ValueError):
        manager.reserve(None, Decimal("-1.00"))
    reservation = manager.reserve(None, Decimal("1.00"))
    with pytest.raises(ValueError):
        manager.settle(reservation, Decimal("-0.01"))


def test_status_ist_an_den_aktuellen_monat_der_uhr_gebunden(
    budget_store: BudgetRepository,
) -> None:
    clock = FakeClock(datetime(2026, 3, 1, 0, 0, tzinfo=UTC))
    manager = _manager(budget_store, clock=clock)
    assert manager.status().month == date(2026, 3, 1)
    # 1. März 00:30 in UTC+2 ist noch der 28. Februar in UTC: Monatsgrenze UTC.
    clock.now = datetime(2026, 3, 1, 0, 30, tzinfo=timezone(timedelta(hours=2)))
    assert manager.status().month == date(2026, 2, 1)
