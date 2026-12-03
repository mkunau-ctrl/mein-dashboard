"""Tests für die gemeinsame Agentenbasis (Etappe E7, T1).

Alles läuft mit einem Fake-Router: kein Netzwerk, kein echter Modellaufruf.
Geprüft werden Laden von Konfiguration/Prompt/Rechten, der Aufruf über ein
Modellprofil, strukturierte Fehler, Ereignisse, Audit und Eingabegrenzen.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from agents.base import (
    AgentConfig,
    AgentLimits,
    AgentRuleViolation,
    BaseAgent,
    load_agent_config,
)
from core.audit import AuditLogger, InMemoryAuditStore
from core.event_bus import EventBus
from core.model_router import BudgetUnavailableError, ModelResult
from core.repository import InMemoryTaskRepository
from core.task_manager import TaskManager
from core.untrusted import wrap_untrusted

JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[1]
AGENTEN = ("ceo", "orchestrator", "research", "developer", "qa")
VERBOTENE_NAMEN = (
    "openrouter",
    "deepseek",
    "openai",
    "anthropic",
    "claude",
    "gemini",
    "llama",
    "gpt-",
    "base_url",
    "api_key",
)


class FakeRouter:
    """Minimaler Router-Ersatz: merkt sich Aufrufe, liefert eine Antwort."""

    def __init__(self, *, fehler: Exception | None = None) -> None:
        self.calls: list[tuple[str, object]] = []
        self.fehler = fehler

    def complete_class(self, task_class: str, request: object) -> ModelResult:
        return self._aufruf(task_class, request)

    def complete(self, profile_name: str, request: object) -> ModelResult:
        return self._aufruf(profile_name, request)

    def _aufruf(self, name: str, request: object) -> ModelResult:
        self.calls.append((name, request))
        if self.fehler is not None:
            raise self.fehler
        return ModelResult(
            provider="fake",
            model_id="fake-modell",
            content=wrap_untrusted("Antwort", "fake"),
            tokens_in=3,
            tokens_out=2,
            tokens_cache=0,
            cost_cents=0,
            fallback_reason="free_primary",
            attempts=1,
            duration_ms=1,
        )


def _agent(router: FakeRouter, **kwargs: object) -> BaseAgent:
    config = AgentConfig(
        agent="test",
        model_profile="free_general",
        limits=AgentLimits(max_output_tokens=64, max_input_chars=100),
    )
    return BaseAgent(
        name="test",
        system_prompt="Du bist ein Testagent.",
        config=config,
        router=router,  # type: ignore[arg-type]
        clock=lambda: JETZT,
        **kwargs,
    )


def _manager() -> tuple[TaskManager, InMemoryTaskRepository]:
    repository = InMemoryTaskRepository()
    return TaskManager(repository, clock=lambda: JETZT), repository


def test_jeder_agent_hat_prompt_konfiguration_rechte_tools_und_tests() -> None:
    fehlend = []
    for name in AGENTEN:
        basis = ROOT / "agents" / name
        for datei in ("system_prompt.md", "config.yaml", "permissions.yaml", "tools.py"):
            if not (basis / datei).is_file():
                fehlend.append(f"agents/{name}/{datei}")
        if not (basis / "tests").is_dir():
            fehlend.append(f"agents/{name}/tests/")
    assert fehlend == []


def test_agentenkonfiguration_laedt_klasse_und_limits() -> None:
    config = load_agent_config(ROOT / "agents" / "ceo" / "config.yaml")
    assert config.agent == "ceo"
    assert config.task_class == "architektur"
    assert config.model_profile is None
    assert config.limits.max_output_tokens > 0
    assert config.limits.max_calls_per_run == 1


def test_jede_agentenkonfiguration_verweist_auf_existierende_klasse() -> None:
    from gateway.model_catalog import ModelConfig

    katalog = ModelConfig.load(ROOT / "config" / "models.yaml")
    for name in (*AGENTEN, "visual", "memory", "security", "monitor"):
        config = load_agent_config(ROOT / "agents" / name / "config.yaml")
        assert config.task_class is not None, name
        assert config.model_profile is None, name
        assert katalog.aufgabenklasse(config.task_class).name == config.task_class
        if config.complex_task_class is not None:
            assert katalog.aufgabenklasse(config.complex_task_class)


def test_komplexe_aufgabe_waehlt_die_schwere_klasse() -> None:
    config = load_agent_config(ROOT / "agents" / "research" / "config.yaml")
    assert config.task_class == "recherche_einfach"
    assert config.complex_task_class == "recherche_komplex"
    assert config.aktive_klasse == "recherche_einfach"

    from dataclasses import replace

    schwer = replace(config, complex_task=True)
    assert schwer.aktive_klasse == "recherche_komplex"


def test_systemprompts_enthalten_keine_anbieter_oder_modellnamen() -> None:
    for name in AGENTEN:
        text = (ROOT / "agents" / name / "system_prompt.md").read_text(encoding="utf-8").lower()
        treffer = [wort for wort in VERBOTENE_NAMEN if wort in text]
        assert treffer == [], f"{name}: {treffer}"


def test_agent_fuehrt_aufgabe_ueber_modellprofil_aus() -> None:
    router = FakeRouter()
    manager, _ = _manager()
    aufgabe = manager.create_task(creator="user:test", input_text="Prüfe den Auftrag")

    ergebnis = _agent(router).execute(aufgabe)

    assert ergebnis.success is True
    assert len(router.calls) == 1
    profil, request = router.calls[0]
    assert profil == "free_general"
    nachrichten = request.messages  # type: ignore[attr-defined]
    assert nachrichten[0] == {"role": "system", "content": "Du bist ein Testagent."}
    assert nachrichten[-1]["content"].startswith("Prüfe den Auftrag")
    assert request.agent_identity == "agent:test"  # type: ignore[attr-defined]
    assert request.task_id == aufgabe.id  # type: ignore[attr-defined]
    assert ergebnis.summary.startswith("[[UNTRUSTED")
    assert ergebnis.tokens == 5


def test_agent_ruft_router_ueber_aufgabenklasse() -> None:
    router = FakeRouter()
    manager, _ = _manager()
    aufgabe = manager.create_task(creator="user:test", input_text="Hallo")
    config = AgentConfig(agent="test", task_class="recherche_einfach")
    agent = BaseAgent(
        name="test",
        system_prompt="Du bist ein Testagent.",
        config=config,
        router=router,  # type: ignore[arg-type]
    )

    ergebnis = agent.execute(aufgabe)

    assert ergebnis.success is True
    assert router.calls[0][0] == "recherche_einfach"
    assert router.calls[0][1].task_class == "recherche_einfach"  # type: ignore[attr-defined]
    assert ergebnis.data["klasse"] == "recherche_einfach"


def test_agent_schreibt_ereignis_ueber_den_bus() -> None:
    manager, repository = _manager()
    bus = EventBus(repository)
    aufgabe = manager.create_task(creator="user:test", input_text="Hallo")
    agent = _agent(FakeRouter(), bus=bus)

    agent.execute(aufgabe)

    ereignisse = [e for e in repository.list_events(aufgabe.id) if e.event_type == "agent_result"]
    assert len(ereignisse) == 1
    assert ereignisse[0].actor == "agent:test"
    assert "erfolg=True" in (ereignisse[0].detail or "")


def test_agent_schreibt_audit_eintrag() -> None:
    manager, _ = _manager()
    speicher = InMemoryAuditStore()
    aufgabe = manager.create_task(creator="user:test", input_text="Hallo")
    agent = _agent(FakeRouter(), audit=AuditLogger(speicher))

    agent.execute(aufgabe)

    eintraege = speicher.list_events()
    assert len(eintraege) == 1
    assert eintraege[0].actor == "agent:test"
    assert eintraege[0].action == "agent_run"
    assert eintraege[0].target == aufgabe.id


def test_zu_lange_eingabe_wird_abgelehnt_ohne_routeraufruf() -> None:
    router = FakeRouter()
    manager, _ = _manager()
    aufgabe = manager.create_task(creator="user:test", input_text="x" * 101)

    ergebnis = _agent(router).execute(aufgabe)

    assert ergebnis.success is False
    assert ergebnis.error == "AgentRuleViolation"
    assert router.calls == []


def test_routerfehler_wird_strukturiert_gemeldet() -> None:
    router = FakeRouter(fehler=BudgetUnavailableError("Budget erschöpft"))
    manager, repository = _manager()
    aufgabe = manager.create_task(creator="user:test", input_text="Hallo")
    agent = _agent(router, repository=repository)

    ergebnis = agent.execute(aufgabe)

    assert ergebnis.success is False
    assert ergebnis.error == "BudgetUnavailableError"
    assert "Budget" not in repr(ergebnis.data)
    ereignisse = [e for e in repository.list_events(aufgabe.id) if e.event_type == "agent_result"]
    assert ereignisse and "erfolg=False" in (ereignisse[0].detail or "")


def test_agent_ist_als_worker_runner_verwendbar() -> None:
    manager, _ = _manager()
    aufgabe = manager.create_task(creator="user:test", input_text="Hallo")

    outcome = _agent(FakeRouter()).run(aufgabe)

    assert outcome.success is True
    assert outcome.detail


def test_regelverstoss_wird_als_fehlerergebnis_gemeldet() -> None:
    class StrengerAgent(BaseAgent):
        def _pruefe_aufgabe(self, task: object) -> None:
            raise AgentRuleViolation("nicht erlaubt")

    manager, _ = _manager()
    aufgabe = manager.create_task(creator="user:test", input_text="Hallo")
    config = AgentConfig(agent="streng", model_profile="free_general")
    agent = StrengerAgent(
        name="streng",
        system_prompt="Streng.",
        config=config,
        router=FakeRouter(),  # type: ignore[arg-type]
    )

    ergebnis = agent.execute(aufgabe)

    assert ergebnis.success is False
    assert ergebnis.error == "AgentRuleViolation"


def test_prompts_enthalten_keine_modell_ids_oder_urls() -> None:
    # Schutz gegen versehentliche Modell-IDs oder Anbieter-URLs in Promptdateien.
    for name in AGENTEN:
        text = (ROOT / "agents" / name / "system_prompt.md").read_text(encoding="utf-8")
        assert ":free" not in text
        assert "://" not in text


def test_limits_werden_validiert() -> None:
    with pytest.raises(ValueError):
        AgentLimits(max_output_tokens=0)
    with pytest.raises(ValueError):
        AgentLimits(max_input_chars=0)
    with pytest.raises(ValueError):
        AgentLimits(max_calls_per_run=2)
