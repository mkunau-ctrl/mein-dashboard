"""Gemeinsame Store-Tests für den Modellkatalog (Etappe E5, T2).

Läuft gegen die ``model_catalog_store``-Fixture, also In-Memory und (mit
``AURORA_TEST_DB_URL``) Postgres. Den ``db``-Lauf führt der Chef aus.
"""

from __future__ import annotations

from dataclasses import replace

from gateway.model_catalog import CatalogModel, ModelCatalogRepository, load_model_config


def _beispiel() -> CatalogModel:
    return replace(
        load_model_config().models["platzhalter-free-schnell"],
        id="test-modell",
    )


def test_katalog_wird_gespeichert_und_gelesen(
    model_catalog_store: ModelCatalogRepository,
) -> None:
    modell = _beispiel()
    gespeichert = model_catalog_store.upsert_model(modell)
    assert gespeichert.id == "test-modell"

    gelesen = model_catalog_store.get_model("test-modell")
    assert gelesen is not None
    assert gelesen.provider == modell.provider
    assert gelesen.is_free is True
    assert gelesen.context_window == modell.context_window
    assert gelesen.max_output_tokens == modell.max_output_tokens
    assert gelesen.minimaltest_ok is False
    assert gelesen.platzhalter is True
    assert model_catalog_store.get_model("unbekannt") is None


def test_katalog_aktualisiert_vorhandenen_eintrag(
    model_catalog_store: ModelCatalogRepository,
) -> None:
    modell = _beispiel()
    model_catalog_store.upsert_model(modell)
    model_catalog_store.upsert_model(
        replace(
            modell,
            platzhalter=False,
            minimaltest_ok=True,
            geprueft_am="2026-11-20",
            supports_vision=True,
        )
    )
    gelesen = model_catalog_store.get_model("test-modell")
    assert gelesen is not None
    assert gelesen.minimaltest_ok is True
    assert gelesen.geprueft_am == "2026-11-20"
    assert gelesen.supports_vision is True
    assert len(model_catalog_store.list_models()) == 1
