"""Verfügbarkeit kostenloser Modelle: deterministisch, gedrosselt, mit Fake (E8)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from agents.monitor.availability import FreeModelAvailabilityChecker
from gateway.model_catalog import (
    CatalogModel,
    ModelConfig,
    ModelProfile,
    ProviderConfig,
    RoutingSettings,
)
from gateway.providers import ChatRequest, ChatResponse, ProviderRateLimitError

JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


def _modell(modell_id: str, *, frei: bool) -> CatalogModel:
    return CatalogModel(
        id=modell_id,
        provider="testanbieter",
        is_free=frei,
        context_window=8192,
        max_output_tokens=1024,
    )


def _katalog() -> ModelConfig:
    return ModelConfig(
        providers={
            "testanbieter": ProviderConfig(
                name="testanbieter",
                base_url="https://beispiel.invalid/v1",
                api_key_setting="test_key",
            )
        },
        models={
            "frei-b": _modell("frei-b", frei=True),
            "frei-a": _modell("frei-a", frei=True),
            "frei-c": _modell("frei-c", frei=True),
            "bezahlt": _modell("bezahlt", frei=False),
        },
        profiles={
            "free_general": ModelProfile(
                name="free_general", model_ids=("frei-a", "frei-b", "frei-c", "bezahlt")
            )
        },
        routing=RoutingSettings(
            max_parallel_paid=2,
            free_limit_per_minute=20,
            free_limit_per_day=1000,
            max_input_chars_per_task=20000,
            max_input_tokens_per_task=8000,
            chars_per_token=3,
            max_output_tokens_per_task=2048,
            probe_max_output_tokens=8,
            backoff_basis_s=1.0,
            backoff_max_s=10.0,
            backoff_attempts=3,
            backoff_jitter=0.1,
        ),
    )


class FakeProvider:
    def __init__(self, *, fehler: set[str] | None = None) -> None:
        self.name = "testanbieter"
        self.fehler = fehler or set()
        self.aufrufe: list[ChatRequest] = []

    def complete(self, request: ChatRequest) -> ChatResponse:
        self.aufrufe.append(request)
        if request.model_id in self.fehler:
            raise ProviderRateLimitError("Limit", retry_after_s=1.0)
        return ChatResponse(
            provider=self.name,
            model_id=request.model_id,
            content="OK",
            tokens_in=1,
            tokens_out=1,
        )


def _checker(provider: FakeProvider, **kwargs: object) -> FreeModelAvailabilityChecker:
    return FreeModelAvailabilityChecker(
        _katalog(),
        provider_for=lambda name: provider,
        clock=lambda: JETZT,
        **kwargs,
    )


def test_nur_kostenlose_modelle_und_nur_wenige_aufrufe() -> None:
    provider = FakeProvider()
    checker = _checker(provider, max_models=2)

    ergebnisse = checker.check()

    assert [aufruf.model_id for aufruf in provider.aufrufe] == ["frei-a", "frei-b"]
    assert [eintrag.model_id for eintrag in ergebnisse] == ["frei-a", "frei-b"]
    assert all(eintrag.available for eintrag in ergebnisse)
    assert all(aufruf.max_output_tokens == 8 for aufruf in provider.aufrufe)
    assert "bezahlt" not in [aufruf.model_id for aufruf in provider.aufrufe]


def test_fehler_markiert_modell_als_nicht_verfuegbar() -> None:
    provider = FakeProvider(fehler={"frei-a"})
    checker = _checker(provider, max_models=3)

    ergebnisse = {eintrag.model_id: eintrag for eintrag in checker.check()}

    assert ergebnisse["frei-a"].available is False
    assert "ProviderRateLimitError" in ergebnisse["frei-a"].detail
    assert ergebnisse["frei-b"].available is True
    assert checker.status()["frei-a"].available is False


def test_intervall_drosselt_weitere_aufrufe() -> None:
    provider = FakeProvider()
    zeiten = [JETZT]

    def jetzt() -> datetime:
        return zeiten[0]

    checker = FreeModelAvailabilityChecker(
        _katalog(),
        provider_for=lambda name: provider,
        clock=jetzt,
        max_models=1,
        min_interval_s=300,
    )

    assert checker.check()
    assert len(provider.aufrufe) == 1
    assert checker.check() == ()
    assert len(provider.aufrufe) == 1

    zeiten[0] = JETZT + timedelta(seconds=301)
    assert checker.check()
    assert len(provider.aufrufe) == 2


def test_unbekannter_anbieter_wird_nicht_abgestuerzt() -> None:
    def fehlend(name: str):
        raise KeyError(name)

    checker = FreeModelAvailabilityChecker(
        _katalog(), provider_for=fehlend, clock=lambda: JETZT, max_models=1
    )

    ergebnis = checker.check()[0]

    assert ergebnis.available is False
    assert "KeyError" in ergebnis.detail
