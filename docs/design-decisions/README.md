# Design Decisions

This document captures the key architectural and engineering decisions made while building the Distributed Job Scheduler, along with the reasoning behind each choice.

---

## 1. PostgreSQL as the Single Source of Truth

**Decision:** Use PostgreSQL (not Redis, Kafka, or a message broker) as the job queue backend.

**Why:**
- Jobs are stateful domain objects that need ACID semantics — partial updates (e.g., incrementing retry count while updating status) must be atomic.
- `SELECT FOR UPDATE SKIP LOCKED` gives us exactly-once delivery at the database level without any external infrastructure.
- Reduces operational complexity: no Kafka cluster to manage, no Redis sentinel setup.
- DLQ, execution logs, and retry history are naturally relational — querying across them (e.g. "show all failed jobs by queue") is trivial.

**Trade-off:** At very high throughput (>50k jobs/sec), a dedicated message broker will outperform PostgreSQL. For most real-world workloads (< 10k/sec), Postgres is more than sufficient.

---

## 2. `SELECT FOR UPDATE SKIP LOCKED` for Job Claiming

**Decision:** Workers claim jobs atomically using `SELECT FOR UPDATE SKIP LOCKED`.

**Why:**
- Prevents duplicate execution — two workers cannot claim the same execution.
- `SKIP LOCKED` means a worker moves on to the next available job if the current one is being claimed, eliminating contention.
- No application-level distributed locks needed.

**Code pattern:**
```python
query = (
    select(JobExecution)
    .where(JobExecution.status == ExecutionStatus.pending)
    .order_by(Job.priority.desc(), JobExecution.scheduled_at.asc())
    .limit(1)
    .with_for_update(skip_locked=True)
)
```

---

## 3. Scheduler as a Separate Process

**Decision:** The scheduler (`scheduler/`) runs as a completely independent Python process, not as a background thread inside the FastAPI app.

**Why:**
- Avoids GIL contention and async event loop sharing.
- Can be scaled and deployed independently.
- Failure in the scheduler does not crash the API, and vice versa.
- Clean separation of concerns: API handles user intent; scheduler handles time-based state transitions.

**Communication:** The scheduler reads/writes directly to the shared PostgreSQL database. There is no RPC or message-passing between the scheduler and the API.

---

## 4. Heartbeat-Based Stale Execution Recovery

**Decision:** Workers send periodic heartbeats updating `last_heartbeat_at` on the `job_executions` table. The scheduler recovers executions where the heartbeat has timed out.

**Why:**
- Handles worker crashes, OOM kills, and network partitions gracefully.
- No need for an external health-check service.
- Timeout is configurable (`WORKER_HEARTBEAT_TIMEOUT_SECONDS`), giving ops teams control.

**Recovery flow:**
```
Worker dies → heartbeat stops → scheduler detects timeout →
marks execution as failed → schedules retry if attempts remain → else moves to DLQ
```

---

## 5. Async First with psycopg3

**Decision:** Use `psycopg[binary]` (psycopg3) with SQLAlchemy's async engine for all runtime operations.

**Why:**
- FastAPI is async — blocking DB calls would block the event loop and destroy throughput.
- psycopg3 supports native async `SELECT FOR UPDATE SKIP LOCKED`.
- `psycopg[binary]` ships pre-built wheels — no `pg_config` / libpq build required, simplifying Docker builds.

**Note:** Alembic migrations use the synchronous connection (psycopg3 sync) since Alembic's `run_migrations_online()` is inherently synchronous.

---

## 6. Priority Queue via Database Ordering

**Decision:** Job priority is implemented as an integer column on the `jobs` table, ordered `DESC` in all worker queries.

**Why:**
- Simple, no external priority queue infrastructure needed.
- Priority is persistent — survives restarts.
- Integer range (0-100) is flexible enough to express priority tiers (critical=100, high=75, normal=50, low=25).

**Trade-off:** True O(log n) priority queue semantics require a heap structure. Database ordering is O(n log n) per query but indexed, so it's fast enough for queues up to millions of jobs.

---

## 7. Dead Letter Queue as a First-Class Entity

**Decision:** Failed jobs that exhaust retries are moved to a `dead_letter_queue` table, not deleted.

**Why:**
- Preserves the full job payload and failure reason for post-mortem debugging.
- Supports requeue: the DLQ entry can be marked as requeued and the original job reset to pending.
- Audit trail — know exactly what failed and why.

---

## 8. Backoff Strategy as a Policy Object

**Decision:** Retry behaviour (max retries, backoff type, delays) is configured at the Queue level via a `RetryPolicy` object, not hardcoded per-job.

**Why:**
- Queue-level configuration means all jobs in a queue inherit the same retry behaviour.
- Per-job `max_retries` override allows fine-grained control when needed.
- Three backoff types cover all real-world needs:
  - `fixed` — retry every N seconds.
  - `linear` — delay grows: N, 2N, 3N...
  - `exponential` — delay doubles: N, 2N, 4N, 8N (capped at max).

---

## 9. API-First Design with OpenAPI

**Decision:** All functionality is exposed via a RESTful FastAPI API with full OpenAPI documentation.

**Why:**
- Enables building a frontend dashboard, CLI, and SDK on top.
- FastAPI generates OpenAPI schema automatically — no manual spec maintenance.
- JWT authentication keeps the API stateless.

Available at: `http://localhost:8000/docs`

---

## 10. UUID Primary Keys

**Decision:** All entities use UUID v4 primary keys, not auto-increment integers.

**Why:**
- IDs are safe to expose in URLs — no enumeration attacks.
- Unique across services and DBs — important if sharding is ever needed.
- IDs can be generated client-side before insertion.

---

## 11. Milestone-Based Development Order

**Decision:** Implementation followed a strict dependency order: infrastructure → schema → auth → resources → scheduler → workers → integration tests → docs.

**Why:**
- Earlier milestones provide the foundation for later ones.
- Testing at each layer catches issues before they propagate.
- Mirrors how a real engineering team would structure sprints.
