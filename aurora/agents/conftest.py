"""Agententests dürfen nie die echte ``config/`` laden (E7).

Wie in ``tests/conftest.py`` zeigen die Standardpfade auf die
Platzhalter-Konfiguration. Agententests bauen ihre Router-Konfiguration
zusätzlich selbst; diese Sperre ist die zweite Sicherung.
"""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _platzhalter_konfiguration(monkeypatch: pytest.MonkeyPatch) -> None:
    import gateway.model_catalog as katalog
    import gateway.pricing as preise

    fixtures = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
    monkeypatch.setattr(katalog, "STANDARD_PFAD", fixtures / "models_platzhalter.yaml")
    monkeypatch.setattr(preise, "STANDARD_PFAD", fixtures / "pricing_platzhalter.yaml")
