"""Preise je Modell und Kostenberechnung (Etappe E3, T1).

Preise, Währungskurs und Prüfdatum stehen ausschließlich in
``config/pricing.yaml`` – nie im Code. Beträge werden als ``Decimal``
gerechnet und als ganze Cent (``int``) zurückgegeben; ``float`` wird
abgelehnt. Kosten werden auf den nächsten Cent **aufgerundet**, damit das
Budget nie zu knapp reserviert.

Unbekannte Modell-IDs erhalten entweder einen konfigurierten, bewusst teuren
Pufferpreis (``aktion: puffer``) oder werden abgelehnt (``aktion: sperre``).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from types import MappingProxyType
from typing import Any

import yaml

STANDARD_PFAD = Path(__file__).resolve().parents[1] / "config" / "pricing.yaml"
TOKEN_PRO_MILLION = Decimal(1_000_000)
CENT = Decimal("0.01")


class PricingError(ValueError):
    """Ungültige Preiskonfiguration."""


class UnknownModelError(PricingError):
    """Modell-ID unbekannt und Konfiguration erlaubt keinen Pufferpreis."""


def _decimal(wert: Any, feld: str) -> Decimal:
    """Wandelt einen Konfigurationswert exakt in ``Decimal``.

    ``float`` wird abgelehnt, weil bereits das YAML-Parsen Rundungsfehler
    einführen würde; die Konfiguration schreibt Preise deshalb als Text.
    """
    if isinstance(wert, bool) or isinstance(wert, float) or wert is None:
        raise PricingError(f"{feld}: Wert muss eine Dezimalzahl als Text sein, nicht {wert!r}")
    try:
        zahl = Decimal(str(wert))
    except ArithmeticError as fehler:  # pragma: no cover – Decimal(str) ist tolerant
        raise PricingError(f"{feld}: ungültiger Wert {wert!r}") from fehler
    if not zahl.is_finite() or zahl < 0:
        raise PricingError(f"{feld}: Wert muss eine endliche, nichtnegative Zahl sein")
    return zahl


@dataclass(frozen=True, slots=True)
class ModelPrice:
    """Preise je 1 Mio. Token in USD."""

    model_id: str
    eingabe_usd_pro_1m: Decimal
    ausgabe_usd_pro_1m: Decimal
    cache_lesen_usd_pro_1m: Decimal
    platzhalter: bool = True


@dataclass(frozen=True, slots=True)
class Pricing:
    """Geladene Preiskonfiguration."""

    usd_eur: Decimal
    modelle: Mapping[str, ModelPrice]
    unbekannt_aktion: str
    puffer: ModelPrice
    geprueft_am: str | None
    quelle: str
    stand: str

    # -- Laden ---------------------------------------------------------
    @classmethod
    def load(cls, pfad: str | Path | None = None) -> Pricing:
        ziel = Path(pfad) if pfad is not None else STANDARD_PFAD
        with ziel.open(encoding="utf-8") as datei:
            daten = yaml.safe_load(datei)
        if not isinstance(daten, Mapping):
            raise PricingError("pricing.yaml muss eine Zuordnung enthalten")
        return cls.from_mapping(daten)

    @classmethod
    def from_mapping(cls, daten: Mapping[str, Any]) -> Pricing:
        try:
            usd_eur = _decimal(daten["usd_eur"], "usd_eur")
            roh_modelle = daten["modelle"] or {}
            roh_unbekannt = daten["unbekanntes_modell"]
        except KeyError as fehler:
            raise PricingError(f"Pflichtfeld fehlt: {fehler.args[0]}") from fehler
        if not isinstance(roh_modelle, Mapping):
            raise PricingError("modelle muss eine Zuordnung sein")

        modelle: dict[str, ModelPrice] = {}
        for model_id, eintrag in roh_modelle.items():
            if not isinstance(eintrag, Mapping):
                raise PricingError(f"Modell {model_id}: Eintrag muss eine Zuordnung sein")
            modelle[str(model_id)] = ModelPrice(
                model_id=str(model_id),
                eingabe_usd_pro_1m=_decimal(
                    eintrag.get("eingabe_usd_pro_1m"), f"{model_id}.eingabe_usd_pro_1m"
                ),
                ausgabe_usd_pro_1m=_decimal(
                    eintrag.get("ausgabe_usd_pro_1m"), f"{model_id}.ausgabe_usd_pro_1m"
                ),
                cache_lesen_usd_pro_1m=_decimal(
                    eintrag.get("cache_lesen_usd_pro_1m"),
                    f"{model_id}.cache_lesen_usd_pro_1m",
                ),
                platzhalter=bool(eintrag.get("platzhalter", False)),
            )

        if not isinstance(roh_unbekannt, Mapping):
            raise PricingError("unbekanntes_modell muss eine Zuordnung sein")
        aktion = str(roh_unbekannt.get("aktion", "puffer"))
        if aktion not in ("puffer", "sperre"):
            raise PricingError("unbekanntes_modell.aktion muss 'puffer' oder 'sperre' sein")
        puffer = ModelPrice(
            model_id="*unbekannt*",
            eingabe_usd_pro_1m=_decimal(
                roh_unbekannt.get("eingabe_usd_pro_1m"),
                "unbekanntes_modell.eingabe_usd_pro_1m",
            ),
            ausgabe_usd_pro_1m=_decimal(
                roh_unbekannt.get("ausgabe_usd_pro_1m"),
                "unbekanntes_modell.ausgabe_usd_pro_1m",
            ),
            cache_lesen_usd_pro_1m=_decimal(
                roh_unbekannt.get("cache_lesen_usd_pro_1m"),
                "unbekanntes_modell.cache_lesen_usd_pro_1m",
            ),
        )

        geprueft_am = daten.get("geprueft_am")
        return cls(
            usd_eur=usd_eur,
            modelle=MappingProxyType(modelle),
            unbekannt_aktion=aktion,
            puffer=puffer,
            geprueft_am=str(geprueft_am) if geprueft_am is not None else None,
            quelle=str(daten.get("quelle", "")),
            stand=str(daten.get("stand", "")),
        )

    # -- Abfragen ------------------------------------------------------
    def ist_bekannt(self, model_id: str) -> bool:
        return model_id in self.modelle

    def preis(self, model_id: str) -> ModelPrice:
        preis = self.modelle.get(model_id)
        if preis is not None:
            return preis
        if self.unbekannt_aktion == "sperre":
            raise UnknownModelError(f"Unbekanntes Modell und Sperre konfiguriert: {model_id}")
        return self.puffer

    def cost_eur(
        self,
        model_id: str,
        *,
        tokens_in: int = 0,
        tokens_out: int = 0,
        tokens_cache: int = 0,
    ) -> Decimal:
        """Kosten in EUR (auf Cent aufgerundet), exakt als ``Decimal``."""
        return Decimal(self.cost_cents(
            model_id, tokens_in=tokens_in, tokens_out=tokens_out, tokens_cache=tokens_cache
        )) * CENT

    def cost_cents(
        self,
        model_id: str,
        *,
        tokens_in: int = 0,
        tokens_out: int = 0,
        tokens_cache: int = 0,
    ) -> int:
        """Kosten in ganzen Cent, aufgerundet.

        ``tokens_cache`` sind separat gemeldete Cache-Lesetoken; sie sind
        nicht zusätzlich in ``tokens_in`` enthalten.
        """
        for name, wert in (
            ("tokens_in", tokens_in),
            ("tokens_out", tokens_out),
            ("tokens_cache", tokens_cache),
        ):
            if wert < 0:
                raise ValueError(f"{name} darf nicht negativ sein")
        preis = self.preis(model_id)
        usd = (
            Decimal(tokens_in) * preis.eingabe_usd_pro_1m
            + Decimal(tokens_out) * preis.ausgabe_usd_pro_1m
            + Decimal(tokens_cache) * preis.cache_lesen_usd_pro_1m
        ) / TOKEN_PRO_MILLION
        eur = usd * self.usd_eur
        return int((eur / CENT).to_integral_value(rounding=ROUND_CEILING))
