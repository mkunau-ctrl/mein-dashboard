"""Konfiguration aus Umgebung und ``.env`` (Etappe E1, T2).

Geheime Werte werden als ``SecretStr`` gehalten und nur maskiert ausgegeben.
Klarwerte verlassen dieses Modul nur über ``get_secret_value()`` an der Stelle,
die sie tatsächlich braucht (z. B. Datenbankverbindung).
"""

from __future__ import annotations

from typing import Any

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


def mask_secret(value: str) -> str:
    """Kürzt einen geheimen Wert auf Präfix und letzte vier Zeichen.

    Beispiel: ``sk-or-v1-abcdef1234`` wird zu ``sk-…1234``.
    """
    if not value:
        return ""
    if len(value) <= 8:
        return "…"
    return f"{value[:3]}…{value[-4:]}"


class Settings(BaseSettings):
    """Einstellungen aus Umgebungsvariablen bzw. ``.env``.

    Feldnamen entsprechen den Variablennamen in Kleinschreibung
    (``OPENROUTER_API_KEY`` -> ``openrouter_api_key``).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="",
        case_sensitive=False,
        extra="ignore",
    )

    database_url: SecretStr = SecretStr("")
    openrouter_api_key: SecretStr = SecretStr("")
    deepseek_api_key: SecretStr = SecretStr("")
    aurora_api_token: SecretStr = SecretStr("")
    aurora_budget_eur: float = Field(default=25.0, ge=0)

    def safe_dump(self) -> dict[str, Any]:
        """Gibt alle Einstellungen aus, Geheimnisse nur maskiert."""
        daten: dict[str, Any] = {}
        for name in type(self).model_fields:
            wert = getattr(self, name)
            if isinstance(wert, SecretStr):
                daten[name] = mask_secret(wert.get_secret_value())
            else:
                daten[name] = wert
        return daten
