"""Ende-zu-Ende-Test der Agentenkette mit Fake-Gateway (Etappe E7, T3).

Auftrag -> CEO -> Orchestrator -> Developer -> QA -> Ergebnis. Es gibt keinen
echten Modellaufruf und keinen Netzwerkzugriff: der Router läuft mit einem
Fake-Provider. Zusätzlich wird geprüft, dass eine Budgetsperre die Kette
abbricht, bevor weitere Agenten laufen.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from agents.ceo.agent import CEOAgent
from agents.developer.agent import DeveloperAgent
from agents.orchestrator.agent import OrchestratorAgent
from agents.qa.agent import QAAgent
from agents.qa.tools import TestRunResult as PruefLauf
from agents.research.agent import ResearchAgent
from agents.testing import FakeRouter
from core.budget_manager import BudgetManager
from core.budget_repository import InMemoryBudgetRepository
from core.event_bus import EventBus
from core.model_router import ModelRouter
from core.orchestrator import Orchestrator
from core.repository import InMemoryTaskRepository, Task
from core.sandbox_client import SandboxResult
from core.task_manager import TaskManager
from gateway.fallback import FreeCallLimiter
from gateway.model_catalog import ModelConfig
from gateway.pricing import Pricing
from gateway.providers import ChatRequest, ChatResponse

JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[1]
PROFILE = ("free_fast", "free_general", "free_reasoning", "free_coding")


class FakeProvider:
    """Fake-Anbieter ohne Netzwerk; zählt Aufrufe."""

    def __init__(self, name: str, inhalt: str) -> None:
        self.name = name
        self.inhalt = inhalt
        self.calls: list[ChatRequest] = []

    def complete(self, request: ChatRequest) -> ChatResponse:
        self.calls.append(request)
        return ChatResponse(
            provider=self.name,
            model_id=request.model_id,
            content=self.inhalt,
            tokens_in=10,
            tokens_out=5,
        )


def _routing() -> dict:
    return {
        "max_parallel_paid": 2,
        "free_limit_pro_minute": 100,
        "free_limit_pro_tag": 1000,
        "max_input_chars_per_task": 40000,
        "max_input_tokens_per_task": 10000,
        "zeichen_pro_token": 4,
        "max_output_tokens_per_task": 4096,
        "probe_max_output_tokens": 8,
        "backoff": {"basis_s": 0.0, "maximum_s": 0.0, "versuche": 1, "jitter": 0.0},
        "bezahlter_fallback": {profil: "bezahlt_profil" for profil in PROFILE},
        "aufgabenklassen": {
            "architektur": {"erste_wahl": "free_reasoning", "fallback": "bezahlt_profil"},
            "klassifizierung": {"erste_wahl": "free_fast", "fallback": "bezahlt_profil"},
            "recherche_einfach": {"erste_wahl": "free_general", "fallback": "bezahlt_profil"},
            "recherche_komplex": {"erste_wahl": "free_general", "fallback": "bezahlt_profil"},
            "code_klein": {
                "erste_wahl": "free_coding",
                "fallback": "bezahlt_profil",
                "braucht": ["tools"],
            },
            "code_komplex": {"erste_wahl": "free_coding", "fallback": "bezahlt_profil"},
            "qa_review": {"erste_wahl": "free_general", "fallback": "bezahlt_profil"},
        },
    }


def _model_config() -> ModelConfig:
    return ModelConfig.from_mapping(
        {
            "providers": {
                "frei": {
                    "base_url": "https://frei.invalid/v1",
                    "api_key_setting": "frei_api_key",
                    "timeout_s": 10,
                },
                "bezahlt": {
                    "base_url": "https://bezahlt.invalid/v1",
                    "api_key_setting": "bezahlt_api_key",
                    "timeout_s": 10,
                },
            },
            "model_catalog": {
                "frei-modell": {
                    "provider": "frei",
                    "is_free": True,
                    "context_window": 8192,
                    "max_output_tokens": 4096,
                    "supports_tools": True,
                    "supports_json": True,
                    "supports_vision": False,
                    "supports_streaming": True,
                    "geprueft_am": "2026-11-20",
                    "minimaltest_ok": True,
                    "platzhalter": False,
                },
                "bezahlt-modell": {
                    "provider": "bezahlt",
                    "is_free": False,
                    "context_window": 16384,
                    "max_output_tokens": 4096,
                    "supports_tools": True,
                    "supports_json": True,
                    "supports_vision": False,
                    "supports_streaming": True,
                    "geprueft_am": "2026-11-20",
                    "minimaltest_ok": True,
                    "platzhalter": False,
                },
            },
            "profiles": {
                **{profil: {"modelle": ["frei-modell"]} for profil in PROFILE},
                "bezahlt_profil": {"modelle": ["bezahlt-modell"]},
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


@dataclass
class Umgebung:
    repository: InMemoryTaskRepository
    tasks: TaskManager
    bus: EventBus
    store: InMemoryBudgetRepository
    budget: BudgetManager
    router: ModelRouter
    frei: FakeProvider
    bezahlt: FakeProvider


def _umgebung(
    *,
    free_limits: tuple[int, int] = (100, 1000),
    budget: BudgetManager | None = None,
) -> Umgebung:
    repository = InMemoryTaskRepository()
    tasks = TaskManager(repository, clock=lambda: JETZT)
    bus = EventBus(repository)
    store = InMemoryBudgetRepository()
    budget = budget or BudgetManager(
        store,
        limit_eur=25,
        safety_reserve_eur=0,
        warn_eur=15,
        throttle_eur=20,
        block_eur=22,
        kill_eur=25,
        clock=lambda: JETZT,
    )
    frei = FakeProvider("frei", "Vorschlag vom freien Modell")
    bezahlt = FakeProvider("bezahlt", "Vorschlag vom bezahlten Modell")
    router = ModelRouter(
        _model_config(),
        {"frei": frei, "bezahlt": bezahlt},
        store,
        budget,
        pricing=_pricing(),
        task_manager=tasks,
        free_limiter=FreeCallLimiter(*free_limits, clock=lambda: JETZT),
        sleep=lambda sekunden: None,
        random_func=lambda: 0.5,
        clock=lambda: JETZT,
    )
    return Umgebung(repository, tasks, bus, store, budget, router, frei, bezahlt)


def _verzeichnis(name: str) -> Path:
    return ROOT / "agents" / name


class _FakeSandbox:
    """Sandbox ohne Dienst: die Kette prüft den Ablauf, nicht den Runner."""

    def laeuft(self, *, max_alter_s: float = 30.0) -> bool:
        return True

    def run(self, projekt: str, befehl, *, timeout_s: float | None = None) -> SandboxResult:
        return SandboxResult(0, "1 passed", "", False, 0.01)


def _agenten(
    umgebung: Umgebung,
    workspace: Path,
    *,
    developer_router: object | None = None,
    sandbox: object | None = None,
) -> tuple[CEOAgent, OrchestratorAgent, ResearchAgent, DeveloperAgent, QAAgent]:
    gemeinsam = {"router": umgebung.router, "bus": umgebung.bus}
    ceo = CEOAgent.from_directory(
        _verzeichnis("ceo"),
        permissions_base_dir=workspace,
        **gemeinsam,
    )
    orchestrator = OrchestratorAgent.from_directory(
        _verzeichnis("orchestrator"),
        permissions_base_dir=workspace,
        orchestrator=Orchestrator(umgebung.repository, umgebung.tasks),
        **gemeinsam,
    )
    research = ResearchAgent.from_directory(
        _verzeichnis("research"),
        permissions_base_dir=workspace,
        **gemeinsam,
    )
    developer = DeveloperAgent.from_directory(
        _verzeichnis("developer"),
        permissions_base_dir=workspace,
        router=developer_router or umgebung.router,
        bus=umgebung.bus,
        workspace_root=workspace / "workspaces",
        sandbox=sandbox,
    )
    qa = QAAgent.from_directory(
        _verzeichnis("qa"),
        permissions_base_dir=workspace,
        project_root=workspace,
        file_reader=lambda pfad: (workspace / pfad).read_text(encoding="utf-8"),
        test_runner=lambda command: PruefLauf(command, True, 0, "1 passed"),
        **gemeinsam,
    )
    return ceo, orchestrator, research, developer, qa


def _auftrag(umgebung: Umgebung, text: str) -> Task:
    return umgebung.tasks.create_task(creator="user:test", input_text=text)


def test_kette_auftrag_ceo_orchestrator_developer_qa(tmp_path: Path) -> None:
    umgebung = _umgebung()
    developer_router = FakeRouter(
        inhalt=json.dumps(
            {
                "projekt": "e2e",
                "dateien": [
                    {"pfad": "app.py", "inhalt": "def add(a, b):\n    return a + b\n"}
                ],
                "befehle": [["python", "-m", "compileall", "-q", "."]],
            }
        )
    )
    ceo, orchestrator, research, developer, qa = _agenten(
        umgebung,
        tmp_path,
        developer_router=developer_router,
        sandbox=_FakeSandbox(),
    )
    auftrag = _auftrag(umgebung, "Baue eine kleine Beispielseite")

    # 1. CEO übersetzt den Auftrag in ein Ziel.
    ceo_ergebnis = ceo.execute(auftrag)
    assert ceo_ergebnis.success is True
    ziel = str(ceo_ergebnis.data["ziel"])

    # 2. Orchestrator zerlegt deterministisch in abhängige Aufgaben.
    schritte = orchestrator.decompose(ziel, idempotency_base="e2e")
    nach_stufe = {a.idempotency_key.rsplit(":", 1)[-1]: a for a in schritte}
    assert set(nach_stufe) == {"analyse", "umsetzung", "pruefung"}

    # 3. Research bearbeitet die Analyse (Fremdtextfrei in diesem Lauf).
    analyse = research.execute(nach_stufe["analyse"])
    assert analyse.success is True

    # 4. Developer schreibt im freigegebenen Workspace und arbeitet auf Branch.
    developer_datei = developer.write_for_task(
        nach_stufe["umsetzung"],
        "projects/beispiel/app.py",
        "def add(a, b):\n    return a + b\n",
    )
    entwickler = developer.execute(nach_stufe["umsetzung"])
    assert entwickler.success is True
    assert str(entwickler.data["branch"]).startswith("aurora/")
    assert len(str(entwickler.data["commit"])) == 40
    assert (tmp_path / "workspaces" / "e2e" / "app.py").is_file()

    # 5. QA prüft Datei und Testausgabe selbst (keine Behauptung genügt).
    qa_lauf = qa.execute(nach_stufe["pruefung"])
    assert qa_lauf.success is True
    urteil = qa.verify(
        nach_stufe["pruefung"],
        claims={
            "tests_passed": True,
            "files_created": ["projects/beispiel/app.py"],
        },
        expected_files=["projects/beispiel/app.py"],
        test_command=("pytest",),
    )

    assert urteil.passed is True
    assert developer_datei.is_file()
    assert umgebung.frei.calls, "Kein Aufruf über das freie Profil"
    assert not umgebung.bezahlt.calls, "Ohne Not kein bezahlter Aufruf"
    ereignisse = umgebung.repository.list_events(auftrag.id)
    assert any(e.event_type == "agent_result" for e in ereignisse)
    # Die Kette hat ein Ergebnis (Ziel + Urteil), nicht nur einen Modelltext.
    assert ziel and urteil.checks


def test_budgetsperre_bricht_die_kette_ab(tmp_path: Path) -> None:
    store = InMemoryBudgetRepository()
    budget = BudgetManager(
        store,
        limit_eur=1,
        safety_reserve_eur=0,
        warn_eur=0,
        throttle_eur=1,
        block_eur=1,
        kill_eur=1,
        clock=lambda: JETZT,
    )
    reservierung = budget.reserve(None, Decimal("1"))
    budget.settle(reservierung, Decimal("1"))

    umgebung = _umgebung(free_limits=(0, 0), budget=budget)
    ceo, _, _, _, _ = _agenten(umgebung, tmp_path)
    auftrag = _auftrag(umgebung, "Baue eine Beispielseite")

    ergebnis = ceo.execute(auftrag)

    assert ergebnis.success is False
    assert ergebnis.error == "BudgetUnavailableError"
    assert umgebung.bezahlt.calls == [], "Bezahlter Anbieter darf nie aufgerufen werden"
    # Es wurden keine Folgeschritte angelegt; die Kette endet hier.
    assert len(umgebung.repository.list_tasks()) == 1
    assert umgebung.repository.get_task(auftrag.id).status.value == "BLOCKED"  # type: ignore[union-attr]
