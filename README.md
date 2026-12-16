# AI Receptionist Platform

Multi-tenant AI Receptionist & Unified Inbox Platform for service businesses.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [Backend Specification](docs/BACKEND_SPEC.md)
- [Frontend Specification](docs/FRONTEND_SPEC.md)
- [Test Plan](docs/TEST_PLAN.md)

## Quickstart (Local Development)

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL (`pgvector`) and Redis:
   ```bash
   docker compose up -d
   ```
3. **Backend** (`backend/`):
   ```bash
   cd backend
   python3 -m venv .venv && source .venv/bin/activate
   pip install -e ".[dev]"
   uvicorn app.main:app --reload --port 8001
   ```
4. **Frontend** (`frontend/`):
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
