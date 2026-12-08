"""Gemeinsamer Vertrag des Memory-Speichers (E8): In-Memory und Postgres."""

from __future__ import annotations

import os

import pytest

from agents.memory.store import DecisionRecord, InMemoryMemoryStore, KnowledgeEntry


def test_in_memory_speichert_wissen_und_entscheidungen() -> None:
    store = InMemoryMemoryStore()
    wissen = store.save_knowledge(
        KnowledgeEntry(
            title="Titel",
            content="Inhalt",
            area="global",
            tags=("a", "b"),
            project_id="p1",
        )
    )
    entscheidung = store.save_decision(
        DecisionRecord(
            title="Wahl",
            rationale="Grund",
            decided_by="user:test",
            project_id="p1",
        )
    )

    assert wissen.id
    assert store.list_knowledge(project_id="p1") == [wissen]
    assert store.list_knowledge(project_id="p2") == []
    assert entscheidung.id
    assert store.list_decisions(project_id="p1")[0].rationale == "Grund"


@pytest.mark.db
def test_postgres_speichert_wissen_und_entscheidungen() -> None:
    dsn = os.environ.get("AURORA_TEST_DB_URL")
    if not dsn:
        pytest.skip("AURORA_TEST_DB_URL nicht gesetzt")
    from agents.memory.store import PostgresMemoryStore

    store = PostgresMemoryStore(dsn)
    wissen = store.save_knowledge(
        KnowledgeEntry(title="DB-Titel", content="DB-Inhalt", area="global")
    )
    entscheidung = store.save_decision(
        DecisionRecord(title="DB-Wahl", rationale="DB-Grund", decided_by="user:test")
    )
    assert wissen.id
    assert entscheidung.id
