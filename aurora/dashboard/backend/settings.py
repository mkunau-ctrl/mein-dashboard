"""Einstellungen der Dashboard-API (Etappe E9, T1).

Sicherheitsrelevante Werte kommen aus der Umgebung und werden als
``SecretStr`` gehalten: Sitzungsgeheimnis und Argon2-Passwort-Hash stehen
nie im Klartext in Code, Logs oder Antworten. Die API bindet ohne
ausdrückliche Container-Freigabe ausschließlich an ``127.0.0.1``.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from pydantic import SecretStr

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
CONTAINER_HOSTS = frozenset({"127.0.0.1", "0.0.0.0"})


def _wahr(wert: str, feld: str) -> bool:
    text = wert.strip().lower()
    if text in {"1", "true", "ja", "yes", "on"}:
        return True
    if text in {"0", "false", "nein", "no", "off"}:
        return False
    raise ValueError(f"{feld} muss ein Wahrheitswert sein (1/0, true/false)")


def _ganzzahl(wert: str, feld: str, *, minimum: int, maximum: int) -> int:
    try:
        zahl = int(wert)
    except (TypeError, ValueError) as fehler:
        raise ValueError(f"{feld} muss eine ganze Zahl sein") from fehler
    if not minimum <= zahl <= maximum:
        raise ValueError(f"{feld} muss zwischen {minimum} und {maximum} liegen")
    return zahl


@dataclass(frozen=True, slots=True)
class ApiSettings:
    """Feste Einstellungen der API; Tests injizieren sie vollständig."""

    session_secret: SecretStr
    admin_password_hash: SecretStr
    host: str = "127.0.0.1"
    port: int = 8000
    cookie_secure: bool = True
    session_max_age_seconds: int = 8 * 3600
    cookie_name: str = "aurora_session"
    csrf_header: str = "x-csrf-token"
    login_max_attempts: int = 5
    login_window_seconds: int = 300
    login_lockout_seconds: int = 900
    # Nur im Container: dort muss auf 0.0.0.0 gelauscht werden, damit die
    # 127.0.0.1-Portfreigabe des Hosts den Dienst erreicht. Nach außen bleibt
    # ausschließlich der Loopback-Port sichtbar.
    container_mode: bool = False

    def __post_init__(self) -> None:
        erlaubte_hosts = CONTAINER_HOSTS if self.container_mode else LOOPBACK_HOSTS
        if self.host not in erlaubte_hosts:
            raise ValueError(
                "API darf nur an Loopback binden (127.0.0.1); "
                "0.0.0.0 nur mit ausdrücklichem Container-Modus"
            )
        if not 1 <= self.port <= 65535:
            raise ValueError("port muss zwischen 1 und 65535 liegen")
        if not self.session_secret or not self.session_secret.get_secret_value():
            raise ValueError("session_secret darf nicht leer sein")
        if not self.admin_password_hash or not self.admin_password_hash.get_secret_value():
            raise ValueError("admin_password_hash darf nicht leer sein")
        if not self.admin_password_hash.get_secret_value().startswith("$argon2"):
            raise ValueError(
                "admin_password_hash muss ein Argon2-Hash sein; Klartext ist nicht erlaubt"
            )
        if self.session_max_age_seconds <= 0:
            raise ValueError("session_max_age_seconds muss positiv sein")
        if self.login_max_attempts <= 0:
            raise ValueError("login_max_attempts muss positiv sein")
        if self.login_window_seconds <= 0 or self.login_lockout_seconds <= 0:
            raise ValueError("Login-Zeitfenster und Sperrdauer müssen positiv sein")

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> ApiSettings:
        """Liest die Konfiguration aus der Umgebung.

        Fehlende Pflichtvariablen werden mit ihrem **Namen** gemeldet, nie
        mit einem Wert.
        """
        werte = os.environ if environ is None else environ
        fehlend = [
            name
            for name in ("AURORA_SESSION_SECRET", "AURORA_ADMIN_PASSWORD_HASH")
            if not werte.get(name)
        ]
        if fehlend:
            raise RuntimeError(
                "Pflichtvariablen fehlen: " + ", ".join(fehlend)
            )

        return cls(
            session_secret=SecretStr(werte["AURORA_SESSION_SECRET"]),
            admin_password_hash=SecretStr(werte["AURORA_ADMIN_PASSWORD_HASH"]),
            host=werte.get("AURORA_API_HOST", "127.0.0.1"),
            port=_ganzzahl(
                werte.get("AURORA_API_PORT", "8000"),
                "AURORA_API_PORT",
                minimum=1,
                maximum=65535,
            ),
            cookie_secure=_wahr(
                werte.get("AURORA_COOKIE_SECURE", "1"), "AURORA_COOKIE_SECURE"
            ),
            session_max_age_seconds=_ganzzahl(
                werte.get("AURORA_SESSION_MAX_AGE", str(8 * 3600)),
                "AURORA_SESSION_MAX_AGE",
                minimum=60,
                maximum=7 * 24 * 3600,
            ),
            login_max_attempts=_ganzzahl(
                werte.get("AURORA_LOGIN_MAX_ATTEMPTS", "5"),
                "AURORA_LOGIN_MAX_ATTEMPTS",
                minimum=1,
                maximum=100,
            ),
            login_window_seconds=_ganzzahl(
                werte.get("AURORA_LOGIN_WINDOW", "300"),
                "AURORA_LOGIN_WINDOW",
                minimum=10,
                maximum=86_400,
            ),
            login_lockout_seconds=_ganzzahl(
                werte.get("AURORA_LOGIN_LOCKOUT", "900"),
                "AURORA_LOGIN_LOCKOUT",
                minimum=10,
                maximum=86_400,
            ),
            container_mode=_wahr(
                werte.get("AURORA_API_CONTAINER", "0"), "AURORA_API_CONTAINER"
            ),
        )
