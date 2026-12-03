"""Dispatcher: Aufgabe -> Agent nach ``assignee`` (Etappe E13, T1).

Der Dispatcher ruft höchstens den zugeordneten Agenten auf. Unbekannte oder
fehlende Zuordnungen enden kontrolliert als Fehlergebnis; eine Ausnahme im
Agenten reißt die Worker-Schleife nicht mit.
"""

from __future__ import annotations

from core.dispatcher import AgentDispatcher, normalize_assignee
from core.main import AgentOutcome
from core.repository import Task


def _task(assignee: str | None, *, task_id: str = "t-1") -> Task:
    return Task(id=task_id, creator="user:test", input_text="Text", assignee=assignee)


class FakeAgent:
    """Agenten-Attrappe ohne Router; merkt sich Aufrufe."""

    def __init__(
        self,
        *,
        outcome: AgentOutcome | None = None,
        fehler: Exception | None = None,
    ) -> None:
        self.outcome = outcome or AgentOutcome(success=True, detail="ok")
        self.fehler = fehler
        self.calls: list[Task] = []

    def run(self, task: Task) -> AgentOutcome:
        self.calls.append(task)
        if self.fehler is not None:
            raise self.fehler
        return self.outcome


def test_bekannter_agent_wird_ausgefuehrt() -> None:
    developer = FakeAgent(
        outcome=AgentOutcome(
            success=True, detail="fertig", result_ref="a.md", tokens=7, cost_eur=0.25
        )
    )
    dispatcher = AgentDispatcher({"developer": developer})

    ergebnis = dispatcher.run(_task("developer"))

    assert ergebnis.success is True
    assert ergebnis.detail == "fertig"
    assert ergebnis.result_ref == "a.md"
    assert ergebnis.tokens == 7
    assert ergebnis.cost_eur == 0.25
    assert len(developer.calls) == 1


def test_agent_praefix_wird_toleriert() -> None:
    ceo = FakeAgent()
    dispatcher = AgentDispatcher({"ceo": ceo})

    ergebnis = dispatcher.run(_task("agent:ceo"))

    assert ergebnis.success is True
    assert len(ceo.calls) == 1


def test_unbekannter_assignee_schlaegt_kontrolliert_fehl() -> None:
    developer = FakeAgent()
    dispatcher = AgentDispatcher({"developer": developer})

    ergebnis = dispatcher.run(_task("gibtsnicht"))

    assert ergebnis.success is False
    assert "Unbekannter Agent" in ergebnis.detail
    assert developer.calls == []


def test_leerer_assignee_schlaegt_kontrolliert_fehl() -> None:
    developer = FakeAgent()
    dispatcher = AgentDispatcher({"developer": developer})

    for leer in (None, "", "   ", "agent:"):
        ergebnis = dispatcher.run(_task(leer))
        assert ergebnis.success is False
        assert "assignee" in ergebnis.detail.lower()
    assert developer.calls == []


def test_monitor_ruft_kein_modell_auf() -> None:
    class ModelFreeMonitor:
        """Monitor-Attrappe mit ausdrücklich verbotenem Router."""

        def __init__(self) -> None:
            self.calls = 0

        @property
        def router(self) -> None:
            raise AssertionError("Der Monitor darf keinen Router besitzen")

        def run(self, task: Task) -> AgentOutcome:
            self.calls += 1
            return AgentOutcome(success=True, detail="Systemstatus: ok")

    monitor = ModelFreeMonitor()
    dispatcher = AgentDispatcher({"monitor": monitor})

    ergebnis = dispatcher.run(_task("monitor"))

    assert ergebnis.success is True
    assert monitor.calls == 1


def test_ausnahme_im_agenten_wird_zum_fehlschlag() -> None:
    kaputt = FakeAgent(fehler=ValueError("api_key=sk-geheim-9999"))
    dispatcher = AgentDispatcher({"developer": kaputt})

    ergebnis = dispatcher.run(_task("developer"))

    assert ergebnis.success is False
    assert "ValueError" in ergebnis.detail
    assert "sk-geheim" not in ergebnis.detail


def test_assignee_wird_normalisiert() -> None:
    assert normalize_assignee("agent:ceo") == "ceo"
    assert normalize_assignee("  developer  ") == "developer"
    assert normalize_assignee(None) is None
    assert normalize_assignee("agent:") is None
