#!/usr/bin/env bash
# AURORA-Datenbankbackup (Etappe E11, T1).
#
# Laeuft im WSL-Linux, nicht unter Windows. Voraussetzung: Docker laeuft,
# der Container aurora-postgres-1 ist gesund. Das Backup entsteht mit
# pg_dump im Container, wird auf dem Host gzip-komprimiert und liegt
# ausserhalb des Repos.
#
# Aufruf:
#   ./scripts/backup.sh
#   AURORA_BACKUP_RETENTION_DAYS=7 ./scripts/backup.sh
#
# Variablen:
#   AURORA_BACKUP_DIR              Zielordner (Standard: ~/aurora-backups)
#   AURORA_BACKUP_RETENTION_DAYS   Aufbewahrung in Tagen (Standard: 14,
#                                  0 = nie automatisch loeschen)
#   AURORA_POSTGRES_CONTAINER      Containername (Standard: aurora-postgres-1)
#   POSTGRES_USER / POSTGRES_DB    Datenbankbenutzer/-name (Standard: aurora)
#   AURORA_DOCKER                  Docker-Befehl (Standard: docker, z. B.
#                                  "sudo docker", wenn der Nutzer nicht in der
#                                  docker-Gruppe ist)
#
# Das Skript bricht bei jedem Fehler ab (set -euo pipefail, pipefail ist
# fuer pg_dump | gzip wichtig). Alte Backups werden erst nach einem
# erfolgreich geschriebenen und geprueften neuen Backup geloescht.
set -euo pipefail
umask 077

BACKUP_DIR="${AURORA_BACKUP_DIR:-$HOME/aurora-backups}"
RETENTION_DAYS="${AURORA_BACKUP_RETENTION_DAYS:-14}"
CONTAINER="${AURORA_POSTGRES_CONTAINER:-aurora-postgres-1}"
DB_USER="${POSTGRES_USER:-aurora}"
DB_NAME="${POSTGRES_DB:-aurora}"
DOCKER_ROH="${AURORA_DOCKER:-docker}"

fehler() {
  echo "FEHLER: $*" >&2
  exit 1
}

# Konfiguration pruefen, bevor irgendetwas geschrieben oder geloescht wird.
case "$RETENTION_DAYS" in
  '' | *[!0-9]*)
    fehler "AURORA_BACKUP_RETENTION_DAYS muss eine ganze Zahl >= 0 sein"
    ;;
esac
[ -n "$BACKUP_DIR" ] || fehler "AURORA_BACKUP_DIR ist leer"
[ -n "$CONTAINER" ] || fehler "AURORA_POSTGRES_CONTAINER ist leer"
[ -n "$DB_USER" ] || fehler "POSTGRES_USER ist leer"
[ -n "$DB_NAME" ] || fehler "POSTGRES_DB ist leer"
read -r -a DOCKER <<< "$DOCKER_ROH"
[ "${#DOCKER[@]}" -gt 0 ] || fehler "AURORA_DOCKER ist leer"

mkdir -p -- "$BACKUP_DIR"
chmod 700 -- "$BACKUP_DIR"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
ZIEL="$BACKUP_DIR/aurora-$STAMP.sql.gz"
TEMP="$BACKUP_DIR/.aurora-$STAMP.sql.gz.part"
[ ! -e "$ZIEL" ] || fehler "Backup $ZIEL existiert bereits"

aufraeumen() {
  # Nur die eigene, zuvor gepruefte Temporaerdatei entfernen.
  if [ -n "${TEMP:-}" ] && [ -f "$TEMP" ]; then
    rm -f -- "$TEMP"
  fi
}
trap aufraeumen EXIT

echo "Sichere Datenbank $DB_NAME aus $CONTAINER nach $ZIEL" >&2
# pg_dump schreibt nach stdout, gzip auf dem Host; pipefail laesst jeden
# Fehler der Pipeline das Skript beenden. Die Datei ist erst nach mv final.
"${DOCKER[@]}" exec "$CONTAINER" \
  pg_dump --no-owner --no-privileges -U "$DB_USER" -d "$DB_NAME" \
  | gzip -9 -c > "$TEMP"

[ -s "$TEMP" ] || fehler "Backup ist leer"
gzip -t -- "$TEMP" || fehler "Backup ist kein gueltiges gzip"
chmod 600 -- "$TEMP"
mv -- "$TEMP" "$ZIEL"
TEMP=""

echo "Backup geschrieben: $ZIEL ($(du -h -- "$ZIEL" | cut -f1))" >&2

# Aufbewahrung erst nach erfolgreichem Backup. Nur Dateien mit dem festen
# Namensmuster aurora-*.sql.gz werden betrachtet, nie Ordner oder Fremddateien.
if [ "$RETENTION_DAYS" -gt 0 ]; then
  ANZAHL="$(
    find "$BACKUP_DIR" -maxdepth 1 -type f -name 'aurora-*.sql.gz' \
      -mtime "+$RETENTION_DAYS" -print -delete | wc -l
  )"
  echo "Aufbewahrung: $ANZAHL alte Backups geloescht (aelter als $RETENTION_DAYS Tage)" >&2
fi

echo "$ZIEL"
