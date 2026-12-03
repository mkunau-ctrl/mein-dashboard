"""Tests für die Konfiguration (Etappe E1, T2)."""

from __future__ import annotations

import json

from core.config import Settings, mask_secret

GEHEIMWERTE = {
    "database_url": "postgresql://aurora:streng-geheim@db:5432/aurora",
    "openrouter_api_key": "sk-or-v1-abcdef1234",
    "deepseek_api_key": "sk-ds-9999wxyz",
    "aurora_api_token": "token-abc-123456",
}


def _settings(**kwargs: str) -> Settings:
    return Settings(_env_file=None, **kwargs)  # type: ignore[arg-type]


def test_laedt_werte_aus_umgebung(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", GEHEIMWERTE["database_url"])
    monkeypatch.setenv("OPENROUTER_API_KEY", GEHEIMWERTE["openrouter_api_key"])
    monkeypatch.setenv("DEEPSEEK_API_KEY", GEHEIMWERTE["deepseek_api_key"])
    monkeypatch.setenv("AURORA_API_TOKEN", GEHEIMWERTE["aurora_api_token"])
    monkeypatch.setenv("AURORA_BUDGET_EUR", "25")

    settings = Settings(_env_file=None)

    assert settings.database_url.get_secret_value() == GEHEIMWERTE["database_url"]
    assert settings.openrouter_api_key.get_secret_value() == GEHEIMWERTE["openrouter_api_key"]
    assert settings.deepseek_api_key.get_secret_value() == GEHEIMWERTE["deepseek_api_key"]
    assert settings.aurora_api_token.get_secret_value() == GEHEIMWERTE["aurora_api_token"]
    assert settings.aurora_budget_eur == 25.0


def test_laedt_werte_aus_dotenv_datei(tmp_path) -> None:
    env_datei = tmp_path / ".env"
    env_datei.write_text(
        "OPENROUTER_API_KEY=sk-or-v1-testdatei01\nAURORA_BUDGET_EUR=25\n",
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_datei)  # type: ignore[arg-type]

    assert settings.openrouter_api_key.get_secret_value() == "sk-or-v1-testdatei01"
    assert settings.aurora_budget_eur == 25.0


def test_standardwerte_ohne_umgebung(monkeypatch) -> None:
    for name in (*GEHEIMWERTE, "AURORA_BUDGET_EUR"):
        monkeypatch.delenv(name, raising=False)

    settings = Settings(_env_file=None)

    assert settings.database_url.get_secret_value() == ""
    assert settings.aurora_budget_eur == 25.0


def test_mask_secret_format() -> None:
    assert mask_secret("sk-or-v1-abcdef1234") == "sk-…1234"
    assert mask_secret("sk-test-abcd") == "sk-…abcd"
    assert mask_secret("") == ""
    assert mask_secret("kurz") == "…"


def test_safe_dump_maskiert_schluesselwerte() -> None:
    settings = _settings(**GEHEIMWERTE)

    dump = settings.safe_dump()

    assert dump["openrouter_api_key"] == "sk-…1234"
    assert dump["deepseek_api_key"] == "sk-…wxyz"
    assert dump["aurora_api_token"] == "tok…3456"
    assert dump["database_url"] == "pos…rora"
    assert dump["aurora_budget_eur"] == 25.0


def test_kein_klartext_in_repr_str_und_safe_dump() -> None:
    settings = _settings(**GEHEIMWERTE)

    ausgaben = [
        repr(settings),
        str(settings),
        json.dumps(settings.safe_dump(), ensure_ascii=False),
        json.dumps(settings.model_dump(mode="json"), ensure_ascii=False),
    ]

    for ausgabe in ausgaben:
        for wert in GEHEIMWERTE.values():
            assert wert not in ausgabe, f"Klartext in Ausgabe: {ausgabe}"
