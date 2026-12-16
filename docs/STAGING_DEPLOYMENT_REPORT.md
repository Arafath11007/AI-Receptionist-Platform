# Phase 5: Staging Deployment Report

## 1. Staging Topology

The staging environment is orchestrated via `docker-compose.staging.yml` with `Caddyfile` as the sole public ingress point. All application and data-tier services communicate exclusively over the `staging_internal` Docker bridge network.

```mermaid
flowchart LR
    Client["Client (HTTPS/WSS)"] -->|":80 / :443"| Caddy["Caddy 2 Reverse Proxy"]
    Caddy -->|"/api/*, /ws/*"| Backend["FastAPI Backend (:8000)"]
    Caddy -->|"/*"| Frontend["Nuxt 3 Frontend (:3000)"]
    Backend -->|"5432 (internal)"| Postgres["PostgreSQL 16 + pgvector"]
    Backend -->|"6379 (internal)"| Redis["Redis 7 (AOF)"]
```

| Service | Image / Build | Exposed Host Ports | Internal Port |
| :--- | :--- | :--- | :--- |
| `caddy` | `caddy:2-alpine` | `80`, `443` (TCP/UDP) | `80`, `443` |
| `frontend` | `./frontend/Dockerfile` | None | `3000` |
| `backend` | `./backend/Dockerfile` | None | `8000` |
| `postgres` | `pgvector/pgvector:pg16` | None | `5432` |
| `redis` | `redis:7-alpine` | None | `6379` |

## 2. Security Controls

- **Zero Host-Exposed Data Ports**: `postgres` and `redis` declare no `ports:` mappings, preventing direct external or host-level network access.
- **HTTPS / TLS Enforcement**: Caddy terminates TLS on port `443` and automatically redirects HTTP (`80`) to HTTPS.
- **Security Headers**: Caddy injects `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and strips the `Server` header.
- **Hardened Runtime**: The FastAPI backend runs with `ENVIRONMENT=staging` and `DEBUG=false`, disabling interactive debug tracebacks.
- **Required Secrets**: `POSTGRES_PASSWORD`, `SECRET_KEY`, and `ENCRYPTION_KEY` are enforced as required environment variables at compose startup (`:?`).

## 3. Health Checks

| Service | Check Command | Interval | Retries |
| :--- | :--- | :--- | :--- |
| `postgres` | `pg_isready -U $POSTGRES_USER -d $POSTGRES_DB` | 10s | 5 |
| `redis` | `redis-cli ping` | 10s | 5 |
| `backend` | `GET http://localhost:8000/api/v1/health` | 15s | 5 |
| `frontend` | `wget -qO- http://localhost:3000/` | 15s | 5 |

`backend` waits for `postgres` and `redis` to report `service_healthy`; `frontend` waits for `backend`; `caddy` waits for both `backend` and `frontend`.

## 4. Rollback Procedure

1. **Identify last known good image/commit**:
   ```bash
   git log -n 5 --oneline
   ```
2. **Check out the target release tag or commit**:
   ```bash
   git checkout <previous-tag-or-sha>
   ```
3. **Rebuild and restart services without dropping volumes**:
   ```bash
   docker compose -f docker-compose.staging.yml up -d --build --remove-orphans
   ```
4. **Verify service health**:
   ```bash
   docker compose -f docker-compose.staging.yml ps
   curl -fsS https://${STAGING_DOMAIN:-staging.aireceptionist.local}/api/v1/health
   ```
5. **If database schema rollback is required**: Restore from the latest pre-deploy `pg_dump` archive following `docs/BACKUP_RESTORE_REPORT.md`.
