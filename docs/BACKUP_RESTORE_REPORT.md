# Phase 6: Backup & Restore Report

## 1. Automated Backup Procedure (`pg_dump`)

Backups target the `ai_receptionist_postgres_staging` container directly over the Docker socket without exposing PostgreSQL ports to the host.

### Daily Backup Command

```bash
BACKUP_DIR="/var/backups/aireceptionist/postgres"
TIMESTAMP=$(date -u +"%Y%m%dT%H%M%SZ")
mkdir -p "$BACKUP_DIR"

docker exec ai_receptionist_postgres_staging \
  pg_dump -U "${POSTGRES_USER:-aireceptionist}" \
          -d "${POSTGRES_DB:-aireceptionist}" \
          -Fc --no-owner --no-acl \
  > "$BACKUP_DIR/aireceptionist_${TIMESTAMP}.dump"
```

- **Format**: Custom compressed format (`-Fc`) compatible with `pg_restore` and parallel restore (`-j`).
- **Schedule**: Run daily at `02:00 UTC` via host cron (`0 2 * * *`).

## 2. Retention Policy

| Tier | Retention Window | Pruning Rule |
| :--- | :--- | :--- |
| Daily | 7 days | Delete `.dump` files older than 7 days (`find ... -mtime +7 -delete`) |
| Weekly | 4 weeks | Retain Sunday `02:00 UTC` snapshots for 28 days |
| Monthly | 6 months | Retain 1st-of-month snapshots for 180 days |

## 3. Restore Procedure (`pg_restore`)

1. **Stop application writers** to prevent concurrent writes during restore:
   ```bash
   docker compose -f docker-compose.staging.yml stop backend frontend
   ```
2. **Restore into target database**:
   ```bash
   cat /var/backups/aireceptionist/postgres/aireceptionist_<TIMESTAMP>.dump | \
     docker exec -i ai_receptionist_postgres_staging \
       pg_restore -U "${POSTGRES_USER:-aireceptionist}" \
                  -d "${POSTGRES_DB:-aireceptionist}" \
                  --clean --if-exists --no-owner --no-acl
   ```
3. **Restart application services**:
   ```bash
   docker compose -f docker-compose.staging.yml start backend frontend
   ```

## 4. Verification Checklist

- [ ] `pg_dump` exits with code `0` and produces a non-empty `.dump` file.
- [ ] `pg_restore --list <file>.dump` lists expected tables and `pgvector` extension objects without errors.
- [ ] Monthly restore drill executed against an ephemeral database (`aireceptionist_verify`) and row counts verified.
- [ ] Backup directory permissions restricted to `0700` on the host.
- [ ] Off-site / encrypted object storage sync (e.g., S3/GCS) verified if enabled for production promotion.
