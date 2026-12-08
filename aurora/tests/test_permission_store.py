"""Gemeinsame Store-Tests für Berechtigungsregeln (Etappe E4, T1).

Läuft gegen In-Memory und – nur mit ``AURORA_TEST_DB_URL`` – gegen Postgres.
Die ``db``-Parameter führt der Chef in WSL aus, nicht der Worker.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from core.permission_repository import PermissionRepository, PermissionRule

JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


def test_regel_anlegen_und_lesen(permission_store: PermissionRepository) -> None:
    angelegt = permission_store.set_rule(
        PermissionRule("beispiel_developer", "read", "workspace/a.txt", False), now=JETZT
    )
    assert angelegt.id is not None
    assert angelegt.created_at is not None

    gelesen = permission_store.get_rule("beispiel_developer", "read", "workspace/a.txt")
    assert gelesen is not None
    assert gelesen.allowed is False
    assert gelesen.id == angelegt.id


def test_upsert_ueberschreibt_und_behaelt_id(permission_store: PermissionRepository) -> None:
    erst = permission_store.set_rule(
        PermissionRule("a", "external", "https://beispiel.invalid", False), now=JETZT
    )
    zweit = permission_store.set_rule(
        PermissionRule("a", "external", "https://beispiel.invalid", True), now=JETZT
    )
    assert zweit.id == erst.id
    assert permission_store.list_rules("a")[0].allowed is True


def test_liste_filtert_nach_agent(permission_store: PermissionRepository) -> None:
    permission_store.set_rule(PermissionRule("a", "read", "*", True), now=JETZT)
    permission_store.set_rule(PermissionRule("b", "read", "*", True), now=JETZT)
    assert [regel.agent_name for regel in permission_store.list_rules("a")] == ["a"]
    assert len(permission_store.list_rules()) == 2


def test_loeschen(permission_store: PermissionRepository) -> None:
    permission_store.set_rule(PermissionRule("a", "read", "*", True), now=JETZT)
    assert permission_store.delete_rule("a", "read", "*") is True
    assert permission_store.get_rule("a", "read", "*") is None
    assert permission_store.delete_rule("a", "read", "*") is False


def test_leere_felder_werden_abgelehnt(permission_store: PermissionRepository) -> None:
    with pytest.raises(ValueError):
        permission_store.set_rule(PermissionRule("", "read", "*"), now=JETZT)
