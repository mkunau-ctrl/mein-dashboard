"""Ergänzende Sicherheitsprüfungen (Etappe E8).

Alles hier ist ein **Hinweis**: Diese Funktionen liefern Funde und Urteile,
ersetzen aber keine technische Prüfung des Cores.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import PurePosixPath

from core.secrets_scan import scan_text

RISIKO_WURZELN = frozenset({"config", "core", "infrastructure"})
RISIKO_NAMEN = frozenset({".env", ".env.local", "permissions.yaml"})


def secret_funde(text: str) -> tuple[str, ...]:
    """Fundstellen als redigierte Hinweise (nie der Klartext)."""
    return tuple(
        f"secret:{fund.kind}:Zeile {fund.line}:{fund.preview}"
        for fund in scan_text(text)
    )


def pfad_funde(pfad: str) -> tuple[str, ...]:
    """Sicherheits-/Systemkonfiguration als riskanter Schreibpfad."""
    text = pfad.strip().replace("\\", "/")
    relativ = PurePosixPath(text)
    if any(teil == ".." for teil in relativ.parts):
        return (f"riskanter Pfad (Ausbruch): {pfad}",)
    teile = tuple(teil.lower() for teil in relativ.parts)
    if teile and teile[0] in RISIKO_WURZELN:
        return (f"riskanter Systempfad: {pfad}",)
    if any(teil in RISIKO_NAMEN or "permission" in teil for teil in teile):
        return (f"riskanter Pfad (Berechtigungen/Secrets): {pfad}",)
    return ()


def audit_funde(ereignisse: Sequence[Mapping[str, object]]) -> tuple[str, ...]:
    """Auffällige Audit-Einträge: abgelehnte oder ungewöhnliche Aktionen."""
    funde: list[str] = []
    for ereignis in ereignisse:
        ergebnis = str(ereignis.get("result", "")).lower()
        aktion = str(ereignis.get("action", "")).lower()
        if ergebnis in {"denied", "abgelehnt", "fehler"} or aktion in {
            "permissions",
            "budget",
        }:
            funde.append(
                "audit: actor={actor} action={action} result={result}".format(
                    actor=ereignis.get("actor", "?"),
                    action=ereignis.get("action", "?"),
                    result=ereignis.get("result", "?"),
                )
            )
    return tuple(funde)
