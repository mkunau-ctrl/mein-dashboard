"""Werkzeuge für die visuelle Prüfung (Etappe E8).

Ein Bildmodell zählt nur, wenn der Katalog ``supports_vision`` **und** einen
bestandenen Minimaltest (``minimaltest_ok``) belegt. Eine bloße
Fähigkeitsangabe genügt nicht.
"""

from __future__ import annotations

from collections.abc import Sequence

from gateway.model_catalog import CatalogModel, ModelConfig

MANUELL_ZU_PRUEFEN = "manuell_zu_pruefen"


def vision_kandidaten(config: ModelConfig, profile: str) -> list[CatalogModel]:
    """Modelle des Profils mit verifiziertem Bildinput (keine Vermutungen)."""
    return config.candidates(profile, requires=("vision",))


def verifiziertes_vision_modell(modell: CatalogModel) -> bool:
    """``True`` nur bei deklarierter Bildfähigkeit und bestandenem Test."""
    return modell.supports_vision and modell.minimaltest_ok


def manuell_zu_pruefen(profil: str) -> dict[str, object]:
    """Strukturierte Markierung für die Aufgabe (kein Modellaufruf)."""
    return {
        "status": MANUELL_ZU_PRUEFEN,
        "profil": profil,
        "grund": "kein Modell mit verifiziertem Bildinput verfügbar",
    }


def finde_verifizierte(reihenfolge: Sequence[CatalogModel]) -> CatalogModel | None:
    """Erstes verifiziertes Bildmodell in der übergebenen Reihenfolge."""
    return next((modell for modell in reihenfolge if verifiziertes_vision_modell(modell)), None)
