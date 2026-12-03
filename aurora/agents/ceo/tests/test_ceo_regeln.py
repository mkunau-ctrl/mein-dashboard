"""Negativ-Tests: Der CEO darf nichts verändern und keine Rechte erhöhen (E7)."""

from __future__ import annotations

import pytest

from agents.base import ProductionChangeDenied
from agents.ceo.agent import CEOAgent
from agents.testing import FakeRouter, agent_verzeichnis, manager_und_repo
from core.permission_manager import ActionClass, PermissionDenied
from core.repository import Task


def _ceo(tmp_path) -> CEOAgent:
    return CEOAgent.from_directory(
        agent_verzeichnis("ceo"),
        router=FakeRouter(),
        permissions_base_dir=tmp_path,
    )


def test_ceo_darf_keine_rechte_erhoehen(tmp_path) -> None:
    ceo = _ceo(tmp_path)

    with pytest.raises(PermissionDenied):
        ceo.request_right_change(kind="permissions", target_agent="ceo")
    with pytest.raises(PermissionDenied):
        ceo.request_right_change(kind="budget", target_agent="developer")


def test_ceo_darf_keine_produktionsaenderung_ausloesen(tmp_path) -> None:
    ceo = _ceo(tmp_path)

    for aktion in ("write_production", "deploy", "delete_production"):
        with pytest.raises(ProductionChangeDenied):
            ceo.require_no_change(aktion)
    # Reine Leseaktionen bleiben erlaubt.
    ceo.require_no_change("read")


def test_ceo_hat_kein_schreibrecht(tmp_path) -> None:
    ceo = _ceo(tmp_path)

    assert ceo.check_action(
        ActionClass.READ, resource="knowledge/global/notiz.md"
    ) is not None
    with pytest.raises(PermissionDenied):
        ceo.check_action(
            ActionClass.WRITE_WORKSPACE, resource="knowledge/global/notiz.md"
        )


def test_ceo_liefert_das_ziel_strukturiert_zurueck(tmp_path) -> None:
    ceo = _ceo(tmp_path)
    manager, _ = manager_und_repo()
    aufgabe: Task = manager.create_task(
        creator="user:test", input_text="Baue eine Beispielseite"
    )

    ergebnis = ceo.execute(aufgabe)

    assert ergebnis.success is True
    assert ergebnis.data["ziel"] == "Baue eine Beispielseite"
