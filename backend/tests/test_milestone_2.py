"""
Milestone 2 tests — Database models and schema.

Tests that all SQLAlchemy models import cleanly and have the correct columns.
No DB connection required — purely structural.
"""
import pytest
import uuid
from sqlalchemy import inspect
from sqlalchemy.orm import DeclarativeBase

from app.db.base import Base
from app.organizations.models import Organization
from app.users.models import User
from app.projects.models import Project
from app.queues.models import Queue
from app.retries.models import RetryPolicy, BackoffType
from app.workers.models import Worker, WorkerStatus
from app.jobs.models import Job, JobExecution, JobStatus, JobType, ExecutionStatus
from app.dlq.models import DeadLetterEntry
from app.logs.models import ExecutionLog, LogLevel


class TestModelImports:
    def test_all_models_importable(self):
        """All domain models can be imported without error."""
        assert Organization is not None
        assert User is not None
        assert Project is not None
        assert Queue is not None
        assert RetryPolicy is not None
        assert Worker is not None
        assert Job is not None
        assert JobExecution is not None
        assert DeadLetterEntry is not None
        assert ExecutionLog is not None

    def test_all_models_registered_in_metadata(self):
        """All models are registered in Base.metadata."""
        table_names = set(Base.metadata.tables.keys())
        expected = {
            "organizations", "users", "projects", "queues",
            "retry_policies", "workers", "jobs", "job_executions",
            "dead_letter_queue", "execution_logs",
        }
        assert expected.issubset(table_names), f"Missing tables: {expected - table_names}"


class TestOrganizationModel:
    def test_tablename(self):
        assert Organization.__tablename__ == "organizations"

    def test_required_columns(self):
        cols = {c.key for c in inspect(Organization).mapper.columns}
        assert "id" in cols
        assert "name" in cols
        assert "slug" in cols
        assert "is_active" in cols
        assert "created_at" in cols
        assert "updated_at" in cols


class TestUserModel:
    def test_tablename(self):
        assert User.__tablename__ == "users"

    def test_required_columns(self):
        cols = {c.key for c in inspect(User).mapper.columns}
        assert "email" in cols
        assert "hashed_password" in cols
        assert "organization_id" in cols
        assert "is_superuser" in cols


class TestJobModel:
    def test_tablename(self):
        assert Job.__tablename__ == "jobs"

    def test_status_enum_values(self):
        statuses = {s.value for s in JobStatus}
        assert "pending" in statuses
        assert "running" in statuses
        assert "completed" in statuses
        assert "failed" in statuses
        assert "dead" in statuses

    def test_job_type_enum_values(self):
        types = {t.value for t in JobType}
        assert "immediate" in types
        assert "delayed" in types
        assert "cron" in types


class TestWorkerModel:
    def test_status_enum_values(self):
        statuses = {s.value for s in WorkerStatus}
        assert "idle" in statuses
        assert "busy" in statuses
        assert "dead" in statuses

    def test_last_heartbeat_at_column(self):
        cols = {c.key for c in inspect(Worker).mapper.columns}
        assert "last_heartbeat_at" in cols


class TestRetryPolicyModel:
    def test_backoff_types(self):
        types = {t.value for t in BackoffType}
        assert "fixed" in types
        assert "linear" in types
        assert "exponential" in types


class TestExecutionLogModel:
    def test_log_levels(self):
        levels = {l.value for l in LogLevel}
        assert "debug" in levels
        assert "info" in levels
        assert "warn" in levels
        assert "error" in levels
