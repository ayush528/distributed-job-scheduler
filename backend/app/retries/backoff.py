"""
Backoff delay calculation for retry policies.
"""
from datetime import timedelta

from app.retries.models import BackoffType, RetryPolicy


def compute_next_retry_delay(attempt: int, policy: RetryPolicy) -> timedelta:
    """
    Calculate the delay before the next retry attempt.

    Args:
        attempt: The current attempt number (1-based, the attempt that just FAILED).
        policy: The RetryPolicy for this queue.

    Returns:
        timedelta representing how long to wait before the next attempt.
    """
    base = policy.base_delay_seconds
    max_d = policy.max_delay_seconds

    if policy.backoff_type == BackoffType.fixed:
        delay_seconds = base
    elif policy.backoff_type == BackoffType.linear:
        delay_seconds = base * attempt
    else:  # exponential
        delay_seconds = min(base * (2 ** (attempt - 1)), max_d)

    return timedelta(seconds=min(delay_seconds, max_d))
