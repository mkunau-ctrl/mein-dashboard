"""Prüft die echten Dateien config/models.yaml und config/pricing.yaml (keine Platzhalter)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import yaml

from gateway.model_catalog import load_model_config
from gateway.pricing import Pricing

CONFIG = Path(__file__).resolve().parents[1] / "config"


def test_modellkonfiguration_laedt_und_ist_kein_platzhalter() -> None:
    config = load_model_config(CONFIG / "models.yaml")
    assert config.models, "Katalog ist leer"
    for modell_id, modell in config.models.items():
        assert not modell_id.startswith("platzhalter"), modell_id
        assert modell.geprueft_am, f"{modell_id}: Prüfdatum fehlt"


def test_jedes_profil_verweist_auf_katalogmodelle() -> None:
    roh = yaml.safe_load((CONFIG / "models.yaml").read_text(encoding="utf-8"))
    katalog = set(roh["model_catalog"])
    for profil, werte in roh["profiles"].items():
        assert werte["modelle"], profil
        for modell_id in werte["modelle"]:
            assert modell_id in katalog, f"{profil}: {modell_id} nicht im Katalog"


def test_kostenlose_modelle_kosten_nichts_und_bezahlte_haben_preise() -> None:
    roh = yaml.safe_load((CONFIG / "models.yaml").read_text(encoding="utf-8"))
    for modell_id, eintrag in roh["model_catalog"].items():
        eingabe = Decimal(eintrag["preis"]["eingabe_usd_pro_1m"])
        ausgabe = Decimal(eintrag["preis"]["ausgabe_usd_pro_1m"])
        if eintrag["is_free"]:
            assert eingabe == 0 and ausgabe == 0, modell_id
        else:
            assert eingabe > 0 and ausgabe > 0, modell_id


def test_preise_decken_alle_katalogmodelle_ab() -> None:
    roh = yaml.safe_load((CONFIG / "models.yaml").read_text(encoding="utf-8"))
    preise = Pricing.load(CONFIG / "pricing.yaml")
    for modell_id in roh["model_catalog"]:
        assert preise.ist_bekannt(modell_id), modell_id


MASTER_KLASSEN = (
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
    "planung",  # Orchestrator (E14), kein Teil der Master-Prompt-Tabelle
)


def test_aufgabenklassen_aus_dem_master_prompt_sind_vorhanden() -> None:
    roh = yaml.safe_load((CONFIG / "models.yaml").read_text(encoding="utf-8"))
    klassen = roh["routing"]["aufgabenklassen"]
    assert set(klassen) == set(MASTER_KLASSEN)
    for name, eintrag in klassen.items():
        assert eintrag["erste_wahl"] in roh["profiles"], name
        fallback = eintrag["fallback"]
        assert fallback in roh["profiles"] or fallback in ("pausieren", "manuell"), name
        for faehigkeit in eintrag.get("braucht") or []:
            assert faehigkeit in ("tools", "json", "vision", "streaming"), name
        assert eintrag.get("denken", "standard") in ("aus", "niedrig", "standard"), name


def test_denk_kontrolle_der_modelle_ist_ein_wahrheitswert() -> None:
    roh = yaml.safe_load((CONFIG / "models.yaml").read_text(encoding="utf-8"))
    for modell_id, eintrag in roh["model_catalog"].items():
        assert isinstance(eintrag.get("supports_reasoning_control", False), bool), modell_id


def test_kein_deepseek_pro_mehr_in_der_konfiguration() -> None:
    for datei in ("models.yaml", "pricing.yaml"):
        text = (CONFIG / datei).read_text(encoding="utf-8").lower()
        assert "deepseek_pro" not in text, datei
        assert "v4-pro" not in text, datei


def test_jede_klasse_hat_eindeutig_freie_oder_bezahlte_erste_wahl() -> None:
    roh = yaml.safe_load((CONFIG / "models.yaml").read_text(encoding="utf-8"))
    for name, eintrag in roh["routing"]["aufgabenklassen"].items():
        modell_ids = roh["profiles"][eintrag["erste_wahl"]]["modelle"]
        frei = {roh["model_catalog"][modell_id]["is_free"] for modell_id in modell_ids}
        assert len(frei) == 1, name


def test_bezahlter_fallback_zeigt_auf_bezahlte_profile() -> None:
    roh = yaml.safe_load((CONFIG / "models.yaml").read_text(encoding="utf-8"))
    for frei, bezahlt in roh["routing"]["bezahlter_fallback"].items():
        assert frei.startswith("free_")
        assert bezahlt in roh["profiles"]
        for modell_id in roh["profiles"][bezahlt]["modelle"]:
            assert roh["model_catalog"][modell_id]["is_free"] is False
