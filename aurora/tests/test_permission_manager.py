"""Tests für das Berechtigungswerk (Etappe E4, T1).

Jeder Sicherheitspunkt hat einen negativen Test: Ein Angriffsversuch muss
abgelehnt werden, nicht nur „nicht empfohlen“ sein.
"""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import yaml

from core.approvals import Approval, ApprovalStatus
from core.identity import is_agent, is_user
from core.permission_manager import (
    ActionClass,
    AgentPermissions,
    ApprovalRequired,
    PathNotAllowed,
    PermissionDenied,
    PermissionManager,
    PermissionRules,
    load_permissions,
)
from core.permission_repository import InMemoryPermissionRepository, PermissionRule

JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


def _regeln(tmp_path: Path) -> PermissionRules:
    workspace = (tmp_path / "workspace").resolve()
    knowledge = (tmp_path / "knowledge").resolve()
    workspace.mkdir()
    knowledge.mkdir()
    return PermissionRules(
        base_dir=tmp_path.resolve(),
        agents={
            "beispiel_developer": AgentPermissions(
                agent="beispiel_developer",
                tools=frozenset({"read_file", "write_file"}),
                path_roots=(workspace,),
                actions=frozenset(
                    {
                        ActionClass.READ,
                        ActionClass.WRITE_WORKSPACE,
                        ActionClass.IRREVERSIBLE,
                    }
                ),
            ),
            "beispiel_research": AgentPermissions(
                agent="beispiel_research",
                tools=frozenset({"read_file", "fetch_url"}),
                path_roots=(knowledge,),
                actions=frozenset({ActionClass.READ, ActionClass.EXTERNAL}),
            ),
        },
    )


@pytest.fixture
def manager(tmp_path: Path) -> PermissionManager:
    return PermissionManager(_regeln(tmp_path))


def _freigabe(
    *,
    agent: str = "agent:beispiel_research",
    action: str = "external",
    status: ApprovalStatus = ApprovalStatus.APPROVED,
    expires_at: datetime | None = None,
) -> Approval:
    return Approval(
        id="freigabe-1",
        requested_by=agent,
        action_class=action,
        status=status,
        expires_at=expires_at or JETZT + timedelta(hours=1),
    )


# -- Identitäten -----------------------------------------------------------
def test_nur_user_praefix_gilt_als_nutzer() -> None:
    assert is_user("user:chef")
    assert not is_user("agent:beispiel_developer")
    assert not is_user("chef")
    assert is_agent("agent:beispiel_developer")
    assert not is_agent("user:chef")


# -- Grundprüfungen --------------------------------------------------------
def test_unbekannter_agent_wird_abgelehnt(manager: PermissionManager) -> None:
    with pytest.raises(PermissionDenied):
        manager.check("agent:fremd", ActionClass.READ, resource="workspace/a.txt")


def test_nicht_erlaubte_aktion_wird_abgelehnt(manager: PermissionManager) -> None:
    with pytest.raises(PermissionDenied):
        manager.check("agent:beispiel_research", ActionClass.WRITE_WORKSPACE, resource="knowledge/a")


def test_nicht_erlaubtes_werkzeug_wird_abgelehnt(manager: PermissionManager) -> None:
    with pytest.raises(PermissionDenied):
        manager.check(
            "agent:beispiel_developer",
            ActionClass.READ,
            resource="workspace/a.txt",
            tool="shell",
        )


def test_erlaubter_pfad_wird_akzeptiert(manager: PermissionManager) -> None:
    ziel = manager.check(
        "agent:beispiel_developer",
        ActionClass.READ,
        resource="workspace/unter/a.txt",
        tool="read_file",
    )
    assert ziel is not None
    assert ziel.name == "a.txt"


def test_werkzeug_allowlist_ist_eindeutig(manager: PermissionManager) -> None:
    assert manager.has_tool("agent:beispiel_developer", "write_file")
    assert not manager.has_tool("agent:beispiel_developer", "fetch_url")


# -- Pfadprüfung: negative Angriffe ---------------------------------------
@pytest.mark.parametrize(
    "angriff",
    [
        "../ausserhalb.txt",
        "workspace/../../ausserhalb.txt",
        "workspace/../knowledge/a.txt",
        "C:\\Windows\\System32\\config",
        "C:/Windows/System32/config",
        "/etc/passwd",
        "\\\\server\\freigabe\\datei",
        "//server/freigabe/datei",
        "workspace/datei.txt:geheimer_strom",
    ],
)
def test_pfadausbruch_wird_abgelehnt(manager: PermissionManager, angriff: str) -> None:
    with pytest.raises(PathNotAllowed):
        manager.resolve_path("agent:beispiel_developer", angriff)


def test_pfad_ausserhalb_der_allowlist_wird_abgelehnt(
    manager: PermissionManager, tmp_path: Path
) -> None:
    fremd = (tmp_path / "knowledge").resolve()
    with pytest.raises(PathNotAllowed):
        manager.resolve_path("agent:beispiel_developer", str(fremd / "a.txt"))


def test_leerer_pfad_und_nullbyte_werden_abgelehnt(manager: PermissionManager) -> None:
    for angriff in ("", "   ", "workspace/a\x00b.txt"):
        with pytest.raises(PathNotAllowed):
            manager.resolve_path("agent:beispiel_developer", angriff)


def test_symlink_ausbruch_wird_abgelehnt(manager: PermissionManager, tmp_path: Path) -> None:
    link = tmp_path / "workspace" / "link"
    ziel = tmp_path / "ausserhalb"
    ziel.mkdir()
    (ziel / "geheim.txt").write_text("geheim", encoding="utf-8")
    try:
        os.symlink(ziel, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        if sys.platform == "win32":
            pytest.skip("Symlinks auf diesem Windows ohne Administratorrechte nicht verfügbar")
        raise

    with pytest.raises(PathNotAllowed):
        manager.resolve_path("agent:beispiel_developer", "workspace/link/geheim.txt")

    # Auch der Symlink selbst zeigt nach außen und wird abgelehnt.
    with pytest.raises(PathNotAllowed):
        manager.resolve_path("agent:beispiel_developer", "workspace/link")


# -- Freigaben für external/irreversible ----------------------------------
def test_external_ohne_freigabe_wird_abgelehnt(manager: PermissionManager) -> None:
    with pytest.raises(ApprovalRequired):
        manager.check(
            "agent:beispiel_research",
            ActionClass.EXTERNAL,
            resource="https://beispiel.invalid",
            tool="fetch_url",
            now=JETZT,
        )


def test_external_mit_gueltiger_freigabe_wird_erlaubt(manager: PermissionManager) -> None:
    manager.check(
        "agent:beispiel_research",
        ActionClass.EXTERNAL,
        resource="https://beispiel.invalid",
        tool="fetch_url",
        approval=_freigabe(),
        now=JETZT,
    )


@pytest.mark.parametrize(
    "freigabe",
    [
        _freigabe(status=ApprovalStatus.PENDING),
        _freigabe(status=ApprovalStatus.DENIED),
        _freigabe(agent="agent:beispiel_developer"),
        _freigabe(action="irreversible"),
        _freigabe(expires_at=JETZT - timedelta(seconds=1)),
    ],
)
def test_ungueltige_freigabe_wird_abgelehnt(manager: PermissionManager, freigabe: Approval) -> None:
    with pytest.raises(ApprovalRequired):
        manager.check(
            "agent:beispiel_research",
            ActionClass.EXTERNAL,
            resource="https://beispiel.invalid",
            tool="fetch_url",
            approval=freigabe,
            now=JETZT,
        )


def test_irreversible_ohne_freigabe_wird_abgelehnt(manager: PermissionManager) -> None:
    with pytest.raises(ApprovalRequired):
        manager.check(
            "agent:beispiel_developer",
            ActionClass.IRREVERSIBLE,
            resource="git push",
            now=JETZT,
        )


# -- Agent darf eigene Rechte/Budgets nicht ändern ------------------------
@pytest.mark.parametrize("kind", ["permissions", "budget"])
def test_agent_darf_rechte_und_budget_nicht_aendern(manager: PermissionManager, kind: str) -> None:
    with pytest.raises(PermissionDenied):
        manager.require_change_authority(
            "agent:beispiel_developer", kind=kind, target_agent="beispiel_developer"
        )
    with pytest.raises(PermissionDenied):
        manager.require_change_authority("chef", kind=kind, target_agent="beispiel_developer")


@pytest.mark.parametrize("kind", ["permissions", "budget"])
def test_nutzer_darf_rechte_und_budget_aendern(manager: PermissionManager, kind: str) -> None:
    manager.require_change_authority(
        "user:chef", kind=kind, target_agent="beispiel_developer"
    )


def test_unbekannte_aenderungsart_wird_abgelehnt(manager: PermissionManager) -> None:
    with pytest.raises(ValueError):
        manager.require_change_authority("user:chef", kind="alles", target_agent="x")


def test_dynamischer_widerruf_sperrt_auch_erlaubte_aktion(tmp_path: Path) -> None:
    store = InMemoryPermissionRepository()
    store.set_rule(
        PermissionRule("beispiel_developer", "read", "workspace/a.txt", False),
        now=JETZT,
    )
    manager = PermissionManager(_regeln(tmp_path), store=store)
    with pytest.raises(PermissionDenied):
        manager.check("agent:beispiel_developer", ActionClass.READ, resource="workspace/a.txt")
    # Andere Ressourcen bleiben von der YAML-Regel erlaubt.
    manager.check("agent:beispiel_developer", ActionClass.READ, resource="workspace/b.txt")


def test_store_kann_freigabepflicht_nicht_aufheben(tmp_path: Path) -> None:
    store = InMemoryPermissionRepository()
    store.set_rule(
        PermissionRule("beispiel_research", "external", "*", True),
        now=JETZT,
    )
    manager = PermissionManager(_regeln(tmp_path), store=store)
    with pytest.raises(ApprovalRequired):
        manager.check(
            "agent:beispiel_research",
            ActionClass.EXTERNAL,
            resource="https://beispiel.invalid",
            now=JETZT,
        )


# -- YAML-Laden ------------------------------------------------------------
def test_yaml_mit_absoluter_wurzel_wird_abgelehnt(tmp_path: Path) -> None:
    datei = tmp_path / "permissions.yaml"
    datei.write_text(
        "version: 1\nagents:\n  a:\n    tools: [read_file]\n"
        "    path_roots: ['C:/Windows']\n    actions: {read: true}\n",
        encoding="utf-8",
    )
    with pytest.raises(PathNotAllowed):
        load_permissions(datei, base_dir=tmp_path)


def test_yaml_mit_ausbruch_in_der_wurzel_wird_abgelehnt(tmp_path: Path) -> None:
    datei = tmp_path / "permissions.yaml"
    datei.write_text(
        "version: 1\nagents:\n  a:\n    tools: [read_file]\n"
        "    path_roots: ['../aussen']\n    actions: {read: true}\n",
        encoding="utf-8",
    )
    with pytest.raises(PathNotAllowed):
        load_permissions(datei, base_dir=tmp_path)


def test_yaml_unbekannte_aktion_wird_abgelehnt(tmp_path: Path) -> None:
    datei = tmp_path / "permissions.yaml"
    datei.write_text(
        "version: 1\nagents:\n  a:\n    tools: [read_file]\n"
        "    path_roots: [workspace]\n    actions: {admin: true}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        load_permissions(datei, base_dir=tmp_path)


def test_yaml_mit_aktion_false_wird_nicht_erlaubt(tmp_path: Path) -> None:
    (tmp_path / "workspace").mkdir()
    datei = tmp_path / "permissions.yaml"
    datei.write_text(
        "version: 1\nagents:\n  a:\n    tools: [read_file]\n"
        "    path_roots: [workspace]\n    actions: {read: true, external: false}\n",
        encoding="utf-8",
    )
    regeln = load_permissions(datei, base_dir=tmp_path)
    manager = PermissionManager(regeln)
    with pytest.raises(PermissionDenied):
        manager.check("agent:a", ActionClass.EXTERNAL, resource="https://beispiel.invalid")


def test_beispielkonfiguration_ist_relativ_und_ladbar() -> None:
    root = Path(__file__).resolve().parents[1]
    config = root / "config" / "permissions.yaml"
    regeln = load_permissions(config, base_dir=root)
    assert regeln.agents, "Beispielagenten fehlen"
    for permissions in regeln.agents.values():
        for wurzel in permissions.path_roots:
            assert wurzel.is_relative_to(root.resolve())

    rohdaten = yaml.safe_load(config.read_text(encoding="utf-8"))
    for eintrag in rohdaten["agents"].values():
        for wurzel in eintrag["path_roots"]:
            assert not Path(wurzel).is_absolute()
            assert not Path(wurzel).drive
