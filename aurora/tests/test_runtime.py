"""Laufzeit-Verdrahtung des Agentenmodus (Etappe E13, T2).

Gebaut wird der echte Router mit echten Agentenverzeichnissen, aber einem
Fake-Transport: kein Netzwerk, keine echten Schlüssel.
"""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from core.budget_repository import InMemoryBudgetRepository
from core.repository import InMemoryTaskRepository
from core.runtime import (
    AGENT_CLASSES,
    RuntimeConfigError,
    build_agent_runtime,
    task_max_cost_eur,
)
from core.task_manager import TaskManager
from gateway.model_catalog import ModelConfig
from gateway.pricing import Pricing

JETZT = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)
KLASSEN = (
    "architektur",
    "bildanalyse",
    "code_komplex",
    "code_klein",
    "klassifizierung",
    "memory",
    "qa_review",
    "recherche_einfach",
    "recherche_komplex",
)


def _routing() -> dict:
    return {
        "max_parallel_paid": 1,
        "free_limit_pro_minute": 100,
        "free_limit_pro_tag": 1000,
        "max_input_chars_per_task": 40000,
        "max_input_tokens_per_task": 10000,
        "zeichen_pro_token": 4,
        "max_output_tokens_per_task": 4096,
        "probe_max_output_tokens": 8,
        "backoff": {"basis_s": 0.0, "maximum_s": 0.0, "versuche": 1, "jitter": 0.0},
        "bezahlter_fallback": {"frei": "bezahlt"},
        "aufgabenklassen": {
            "architektur": {"erste_wahl": "bezahlt", "fallback": "frei"},
            "bildanalyse": {
                "erste_wahl": "frei",
                "fallback": "bezahlt",
                "braucht": ["vision"],
            },
            "code_komplex": {"erste_wahl": "bezahlt", "fallback": "frei"},
            "code_klein": {
                "erste_wahl": "frei",
                "fallback": "bezahlt",
                "braucht": ["tools"],
            },
            "klassifizierung": {"erste_wahl": "frei", "fallback": "bezahlt"},
            "memory": {"erste_wahl": "frei", "fallback": "bezahlt"},
            "qa_review": {"erste_wahl": "frei", "fallback": "bezahlt"},
            "recherche_einfach": {"erste_wahl": "frei", "fallback": "bezahlt"},
            "recherche_komplex": {"erste_wahl": "bezahlt", "fallback": "frei"},
        },
    }


def _config() -> ModelConfig:
    return ModelConfig.from_mapping(
        {
            "providers": {
                "openrouter": {
                    "base_url": "https://openrouter.invalid/api/v1",
                    "api_key_setting": "openrouter_api_key",
                    "timeout_s": 5,
                }
            },
            "model_catalog": {
                "frei-modell": {
                    "provider": "openrouter",
                    "is_free": True,
                    "context_window": 8192,
                    "max_output_tokens": 4096,
                    "supports_tools": True,
                    "supports_json": True,
                    "supports_vision": True,
                    "supports_streaming": True,
                    "geprueft_am": "2026-11-21",
                    "minimaltest_ok": True,
                    "platzhalter": False,
                },
                "bezahlt-modell": {
                    "provider": "openrouter",
                    "is_free": False,
                    "context_window": 16384,
                    "max_output_tokens": 4096,
                    "supports_tools": True,
                    "supports_json": True,
                    "supports_vision": True,
                    "supports_streaming": True,
                    "geprueft_am": "2026-11-21",
                    "minimaltest_ok": True,
                    "platzhalter": False,
                },
            },
            "profiles": {
                "frei": {"modelle": ["frei-modell"]},
                "bezahlt": {"modelle": ["bezahlt-modell"]},
            },
            "routing": _routing(),
        }
    )


def _pricing() -> Pricing:
    return Pricing.from_mapping(
        {
            "usd_eur": "1.0",
            "modelle": {
                "frei-modell": {
                    "eingabe_usd_pro_1m": "0",
                    "ausgabe_usd_pro_1m": "0",
                    "cache_lesen_usd_pro_1m": "0",
                },
                "bezahlt-modell": {
                    "eingabe_usd_pro_1m": "1.0",
                    "ausgabe_usd_pro_1m": "1.0",
                    "cache_lesen_usd_pro_1m": "1.0",
                },
            },
            "unbekanntes_modell": {
                "aktion": "sperre",
                "eingabe_usd_pro_1m": "0",
                "ausgabe_usd_pro_1m": "0",
                "cache_lesen_usd_pro_1m": "0",
            },
        }
    )


def _settings(*, schluessel: str = "sk-test-nur-erfunden-1234") -> SimpleNamespace:
    return SimpleNamespace(
        openrouter_api_key=SecretStr(schluessel),
        deepseek_api_key=SecretStr(""),
        aurora_budget_eur=25.0,
    )


class FakeTransport(httpx.BaseTransport):
    """Antwortet wie ein OpenAI-kompatibler Anbieter und zählt Aufrufe."""

    def __init__(self, inhalt: str = "Antwort aus dem Fake") -> None:
        self.inhalt = inhalt
        self.requests: list[httpx.Request] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": self.inhalt}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )


def _umgebung(transport: FakeTransport | None = None):
    repository = InMemoryTaskRepository()
    manager = TaskManager(repository, clock=lambda: JETZT)
    store = InMemoryBudgetRepository()
    runtime = build_agent_runtime(
        _settings(),
        {},
        transport=transport or FakeTransport(),
        model_config=_config(),
        pricing=_pricing(),
        budget_store=store,
        repository=repository,
        task_manager=manager,
        clock=lambda: JETZT,
    )
    return runtime, repository, manager, store


def test_alle_neun_agenten_werden_geladen() -> None:
    runtime, _, _, _ = _umgebung()

    assert set(runtime.agents) == set(AGENT_CLASSES)
    assert len(runtime.agents) == 9
    assert set(runtime.dispatcher.agents) == set(AGENT_CLASSES)


def test_aufgabe_laeuft_ueber_router_mit_fake_transport() -> None:
    transport = FakeTransport("Ergebnis vom Modell")
    runtime, repository, manager, store = _umgebung(transport)
    aufgabe = manager.create_task(
        creator="user:test", input_text="Fasse zusammen", assignee="ceo"
    )

    ergebnis = runtime.dispatcher.run(aufgabe)

    assert ergebnis.success is True
    assert ergebnis.tokens == 15
    assert "provider:openrouter" in ergebnis.detail
    assert len(transport.requests) == 1
    aufrufe = store.list_model_calls(aufgabe.id)
    assert len(aufrufe) == 1
    assert aufrufe[0].task_class == "architektur"


def test_fehlender_schluessel_meldet_feldnamen_ohne_werte() -> None:
    repository = InMemoryTaskRepository()
    with pytest.raises(RuntimeConfigError) as fehler:
        build_agent_runtime(
            _settings(schluessel=""),
            {},
            transport=FakeTransport(),
            model_config=_config(),
            pricing=_pricing(),
            budget_store=InMemoryBudgetRepository(),
            repository=repository,
            task_manager=TaskManager(repository),
        )

    text = str(fehler.value)
    assert "openrouter_api_key" in text
    assert "sk-test" not in text


def test_ohne_repository_startet_der_modus_nicht() -> None:
    with pytest.raises(ValueError, match="repository"):
        build_agent_runtime(
            _settings(),
            {},
            transport=FakeTransport(),
            model_config=_config(),
            pricing=_pricing(),
            budget_store=InMemoryBudgetRepository(),
        )


def test_kostengrenze_wird_aus_der_umgebung_gelesen() -> None:
    assert task_max_cost_eur({}) == 0.5
    assert task_max_cost_eur({"AURORA_TASK_MAX_COST_EUR": "1.25"}) == 1.25
    with pytest.raises(ValueError):
        task_max_cost_eur({"AURORA_TASK_MAX_COST_EUR": "viel"})
    with pytest.raises(ValueError):
        task_max_cost_eur({"AURORA_TASK_MAX_COST_EUR": "-1"})


def test_monitor_aufgabe_ohne_modellaufruf() -> None:
    transport = FakeTransport()
    runtime, repository, manager, store = _umgebung(transport)
    aufgabe = manager.create_task(
        creator="user:test", input_text="Status?", assignee="monitor"
    )

    ergebnis = runtime.dispatcher.run(aufgabe)

    assert ergebnis.success is True
    assert transport.requests == []
    assert store.list_model_calls(aufgabe.id) == []


