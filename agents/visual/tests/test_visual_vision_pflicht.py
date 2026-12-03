"""Visual QA nutzt nur verifizierte Bildmodelle, sonst „manuell zu prüfen“ (E8)."""

from __future__ import annotations

from pathlib import Path

from agents.testing import FakeRouter, agent_verzeichnis
from agents.visual.agent import VisualQAAgent
from gateway.model_catalog import (
    Aufgabenklasse,
    CatalogModel,
    ModelConfig,
    ModelProfile,
    ProviderConfig,
    RoutingSettings,
)


def _routing() -> RoutingSettings:
    return RoutingSettings(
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
        aufgabenklassen={
            "bildanalyse": Aufgabenklasse(
                name="bildanalyse", erste_wahl="free_vision", fallback="manuell"
            )
        },
    )


def _katalog(*, vision: bool, geprueft: bool) -> ModelConfig:
    modell = CatalogModel(
        id="test-bildmodell",
        provider="testanbieter",
        is_free=True,
        context_window=8192,
        max_output_tokens=1024,
        supports_vision=vision,
        geprueft_am="2026-11-20" if geprueft else None,
        minimaltest_ok=geprueft,
        platzhalter=not geprueft,
    )
    return ModelConfig(
        providers={
            "testanbieter": ProviderConfig(
                name="testanbieter",
                base_url="https://beispiel.invalid/v1",
                api_key_setting="test_key",
            )
        },
        models={"test-bildmodell": modell},
        profiles={
            "free_vision": ModelProfile(name="free_vision", model_ids=("test-bildmodell",))
        },
        routing=_routing(),
    )


def _agent(tmp_path: Path, *, vision: bool, geprueft: bool) -> tuple[VisualQAAgent, FakeRouter]:
    router = FakeRouter()
    agent = VisualQAAgent.from_directory(
        agent_verzeichnis("visual"),
        router=router,
        permissions_base_dir=tmp_path,
        catalog=_katalog(vision=vision, geprueft=geprueft),
    )
    return agent, router


def _aufgabe():
    from agents.testing import manager_und_repo

    manager, _ = manager_und_repo()
    return manager.create_task(creator="user:test", input_text="Prüfe den Screenshot")


def test_ohne_verifiziertes_bildmodell_wird_manuell_geprueft(tmp_path: Path) -> None:
    agent, router = _agent(tmp_path, vision=True, geprueft=False)

    ergebnis = agent.execute(_aufgabe())

    assert ergebnis.success is False
    assert ergebnis.error == "ManuellZuPruefen"
    assert ergebnis.data["status"] == "manuell_zu_pruefen"
    assert "manuell zu prüfen" in ergebnis.summary
    assert router.calls == []


def test_bildfaehigkeit_ohne_minimaltest_zaehlt_nicht(tmp_path: Path) -> None:
    agent, router = _agent(tmp_path, vision=True, geprueft=False)
    agent.execute(_aufgabe())
    assert router.calls == []


def test_nicht_bildfaehiges_modell_zaehlt_nicht(tmp_path: Path) -> None:
    agent, router = _agent(tmp_path, vision=False, geprueft=True)
    agent.execute(_aufgabe())
    assert router.calls == []


def test_verifiziertes_bildmodell_wird_mit_vision_aufgerufen(tmp_path: Path) -> None:
    agent, router = _agent(tmp_path, vision=True, geprueft=True)

    ergebnis = agent.execute(_aufgabe())

    assert ergebnis.success is True
    assert len(router.calls) == 1
    klasse, request = router.calls[0]
    assert klasse == "bildanalyse"
    assert "vision" in request.capabilities


def test_prompt_nennt_keine_anbieter_oder_modellnamen() -> None:
    text = (agent_verzeichnis("visual") / "system_prompt.md").read_text(encoding="utf-8").lower()
    for name in ("openrouter", "deepseek", "gemini", "gpt", "claude", "llama", "gemma"):
        assert name not in text
