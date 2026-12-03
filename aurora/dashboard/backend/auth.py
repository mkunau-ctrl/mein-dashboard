"""Anmeldung, Sitzung, CSRF und Login-Sperre (Etappe E9, T1).

* Passwörter werden ausschließlich als Argon2-Hash geprüft; Klartext wird
  nie gespeichert, geloggt oder zurückgegeben.
* Sitzungen sind mit ``itsdangerous`` signiert und laufen ab.
* CSRF-Tokens werden konstantzeitig verglichen.
* Wiederholte Fehlversuche sperren den Client zeitweise (In-Memory).
"""

from __future__ import annotations

import hmac
import secrets
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from core.identity import is_user

SESSION_SALT = "aurora-session"

_PASSWORT_HASHER = PasswordHasher()
# Fester Dummy-Hash: Auch ohne echte Anmeldung wird Argon2 gerechnet, damit
# ein fehlendes Passwort nicht schneller antwortet als ein falsches.
_DUMMY_HASH = _PASSWORT_HASHER.hash("aurora-dummy-nur-fuer-gleiche-rechenzeit")


def hash_password(password: str) -> str:
    """Erzeugt einen Argon2-Hash (für Tests und das Hash-Skript)."""
    if not password:
        raise ValueError("Passwort darf nicht leer sein")
    return _PASSWORT_HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Prüft ein Passwort gegen den Argon2-Hash, ohne Fehler nach außen zu geben."""
    if not isinstance(password, str):
        password = ""
    try:
        return _PASSWORT_HASHER.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        # Auch ein kaputter Hash kostet eine volle Argon2-Prüfung, damit die
        # Antwortzeit nichts über die Konfiguration verrät.
        try:
            _PASSWORT_HASHER.verify(_DUMMY_HASH, password)
        except Exception:  # noqa: BLE001 – nur Rechenzeit, kein Ergebnis
            pass
        return False
    except Exception:  # noqa: BLE001 – kaputter Hash darf nie 500 auslösen
        return False


def secure_compare(a: str, b: str) -> bool:
    """Vergleicht zwei Texte in konstanter Zeit."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


@dataclass(frozen=True, slots=True)
class Session:
    identity: str
    csrf_token: str


class SessionAuth:
    """Erzeugt und prüft signierte Sitzungscookies."""

    def __init__(
        self,
        secret: str,
        *,
        max_age: int,
        salt: str = SESSION_SALT,
    ) -> None:
        if not secret:
            raise ValueError("Sitzungsgeheimnis darf nicht leer sein")
        self._serializer = URLSafeTimedSerializer(secret, salt=salt)
        self._max_age = max_age

    def create(self, identity: str = "user:admin") -> tuple[str, str]:
        """Liefert (Cookie-Wert, CSRF-Token); nur Nutzeridentitäten sind gültig."""
        if not is_user(identity):
            raise ValueError("Sitzung nur für user:-Identitäten")
        csrf_token = secrets.token_urlsafe(32)
        token = self._serializer.dumps({"sub": identity, "csrf": csrf_token})
        return token, csrf_token

    def load(self, token: str | None) -> Session | None:
        """Prüft Signatur und Ablauf; bei jedem Zweifel ``None``."""
        if not token:
            return None
        try:
            daten = self._serializer.loads(token, max_age=self._max_age)
        except (BadSignature, SignatureExpired):
            return None
        except Exception:  # noqa: BLE001 – manipulierte Daten nie durchreichen
            return None
        if not isinstance(daten, dict):
            return None
        identity = daten.get("sub")
        csrf_token = daten.get("csrf")
        if not is_user(identity) or not isinstance(csrf_token, str) or not csrf_token:
            return None
        return Session(identity=identity, csrf_token=csrf_token)

    @staticmethod
    def verify_csrf(session: Session, provided: str | None) -> bool:
        if not provided:
            return False
        return secure_compare(session.csrf_token, provided)


class LoginRateLimiter:
    """Zählt Fehlversuche je Client und sperrt nach einer Obergrenze."""

    def __init__(
        self,
        *,
        max_attempts: int = 5,
        window_seconds: float = 300.0,
        lockout_seconds: float = 900.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_attempts <= 0:
            raise ValueError("max_attempts muss positiv sein")
        if window_seconds <= 0 or lockout_seconds <= 0:
            raise ValueError("Zeitfenster und Sperrdauer müssen positiv sein")
        self._max = max_attempts
        self._window = float(window_seconds)
        self._lockout = float(lockout_seconds)
        self._clock = clock
        self._fehler: dict[str, deque[float]] = {}
        self._gesperrt_bis: dict[str, float] = {}
        self._lock = threading.Lock()

    def retry_after(self, key: str) -> int:
        """Restliche Sperrzeit in Sekunden; ``0`` heißt erlaubt."""
        with self._lock:
            jetzt = self._clock()
            bis = self._gesperrt_bis.get(key)
            if bis is not None and bis > jetzt:
                return max(1, int(round(bis - jetzt)))
            if bis is not None:
                self._gesperrt_bis.pop(key, None)
            self._aufraeumen(key, jetzt)
            return 0

    def record_failure(self, key: str) -> int:
        """Zählt einen Fehlversuch und liefert die Sperrzeit danach."""
        with self._lock:
            jetzt = self._clock()
            self._aufraeumen(key, jetzt)
            fehler = self._fehler.setdefault(key, deque())
            fehler.append(jetzt)
            if len(fehler) >= self._max:
                self._gesperrt_bis[key] = jetzt + self._lockout
                fehler.clear()
                return max(1, int(round(self._lockout)))
            return 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._fehler.pop(key, None)
            self._gesperrt_bis.pop(key, None)

    def _aufraeumen(self, key: str, jetzt: float) -> None:
        fehler = self._fehler.get(key)
        if fehler is None:
            return
        grenze = jetzt - self._window
        while fehler and fehler[0] < grenze:
            fehler.popleft()
        if not fehler:
            self._fehler.pop(key, None)
