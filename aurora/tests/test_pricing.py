"""Tests für Preiskonfiguration und Kostenberechnung (Etappe E3, T1)."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from gateway.pricing import Pricing, PricingError, UnknownModelError

ROOT = Path(__file__).resolve().parents[1]
PREISE = ROOT / "tests" / "fixtures" / "pricing_platzhalter.yaml"


def _pricing() -> Pricing:
    return Pricing.load(PREISE)


def test_konfiguration_ist_nur_als_platzhalter_markiert() -> None:
    pricing = _pricing()
    assert pricing.geprueft_am is None
    assert "platzhalter" in pricing.quelle.lower()
    assert pricing.modelle, "mindestens ein Platzhaltermodell erwartet"
    for preis in pricing.modelle.values():
        assert preis.platzhalter is True


def test_konfiguration_enthaelt_keine_fliesskommazahlen() -> None:
    """YAML würde unquotierte Preise als float lesen; das ist verboten."""
    daten = yaml.safe_load(PREISE.read_text(encoding="utf-8"))
    werte = [daten["usd_eur"]]
    for eintrag in daten["modelle"].values():
        werte.extend(
            eintrag[name]
            for name in (
                "eingabe_usd_pro_1m",
                "ausgabe_usd_pro_1m",
                "cache_lesen_usd_pro_1m",
            )
        )
    werte.extend(
        daten["unbekanntes_modell"][name]
        for name in ("eingabe_usd_pro_1m", "ausgabe_usd_pro_1m", "cache_lesen_usd_pro_1m")
    )
    assert all(not isinstance(wert, float) for wert in werte)


def test_kosten_je_million_token() -> None:
    pricing = _pricing()
    preis = pricing.preis("platzhalter-gross")
    assert preis.eingabe_usd_pro_1m == Decimal("2.0000")
    # 2 USD * 0.9 = 1.80 EUR = 180 Cent
    assert pricing.cost_cents("platzhalter-gross", tokens_in=1_000_000) == 180
    # 8 USD * 0.9 = 7.20 EUR = 720 Cent
    assert pricing.cost_cents("platzhalter-gross", tokens_out=1_000_000) == 720
    # Cache-Lesetoken haben einen eigenen, günstigeren Preis.
    assert pricing.cost_cents("platzhalter-gross", tokens_cache=1_000_000) == 90


def test_kosten_werden_auf_cent_aufgerundet() -> None:
    pricing = _pricing()
    # (1000*2 + 500*8 + 2000*1)/1e6 = 0.008 USD = 0.0072 EUR = 0.72 Cent
    assert (
        pricing.cost_cents(
            "platzhalter-gross", tokens_in=1000, tokens_out=500, tokens_cache=2000
        )
        == 1
    )
    # Auch ein einzelnes Token kostet mindestens einen Cent.
    assert pricing.cost_cents("platzhalter-klein", tokens_in=1) == 1
    assert pricing.cost_cents("platzhalter-klein") == 0


def test_unbekanntes_modell_nutzt_konservativen_pufferpreis() -> None:
    pricing = _pricing()
    assert pricing.ist_bekannt("platzhalter-klein")
    assert not pricing.ist_bekannt("gibt-es-nicht")
    # Puffer: 15 USD je 1M Eingabetoken * 0.9 = 13.50 EUR = 1350 Cent
    assert pricing.cost_cents("gibt-es-nicht", tokens_in=1_000_000) == 1350


def test_unbekanntes_modell_kann_gesperrt_werden() -> None:
    pricing = replace(_pricing(), unbekannt_aktion="sperre")
    with pytest.raises(UnknownModelError):
        pricing.cost_cents("gibt-es-nicht", tokens_in=10)


def test_negative_tokenzahlen_werden_abgelehnt() -> None:
    pricing = _pricing()
    with pytest.raises(ValueError):
        pricing.cost_cents("platzhalter-klein", tokens_in=-1)


def test_preise_als_float_werden_abgelehnt() -> None:
    daten = {
        "stand": "2026-11-20",
        "geprueft_am": None,
        "quelle": "Platzhalter",
        "usd_eur": 0.9,
        "modelle": {},
        "unbekanntes_modell": {
            "aktion": "puffer",
            "eingabe_usd_pro_1m": "1.0",
            "ausgabe_usd_pro_1m": "1.0",
            "cache_lesen_usd_pro_1m": "1.0",
        },
    }
    with pytest.raises(PricingError):
        Pricing.from_mapping(daten)
