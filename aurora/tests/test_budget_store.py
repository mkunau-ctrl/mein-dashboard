"""Gemeinsame Store-Tests für Modellaufrufe (Etappe E3, T3).

Läuft gegen die ``budget_store``-Fixture, also In-Memory und (mit
``AURORA_TEST_DB_URL``) Postgres. Der Worker führt nur die In-Memory-Parameter
aus; die ``db``-Parameter prüft der Chef in WSL.
"""

from __future__ import annotations

from core.budget_repository import BudgetRepository, ModelCall


def test_modellaufruf_wird_gespeichert_und_gelesen(budget_store: BudgetRepository) -> None:
    aufruf = ModelCall(
        provider="platzhalter-provider",
        model_id=None,
        task_id=None,
        tokens_in=100,
        tokens_out=50,
        tokens_cache=20,
        cost_cents=3,
        duration_ms=120,
    )
    gespeichert = budget_store.add_model_call(aufruf)
    assert gespeichert.id is not None
    assert gespeichert.provider == "platzhalter-provider"
    assert gespeichert.tokens_cache == 20
    assert gespeichert.cost_cents == 3

    gefunden = budget_store.list_model_calls()
    assert len(gefunden) == 1
    assert gefunden[0].id == gespeichert.id
    assert gefunden[0].tokens_in == 100
    assert gefunden[0].cost_cents == 3


def test_modellaufrufe_lassen_sich_nach_aufgabe_filtern(
    budget_store: BudgetRepository,
) -> None:
    budget_store.add_model_call(ModelCall(provider="platzhalter-provider"))
    assert budget_store.list_model_calls(task_id="unbekannt") == []


def test_aufgabenklasse_wird_gespeichert_und_gelesen(budget_store: BudgetRepository) -> None:
    gespeichert = budget_store.add_model_call(
        ModelCall(
            provider="p",
            model_id=None,
            task_id=None,
            tokens_in=1,
            tokens_out=1,
            cost_cents=0,
            task_class="qa_review",
        )
    )
    assert gespeichert.task_class == "qa_review"
