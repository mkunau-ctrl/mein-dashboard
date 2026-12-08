#!/usr/bin/env bash
# Wiederherstellungstest fuer AURORA (Etappe E11, T1).
#
# Stellt das neueste Backup in eine Wegwerf-Datenbank im **selben**
# Postgres-Container wieder her, vergleicht die Zeilenzahlen aller
# Benutzertabellen mit der Quelle und loescht die Wegwerf-Datenbank
# anschliessend wieder. Die echte Datenbank wird nur gelesen, nie
# beschrieben.
#
# Aufruf:
#   ./scripts/restore_test.sh
#
# Variablen:
#   AURORA_BACKUP_DIR              Ordner mit den Backups (~/aurora-backups)
#   AURORA_RESTORE_TEST_DB         Wegwerf-DB, muss mit aurora_restore_
#                                  beginnen (Standard: aurora_restore_test)
#   AURORA_POSTGRES_CONTAINER      Containername (aurora-postgres-1)
#   POSTGRES_USER / POSTGRES_DB    Benutzer und Quelldatenbank (aurora)
#   AURORA_DOCKER                  Docker-Befehl (docker, ggf. "sudo docker")
#
# Schutzregeln: Der Name der Wegwerf-DB wird vor jedem Schritt geprueft
# (fester Praefix, gueltige Zeichen, nicht die Quelldatenbank, keine
# Systemdatenbank). Ein EXIT-Trap loescht nur diese DB. Schlaegt der
# Zaehlvergleich fehl, endet das Skript mit Exit-Code 1.
set -euo pipefail

BACKUP_DIR="${AURORA_BACKUP_DIR:-$HOME/aurora-backups}"
CONTAINER="${AURORA_POSTGRES_CONTAINER:-aurora-postgres-1}"
DB_USER="${POSTGRES_USER:-aurora}"
QUELLE_DB="${POSTGRES_DB:-aurora}"
TEST_DB="${AURORA_RESTORE_TEST_DB:-aurora_restore_test}"
DOCKER_ROH="${AURORA_DOCKER:-docker}"

fehler() {
  echo "FEHLER: $*" >&2
  exit 1
}

# -- Datenbanknamen streng pruefen ---------------------------------------
case "$TEST_DB" in
  aurora_restore_*) ;;
  *)
    fehler "Wegwerf-Datenbank muss mit aurora_restore_ beginnen: $TEST_DB"
    ;;
esac
case "$TEST_DB" in
  '' | *[!a-z0-9_]*)
    fehler "Wegwerf-Datenbank enthaelt unerlaubte Zeichen: $TEST_DB"
    ;;
esac
[ "$TEST_DB" != "$QUELLE_DB" ] || fehler "Wegwerf-Datenbank ist die Quelldatenbank"
case "$TEST_DB" in
  postgres | template0 | template1)
    fehler "Wegwerf-Datenbank ist eine Systemdatenbank: $TEST_DB"
    ;;
esac
[ -n "$QUELLE_DB" ] || fehler "POSTGRES_DB ist leer"
[ -n "$CONTAINER" ] || fehler "AURORA_POSTGRES_CONTAINER ist leer"
[ -n "$DB_USER" ] || fehler "POSTGRES_USER ist leer"
read -r -a DOCKER <<< "$DOCKER_ROH"
[ "${#DOCKER[@]}" -gt 0 ] || fehler "AURORA_DOCKER ist leer"

# -- Neuestes Backup finden ----------------------------------------------
# sed liest die ganze Liste (kein SIGPIPE wie bei head unter pipefail).
BACKUP="$(
  find "$BACKUP_DIR" -maxdepth 1 -type f -name 'aurora-*.sql.gz' \
    -printf '%T@ %p\n' | sort -nr | sed -n '1p' | cut -d' ' -f2-
)"
[ -n "$BACKUP" ] && [ -f "$BACKUP" ] || fehler "Kein Backup in $BACKUP_DIR gefunden"
gzip -t -- "$BACKUP" || fehler "Backup ist kein gueltiges gzip: $BACKUP"

psql_db() {
  local datenbank="$1"
  shift
  "${DOCKER[@]}" exec "$CONTAINER" \
    psql -X -q -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$datenbank" "$@"
}

AUFRAEUMEN=0
aufraeumen() {
  # Loescht ausschliesslich die oben gepruefte Wegwerf-Datenbank.
  if [ "$AUFRAEUMEN" = "1" ]; then
    if ! psql_db postgres -c "DROP DATABASE IF EXISTS \"$TEST_DB\"" >/dev/null 2>&1; then
      echo "WARNUNG: Wegwerf-Datenbank $TEST_DB konnte nicht geloescht werden" >&2
    fi
  fi
}
trap aufraeumen EXIT

echo "Wiederherstellungstest: $BACKUP -> $TEST_DB" >&2

# Alte Wegwerf-DB aus einem abgebrochenen Lauf entfernen (nur dieser Name).
psql_db postgres -c "DROP DATABASE IF EXISTS \"$TEST_DB\"" >/dev/null
AUFRAEUMEN=1
psql_db postgres -c "CREATE DATABASE \"$TEST_DB\"" >/dev/null

# Wiederherstellung; ON_ERROR_STOP bricht bei SQL-Fehlern ab.
gunzip -c -- "$BACKUP" \
  | "${DOCKER[@]}" exec -i "$CONTAINER" \
      psql -X -q -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$TEST_DB" >/dev/null

# Exakte Zeilenzahl je Benutzertabelle. query_to_xml fuehrt das count(*)
# aus; %I im format() schuetzt die aus dem Katalog gelesenen Namen.
zaehle_tabellen() {
  local datenbank="$1"
  psql_db "$datenbank" -At -c "
    SELECT schemaname || '.' || relname || '=' ||
           (xpath('/row/c/text()',
                  query_to_xml(format('SELECT count(*) AS c FROM %I.%I',
                                      schemaname, relname),
                               false, true, '')))[1]::text::bigint
    FROM pg_stat_user_tables
    ORDER BY schemaname, relname"
}

QUELL_ZAEHLUNG="$(zaehle_tabellen "$QUELLE_DB")"
TEST_ZAEHLUNG="$(zaehle_tabellen "$TEST_DB")"

if [ "$QUELL_ZAEHLUNG" != "$TEST_ZAEHLUNG" ]; then
  echo "Zaehlvergleich Quelle ($QUELLE_DB) gegen Wiederherstellung ($TEST_DB):" >&2
  diff -u <(printf '%s\n' "$QUELL_ZAEHLUNG") <(printf '%s\n' "$TEST_ZAEHLUNG") >&2 || true
  fehler "Wiederherstellung stimmt nicht mit der Quelle ueberein"
fi

ANZAHL=0
if [ -n "$QUELL_ZAEHLUNG" ]; then
  ANZAHL="$(printf '%s\n' "$QUELL_ZAEHLUNG" | wc -l)"
fi
echo "OK: $ANZAHL Tabellen mit identischen Zeilenzahlen (Backup: $BACKUP)" >&2
