"""Postgres-Implementierung des Modellkatalogs (Etappe E5, T2).

Gleicher Vertrag wie ``InMemoryModelCatalogRepository``. Erwartet
``001_schema.sql`` und ``004_model_catalog_erweiterung.sql``. Nur der Chef
führt die ``db``-Tests gegen echtes Postgres aus.
"""

from __future__ import annotations

from datetime import date

import psycopg
from psycopg.rows import dict_row

from gateway.model_catalog import CatalogModel

_SPALTEN = """
    id, provider, is_free, price_in_usd, price_out_usd, price_cache_usd,
    context_window, max_output_tokens, supports_tools, supports_json,
    supports_vision, supports_streaming, geprueft_am, minimaltest_ok,
    rate_limit_hinweis, platzhalter
"""


def _modell_from_row(row: dict) -> CatalogModel:
    geprueft = row["geprueft_am"]
    return CatalogModel(
        id=row["id"],
        provider=row["provider"],
        is_free=row["is_free"],
        context_window=row["context_window"],
        max_output_tokens=row["max_output_tokens"],
        supports_tools=row["supports_tools"],
        supports_json=row["supports_json"],
        supports_vision=row["supports_vision"],
        supports_streaming=row["supports_streaming"],
        geprueft_am=geprueft.isoformat() if isinstance(geprueft, date) else geprueft,
        minimaltest_ok=row["minimaltest_ok"],
        platzhalter=row["platzhalter"],
        rate_limit_hinweis=row["rate_limit_hinweis"] or "",
        price_in_usd=row["price_in_usd"],
        price_out_usd=row["price_out_usd"],
        price_cache_usd=row["price_cache_usd"],
    )


class PostgresModelCatalogRepository:
    """Katalog-Speicher gegen Postgres (ein Datensatz je Modell-ID)."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def _connect(self):
        return psycopg.connect(self._dsn, row_factory=dict_row)

    def close(self) -> None:
        return None

    def upsert_model(self, model: CatalogModel) -> CatalogModel:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                INSERT INTO model_catalog
                    (id, provider, is_free, price_in_usd, price_out_usd,
                     price_cache_usd, context_window, max_output_tokens,
                     supports_tools, supports_json, supports_vision,
                     supports_streaming, geprueft_am, minimaltest_ok,
                     rate_limit_hinweis, platzhalter, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
                ON CONFLICT (id) DO UPDATE SET
                    provider = EXCLUDED.provider,
                    is_free = EXCLUDED.is_free,
                    price_in_usd = EXCLUDED.price_in_usd,
                    price_out_usd = EXCLUDED.price_out_usd,
                    price_cache_usd = EXCLUDED.price_cache_usd,
                    context_window = EXCLUDED.context_window,
                    max_output_tokens = EXCLUDED.max_output_tokens,
                    supports_tools = EXCLUDED.supports_tools,
                    supports_json = EXCLUDED.supports_json,
                    supports_vision = EXCLUDED.supports_vision,
                    supports_streaming = EXCLUDED.supports_streaming,
                    geprueft_am = EXCLUDED.geprueft_am,
                    minimaltest_ok = EXCLUDED.minimaltest_ok,
                    rate_limit_hinweis = EXCLUDED.rate_limit_hinweis,
                    platzhalter = EXCLUDED.platzhalter,
                    updated_at = now()
                RETURNING {_SPALTEN}
                """,
                (
                    model.id,
                    model.provider,
                    model.is_free,
                    model.price_in_usd,
                    model.price_out_usd,
                    model.price_cache_usd,
                    model.context_window,
                    model.max_output_tokens,
                    model.supports_tools,
                    model.supports_json,
                    model.supports_vision,
                    model.supports_streaming,
                    model.geprueft_am,
                    model.minimaltest_ok,
                    model.rate_limit_hinweis,
                    model.platzhalter,
                ),
            )
            row = cur.fetchone()
            if row is None:  # pragma: no cover
                raise RuntimeError("Katalogeintrag konnte nicht gespeichert werden")
            return _modell_from_row(row)

    def get_model(self, model_id: str) -> CatalogModel | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(f"SELECT {_SPALTEN} FROM model_catalog WHERE id = %s", (model_id,))
            row = cur.fetchone()
            return _modell_from_row(row) if row is not None else None

    def list_models(self) -> list[CatalogModel]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(f"SELECT {_SPALTEN} FROM model_catalog ORDER BY id")
            return [_modell_from_row(row) for row in cur.fetchall()]
