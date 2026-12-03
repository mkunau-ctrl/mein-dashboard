

def test_zu_langes_vorgaengerergebnis_wird_sichtbar_gekuerzt() -> None:
    """Echtlauf: Stilles Abschneiden ließ QA 'abgeschnittene Dokumente' melden; Kürzung muss erkennbar sein."""
    from core.chain import MAX_VORGAENGER_ZEICHEN, _kuerze

    kurz = "a" * 100
    assert _kuerze(kurz) == kurz
    lang = "b" * (MAX_VORGAENGER_ZEICHEN + 500)
    ergebnis = _kuerze(lang)
    assert "gekürzt: 500 weitere Zeichen" in ergebnis
    assert ergebnis.startswith("b" * 100)
