"""Monitor arbeitet deterministisch und ohne jeden Modellaufruf (E8)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from agents.monitor.agent import MonitorAgent
from agents.monitor.tools import (
    PRUEFUNGEN,
    CheckResult,
    CheckStatus,
    disk_check,
    ram_cpu_check,
)
from agents.testing import agent_verzeichnis
from core.budget_manager import BudgetLevel


def _checks(ergebnis: CheckStatus = CheckStatus.OK) -> tuple[dict[str, object], list[str]]:
    aufrufe: list[str] = []

    def bauen(name: str):
        def pruefen() -> CheckResult:
            aufrufe.append(name)
            return CheckResult(name=name, status=ergebnis, detail="fake")

        return pruefen

    return {name: bauen(name) for name in PRUEFUNGEN}, aufrufe


def _monitor(tmp_path: Path, **kwargs: object) -> MonitorAgent:
    return MonitorAgent.from_directory(
        agent_verzeichnis("monitor"),
        permissions_base_dir=tmp_path,
        **kwargs,
    )


def test_alle_pruefungen_werden_ausgefuehrt_und_gesammelt(tmp_path: Path) -> None:
    checks, aufrufe = _checks()

    bericht = _monitor(tmp_path, checks=checks).check_all()

    assert set(aufrufe) == set(PRUEFUNGEN)
    assert bericht.overall == "ok"
    assert {eintrag.name for eintrag in bericht.results} == set(PRUEFUNGEN)


def test_fehlende_pruefung_bleibt_unbekannt(tmp_path: Path) -> None:
    checks, _ = _checks()

    bericht = _monitor(tmp_path, checks={"api": checks["api"]}).check_all()

    assert bericht.overall == "warnung"
    fehlend = {eintrag.name: eintrag.status for eintrag in bericht.results}
    assert fehlend["container"] == CheckStatus.UNBEKANNT


def test_ausnahme_einer_pruefung_stoppt_die_anderen_nicht(tmp_path: Path) -> None:
    checks, aufrufe = _checks()

    def kaputt() -> CheckResult:
        aufrufe.append("api")
        raise RuntimeError("dienst weg")

    checks = {**checks, "api": kaputt}
    bericht = _monitor(tmp_path, checks=checks).check_all()

    assert bericht.overall == "fehler"
    assert set(aufrufe) == set(PRUEFUNGEN)
    fehler = {eintrag.name: eintrag for eintrag in bericht.results}["api"]
    assert fehler.status == CheckStatus.FEHLER
    assert "RuntimeError" in fehler.detail


def test_monitor_hat_keinen_router_und_zaehlt_keine_tokens(tmp_path: Path) -> None:
    checks, _ = _checks()
    monitor = _monitor(tmp_path, checks=checks)

    ergebnis = monitor.execute(_aufgabe())

    assert not hasattr(monitor, "_router")
    assert ergebnis.success is True
    assert ergebnis.tokens == 0
    assert ergebnis.cost_eur == 0.0
    assert ergebnis.data["overall"] == "ok"


def test_budget_kill_switch_wird_als_fehler_gemeldet(tmp_path: Path) -> None:
    checks, _ = _checks()
    checks = {name: wert for name, wert in checks.items() if name != "budget"}
    budget = SimpleNamespace(
        status=lambda now=None: SimpleNamespace(
            level=BudgetLevel.KILL_SWITCH,
            available_cents=0,
            spent_cents=2500,
            limit_cents=2500,
        )
    )

    bericht = _monitor(tmp_path, checks=checks, budget=budget).check_all()

    budget_ergebnis = {e.name: e for e in bericht.results}["budget"]
    assert budget_ergebnis.status == CheckStatus.FEHLER
    assert "KILL_SWITCH" in budget_ergebnis.detail
    assert bericht.overall == "fehler"


def test_speicherplatzpruefung_ist_deterministisch(tmp_path: Path) -> None:
    ok = disk_check(tmp_path, min_free_gb=0)
    warnung = disk_check(tmp_path, min_free_gb=10**9)

    assert ok.status == CheckStatus.OK
    assert warnung.status == CheckStatus.WARNUNG


def test_ram_cpu_pruefung_nutzt_injizierten_sampler() -> None:
    hoch = ram_cpu_check(sampler=lambda: (95.0, 50.0), max_percent=90)
    unbekannt = ram_cpu_check(sampler=lambda: (None, None))

    assert hoch.status == CheckStatus.WARNUNG
    assert unknown_status(unbekannt) == CheckStatus.UNBEKANNT


def unknown_status(ergebnis: CheckResult) -> CheckStatus:
    return ergebnis.status


def test_prompt_nennt_keine_anbieter_oder_modellnamen() -> None:
    text = (agent_verzeichnis("monitor") / "system_prompt.md").read_text(encoding="utf-8").lower()
    for name in ("openrouter", "deepseek", "gemini", "gpt", "claude", "llama", "gemma"):
        assert name not in text


def _aufgabe():
    from agents.testing import manager_und_repo

    manager, _ = manager_und_repo()
    return manager.create_task(creator="user:test", input_text="Statusbericht")


def _zeit() -> datetime:
    return datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
