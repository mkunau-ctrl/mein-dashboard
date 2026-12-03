"""Echte Laufzeit-Verdrahtung für den Agentenmodus (Etappe E13, T2).

``build_agent_runtime`` baut aus ``Settings``, ``config/models.yaml`` und den
Verzeichnissen ``agents/<name>/`` den echten Router, die neun Agenten und den
Dispatcher. Alle Bausteine sind injizierbar; Tests verwenden In-Memory-Speicher
und einen Fake-Transport und lösen nie einen Netzwerkaufruf aus.

Fehlt jeder Anbieterschlüssel, startet der Agentenmodus nicht: die Ausnahme
nennt nur die **Feldnamen** aus der Konfiguration, niemals Schlüsselwerte.
"""

from __future__ import annotations

import logging
import math
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any

import httpx

from agents.ceo.agent import CEOAgent
from agents.developer.agent import DeveloperAgent
from agents.memory.agent import MemoryAgent
from agents.monitor.agent import MonitorAgent
from agents.orchestrator.agent import OrchestratorAgent
from agents.qa.agent import QAAgent
from agents.research.agent import ResearchAgent
from agents.security.agent import SecurityAgent
from agents.visual.agent import VisualQAAgent
from core.budget_manager import BudgetManager
from core.budget_repository import BudgetRepository
from core.chain import PlanChain
from core.dispatcher import (
    DEFAULT_TASK_MAX_COST_EUR,
    MODEL_FREE_AGENTS,
    AgentDispatcher,
    normalize_assignee,
)
from core.event_bus import EventBus
from core.model_router import ModelRouter
from core.orchestrator import Orchestrator
from core.permission_manager import PermissionManager
from core.plan_expander import (
    PlanExpander,
    max_open_tasks,
    plan_max_cost_eur,
    plan_max_steps,
)
from core.repository import Task, TaskRepository, utc_now
from core.task_manager import TaskManager
from gateway.model_catalog import ModelConfig, load_model_config
from gateway.pricing import Pricing
from gateway.providers import (
    ChatProvider,
    ProviderNotConfiguredError,
    build_provider,
)

_log = logging.getLogger("aurora.runtime")

AGENT_CLASSES: Mapping[str, type] = MappingProxyType(
    {
        "ceo": CEOAgent,
        "developer": DeveloperAgent,
        "memory": MemoryAgent,
        "monitor": MonitorAgent,
        "orchestrator": OrchestratorAgent,
        "qa": QAAgent,
        "research": ResearchAgent,
        "security": SecurityAgent,
        "visual": VisualQAAgent,
    }
)

TASK_MAX_COST_ENV = "AURORA_TASK_MAX_COST_EUR"
_SCHAETZ_ZUSCHLAG = 4000  # Zeichen für Systemprompt und Rahmen


class RuntimeConfigError(RuntimeError):
    """Der Agentenmodus kann mit dieser Konfiguration nicht starten."""


@dataclass(frozen=True, slots=True)
class AgentRuntime:
    """Gebaute Laufzeit: Router, Agenten und Dispatcher."""

    router: ModelRouter
    agents: Mapping[str, Any]
    dispatcher: AgentDispatcher
    task_max_cost_eur: float
    chain: PlanChain | None = None


def task_max_cost_eur(env: Mapping[str, str] | None = None) -> float:
    """Harte Kostenobergrenze je Aufgabe aus der Umgebung (Standard 0.50)."""
    quelle = env if env is not None else os.environ
    roh = quelle.get(TASK_MAX_COST_ENV, str(DEFAULT_TASK_MAX_COST_EUR))
    try:
        wert = float(roh)
    except (TypeError, ValueError) as fehler:
        raise ValueError(f"{TASK_MAX_COST_ENV} muss eine Zahl sein") from fehler
    if not math.isfinite(wert) or wert < 0:
        raise ValueError(f"{TASK_MAX_COST_ENV} muss eine nichtnegative Zahl sein")
    return wert


def _providers_bauen(
    config: ModelConfig,
    settings: Any,
    transport: httpx.BaseTransport | None,
) -> dict[str, ChatProvider]:
    """Baut alle Anbieter, deren Schlüssel gesetzt ist (ohne Werte zu nennen)."""
    providers: dict[str, ChatProvider] = {}
    for provider_config in config.providers.values():
        try:
            providers[provider_config.name] = build_provider(
                provider_config, settings, transport
            )
        except ProviderNotConfiguredError as fehler:
            # Die Meldung nennt nur den Feldnamen, nie den Schlüssel.
            _log.info("Anbieter %s nicht gebaut: %s", provider_config.name, fehler)
    if not providers:
        felder = ", ".join(
            sorted({p.api_key_setting for p in config.providers.values()})
        )
        raise RuntimeConfigError(
            "Kein Modellschluessel gesetzt; der Agentenmodus startet nicht. "
            f"Fehlende Felder: {felder}"
        )
    return providers


def _kosten_schaetzer(
    config: ModelConfig,
    pricing: Pricing,
    agents: Mapping[str, Any],
) -> Callable[[Task], float | None]:
    """Schätzt die Obergrenze eines Agentenlaufs in EUR (konservativ)."""

    def schaetzen(task: Task) -> float | None:
        name = normalize_assignee(task.assignee)
        agent = agents.get(name) if name is not None else None
        if agent is None or name in MODEL_FREE_AGENTS:
            return 0.0
        agent_config = getattr(agent, "config", None)
        if agent_config is None:
            return None

        klasse = getattr(task, "task_class", None) or agent_config.aktive_klasse
        if klasse is not None:
            profil = config.aufgabenklasse(klasse).erste_wahl
        else:
            profil = agent_config.model_profile
        if profil is None:
            return None

        kandidaten = config.candidates(profil, requires=agent_config.capabilities)
        if not kandidaten:
            return None
        zeichen = len(task.input_text) + len(task.success_criteria) + _SCHAETZ_ZUSCHLAG
        tokens_in = (zeichen + config.routing.chars_per_token - 1) // (
            config.routing.chars_per_token
        )
        tokens_out = agent_config.limits.max_output_tokens
        kosten = [
            pricing.cost_cents(modell.id, tokens_in=tokens_in, tokens_out=tokens_out)
            for modell in kandidaten
        ]
        return min(kosten) / 100

    return schaetzen


def _plan_kosten_schaetzer(
    config: ModelConfig,
    pricing: Pricing,
    agents: Mapping[str, Any],
) -> Callable[[str, str], float | None]:
    """Schätzt einen geplanten Schritt anhand Agent und Auftragstext."""

    def schaetzen(agent_name: str, auftrag: str) -> float | None:
        agent = agents.get(normalize_assignee(agent_name) or agent_name)
        if agent is None:
            return None
        if (normalize_assignee(agent_name) or agent_name) in MODEL_FREE_AGENTS:
            return 0.0
        agent_config = getattr(agent, "config", None)
        if agent_config is None:
            return None
        klasse = agent_config.aktive_klasse
        if klasse is None:
            return None
        profil = config.aufgabenklasse(klasse).erste_wahl
        kandidaten = config.candidates(profil, requires=agent_config.capabilities)
        if not kandidaten:
            return None
        zeichen = len(auftrag) + _SCHAETZ_ZUSCHLAG
        tokens_in = (zeichen + config.routing.chars_per_token - 1) // (
            config.routing.chars_per_token
        )
        tokens_out = agent_config.limits.max_output_tokens
        kosten = [
            pricing.cost_cents(modell.id, tokens_in=tokens_in, tokens_out=tokens_out)
            for modell in kandidaten
        ]
        return min(kosten) / 100

    return schaetzen


def _agenten_bauen(
    *,
    router: ModelRouter,
    repository: TaskRepository,
    task_manager: TaskManager,
    budget_manager: BudgetManager,
    agents_root: Path,
    project_root: Path,
    clock: Callable[[], datetime],
    wissen: Any = None,
) -> dict[str, Any]:
    """Lädt alle neun Agenten aus ``agents/<name>/``."""
    gemeinsam = {
        "router": router,
        "repository": repository,
        "permissions_base_dir": project_root,
        "clock": clock,
    }
    if wissen is not None:
        gemeinsam["wissen"] = wissen  # Profil, Wissen und Freigaben aus dem Dashboard
    agenten: dict[str, Any] = {}
    for name, klasse in AGENT_CLASSES.items():
        verzeichnis = agents_root / name
        if not (verzeichnis / "config.yaml").is_file():
            raise RuntimeConfigError(f"Agentenverzeichnis fehlt: {verzeichnis}")
        if name == "monitor":
            agent = MonitorAgent.from_directory(
                verzeichnis,
                permissions_base_dir=project_root,
                budget=budget_manager,
                project_root=project_root,
            )
        elif name == "orchestrator":
            agent = OrchestratorAgent.from_directory(
                verzeichnis,
                orchestrator=Orchestrator(repository, task_manager),
                **gemeinsam,
            )
        elif name == "memory":
            agent = klasse.from_directory(
                verzeichnis, project_root=project_root, **gemeinsam
            )
        elif name == "qa":
            agent = klasse.from_directory(
                verzeichnis, project_root=project_root, **gemeinsam
            )
        else:
            agent = klasse.from_directory(verzeichnis, **gemeinsam)
        agenten[name] = agent
    return agenten


def _wissen_aus_env(env: Mapping[str, str] | None) -> Any:
    """Wissensquelle nur mit Dashboard-URL **und** Nutzer-ID (wie der Sync-Dienst)."""
    quelle = env if env is not None else os.environ
    url = quelle.get("AURORA_DASHBOARD_DATABASE_URL", "").strip()
    nutzer = quelle.get("AURORA_DASHBOARD_USER_ID", "").strip()
    if not url or not nutzer or quelle.get("AURORA_WISSEN", "an").lower() in ("aus", "0", "nein"):
        return None
    from core.wissen import PostgresWissenStore, WissensQuelle

    return WissensQuelle(PostgresWissenStore(url), nutzer)


def build_agent_runtime(
    settings: Any,
    env: Mapping[str, str] | None = None,
    *,
    transport: httpx.BaseTransport | None = None,
    model_config: ModelConfig | None = None,
    pricing: Pricing | None = None,
    budget_store: BudgetRepository | None = None,
    budget_manager: BudgetManager | None = None,
    repository: TaskRepository | None = None,
    task_manager: TaskManager | None = None,
    permission_manager: PermissionManager | None = None,
    bus: EventBus | None = None,
    agents_root: str | Path = "agents",
    project_root: str | Path | None = None,
    clock: Callable[[], datetime] = utc_now,
) -> AgentRuntime:
    """Baut Router, Agenten und Dispatcher aus der echten Konfiguration."""
    if repository is None:
        raise ValueError("repository fehlt; ohne Aufgabenspeicher kein Agentenmodus")
    config = model_config or load_model_config()
    preise = pricing or Pricing.load()
    manager = task_manager or TaskManager(
        repository, clock=clock, on_event=bus.notify if bus is not None else None
    )

    speicher = budget_store
    if speicher is None:
        dsn = getattr(settings, "database_url", None)
        dsn_wert = dsn.get_secret_value() if hasattr(dsn, "get_secret_value") else ""
        if not dsn_wert:
            raise RuntimeConfigError(
                "DATABASE_URL fehlt; das Budget braucht den Postgres-Speicher"
            )
        from core.postgres_budget_repository import PostgresBudgetRepository

        speicher = PostgresBudgetRepository(dsn_wert)
    budget = budget_manager or BudgetManager(
        speicher,
        limit_eur=str(getattr(settings, "aurora_budget_eur", 25)),
        clock=clock,
    )

    providers = _providers_bauen(config, settings, transport)
    router = ModelRouter(
        config,
        providers,
        speicher,
        budget,
        pricing=preise,
        task_manager=manager,
        permission_manager=permission_manager,
        clock=clock,
    )

    wurzel = Path(agents_root)
    projekt = Path(project_root) if project_root is not None else Path.cwd()
    agenten = _agenten_bauen(
        router=router,
        repository=repository,
        task_manager=manager,
        budget_manager=budget,
        agents_root=wurzel,
        project_root=projekt,
        clock=clock,
        wissen=_wissen_aus_env(env),
    )

    grenze = task_max_cost_eur(env)
    dispatcher = AgentDispatcher(
        agenten,
        max_task_cost_eur=grenze,
        estimate_cost=_kosten_schaetzer(config, preise, agenten),
    )
    expander = PlanExpander(
        repository,
        manager,
        estimate_cost=_plan_kosten_schaetzer(config, preise, agenten),
        max_steps=plan_max_steps(env),
        max_cost_eur=plan_max_cost_eur(env),
        max_open=max_open_tasks(env),
        clock=clock,
    )
    chain = PlanChain(
        repository=repository,
        task_manager=manager,
        expander=expander,
        run_agent=dispatcher.run_agent,
        max_cost_eur=plan_max_cost_eur(env),
        clock=clock,
    )
    dispatcher.attach_chain(chain)
    return AgentRuntime(
        router=router,
        agents=MappingProxyType(agenten),
        dispatcher=dispatcher,
        task_max_cost_eur=grenze,
        chain=chain,
    )


__all__ = [
    "AGENT_CLASSES",
    "AgentRuntime",
    "RuntimeConfigError",
    "TASK_MAX_COST_ENV",
    "build_agent_runtime",
    "task_max_cost_eur",
]
