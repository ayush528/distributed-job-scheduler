# System Architecture

## High-Level Architecture

```
┌─────────────────────────────────────────────────────┐
│                   Client Layer                      │
│  ┌─────────────────┐      ┌──────────────────────┐  │
│  │  React SPA      │      │  curl / SDK / CLI    │  │
│  │  (port 3000)    │      │                      │  │
│  └────────┬────────┘      └──────────┬───────────┘  │
└───────────┼────────────────────────-─┼──────────────┘
            │ HTTP                      │ HTTP
            ▼                          ▼
┌─────────────────────────────────────────────────────┐
│           Backend API  (FastAPI · port 8000)        │
│                                                     │
│  Auth │ Orgs │ Projects │ Queues │ Jobs │ Metrics   │
│  DLQ  │ Logs │ Workers  │ Retry Policies            │
└────────────────────────┬────────────────────────────┘
                         │ psycopg3 async
                         ▼
┌─────────────────────────────────────────────────────┐
│            PostgreSQL 17  (port 5432)               │
│                                                     │
│  organizations  users       projects    queues       │
│  retry_policies jobs        job_executions          │
│  workers        dead_letter_queue  execution_logs   │
└──────────┬──────────────────────────┬───────────────┘
           │ poll / write             │ SELECT FOR UPDATE SKIP LOCKED
           ▼                          ▼
┌──────────────────────┐  ┌──────────────────────────┐
│  Scheduler Process   │  │  Worker Process(es)       │
│                      │  │                          │
│  - Cron dispatch     │  │  - Claim executions      │
│  - Delayed dispatch  │  │  - Execute payloads      │
│  - Stale recovery    │  │  - Heartbeat             │
│  - Worker expiry     │  │  - DLQ on max retries    │
└──────────────────────┘  └──────────────────────────┘
```

---

## Service Descriptions

### Backend API (`backend/`)
**Stack:** FastAPI, SQLAlchemy 2.0 async, psycopg3, Alembic, JWT

- Handles all user-facing HTTP operations
- Manages resource CRUD (orgs, projects, queues, jobs, retry policies)
- Provides metrics, DLQ, and execution log endpoints
- Does **not** execute jobs or schedule cron expressions

### Scheduler (`scheduler/`)
**Stack:** Python asyncio, psycopg3, croniter

Tick-based polling process (default interval: 10s):

1. **Cron dispatch** — finds cron jobs with `next_run_at ≤ now`, creates executions, updates `next_run_at`
2. **Delayed dispatch** — finds `delayed` jobs with `scheduled_at ≤ now`, creates first execution
3. **Stale recovery** — marks running executions with expired heartbeats as failed; triggers retry or DLQ
4. **Worker expiry** — marks workers with timed-out heartbeats as `dead`

### Worker (`worker/`)
**Stack:** Python asyncio, psycopg3, httpx

Job execution engine. Multiple replicas safe due to DB-level locking.

**Atomic claim query:**
```sql
SELECT e.* FROM job_executions e
JOIN jobs j ON e.job_id = j.id
JOIN queues q ON j.queue_id = q.id
WHERE e.status = 'pending'
  AND q.is_paused = false
  AND e.scheduled_at <= NOW()
ORDER BY j.priority DESC, e.scheduled_at ASC
LIMIT 1
FOR UPDATE OF e SKIP LOCKED
```

**Handlers:**
- `noop` — no-op, used for testing
- `http_request` — async HTTP call via httpx
- `shell_command` — subprocess execution

### Frontend (`frontend/`)
**Stack:** React 18, Vite, Chart.js, react-router-dom, nginx

Pages: Auth · Dashboard · Organizations · Queues · Jobs · Metrics

---

## Data Flow: Immediate Job Lifecycle

```
API Client → POST /queues/:id/jobs
           → Backend inserts job(pending)
           → returns 201

Worker polls DB every N seconds
  → SELECT FOR UPDATE SKIP LOCKED finds execution
  → claims it (status = running)
  → sends heartbeats every 15s
  → executes payload
  → marks execution + job as completed/failed

On failure:
  → if attempts < max_retries: schedule next execution with backoff delay
  → if attempts >= max_retries: mark job dead + INSERT dead_letter_queue
```

## Data Flow: Cron Job Lifecycle

```
Scheduler ticks every 10s
  → SELECT cron jobs WHERE next_run_at <= NOW()
  → INSERT job_execution(pending)
  → UPDATE job.next_run_at via croniter
  → Worker picks up the execution (same flow as immediate)
```

---

## Concurrency Model

| Layer | Mechanism | Guarantee |
|-------|-----------|-----------|
| API | FastAPI async + uvicorn | High-throughput HTTP |
| Job claiming | `SELECT FOR UPDATE SKIP LOCKED` | Exactly-once per execution |
| Worker parallelism | Multiple worker processes | Horizontal scaling |
| Scheduler | Single process, tick-based | Serialized dispatch |
| DB connections | psycopg3 async pool | Non-blocking |

**Scaling workers:** `docker compose up --scale worker=3`

> **Note:** Run only **one** Scheduler instance. Multiple schedulers would double-dispatch cron jobs.

---

## Security Model

| Concern | Approach |
|---------|----------|
| Authentication | JWT HS256, 60-minute expiry |
| Passwords | bcrypt via passlib (12 rounds) |
| SQL injection | SQLAlchemy ORM parameterization |
| Secrets | Environment variables only |
| Transport | HTTPS via nginx TLS in production |

---

## Technology Stack

| Component | Choice | Reason |
|-----------|--------|--------|
| API framework | FastAPI | Native async, auto OpenAPI |
| DB driver | psycopg3 binary | Async-native, no pg_config needed |
| ORM | SQLAlchemy 2.0 | Async sessions, Alembic migrations |
| Auth | python-jose + passlib | JWT + bcrypt industry standard |
| Cron parsing | croniter | Robust cron expression support |
| HTTP client | httpx | Async, timeout-aware |
| Frontend | React + Vite | Fast HMR, minimal config |
| Charts | Chart.js | Lightweight Canvas charts |
| Container | Docker + nginx | Production-proven static serving |

---

## Deployment

```yaml
# docker-compose.yml services
postgres:5432    ← PostgreSQL 17 (persistent volume)
backend:8000     ← FastAPI (stateless, scalable)
worker           ← Job executor  (scale freely)
scheduler        ← Cron + stale recovery (single instance)
frontend:80      ← React SPA via nginx
```

For further details see:
- [`docs/database/schema.md`](../database/schema.md) — full ER diagram and table reference
- [`docs/design-decisions/README.md`](../design-decisions/README.md) — architectural rationale
- [`docs/api/README.md`](../api/README.md) — endpoint reference
