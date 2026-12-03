"""Backoff, Free-Zähler und Parallelitätsgrenze (Etappe E5, T3).

Alle Grenzen kommen aus ``config/models.yaml`` (``routing``); dieses Modul
enthält keine Zahlenvorgaben. Der Free-Zähler gilt zentral über alle Agenten,
der bezahlte Aufrufpfad ist auf die konfigurierte Zahl paralleler Aufrufe
begrenzt. Backoff ist begrenzt und mit Jitter versehen – kein Endlos-Retry.
"""

from __future__ import annotations

import random
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime

from gateway.providers import (
    ProviderAuthError,
    ProviderClientError,
    ProviderError,
    ProviderNotConfiguredError,
    ProviderProtocolError,
    ProviderRateLimitError,
    ProviderServerError,
    ProviderTimeoutError,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class BackoffPolicy:
    """Begrenzter exponentieller Backoff mit Jitter."""

    def __init__(
        self,
        *,
        basis_s: float,
        maximum_s: float,
        attempts: int,
        jitter: float = 0.0,
        random_func: Callable[[], float] = random.random,
    ) -> None:
        if basis_s < 0 or maximum_s < 0:
            raise ValueError("Backoff-Zeiten dürfen nicht negativ sein")
        if maximum_s < basis_s:
            raise ValueError("maximum_s muss >= basis_s sein")
        if attempts < 1:
            raise ValueError("attempts muss mindestens 1 sein")
        if not 0 <= jitter <= 1:
            raise ValueError("jitter muss zwischen 0 und 1 liegen")
        self._basis_s = float(basis_s)
        self._maximum_s = float(maximum_s)
        self._attempts = int(attempts)
        self._jitter = float(jitter)
        self._random = random_func

    @property
    def attempts(self) -> int:
        return self._attempts

    def delay(self, versuch: int) -> float:
        """Wartezeit vor Wiederholung ``versuch`` (1-basiert), hart begrenzt."""
        if versuch < 1:
            raise ValueError("versuch muss mindestens 1 sein")
        roh = min(self._maximum_s, self._basis_s * (2 ** (versuch - 1)))
        if self._jitter:
            faktor = 1 - self._jitter + 2 * self._jitter * self._random()
            roh = min(self._maximum_s, roh * faktor)
        return max(0.0, roh)


class FreeLimitStatus:
    """Momentaufnahme des Free-Zählers (für Tests und Anzeige)."""

    __slots__ = ("minute_used", "day_used", "minute_limit", "day_limit")

    def __init__(
        self, *, minute_used: int, day_used: int, minute_limit: int, day_limit: int
    ) -> None:
        self.minute_used = minute_used
        self.day_used = day_used
        self.minute_limit = minute_limit
        self.day_limit = day_limit

    @property
    def minute_remaining(self) -> int:
        return max(0, self.minute_limit - self.minute_used)

    @property
    def day_remaining(self) -> int:
        return max(0, self.day_limit - self.day_used)


class FreeCallLimiter:
    """Zentraler Free-Zähler je Minute und Kalendertag (UTC)."""

    def __init__(
        self,
        per_minute: int,
        per_day: int,
        *,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        if per_minute < 0 or per_day < 0:
            raise ValueError("Free-Limits dürfen nicht negativ sein")
        self._per_minute = int(per_minute)
        self._per_day = int(per_day)
        self._clock = clock
        self._lock = threading.Lock()
        self._minute: datetime | None = None
        self._tag: date | None = None
        self._minute_used = 0
        self._day_used = 0

    def _jetzt(self, now: datetime | None) -> datetime:
        zeit = now or self._clock()
        if zeit.tzinfo is None:
            return zeit.replace(tzinfo=UTC)
        return zeit.astimezone(UTC)

    def _rollen(self, zeit: datetime) -> None:
        minute = zeit.replace(second=0, microsecond=0)
        tag = zeit.date()
        if self._minute != minute:
            self._minute = minute
            self._minute_used = 0
        if self._tag != tag:
            self._tag = tag
            self._day_used = 0

    def try_acquire(self, now: datetime | None = None) -> bool:
        """Reserviert einen Free-Aufruf; ``False`` heißt Limit erreicht."""
        with self._lock:
            zeit = self._jetzt(now)
            self._rollen(zeit)
            if self._minute_used >= self._per_minute:
                return False
            if self._day_used >= self._per_day:
                return False
            self._minute_used += 1
            self._day_used += 1
            return True

    def status(self, now: datetime | None = None) -> FreeLimitStatus:
        with self._lock:
            self._rollen(self._jetzt(now))
            return FreeLimitStatus(
                minute_used=self._minute_used,
                day_used=self._day_used,
                minute_limit=self._per_minute,
                day_limit=self._per_day,
            )


class PaidCallGate:
    """Begrenzt gleichzeitige bezahlte Modellaufrufe."""

    def __init__(self, max_parallel: int) -> None:
        if max_parallel < 1:
            raise ValueError("max_parallel muss mindestens 1 sein")
        self._max_parallel = int(max_parallel)
        self._semaphore = threading.BoundedSemaphore(self._max_parallel)

    @property
    def max_parallel(self) -> int:
        return self._max_parallel

    @contextmanager
    def slot(self) -> Iterator[None]:
        self._semaphore.acquire()
        try:
            yield
        finally:
            self._semaphore.release()


def ist_wiederholbar(fehler: BaseException) -> bool:
    """Nur vorübergehende Fehler werden wiederholt; Auth/Protokoll nicht."""
    if isinstance(
        fehler,
        (
            ProviderRateLimitError,
            ProviderServerError,
            ProviderTimeoutError,
        ),
    ):
        return True
    if isinstance(fehler, (ProviderAuthError, ProviderClientError, ProviderProtocolError)):
        return False
    if isinstance(fehler, ProviderNotConfiguredError):
        return False
    # Sonstige Provider-Fehler (z. B. Verbindungsabbruch) sind vorübergehend;
    # Programmierfehler außerhalb der Provider-Klassen werden nicht wiederholt.
    return isinstance(fehler, ProviderError)


def fehlerart(fehler: BaseException) -> str:
    """Kurzer, geheimnisfreier Grund für Logging und Fallback."""
    if isinstance(fehler, ProviderRateLimitError):
        return "rate_limit"
    if isinstance(fehler, ProviderServerError):
        return "server_error"
    if isinstance(fehler, ProviderTimeoutError):
        return "timeout"
    if isinstance(fehler, ProviderAuthError):
        return "auth_error"
    if isinstance(fehler, ProviderProtocolError):
        return "protocol_error"
    return "provider_error"


def redigierte_fehlerklasse(fehler: BaseException) -> str:
    """Klassenname ohne Nachricht – garantiert frei von Geheimnissen."""
    return type(fehler).__name__


__all__: list[str] = [
    "BackoffPolicy",
    "FreeCallLimiter",
    "FreeLimitStatus",
    "PaidCallGate",
    "fehlerart",
    "ist_wiederholbar",
    "redigierte_fehlerklasse",
]
