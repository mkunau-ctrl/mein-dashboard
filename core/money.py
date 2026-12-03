"""Geldbeträge (Etappe E3).

Alle Beträge werden intern als ganze Cent (``int``) geführt. Öffentliche
Schnittstellen nehmen EUR als ``Decimal`` oder Text entgegen; ``float`` wird
abgelehnt, weil schon die Umwandlung Rundungsfehler einführen kann.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")


def eur_to_cents(wert: Decimal | int | str, *, feld: str = "Betrag") -> int:
    """Wandelt EUR exakt in ganze Cent um (kaufmännisch gerundet).

    ``int`` wird als ganze EUR gelesen (nicht als Cent), damit ein
    versehentliches Vertauschen der Einheiten nicht unbemerkt bleibt.
    """
    if isinstance(wert, bool) or isinstance(wert, float):
        raise TypeError(f"{feld} muss Decimal, int oder str sein, nicht {type(wert).__name__}")
    if isinstance(wert, Decimal):
        zahl = wert
    elif isinstance(wert, str):
        try:
            zahl = Decimal(wert)
        except InvalidOperation as fehler:
            raise ValueError(f"{feld}: ungültige Dezimalzahl {wert!r}") from fehler
    elif isinstance(wert, int):
        zahl = Decimal(wert)
    else:
        raise TypeError(f"{feld} muss Decimal, int oder str sein, nicht {type(wert).__name__}")
    if not zahl.is_finite():
        raise ValueError(f"{feld} muss eine endliche Zahl sein")
    return int((zahl * 100).to_integral_value(rounding=ROUND_HALF_UP))


def cents_to_eur(cents: int) -> Decimal:
    """Ganze Cent als EUR mit zwei Nachkommastellen."""
    if isinstance(cents, bool) or not isinstance(cents, int):
        raise TypeError("cents muss int sein")
    return (Decimal(cents) / 100).quantize(CENT)
