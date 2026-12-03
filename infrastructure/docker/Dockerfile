# AURORA – gemeinsames Laufzeit-Image für API und Worker (Etappe E9, T2).
#
# Fester Minor-Tag statt "latest": python:3.12-slim. Kein Digest, damit der
# Build ohne Registry-Pin reproduzierbar bleibt; der Tag wird bei Bedarf
# bewusst angehoben. Der Container läuft als Nicht-Root-Nutzer "aurora".

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Systemnutzer ohne Login-Shell; /app gehört ihm nach dem Kopieren.
# UID/GID fest (999), damit der Sandbox-Dienst dieselben Dateien lesen und schreiben darf.
RUN groupadd --system --gid 999 aurora \
    && useradd --system --uid 999 --gid aurora --home-dir /app \
       --no-create-home --shell /usr/sbin/nologin aurora

# git: der Developer-Agent committet im Workspace (nie push). Keine weiteren Pakete.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Abhängigkeiten exakt wie in pyproject.toml; das Projekt selbst wird nur
# kopiert, nicht als Paket installiert (kein Build-Backend nötig).
RUN pip install --no-cache-dir \
    "argon2-cffi>=23,<26" \
    "fastapi>=0.115,<1" \
    "httpx>=0.27,<1" \
    "itsdangerous>=2.2,<3" \
    "jinja2>=3.1,<4" \
    "psycopg[binary]>=3.1,<4" \
    "pydantic>=2,<3" \
    "pydantic-settings>=2,<3" \
    "pyyaml>=6,<7" \
    "uvicorn>=0.30,<1"

COPY pyproject.toml README.md ./
COPY core ./core
COPY gateway ./gateway
COPY agents ./agents
COPY dashboard ./dashboard
COPY config ./config
COPY scripts ./scripts
# sandbox/runner.py liefert die Befehlsprüfung auch für den Worker (der Runner selbst läuft nur im Sandbox-Image).
COPY sandbox ./sandbox
COPY infrastructure ./infrastructure

RUN mkdir -p /app/logs /app/knowledge /app/backups /workspaces /sandbox-jobs/inbox /sandbox-jobs/outbox \
    && chown -R aurora:aurora /app/logs /app/knowledge /app/backups /workspaces /sandbox-jobs

USER aurora

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).read()"

# Compose überschreibt das Kommando je Dienst (API bzw. Worker).
CMD ["python", "-m", "dashboard.backend.bootstrap"]
