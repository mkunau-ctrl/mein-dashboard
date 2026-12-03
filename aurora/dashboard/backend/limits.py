"""Größenprüfung vor dem Lesen eines Anfragekörpers (Schutz gegen Speicher-Angriffe)."""

from __future__ import annotations

from fastapi import Request


def zu_gross(request: Request, limit: int) -> bool:
    """``True``, wenn Content-Length fehlt-fehlerhaft oder größer als ``limit`` ist."""
    wert = request.headers.get("content-length")
    if wert is None:
        return False  # chunked: das spätere len()-Limit greift weiterhin
    try:
        return int(wert) > limit or int(wert) < 0
    except ValueError:
        return True
