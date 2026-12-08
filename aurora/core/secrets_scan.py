"""Suche nach Schlüsselmustern in Text und Dateien (Etappe E4, T5).

Gedacht für den Security-Agenten und ein Pre-Commit-Skript. Die Vorschau
enthält nie den vollständigen Fund; sie wird zusätzlich durch die Redaction
aus Etappe E1 gefiltert. Überlappende Muster werden nur einmal gemeldet.

Aufruf als Skript::

    python -m core.secrets_scan DATEI [DATEI ...]

Exitcode 1, sobald ein Fund vorliegt – so lässt sich das Skript in Hooks
einbinden.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from core.logging import redact

# Reihenfolge: spezifische Muster vor allgemeinen. Alle Beispiele erfunden.
_MUSTER: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{16,}\b")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("bearer_token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{16,}")),
    (
        "password_assignment",
        re.compile(
            r"(?i)\b(password|passwd|pwd|api[_-]?key|secret|token)\s*[:=]\s*"
            r"['\"]?[^\s'\"]{6,}"
        ),
    ),
)


@dataclass(frozen=True, slots=True)
class SecretFinding:
    kind: str
    start: int
    end: int
    line: int
    preview: str


def _preview(geheimnis: str) -> str:
    redigiert = redact(geheimnis)
    if redigiert != geheimnis:
        return redigiert[:80]
    # Unbekanntes Muster: nur ein kurzer Anfang, nie der ganze Wert.
    return f"{geheimnis[:4]}…" if len(geheimnis) > 8 else "…"


def scan_text(text: str) -> list[SecretFinding]:
    """Sucht Schlüsselmuster in einem Text und liefert Funde ohne Klartext."""
    if not isinstance(text, str):
        raise TypeError("text muss ein str sein")

    funde: list[SecretFinding] = []
    belegt: list[tuple[int, int]] = []
    for art, muster in _MUSTER:
        for treffer in muster.finditer(text):
            start, ende = treffer.span()
            if start == ende:
                continue
            if any(start < belegtes_ende and ende > belegtes_start for belegtes_start, belegtes_ende in belegt):
                continue
            belegt.append((start, ende))
            funde.append(
                SecretFinding(
                    kind=art,
                    start=start,
                    end=ende,
                    line=text.count("\n", 0, start) + 1,
                    preview=_preview(treffer.group(0)),
                )
            )
    funde.sort(key=lambda fund: fund.start)
    return funde


def contains_secret(text: str) -> bool:
    """True, wenn der Text mindestens ein bekanntes Schlüsselmuster enthält."""
    return bool(scan_text(text))


def scan_file(path: str | Path) -> list[SecretFinding]:
    """Scannt eine Textdatei; Binärdateien (mit Nullbyte) werden übersprungen."""
    datei = Path(path)
    rohdaten = datei.read_bytes()
    if b"\x00" in rohdaten:
        return []
    return scan_text(rohdaten.decode("utf-8", errors="replace"))


def main(argv: Sequence[str] | None = None) -> int:
    """Pre-Commit-tauglicher Einstieg; Exitcode 1 bei mindestens einem Fund."""
    parser = argparse.ArgumentParser(description="Suche Schlüsselmuster in Dateien")
    parser.add_argument("paths", nargs="+", help="zu prüfende Dateien")
    args = parser.parse_args(list(argv) if argv is not None else None)

    anzahl = 0
    for pfad in args.paths:
        for fund in scan_file(pfad):
            anzahl += 1
            print(f"{pfad}:{fund.line}: {fund.kind} {fund.preview}")
    return 1 if anzahl else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
