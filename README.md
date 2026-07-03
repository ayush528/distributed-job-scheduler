# Distributed Job Scheduler

A production-grade distributed job scheduler built with FastAPI, PostgreSQL, and Docker. Supports immediate, delayed, cron, and batch jobs with priority queues, configurable retry policies, dead-letter queues, and a real-time dashboard.

```
┌─────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│   Frontend  │───▶│  Backend API │───▶│  PostgreSQL  │◀───│  Scheduler   │
│  (React SPA)│    │  (FastAPI)   │    │   (State)    │◀───│  (Cron/Poll) │
└─────────────┘    └──────────────┘    └──────────────┘    └──────────────┘
                                                 ▲
                                        ┌────────┘
                                        │  Worker
                                        │ (SELECT FOR
                                        │ UPDATE SKIP LOCKED)
                                        └─────────────────
```

## Features

- ✅ **Multiple job types** — immediate, delayed, cron, batch
- ✅ **Priority queues** — integer priority (0-100), higher runs first
- ✅ **Retry policies** — fixed / linear / exponential backoff, configurable per queue
- ✅ **Dead Letter Queue** — failed jobs preserved with full payload + error reason
- ✅ **Heartbeat recovery** — stale executions auto-recovered by scheduler
- ✅ **Atomic job claiming** — `SELECT FOR UPDATE SKIP LOCKED`, no duplicate execution
- ✅ **Execution logs** — per-attempt structured logs with level filtering
- ✅ **Metrics API** — real-time counts by status per queue/project
- ✅ **JWT authentication** — stateless, organization-scoped
- ✅ **OpenAPI docs** — full interactive docs at `/docs`

---

## Architecture

```
backend/
├── app/
│   ├── auth/          # JWT auth: register, login, /me
│   ├── organizations/ # Multi-tenant org management
│   ├── projects/      # Projects within orgs
│   ├── queues/        # Named queues with concurrency limits
│   ├── retries/       # Retry policies (fixed/linear/exponential)
│   ├── jobs/          # Job CRUD + state machine
│   ├── workers/       # Worker registry + status
│   ├── dlq/           # Dead Letter Queue
│   ├── logs/          # Execution log entries
│   ├── metrics/       # Aggregated counts for dashboards
│   ├── core/          # Config, logging, security, exceptions
│   └── db/            # SQLAlchemy base + async session
├── alembic/           # Database migrations
└── tests/
    ├── test_milestone_*.py      # Unit & API tests per milestone
    └── integration/             # Full workflow integration tests

scheduler/             # Standalone cron + stale-job recovery service
worker/                # Job execution service (SELECT FOR UPDATE SKIP LOCKED)
frontend/              # React + Vite dashboard
```

---

## Quick Start

### Prerequisites
- Docker ≥ 24.0
- Docker Compose ≥ 2.20

### 1. Clone and configure
```bash
git clone <repo-url>
cd distributed-job-scheduler
cp .env.example .env   # review defaults
```

### 2. Start everything
```bash
docker compose up --build
```

Services:
| Service | URL |
|---------|-----|
| API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |
| Frontend | http://localhost:3000 |
| PostgreSQL | localhost:5433 |

### 3. Run migrations
```bash
docker compose run --rm backend alembic upgrade head
```

### 4. Run tests
```bash
# All tests (82 unit + 20 integration)
ENVIRONMENT=test \
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5433/distributed_scheduler_test \
SECRET_KEY=test-secret-key \
PYTHONPATH=backend \
python3 -m pytest backend/tests/ -v
```

---

## Configuration

All configuration is via environment variables (see `.env`):

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+psycopg://...` | Async DB connection string |
| `SECRET_KEY` | *(required)* | JWT signing secret (min 32 chars) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | JWT lifetime |
| `ENVIRONMENT` | `development` | `development` / `test` / `production` |
| `WORKER_POLL_INTERVAL_SECONDS` | `5` | How often workers check for new jobs |
| `WORKER_HEARTBEAT_INTERVAL_SECONDS` | `15` | Worker liveness ping frequency |
| `WORKER_HEARTBEAT_TIMEOUT_SECONDS` | `60` | Time before a worker is declared dead |
| `SCHEDULER_POLL_INTERVAL_SECONDS` | `10` | Scheduler tick frequency |

---

## API Reference

See [`docs/api/README.md`](docs/api/README.md) for full endpoint documentation.

Base URL: `http://localhost:8000/api/v1`

### Quick reference

```bash
# Register
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"me@example.com","password":"password123"}'

# Login → get token
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"me@example.com","password":"password123"}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# Create an org
curl -X POST http://localhost:8000/api/v1/organizations \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"My Org","slug":"my-org"}'

# Create an immediate job (after creating org → project → queue)
curl -X POST http://localhost:8000/api/v1/queues/<queue_id>/jobs \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"hello","job_type":"immediate","payload":{"type":"noop"}}'
```

---

## Design Decisions

See [`docs/design-decisions/README.md`](docs/design-decisions/README.md) for full rationale. Key choices:

1. **PostgreSQL as queue backend** — ACID semantics, no extra infra
2. **`SELECT FOR UPDATE SKIP LOCKED`** — atomic, contention-free job claiming
3. **Heartbeat-based recovery** — handles worker crashes gracefully
4. **Scheduler as separate process** — independent failure domain
5. **UUID primary keys** — URL-safe, distributed-friendly
6. **Retry policies at queue level** — configure once, apply to all jobs

---

## Development

### Local backend (without Docker)
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Migrations
```bash
cd backend
# Create a new migration
alembic revision --autogenerate -m "describe change"
# Apply
alembic upgrade head
# Rollback
alembic downgrade -1
```

### Adding a new job handler
1. Create `worker/app/handlers/<name>.py` implementing `async def handle(payload: dict) -> str`
2. Register it in `worker/app/executor.py` handler map
3. Add a test in `backend/tests/`

---

## Milestones

| # | Milestone | Status |
|---|-----------|--------|
| 1 | Infrastructure & Docker | ✅ |
| 2 | Database Models & Migrations | ✅ |
| 3 | Auth (Register/Login/Me) | ✅ |
| 4 | Organizations | ✅ |
| 5 | Projects | ✅ |
| 6 | Queues | ✅ |
| 7 | Retry Policies | ✅ |
| 8 | Job APIs (CRUD + Lifecycle) | ✅ |
| 9 | Scheduler Service | ✅ |
| 10 | Worker Service + Atomic Claiming | ✅ |
| 11 | Execution Engine + Retry Processing | ✅ |
| 12 | Dead Letter Queue API | ✅ |
| 13 | Execution Logs API | ✅ |
| 14 | Metrics API | ✅ |
| 15 | API Polish & OpenAPI | ✅ |
| 16 | Frontend Dashboard | ✅ |
| 17 | Integration Tests | ✅ |
| 18 | Documentation | ✅ |
