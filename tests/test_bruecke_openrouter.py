"""DeepSeek-Aufruf über OpenRouter mit MockTransport (B2-T2)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import httpx
import pytest

from bruecke.openrouter import (
    MAX_TOKENS_PROMPT,
    MODELL,
    OPENROUTER_URL,
    ModellFehler,
    Nutzungszaehler,
    OpenRouterModell,
    TageslimitErreicht,
)

KEY = "sk-erfunden-nicht-echt"


def _antwort(inhalt: str) -> httpx.Response:
    return httpx.Response(
        200, json={"choices": [{"message": {"content": inhalt}}]}
    )


def _modell(handler, nutzung=None) -> OpenRouterModell:
    return OpenRouterModell(
        KEY,
        transport=httpx.MockTransport(handler),
        nutzung=nutzung,
        schlafen=lambda _sekunden: None,
    )


def test_anfrage_enthaelt_modell_und_schutzoptionen() -> None:
    gesehen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        gesehen.append(request)
        return _antwort("Hallo")

    modell = _modell(handler)
    assert modell.antwort("System", "Nutzer", max_tokens=MAX_TOKENS_PROMPT) == "Hallo"
    assert len(gesehen) == 1
    request = gesehen[0]
    assert str(request.url) == OPENROUTER_URL
    assert request.headers["authorization"] == f"Bearer {KEY}"
    daten = json.loads(request.content)
    assert daten["model"] == MODELL == "deepseek/deepseek-v4-flash"
    assert daten["reasoning"] == {"enabled": False}
    assert daten["provider"] == {"zdr": True, "allow_fallbacks": True}
    assert daten["temperature"] == 0.2
    assert daten["max_tokens"] == MAX_TOKENS_PROMPT
    assert daten["messages"][0] == {"role": "system", "content": "System"}
    assert daten["messages"][1] == {"role": "user", "content": "Nutzer"}


def test_429_wird_einmal_wiederholt() -> None:
    status = [429, 200]
    aufrufe: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        aufrufe.append(1)
        return httpx.Response(status.pop(0)) if len(aufrufe) == 1 else _antwort("ok")

    assert _modell(handler).antwort("s", "n", max_tokens=10) == "ok"
    assert len(aufrufe) == 2


def test_500_zweimal_ergibt_fehler_ohne_geheimnis() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    with pytest.raises(ModellFehler) as fehler:
        _modell(handler).antwort("s", "n", max_tokens=10)
    text = str(fehler.value)
    assert "HTTP 500" in text
    assert KEY not in text and "openrouter" not in text.lower()


def test_400_wird_nicht_wiederholt() -> None:
    aufrufe: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        aufrufe.append(1)
        return httpx.Response(400)

    with pytest.raises(ModellFehler):
        _modell(handler).antwort("s", "n", max_tokens=10)
    assert len(aufrufe) == 1


def test_netzfehler_nennt_nur_die_art() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("kaputt", request=request)

    with pytest.raises(ModellFehler) as fehler:
        _modell(handler).antwort("s", "n", max_tokens=10)
    assert "Netzfehler: ConnectError" in str(fehler.value)
    assert KEY not in str(fehler.value)


def test_kaputte_antwort_wird_abgelehnt() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"kein": "text"})

    with pytest.raises(ModellFehler):
        _modell(handler).antwort("s", "n", max_tokens=10)


def test_tageslimit_zaehlt_und_stoppt_vor_dem_netz(
    tmp_path: Path,
) -> None:
    heute = [date(2026, 11, 22)]
    zaehler = Nutzungszaehler(
        tmp_path / "nutzung.json", limit=2, heute=lambda: heute[0]
    )
    aufrufe: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        aufrufe.append(1)
        return _antwort("ok")

    modell = _modell(handler, nutzung=zaehler)
    modell.antwort("s", "n", max_tokens=10)
    modell.antwort("s", "n", max_tokens=10)
    with pytest.raises(TageslimitErreicht) as fehler:
        modell.antwort("s", "n", max_tokens=10)
    assert str(fehler.value) == "Tageslimit erreicht"
    assert len(aufrufe) == 2
    daten = json.loads((tmp_path / "nutzung.json").read_text(encoding="utf-8"))
    assert daten == {"datum": "2026-11-22", "anzahl": 2}

    heute[0] = date(2026, 11, 23)
    assert modell.antwort("s", "n", max_tokens=10) == "ok"
    assert len(aufrufe) == 3
    assert json.loads(
        (tmp_path / "nutzung.json").read_text(encoding="utf-8")
    ) == {"datum": "2026-11-23", "anzahl": 1}


def test_kaputte_nutzungsdatei_blockiert_nicht(tmp_path: Path) -> None:
    pfad = tmp_path / "nutzung.json"
    pfad.write_text("kein json", encoding="utf-8")
    zaehler = Nutzungszaehler(pfad, limit=1, heute=lambda: date(2026, 11, 22))
    assert zaehler.zaehle() == 1
    with pytest.raises(TageslimitErreicht):
        zaehler.zaehle()
