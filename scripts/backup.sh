#!/usr/bin/env bash
set -euo pipefail

CONTAINER_NAME="${POSTGRES_CONTAINER:-ai_receptionist_postgres}"
DB_NAME="${POSTGRES_DB:-ai_receptionist}"
DB_USER="${POSTGRES_USER:-postgres}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP="$(date -u +%Y%m%d_%H%M%S)"
BACKUP_FILE="${1:-${BACKUP_DIR}/${DB_NAME}_${TIMESTAMP}.dump}"

mkdir -p "$(dirname "${BACKUP_FILE}")"

echo "Creating custom-format pg_dump of '${DB_NAME}' from container '${CONTAINER_NAME}'..."
docker exec -t "${CONTAINER_NAME}" pg_dump -U "${DB_USER}" -d "${DB_NAME}" -Fc > "${BACKUP_FILE}"
echo "Backup written to ${BACKUP_FILE}"
