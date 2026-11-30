#!/usr/bin/env bash
# Respaldo diario de la base de datos (conserva 30 días).
# Programar con cron, por ejemplo a las 2:15 a.m.:
#   15 2 * * * /opt/guias-estudio/deploy/respaldo.sh
# Las credenciales se leen de ~/.my.cnf del usuario que ejecuta el respaldo:
#   [mysqldump]
#   user=respaldos
#   password=********
set -euo pipefail
DESTINO="${DESTINO:-/var/backups/guias-estudio}"
BASE="${DB_NAME:-planes_trabajo_db}"
mkdir -p "$DESTINO"
ARCHIVO="$DESTINO/${BASE}_$(date +%Y%m%d_%H%M).sql.gz"
mysqldump --single-transaction --routines --triggers --events "$BASE" | gzip > "$ARCHIVO"
find "$DESTINO" -name "${BASE}_*.sql.gz" -mtime +30 -delete
echo "Respaldo creado: $ARCHIVO"
