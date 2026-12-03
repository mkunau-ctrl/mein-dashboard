"""Tests für Modellkatalog und Profile (Etappe E5, T2).

Der Standardkatalog ist bewusst ein Platzhalter: kein Eintrag ist live
geprüft. Fähigkeiten wie Vision, Tools und JSON werden nur gewählt, wenn der
Minimaltest bestanden wurde.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from gateway.model_catalog import (
    CatalogError,
    CatalogModel,
    ModelConfig,
    load_model_config,
)

KLASSEN = (
    "klassifizierung",
    "zusammenfassung_einfach",
    "recherche_einfach",
    "recherche_komplex",
    "code_klein",
    "code_komplex",
    "architektur",
    "qa_review",
    "bildanalyse",
    "memory",
    "planung",  # E14: eigene Klasse des Orchestrator-Agenten
)


def _modell(**abweichungen) -> CatalogModel:
    basis = CatalogModel(
        id="platzhalter-modell",
        provider="platzhalter-anbieter",
        is_free=True,
        context_window=8192,
        max_output_tokens=1024,
        supports_tools=True,
        supports_json=True,
        supports_vision=True,
        supports_streaming=True,
        minimaltest_ok=True,
        geprueft_am="2026-11-20",
        platzhalter=False,
    )
    return replace(basis, **abweichungen)


def test_standardkatalog_laedt_mit_platzhaltern() -> None:
    config = load_model_config()
    assert config.providers
    assert config.models
    for profilename in (
        "free_fast",
        "free_general",
        "free_reasoning",
        "free_coding",
        "free_vision",
        "deepseek_flash",
        "deepseek_stark",
    ):
        assert profilename in config.profiles

    for modell in config.models.values():
        assert modell.platzhalter is True
        assert modell.minimaltest_ok is False
        assert modell.geprueft_am is None


def test_profiles_verweisen_auf_vorhandene_katalog_ids() -> None:
    config = load_model_config()
    for profil in config.profiles.values():
        for modell_id in profil.model_ids:
            assert config.models[modell_id].id == modell_id


def test_unverifizierte_faehigkeit_wird_nicht_gewaehlt() -> None:
    config = load_model_config()
    # Vision ist im Platzhalterkatalog bewusst deklariert, aber nicht geprüft.
    assert config.models["platzhalter-free-bild"].supports_vision is True
    assert config.candidates("free_vision", requires=frozenset({"vision"})) == []


def test_text_ohne_faehigkeitsanforderung_ist_erlaubt() -> None:
    config = load_model_config()
    kandidaten = config.candidates("free_fast")
    assert [kandidat.id for kandidat in kandidaten] == ["platzhalter-free-schnell"]


def test_verifizierte_faehigkeit_wird_gewaehlt() -> None:
    config = ModelConfig(
        providers={},
        models={"platzhalter-modell": _modell()},
        profiles={},
        routing=load_model_config().routing,
    )
    kandidaten = config.candidates_for_models(
        ("platzhalter-modell",), requires=frozenset({"vision", "tools", "json"})
    )
    assert [kandidat.id for kandidat in kandidaten] == ["platzhalter-modell"]


def test_fehlende_faehigkeit_bleibt_ohne_kandidaten() -> None:
    config = ModelConfig(
        providers={},
        models={"platzhalter-modell": _modell(supports_vision=False)},
        profiles={},
        routing=load_model_config().routing,
    )
    assert (
        config.candidates_for_models(("platzhalter-modell",), requires=frozenset({"vision"}))
        == []
    )


def test_profil_mit_fallback_verweist_auf_bezahltes_profil() -> None:
    config = load_model_config()
    fallback = config.fallback_profile("free_fast")
    assert fallback == "deepseek_flash"
    assert config.candidates(fallback)[0].is_free is False


def test_kaputte_konfiguration_wird_abgelehnt() -> None:
    config = load_model_config()
    roh = {
        "providers": {
            "anbieter": {
                "base_url": "https://beispiel.invalid/v1",
                "api_key_setting": "beispiel_api_key",
                "timeout_s": 10,
            }
        },
        "model_catalog": {
            "modell": {
                "provider": "unbekannt",
                "is_free": True,
                "geprueft_am": None,
                "minimaltest_ok": False,
            }
        },
        "profiles": {"profil": {"modelle": ["modell"]}},
        "routing": config.routing.to_mapping(),
    }
    with pytest.raises(CatalogError, match="unbekannt"):
        ModelConfig.from_mapping(roh)


def test_platzhalter_darf_nicht_als_geprueft_gelten() -> None:
    with pytest.raises(CatalogError, match="platzhalter"):
        _modell(platzhalter=True)


def test_geprueft_ohne_datum_wird_abgelehnt() -> None:
    with pytest.raises(CatalogError, match="geprueft_am"):
        _modell(geprueft_am=None)


def test_float_preis_wird_abgelehnt() -> None:
    config = load_model_config()
    roh = {
        "providers": {
            "anbieter": {
                "base_url": "https://beispiel.invalid/v1",
                "api_key_setting": "beispiel_api_key",
                "timeout_s": 10,
            }
        },
        "model_catalog": {
            "modell": {
                "provider": "anbieter",
                "is_free": True,
                "geprueft_am": None,
                "minimaltest_ok": False,
                "context_window": 8192,
                "max_output_tokens": 1024,
                "preis": {"eingabe_usd_pro_1m": 0.1},
            }
        },
        "profiles": {"profil": {"modelle": ["modell"]}},
        "routing": config.routing.to_mapping(),
    }
    with pytest.raises(CatalogError, match="Text"):
        ModelConfig.from_mapping(roh)


# -- Aufgabenklassen (E5b, T1) -------------------------------------------
def test_platzhalterkatalog_hat_alle_aufgabenklassen() -> None:
    config = load_model_config()
    assert tuple(config.routing.aufgabenklassen) == KLASSEN
    for name in KLASSEN:
        klasse = config.aufgabenklasse(name)
        assert klasse.name == name
        assert klasse.erste_wahl in config.profiles
        assert klasse.fallback in config.profiles or klasse.fallback in (
            "pausieren",
            "manuell",
        )


def test_aufgabenklasse_kennt_forderungen_und_fallbackart() -> None:
    config = load_model_config()
    assert config.aufgabenklasse("bildanalyse").braucht == ("vision",)
    assert config.aufgabenklasse("recherche_komplex").pausiert is True
    assert config.aufgabenklasse("architektur").manuell is True
    assert config.aufgabenklasse("recherche_komplex").fallback_profil is None
    assert config.aufgabenklasse("klassifizierung").fallback_profil == "deepseek_flash"
    assert config.aufgabenklasse("klassifizierung").braucht == ()


def test_unbekannte_aufgabenklasse_ist_ein_klarer_fehler() -> None:
    with pytest.raises(CatalogError, match="Unbekannte Aufgabenklasse"):
        load_model_config().aufgabenklasse("gibt_es_nicht")


def _basis_roh(config: ModelConfig, klassen: object) -> dict:
    routing = config.routing.to_mapping()
    routing["aufgabenklassen"] = klassen
    routing["bezahlter_fallback"] = {}
    return {
        "providers": {
            "anbieter": {
                "base_url": "https://beispiel.invalid/v1",
                "api_key_setting": "beispiel_api_key",
                "timeout_s": 10,
            }
        },
        "model_catalog": {
            "frei": {
                "provider": "anbieter",
                "is_free": True,
                "geprueft_am": None,
                "minimaltest_ok": False,
                "context_window": 8192,
                "max_output_tokens": 1024,
            },
            "bezahlt": {
                "provider": "anbieter",
                "is_free": False,
                "geprueft_am": None,
                "minimaltest_ok": False,
                "context_window": 8192,
                "max_output_tokens": 1024,
            },
        },
        "profiles": {"frei_profil": {"modelle": ["frei"]}, "bezahlt_profil": {"modelle": ["bezahlt"]}},
        "routing": routing,
    }


def test_klasse_mit_unbekanntem_profil_wird_abgelehnt() -> None:
    config = load_model_config()
    roh = _basis_roh(
        config, {"test": {"erste_wahl": "fehlt", "fallback": "bezahlt_profil"}}
    )
    with pytest.raises(CatalogError, match="erste_wahl"):
        ModelConfig.from_mapping(roh)


def test_klasse_mit_unbekanntem_fallback_wort_wird_abgelehnt() -> None:
    config = load_model_config()
    roh = _basis_roh(
        config, {"test": {"erste_wahl": "frei_profil", "fallback": "irgendwas"}}
    )
    with pytest.raises(CatalogError, match="fallback"):
        ModelConfig.from_mapping(roh)


def test_klasse_mit_unbekannter_faehigkeit_wird_abgelehnt() -> None:
    config = load_model_config()
    roh = _basis_roh(
        config,
        {"test": {"erste_wahl": "frei_profil", "fallback": "bezahlt_profil", "braucht": ["hellsehen"]}},
    )
    with pytest.raises(CatalogError, match="hellsehen"):
        ModelConfig.from_mapping(roh)


def test_aufgabenklassen_sind_pflicht() -> None:
    config = load_model_config()
    roh = _basis_roh(config, None)
    del roh["routing"]["aufgabenklassen"]
    with pytest.raises(CatalogError, match="aufgabenklassen"):
        ModelConfig.from_mapping(roh)


def test_klasse_darf_bezahlte_erste_wahl_haben() -> None:
    config = load_model_config()
    roh = _basis_roh(
        config, {"test": {"erste_wahl": "bezahlt_profil", "fallback": "pausieren"}}
    )
    geladen = ModelConfig.from_mapping(roh)
    assert geladen.aufgabenklasse("test").erste_wahl == "bezahlt_profil"
    assert geladen.aufgabenklasse("test").pausiert is True


# -- Denk-Aufwand (E5c, T1) ----------------------------------------------
def test_denk_kontrolle_ist_im_katalog_standardmaessig_aus() -> None:
    config = load_model_config()
    assert config.models["platzhalter-free-schnell"].supports_reasoning_control is False
    assert config.models["platzhalter-free-denken"].supports_reasoning_control is True


def test_denk_wert_wird_geladen_und_standard_ist_standard() -> None:
    config = load_model_config()
    assert config.aufgabenklasse("klassifizierung").denken == "aus"
    assert config.aufgabenklasse("recherche_komplex").denken == "niedrig"
    assert config.aufgabenklasse("zusammenfassung_einfach").denken == "standard"


def test_denk_wert_steht_in_der_rohform() -> None:
    konfiguration = load_model_config()
    roh = konfiguration.routing.to_mapping()["aufgabenklassen"]
    assert roh["klassifizierung"]["denken"] == "aus"
    assert roh["zusammenfassung_einfach"]["denken"] == "standard"


def test_klasse_mit_unbekanntem_denk_wert_wird_abgelehnt() -> None:
    config = load_model_config()
    roh = _basis_roh(
        config,
        {
            "test": {
                "erste_wahl": "frei_profil",
                "fallback": "bezahlt_profil",
                "denken": "hoch",
            }
        },
    )
    with pytest.raises(CatalogError, match="denken.*hoch"):
        ModelConfig.from_mapping(roh)
