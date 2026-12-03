"""JSON-Logging mit Secret-Redaction (Etappe E1, T3).

Alle Logzeilen werden als JSON geschrieben. Geheimnisse werden vor dem
Schreiben per Regex entfernt, damit sie weder in der Konsole noch in
rotierenden Dateien landen.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

REDACTED = "[REDACTED]"
MAX_REDACT_LAENGE = 32_768

_WERT = r'(?:"[^"]*"|\'[^\']*\'|[^\s,;&}]+)'
_SCHLUESSEL = (
    r'(?i)([A-Za-z0-9_]{0,64}(?:api[_-]?key|password|passwd|pwd|secret|token))"?'
    r"(\s*[:=]\s*)"
    r"(?:" + _WERT + r")"
)

# Reihenfolge: zusammengesetzte Muster vor speziellen Tokenmustern.
_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]+"),
        r"\1 " + REDACTED,
    ),
    (
        re.compile(r"(?i)\b(basic)\s+[A-Za-z0-9+/=]{8,}"),
        r"\1 " + REDACTED,
    ),
    (
        re.compile(r"sk-[A-Za-z0-9][A-Za-z0-9_-]*"),
        "sk-" + REDACTED,
    ),
    (
        re.compile(_SCHLUESSEL),
        r"\1\2" + REDACTED,
    ),
)

# Feldnamen, deren Wert nie geloggt wird, egal wie er aussieht.
_SENSITIVE_KEY = re.compile(
    r"(?i)(api[_-]?key|password|passwd|pwd|secret|token|authorization|credential|"
    r"database[_-]?url|dsn|cookie|private[_-]?key)"
)

_STANDARD_ATTRS = frozenset(
    {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "taskName",
        "message",
        "asctime",
    }
)


_WORTGRENZE = re.compile(r"(\s+)")


def _redact_url_wort(wort: str) -> str:
    """Maskiert ``scheme://nutzer:passwort@host`` in einem Wort (linear, ohne Backtracking).

    Alles zwischen dem ersten ``:`` nach dem Nutzer und dem **letzten** ``@`` im Wort
    gilt als Passwort. Das ist absichtlich großzügig: lieber zu viel als zu wenig maskieren.
    """
    i = wort.find("://")
    if i < 1:
        return wort
    beginn = i + 3
    at = wort.rfind("@")
    if at < beginn:
        return wort
    userinfo = wort[beginn:at]
    doppelpunkt = userinfo.find(":")
    if doppelpunkt < 0:
        return wort
    return wort[: beginn + doppelpunkt + 1] + REDACTED + wort[at:]


def _redact_urls(text: str) -> str:
    teile = _WORTGRENZE.split(text)
    # Ungerade Indizes sind die Trenner (Leerraum), gerade die Wörter.
    for k in range(0, len(teile), 2):
        if "://" in teile[k]:
            teile[k] = _redact_url_wort(teile[k])
    return "".join(teile)


def _kuerzen(text: str) -> str:
    """Kürzt nur an einer Wortgrenze, damit kein Geheimnis in der Mitte durchschnitten wird.

    Gibt es innerhalb der Grenze keinen Leerraum, wird der Text vollständig verworfen.
    """
    if len(text) <= MAX_REDACT_LAENGE:
        return text
    schnitt = max(
        text.rfind(" ", 0, MAX_REDACT_LAENGE),
        text.rfind("\n", 0, MAX_REDACT_LAENGE),
        text.rfind("\t", 0, MAX_REDACT_LAENGE),
    )
    if schnitt <= 0:
        return "[gekürzt]"
    return text[:schnitt] + " …[gekürzt]"


def redact(text: str) -> str:
    """Entfernt bekannte Geheimnismuster aus einem Text.

    Sehr lange Texte werden vorher an einer Wortgrenze gekürzt (Schutz gegen
    Rechenzeit-Angriffe auf die Muster).
    """
    text = _kuerzen(text)
    text = _redact_urls(text)
    for muster, ersatz in _SECRET_PATTERNS:
        text = muster.sub(ersatz, text)
    return text


def _redact_value(value: Any, key: str | None = None) -> Any:
    """Entfernt Geheimnisse rekursiv; sensible Feldnamen verdecken den ganzen Wert."""
    if key is not None and _SENSITIVE_KEY.search(key):
        return REDACTED
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, (bytes, bytearray)):
        return redact(bytes(value).decode("utf-8", errors="replace"))
    if isinstance(value, dict):
        return {k: _redact_value(inhalt, str(k)) for k, inhalt in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_redact_value(inhalt) for inhalt in value]
    # Unbekannte Objekte: als Text darstellen und filtern, nie roh serialisieren.
    return redact(str(value))


def redact_value(value: Any, key: str | None = None) -> Any:
    """Öffentliche Hülle für rekursive Redaction (Audit, Dashboard).

    Sensible Feldnamen verdecken den ganzen Wert; verschachtelte Strukturen
    werden rekursiv gefiltert.
    """
    return _redact_value(value, key)


class JsonFormatter(logging.Formatter):
    """Formatiert Log-Einträge als eine JSON-Zeile."""

    def format(self, record: logging.LogRecord) -> str:
        daten: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact(record.getMessage()),
        }
        if record.exc_info:
            daten["exception"] = redact(self.formatException(record.exc_info))
        if record.stack_info:
            daten["stack"] = redact(record.stack_info)

        for key, wert in record.__dict__.items():
            if key in _STANDARD_ATTRS or key.startswith("_"):
                continue
            daten[key] = _redact_value(wert, key)

        return json.dumps(daten, ensure_ascii=False, default=str)


def setup_logging(
    level: int | str = logging.INFO,
    log_file: str | Path | None = "logs/aurora.log",
    *,
    max_bytes: int = 5_000_000,
    backup_count: int = 5,
    console: bool = True,
    logger_name: str = "aurora",
) -> logging.Logger:
    """Konfiguriert JSON-Logging auf Konsole und/oder rotierender Datei.

    Die Rotation ist über ``max_bytes`` und ``backup_count`` einstellbar.
    """
    logger = logging.getLogger(logger_name)
    logger.setLevel(level)
    logger.propagate = False

    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)

    formatter = JsonFormatter()

    if console:
        konsole = logging.StreamHandler()
        konsole.setFormatter(formatter)
        logger.addHandler(konsole)

    if log_file is not None:
        pfad = Path(log_file)
        pfad.parent.mkdir(parents=True, exist_ok=True)
        datei = RotatingFileHandler(
            pfad,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        datei.setFormatter(formatter)
        logger.addHandler(datei)

    return logger
