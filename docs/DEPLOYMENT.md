# Deployment Guide

This guide covers deploying the AI Receptionist Platform (FastAPI backend, Nuxt 3 frontend, PostgreSQL 16 with `pgvector`, and Redis 7) in staging and production environments.

---

## 1. Architecture & Container Topology

| Service | Image / Runtime | Default Port | Notes |
| --- | --- | --- | --- |
| `postgres` | `pgvector/pgvector:pg16` | `5432` (host `5433` in dev) | Persistent volume `postgres_data`; `pg_isready` healthcheck |
| `redis` | `redis:7-alpine` | `6379` | Persistent volume `redis_data`; `redis-cli ping` healthcheck |
| `backend` | Python 3.12 + FastAPI (`uvicorn`) | `8001` (or `8000` in container) | Async SQLAlchemy, Alembic migrations, WebSocket `/api/v1/ws/inbox` |
| `worker` | Python 3.12 (`app.workers.tasks`) | — | Redis-backed background tasks (calendar sync, webhook retries) |
| `frontend` | Node 20 + Nuxt 3 (`node .output/server/index.mjs`) | `3000` | SSR/SPA serving UI; proxies or calls `NUXT_PUBLIC_API_BASE` |

> [!NOTE]
> The repository's root `docker-compose.yml` provisions `postgres` and `redis` for local development. For production container orchestration, run `backend`, `worker`, and `frontend` behind a TLS-terminating reverse proxy (Nginx, Caddy, or cloud load balancer) that supports WebSocket upgrades (`Upgrade: websocket`, `Connection: upgrade`).

---

## 2. Environment Variables

Configure these variables in your production secret manager or `.env` file (never commit `.env` to git):

### Database & Cache
- `POSTGRES_USER` — PostgreSQL username (e.g., `aireceptionist`)
- `POSTGRES_PASSWORD` — Strong random password
- `POSTGRES_DB` — Database name (`aireceptionist`)
- `DATABASE_URL` — Async connection string, e.g.:
  `postgresql+asyncpg://<user>:<password>@postgres:5432/aireceptionist`
- `REDIS_URL` — Redis connection string, e.g.:
  `redis://redis:6379/0`

### Security & Application
- `ENVIRONMENT` — `production`
- `DEBUG` — `false`
- `JWT_SECRET_KEY` — 64-byte hex secret (`openssl rand -hex 64`)
- `JWT_ALGORITHM` — `HS256`
- `ENCRYPTION_KEY` — 32-byte base64 key for encrypting tenant credentials at rest (`openssl rand -base64 32`)
- `CORS_ORIGINS` — JSON array of allowed frontend origins, e.g. `["https://app.example.com"]`

### AI & External Channels
- `GEMINI_API_KEY` — Google Gemini API key (optional; falls back to deterministic responses if unset)
- `OPENAI_API_KEY` — Optional fallback LLM key
- `LLM_MODEL` — Default `gemini-2.5-flash`

### Frontend (`frontend/`)
- `NUXT_PUBLIC_API_BASE` — Public backend API URL, e.g. `https://api.example.com/api/v1`
- `NUXT_PUBLIC_WS_BASE` — Public WebSocket URL, e.g. `wss://api.example.com/api/v1`

---

## 3. Database Migrations (Alembic)

Always run migrations **before** starting or rolling out new backend containers:

```bash
cd backend
# Apply all pending migrations
.venv/bin/alembic upgrade head

# Verify current revision
.venv/bin/alembic current
```

### Initial Seed (Idempotent)
For a fresh staging/demo environment, run the idempotent seed script:
```bash
cd backend
.venv/bin/python -m app.db.seed
```

---

## 4. Health Checks

- **Backend Liveness**: `GET /api/v1/health`
  Expected `200 OK`:
  ```json
  {
    "status": "ok",
    "service": "ai-receptionist-api",
    "version": "0.1.0"
  }
  ```
- **PostgreSQL**: `pg_isready -U $POSTGRES_USER`
- **Redis**: `redis-cli ping` (expects `PONG`)

Configure your load balancer / container orchestrator to poll `/api/v1/health` every 10–15s with a 5s timeout.

---

## 5. Backup & Restore

### PostgreSQL Backup
Run daily automated `pg_dump` backups to encrypted object storage (S3/GCS):
```bash
docker exec ai_receptionist_postgres \
  pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" > "backup_$(date +%Y%m%d_%H%M%S).dump"
```

### PostgreSQL Restore
```bash
docker exec -i ai_receptionist_postgres \
  pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists < backup_YYYYMMDD_HHMMSS.dump
```

### Redis
Redis holds transient pub/sub and background job state. Enable AOF persistence (`appendonly yes`) if job durability across restarts is required.

---

## 6. Rollback Procedure

1. **Application Rollback**:
   - Redeploy the previous known-good container image tag for `backend` and `frontend`.
   - Verify `GET /api/v1/health` returns `200 OK`.
2. **Database Rollback (only if a migration introduced breaking schema changes)**:
   ```bash
   cd backend
   .venv/bin/alembic downgrade -1
   ```
   > [!WARNING]
   > Prefer forward-compatible migrations (additive columns/tables) so application rollbacks do not require `alembic downgrade`. If destructive changes occurred, restore from the pre-deploy `pg_dump` snapshot.
