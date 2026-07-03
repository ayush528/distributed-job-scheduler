# API Reference

Base URL: `http://localhost:8000/api/v1`
Interactive docs: `http://localhost:8000/docs`

All protected endpoints require: `Authorization: Bearer <access_token>`

---

## Authentication

### `POST /auth/register`
Register a new user.

**Request:**
```json
{ "email": "user@example.com", "password": "securepassword", "full_name": "Jane Doe" }
```
**Response `201`:**
```json
{ "id": "uuid", "email": "user@example.com", "full_name": "Jane Doe", "is_active": true }
```

### `POST /auth/login`
Obtain a JWT access token.

**Request:**
```json
{ "email": "user@example.com", "password": "securepassword" }
```
**Response `200`:**
```json
{ "access_token": "eyJ...", "token_type": "bearer" }
```

### `GET /auth/me` 🔒
Get the current authenticated user.

---

## Organizations

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/organizations` | Create organization |
| `GET` | `/organizations/{id}` | Get organization |
| `PATCH` | `/organizations/{id}` | Update organization |
| `DELETE` | `/organizations/{id}` | Soft delete organization |

**Create Request:**
```json
{ "name": "Acme Corp", "slug": "acme-corp", "description": "Optional" }
```

---

## Projects

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/organizations/{org_id}/projects` | Create project |
| `GET` | `/organizations/{org_id}/projects` | List projects (paginated) |
| `GET` | `/projects/{id}` | Get project |
| `PATCH` | `/projects/{id}` | Update project |
| `DELETE` | `/projects/{id}` | Delete project |

---

## Queues

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/projects/{project_id}/queues` | Create queue |
| `GET` | `/projects/{project_id}/queues` | List queues |
| `GET` | `/queues/{id}` | Get queue |
| `PATCH` | `/queues/{id}` | Update queue |
| `DELETE` | `/queues/{id}` | Delete queue |
| `POST` | `/queues/{id}/pause` | Pause queue |
| `POST` | `/queues/{id}/resume` | Resume queue |

**Create Request:**
```json
{
  "name": "email-sender",
  "slug": "email-sender",
  "concurrency_limit": 10,
  "description": "Email delivery queue"
}
```

---

## Retry Policies

| Method | Path | Description |
|--------|------|-------------|
| `PUT` | `/queues/{queue_id}/retry-policy` | Upsert retry policy |
| `GET` | `/queues/{queue_id}/retry-policy` | Get retry policy |
| `DELETE` | `/queues/{queue_id}/retry-policy` | Delete retry policy |

**Request:**
```json
{
  "max_retries": 5,
  "backoff_type": "exponential",
  "base_delay_seconds": 30,
  "max_delay_seconds": 1800
}
```

`backoff_type` options: `fixed` | `linear` | `exponential`

---

## Jobs

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/queues/{queue_id}/jobs` | Create job |
| `GET` | `/queues/{queue_id}/jobs` | List jobs (paginated, filterable) |
| `GET` | `/jobs/{id}` | Get job |
| `POST` | `/jobs/{id}/cancel` | Cancel job |
| `GET` | `/jobs/{id}/executions` | List executions for job |

**Job Types:**

**Immediate job:**
```json
{
  "name": "send-welcome-email",
  "job_type": "immediate",
  "payload": { "type": "http_request", "method": "POST", "url": "https://api.example.com/email" },
  "priority": 75
}
```

**Delayed job:**
```json
{
  "name": "reminder-email",
  "job_type": "delayed",
  "scheduled_at": "2026-07-10T09:00:00Z",
  "payload": { "type": "noop" }
}
```

**Cron job:**
```json
{
  "name": "daily-report",
  "job_type": "cron",
  "cron_expression": "0 9 * * *",
  "payload": { "type": "http_request", "method": "GET", "url": "https://api.example.com/report" }
}
```

**Payload types:**
- `noop` — No operation, always succeeds. Fields: `sleep_seconds` (optional).
- `http_request` — HTTP call. Fields: `method`, `url`, `headers`, `body`.
- `shell_command` — Shell command. Fields: `command`.

**Filter jobs by status:** `GET /queues/{id}/jobs?status=failed&limit=20&offset=0`

Status values: `draft` | `pending` | `running` | `completed` | `failed` | `cancelled` | `dead`

---

## Dead Letter Queue

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/projects/{project_id}/dlq` | List DLQ entries |
| `GET` | `/dlq/{id}` | Get DLQ entry |
| `POST` | `/dlq/{id}/requeue` | Requeue failed job |

---

## Execution Logs

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/executions/{execution_id}/logs` | List logs (paginated, filterable by level) |

Query params: `level=error`, `limit=50`, `offset=0`

---

## Metrics

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/metrics/queues/{queue_id}` | Queue job counts by status |
| `GET` | `/metrics/projects/{project_id}` | Project-level dashboard data |
| `GET` | `/metrics/workers` | Worker health and concurrency stats |

**Queue metrics response:**
```json
{
  "queue_id": "uuid",
  "pending": 42,
  "running": 3,
  "completed": 1500,
  "failed": 12,
  "dead": 2,
  "cancelled": 5,
  "is_paused": false,
  "concurrency_limit": 10
}
```

**Worker metrics response:**
```json
{
  "total_workers": 3,
  "idle": 2,
  "busy": 1,
  "dead": 0,
  "total_running_jobs": 4
}
```

---

## Common Responses

| Status | Meaning |
|--------|---------|
| `200` | Success |
| `201` | Created |
| `204` | Deleted |
| `400` | Bad request / invalid state transition |
| `401` | Authentication required or token invalid |
| `403` | Forbidden |
| `404` | Resource not found |
| `409` | Conflict (duplicate slug/email) |
| `422` | Validation error |
| `500` | Internal server error |

**Error response shape:**
```json
{
  "error": "QUEUE_NOT_FOUND",
  "error_code": "QUEUE_NOT_FOUND",
  "message": "Queue not found."
}
```
