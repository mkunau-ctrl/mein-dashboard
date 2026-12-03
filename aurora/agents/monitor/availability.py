"""Verfügbarkeit kostenloser Modelle (Etappe E8).

Periodisch, deterministisch und gedrosselt: pro Lauf werden nur wenige
kostenlose Modelle geprüft, zwischen zwei Läufen gilt ein Mindestabstand.
Anbieteraufrufe laufen ausschließlich über die injizierte
Provider-Schnittstelle; Tests nutzen Fakes, nie das Netz.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from gateway.model_catalog import CatalogModel, ModelConfig
from gateway.providers import ChatProvider, ChatRequest


def _jetzt() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class AvailabilityResult:
    """Ergebnis einer Verfügbarkeitsprüfung für ein kostenloses Modell."""

    model_id: str
    provider: str
    available: bool
    detail: str = ""
    checked_at: datetime = _jetzt()


class FreeModelAvailabilityChecker:
    """Prüft kostenlose Modelle in kleinen, gedrosselten Schritten."""

    def __init__(
        self,
        config: ModelConfig,
        *,
        provider_for: Callable[[str], ChatProvider],
        max_models: int = 3,
        min_interval_s: float = 300.0,
        clock: Callable[[], datetime] = _jetzt,
    ) -> None:
        if max_models < 1:
            raise ValueError("max_models muss mindestens 1 sein")
        if min_interval_s < 0:
            raise ValueError("min_interval_s darf nicht negativ sein")
        self._config = config
        self._provider_for = provider_for
        self._max_models = max_models
        self._min_interval_s = min_interval_s
        self._clock = clock
        self._letzte: datetime | None = None
        self._status: dict[str, AvailabilityResult] = {}

    def due(self, now: datetime | None = None) -> bool:
        """``True``, wenn der Mindestabstand seit dem letzten Lauf erreicht ist."""
        if self._letzte is None:
            return True
        zeit = now or self._clock()
        return (zeit - self._letzte).total_seconds() >= self._min_interval_s

    def status(self) -> dict[str, AvailabilityResult]:
        """Zuletzt gemessener Zustand je Modell (leer vor dem ersten Lauf)."""
        return dict(self._status)

    def check(self, now: datetime | None = None) -> tuple[AvailabilityResult, ...]:
        """Prüft höchstens ``max_models`` kostenlose Modelle; sonst leer."""
        if not self.due(now):
            return ()
        zeit = now or self._clock()
        kostenlos = sorted(
            (modell for modell in self._config.models.values() if modell.is_free),
            key=lambda modell: modell.id,
        )[: self._max_models]
        ergebnisse = tuple(self._pruefe(modell, zeit) for modell in kostenlos)
        self._status.update({eintrag.model_id: eintrag for eintrag in ergebnisse})
        self._letzte = zeit
        return ergebnisse

    def _pruefe(self, modell: CatalogModel, zeit: datetime) -> AvailabilityResult:
        try:
            provider = self._provider_for(modell.provider)
            provider.complete(
                ChatRequest(
                    model_id=modell.id,
                    messages=({"role": "user", "content": "Antworte mit OK."},),
                    max_output_tokens=self._config.routing.probe_max_output_tokens,
                )
            )
        except Exception as fehler:  # noqa: BLE001 – jeder Fehler heißt „nicht verfügbar“
            return AvailabilityResult(
                modell.id, modell.provider, False, type(fehler).__name__, zeit
            )
        return AvailabilityResult(modell.id, modell.provider, True, "erreichbar", zeit)
