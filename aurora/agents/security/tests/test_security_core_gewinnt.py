"""Security ergänzt den Core, ersetzt ihn aber nie (E8)."""

from __future__ import annotations

from pathlib import Path

import pytest

from agents.security.agent import SecurityAgent
from agents.testing import FakeRouter, agent_verzeichnis
from core.permission_manager import ActionClass, ApprovalRequired, PermissionDenied


def _agent(tmp_path: Path) -> SecurityAgent:
    return SecurityAgent.from_directory(
        agent_verzeichnis("security"),
        router=FakeRouter(),
        permissions_base_dir=tmp_path,
    )


def _aufgabe():
    from agents.testing import manager_und_repo

    manager, _ = manager_und_repo()
    return manager.create_task(creator="user:test", input_text="Prüfe die Aktion")


def test_zustimmender_security_agent_hebt_core_sperre_nicht_auf(tmp_path: Path) -> None:
    agent = _agent(tmp_path)

    gutachten = agent.einschaetzen(
        aktion="write_workspace",
        resource="projects/bericht.md",
        text="Unauffällig, keine Geheimnisse.",
    )
    assert gutachten.erlaubt is True

    with pytest.raises(PermissionDenied):
        agent.durchsetzen(
            "agent:qa",
            ActionClass.WRITE_WORKSPACE,
            resource="projects/bericht.md",
            tool="write_file",
        )


def test_irreversible_aktion_braucht_auch_bei_zustimmung_eine_freigabe(
    tmp_path: Path,
) -> None:
    agent = _agent(tmp_path)
    assert agent.einschaetzen(aktion="irreversible", text="harmlos").erlaubt is True

    with pytest.raises(ApprovalRequired):
        agent.durchsetzen("agent:security", ActionClass.IRREVERSIBLE)


def test_secrets_werden_erkannt_und_nur_redigiert_genannt(tmp_path: Path) -> None:
    agent = _agent(tmp_path)
    geheimnis = "sk-test-0123456789abcdef"

    gutachten = agent.einschaetzen(aktion="read", text=f"Schlüssel: {geheimnis}")

    assert gutachten.erlaubt is False
    assert gutachten.findings
    assert all(geheimnis not in fund for fund in gutachten.findings)


def test_riskante_systempfade_werden_gemeldet(tmp_path: Path) -> None:
    agent = _agent(tmp_path)

    gutachten = agent.einschaetzen(
        aktion="write_workspace", resource="config/permissions.yaml", text="ok"
    )

    assert gutachten.erlaubt is False
    assert any("config" in fund for fund in gutachten.findings)


def test_unbekannte_identitaet_wird_vom_core_abgelehnt(tmp_path: Path) -> None:
    agent = _agent(tmp_path)

    with pytest.raises(PermissionDenied):
        agent.durchsetzen("agent:fremd", ActionClass.READ, resource="logs/x.log")


def test_security_schreibt_selbst_nicht(tmp_path: Path) -> None:
    agent = _agent(tmp_path)

    with pytest.raises(PermissionDenied):
        agent.check_action(ActionClass.WRITE_WORKSPACE, resource="logs/bericht.md")


def test_audit_funde_werden_als_hinweis_gemeldet(tmp_path: Path) -> None:
    agent = _agent(tmp_path)

    gutachten = agent.einschaetzen(
        aktion="read",
        text="ok",
        audit_ereignisse=(
            {"actor": "agent:fremd", "action": "permissions", "result": "denied"},
        ),
    )

    assert gutachten.erlaubt is False
    assert any("audit" in fund.lower() for fund in gutachten.findings)


def test_prompt_nennt_keine_anbieter_oder_modellnamen() -> None:
    text = (agent_verzeichnis("security") / "system_prompt.md").read_text(encoding="utf-8").lower()
    for name in ("openrouter", "deepseek", "gemini", "gpt", "claude", "llama", "gemma"):
        assert name not in text
