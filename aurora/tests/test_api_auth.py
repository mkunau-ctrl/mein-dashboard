"""Sicherheitsbausteine der API (Etappe E9, T1).

Geprüft werden Sitzungs-Signatur, CSRF-Vergleich, Argon2-Prüfung,
Login-Sperre und die Bindung an Loopback. Alles ohne Netz und ohne echte
Zugangsdaten.
"""

from __future__ import annotations

import pytest
from pydantic import SecretStr

from dashboard.backend.auth import (
    LoginRateLimiter,
    SessionAuth,
    hash_password,
    secure_compare,
    verify_password,
)
from dashboard.backend.settings import ApiSettings


def test_session_ist_signiert_und_csrf_kommt_zurueck() -> None:
    auth = SessionAuth("test-geheim-nicht-echt", max_age=3600)
    token, csrf = auth.create()

    sitzung = auth.load(token)
    assert sitzung is not None
    assert sitzung.identity == "user:admin"
    assert sitzung.csrf_token == csrf
    assert auth.verify_csrf(sitzung, csrf) is True
    assert auth.verify_csrf(sitzung, csrf + "x") is False


def test_manipuliertes_cookie_wird_abgelehnt() -> None:
    auth = SessionAuth("test-geheim-nicht-echt", max_age=3600)
    token, _ = auth.create()

    assert auth.load(token + "a") is None
    assert auth.load("voellig-ungueltig") is None


def test_fremdes_geheimnis_erzeugt_keine_gueltige_sitzung() -> None:
    erzeuger = SessionAuth("geheim-a", max_age=3600)
    pruefer = SessionAuth("geheim-b", max_age=3600)
    token, _ = erzeuger.create()

    assert pruefer.load(token) is None


def test_nur_nutzeridentitaeten_werden_als_sitzung_akzeptiert() -> None:
    auth = SessionAuth("test-geheim-nicht-echt", max_age=3600)

    with pytest.raises(ValueError):
        auth.create("agent:ceo")

    # Auch ein von außen signierter Agenten-Eintrag wird beim Laden abgewiesen.
    token = auth._serializer.dumps({"sub": "agent:ceo", "csrf": "x"})  # noqa: SLF001
    assert auth.load(token) is None


def test_csrf_vergleich_ist_konstantzeitig_implementiert() -> None:
    assert secure_compare("abc", "abc") is True
    assert secure_compare("abc", "abd") is False
    assert secure_compare("abc", "ab") is False
    assert secure_compare("", "") is True


def test_argon2_hash_enthaelt_kein_klartext_passwort() -> None:
    geheim = "nur-ein-test-passwort"
    geprueft = hash_password(geheim)

    assert geheim not in geprueft
    assert geprueft.startswith("$argon2")
    assert verify_password(geprueft, geheim) is True
    assert verify_password(geprueft, "falsch") is False
    assert verify_password("kein-gueltiger-hash", geheim) is False


class _FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def weiter(self, sekunden: float) -> None:
        self.now += sekunden


def test_login_sperre_nach_fehlversuchen_und_ablauf() -> None:
    uhr = _FakeClock()
    limiter = LoginRateLimiter(
        max_attempts=3,
        window_seconds=60,
        lockout_seconds=120,
        clock=uhr,
    )

    assert limiter.retry_after("127.0.0.1") == 0
    limiter.record_failure("127.0.0.1")
    limiter.record_failure("127.0.0.1")
    assert limiter.retry_after("127.0.0.1") == 0
    limiter.record_failure("127.0.0.1")
    assert limiter.retry_after("127.0.0.1") > 0
    assert limiter.retry_after("anderer-client") == 0

    uhr.weiter(121)
    assert limiter.retry_after("127.0.0.1") == 0


def test_erfolgreicher_login_setzt_zaehler_zurueck() -> None:
    uhr = _FakeClock()
    limiter = LoginRateLimiter(max_attempts=3, window_seconds=60, clock=uhr)

    limiter.record_failure("client")
    limiter.record_failure("client")
    limiter.reset("client")
    limiter.record_failure("client")
    limiter.record_failure("client")
    assert limiter.retry_after("client") == 0


def _settings(**werte: object) -> ApiSettings:
    grundlage: dict[str, object] = {
        "session_secret": SecretStr("test-session-geheim-nicht-echt"),
        "admin_password_hash": SecretStr("$argon2id$v=19$m=1,t=1,p=1$c2FsdA$YQ"),
    }
    grundlage.update(werte)
    return ApiSettings(**grundlage)  # type: ignore[arg-type]


def test_api_bindet_nur_an_loopback() -> None:
    assert _settings().host == "127.0.0.1"
    for host in ("0.0.0.0", "192.168.0.10", "example.org"):
        with pytest.raises(ValueError):
            _settings(host=host)
    # Nur der ausdrückliche Container-Modus darf im Container breit binden;
    # der veröffentlichte Host-Port bleibt trotzdem 127.0.0.1.
    assert _settings(host="0.0.0.0", container_mode=True).host == "0.0.0.0"


def test_klartext_als_passwort_hash_wird_abgelehnt() -> None:
    with pytest.raises(ValueError):
        _settings(admin_password_hash=SecretStr("mein-klartext-passwort"))


def test_geheimnisse_stehen_nicht_im_repr() -> None:
    text = repr(_settings())

    assert "test-session-geheim-nicht-echt" not in text
    assert "argon2" not in text


def test_einstellungen_aus_umgebung_mit_sicheren_standardwerten() -> None:
    werte = {
        "AURORA_SESSION_SECRET": "test-session-geheim-nicht-echt",
        "AURORA_ADMIN_PASSWORD_HASH": "$argon2id$v=19$m=1,t=1,p=1$c2FsdA$YQ",
    }
    settings = ApiSettings.from_env(werte)

    assert settings.host == "127.0.0.1"
    assert settings.cookie_secure is True
    assert settings.login_max_attempts == 5
    assert settings.session_secret.get_secret_value() == "test-session-geheim-nicht-echt"

    angepasst = ApiSettings.from_env(
        {**werte, "AURORA_LOGIN_MAX_ATTEMPTS": "7", "AURORA_LOGIN_LOCKOUT": "60"}
    )
    assert angepasst.login_max_attempts == 7
    assert angepasst.login_lockout_seconds == 60


def test_fehlende_umgebung_nennt_nur_feldnamen() -> None:
    with pytest.raises(RuntimeError) as fehler:
        ApiSettings.from_env({})

    text = str(fehler.value)
    assert "AURORA_SESSION_SECRET" in text
    assert "AURORA_ADMIN_PASSWORD_HASH" in text
    assert "test-session" not in text


def test_ungueltige_umgebungswerte_werden_abgelehnt() -> None:
    basis = {
        "AURORA_SESSION_SECRET": "test-session-geheim-nicht-echt",
        "AURORA_ADMIN_PASSWORD_HASH": "$argon2id$v=19$m=1,t=1,p=1$c2FsdA$YQ",
    }

    with pytest.raises(ValueError):
        ApiSettings.from_env({**basis, "AURORA_API_PORT": "70000"})
    with pytest.raises(ValueError):
        ApiSettings.from_env({**basis, "AURORA_API_HOST": "0.0.0.0"})
    with pytest.raises(ValueError):
        ApiSettings.from_env({**basis, "AURORA_COOKIE_SECURE": "vielleicht"})


def test_login_mit_riesigem_content_length_wird_abgelehnt_ohne_lesen() -> None:
    from dashboard.backend.limits import zu_gross

    class _Anfrage:
        def __init__(self, wert: str | None) -> None:
            self.headers = {} if wert is None else {"content-length": wert}

    assert zu_gross(_Anfrage("999999999"), 8192) is True  # type: ignore[arg-type]
    assert zu_gross(_Anfrage("100"), 8192) is False  # type: ignore[arg-type]
    assert zu_gross(_Anfrage("abc"), 8192) is True  # type: ignore[arg-type]
    assert zu_gross(_Anfrage("-5"), 8192) is True  # type: ignore[arg-type]
    assert zu_gross(_Anfrage(None), 8192) is False  # type: ignore[arg-type]
