# Database Schema & ER Diagram

## Entity Relationship Diagram

```mermaid
erDiagram
    ORGANIZATIONS {
        uuid id PK
        string name
        string slug UK
        string description
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    USERS {
        uuid id PK
        uuid organization_id FK
        string email UK
        string hashed_password
        string full_name
        boolean is_active
        boolean is_superuser
        timestamp created_at
        timestamp updated_at
    }

    PROJECTS {
        uuid id PK
        uuid organization_id FK
        string name
        string slug
        string description
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    QUEUES {
        uuid id PK
        uuid project_id FK
        string name
        string slug
        string description
        integer concurrency_limit
        boolean is_paused
        timestamp created_at
        timestamp updated_at
    }

    RETRY_POLICIES {
        uuid id PK
        uuid queue_id FK "1:1"
        integer max_retries
        string backoff_type
        integer base_delay_seconds
        integer max_delay_seconds
        timestamp created_at
        timestamp updated_at
    }

    JOBS {
        uuid id PK
        uuid queue_id FK
        string name
        string job_type
        string status
        integer priority
        json payload
        string cron_expression
        timestamp scheduled_at
        timestamp next_run_at
        integer max_retries
        integer attempt_count
        timestamp created_at
        timestamp updated_at
    }

    JOB_EXECUTIONS {
        uuid id PK
        uuid job_id FK
        uuid worker_id FK
        string status
        integer attempt_number
        timestamp scheduled_at
        timestamp started_at
        timestamp completed_at
        timestamp last_heartbeat_at
        string error_message
        timestamp created_at
        timestamp updated_at
    }

    WORKERS {
        uuid id PK
        string hostname
        string status
        integer max_concurrency
        timestamp last_heartbeat_at
        timestamp registered_at
        timestamp created_at
        timestamp updated_at
    }

    DEAD_LETTER_QUEUE {
        uuid id PK
        uuid job_id FK
        uuid execution_id FK
        string reason
        json payload
        boolean is_requeued
        timestamp requeued_at
        timestamp created_at
        timestamp updated_at
    }

    EXECUTION_LOGS {
        uuid id PK
        uuid execution_id FK
        string level
        string message
        json extra
        timestamp created_at
    }

    ORGANIZATIONS ||--o{ USERS : "has"
    ORGANIZATIONS ||--o{ PROJECTS : "owns"
    PROJECTS ||--o{ QUEUES : "contains"
    QUEUES ||--o| RETRY_POLICIES : "has one"
    QUEUES ||--o{ JOBS : "contains"
    JOBS ||--o{ JOB_EXECUTIONS : "has"
    WORKERS ||--o{ JOB_EXECUTIONS : "processes"
    JOB_EXECUTIONS ||--o{ EXECUTION_LOGS : "emits"
    JOB_EXECUTIONS ||--o| DEAD_LETTER_QUEUE : "may become"
    JOBS ||--o| DEAD_LETTER_QUEUE : "linked to"
```

---

## Table Reference

### `organizations`
Top-level tenant container. All resources belong to an organization.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | PK, v4 |
| `name` | VARCHAR(255) | Org display name |
| `slug` | VARCHAR(255) | Unique URL-safe identifier |
| `description` | TEXT | Optional |
| `is_active` | BOOLEAN | Soft-delete flag, default `true` |
| `created_at` | TIMESTAMPTZ | Auto-set |
| `updated_at` | TIMESTAMPTZ | Auto-updated |

**Indexes:** `UNIQUE(slug)`, `idx_organizations_is_active`

---

### `users`
Authentication and identity, scoped to an organization.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | PK |
| `organization_id` | UUID | FK → `organizations` |
| `email` | VARCHAR(255) | Unique globally |
| `hashed_password` | VARCHAR(255) | bcrypt hash |
| `full_name` | VARCHAR(255) | Optional |
| `is_active` | BOOLEAN | Default `true` |
| `is_superuser` | BOOLEAN | Default `false` |

**Indexes:** `UNIQUE(email)`, `idx_users_organization_id`

---

### `projects`
Logical grouping of queues within an organization.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | PK |
| `organization_id` | UUID | FK → `organizations` |
| `name` | VARCHAR(255) | |
| `slug` | VARCHAR(255) | Unique per organization |
| `description` | TEXT | Optional |
| `is_active` | BOOLEAN | Default `true` |

**Indexes:** `UNIQUE(organization_id, slug)`, `idx_projects_organization_id`

---

### `queues`
Named job queue with concurrency control.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | PK |
| `project_id` | UUID | FK → `projects` |
| `name` | VARCHAR(255) | |
| `slug` | VARCHAR(255) | Unique per project |
| `description` | TEXT | Optional |
| `concurrency_limit` | INTEGER | Max concurrent executions |
| `is_paused` | BOOLEAN | Pauses worker polling |

**Indexes:** `UNIQUE(project_id, slug)`, `idx_queues_project_id`, `idx_queues_is_paused`

---

### `retry_policies`
Configures retry behaviour for all jobs in a queue. One-to-one with `queues`.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | PK |
| `queue_id` | UUID | FK → `queues`, UNIQUE |
| `max_retries` | INTEGER | 0 = no retry |
| `backoff_type` | ENUM | `fixed` \| `linear` \| `exponential` |
| `base_delay_seconds` | INTEGER | Base wait between retries |
| `max_delay_seconds` | INTEGER | Upper cap on backoff |

---

### `jobs`
The primary job entity representing user intent.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | PK |
| `queue_id` | UUID | FK → `queues` |
| `name` | VARCHAR(255) | |
| `job_type` | ENUM | `immediate` \| `delayed` \| `cron` \| `batch` |
| `status` | ENUM | `pending` \| `running` \| `completed` \| `failed` \| `dead` \| `cancelled` |
| `priority` | INTEGER | 0-100, higher = first |
| `payload` | JSONB | Handler-specific data |
| `cron_expression` | VARCHAR | For cron jobs only |
| `scheduled_at` | TIMESTAMPTZ | For delayed jobs |
| `next_run_at` | TIMESTAMPTZ | Computed by scheduler |
| `max_retries` | INTEGER | Overrides queue policy if set |
| `attempt_count` | INTEGER | Number of execution attempts |

**Indexes:**
- `idx_jobs_queue_id_status` — worker polling filter
- `idx_jobs_next_run_at` — scheduler tick filter
- `idx_jobs_status_priority` — priority ordering for claims

---

### `job_executions`
Each attempt to execute a job. Multiple rows per job on retries.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | PK |
| `job_id` | UUID | FK → `jobs` |
| `worker_id` | UUID | FK → `workers`, nullable |
| `status` | ENUM | `pending` \| `running` \| `completed` \| `failed` |
| `attempt_number` | INTEGER | 1-indexed |
| `scheduled_at` | TIMESTAMPTZ | When this execution becomes eligible |
| `started_at` | TIMESTAMPTZ | When worker claimed it |
| `completed_at` | TIMESTAMPTZ | When it finished |
| `last_heartbeat_at` | TIMESTAMPTZ | Liveness ping from worker |
| `error_message` | TEXT | Set on failure |

**Indexes:**
- `idx_executions_status_scheduled_at` — primary worker poll index
- `idx_executions_job_id` — execution history lookup
- `idx_executions_last_heartbeat_at` — stale execution recovery

**Critical:** The worker poll query uses `SELECT FOR UPDATE SKIP LOCKED` on this table.

---

### `workers`
Registry of active worker processes.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | PK |
| `hostname` | VARCHAR(255) | Worker host identifier |
| `status` | ENUM | `idle` \| `busy` \| `dead` |
| `max_concurrency` | INTEGER | Worker slot count |
| `last_heartbeat_at` | TIMESTAMPTZ | Used for liveness detection |
| `registered_at` | TIMESTAMPTZ | First seen timestamp |

**Indexes:** `idx_workers_status`, `idx_workers_last_heartbeat_at`

---

### `dead_letter_queue`
Permanent record of jobs that exhausted all retry attempts.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | PK |
| `job_id` | UUID | FK → `jobs` |
| `execution_id` | UUID | FK → `job_executions` |
| `reason` | TEXT | Final failure message |
| `payload` | JSONB | Snapshot of job payload at time of failure |
| `is_requeued` | BOOLEAN | Set when manually requeued |
| `requeued_at` | TIMESTAMPTZ | Timestamp of requeue |

---

### `execution_logs`
Structured log entries emitted during job execution.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | PK |
| `execution_id` | UUID | FK → `job_executions` |
| `level` | ENUM | `debug` \| `info` \| `warn` \| `error` |
| `message` | TEXT | Log message body |
| `extra` | JSONB | Arbitrary structured context |
| `created_at` | TIMESTAMPTZ | Log timestamp |

**Indexes:** `idx_execution_logs_execution_id`, `idx_execution_logs_level`

---

## State Machine

### Job Status Transitions

```
draft ──────────────────────────────────────────────────────────┐
  │                                                             ▼
pending ──────► running ──────► completed (terminal)         cancelled (terminal)
  │                │
  │                ├──────► failed ──────► pending (retry)
  │                │              └──────► dead (terminal, max retries)
  └──────────────────────────────► cancelled (terminal)
```

### Job Execution Status Transitions

```
pending ──────► running ──────► completed
                    └──────────► failed
```

---

## Migration History

| Version | Name | Description |
|---------|------|-------------|
| `001` | `initial_schema` | All tables created in one migration |

Run migrations: `alembic upgrade head`
Rollback: `alembic downgrade -1`
