"""Background job domain model, state machine, and cooperative cancellation token."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from ai_2d_asset_studio.domain.project import utc_now
from ai_2d_asset_studio.shared.errors import ValidationError


class JobStatus(StrEnum):
    """Lifecycle states for background jobs."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLING = "cancelling"
    CANCELLED = "cancelled"


_ALLOWED_TRANSITIONS: dict[JobStatus, frozenset[JobStatus]] = {
    JobStatus.QUEUED: frozenset({JobStatus.RUNNING, JobStatus.CANCELLED, JobStatus.FAILED}),
    JobStatus.RUNNING: frozenset({JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLING}),
    JobStatus.CANCELLING: frozenset({JobStatus.CANCELLED, JobStatus.FAILED, JobStatus.SUCCEEDED}),
    JobStatus.SUCCEEDED: frozenset(),
    JobStatus.FAILED: frozenset(),
    JobStatus.CANCELLED: frozenset(),
}

TERMINAL_JOB_STATUSES: frozenset[JobStatus] = frozenset(
    {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED}
)


class CancellationToken:
    """Thread-safe cooperative cancellation token for background tasks."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        """Signal cooperative cancellation."""
        self._event.set()

    @property
    def is_cancelled(self) -> bool:
        """Return True once cancellation has been requested."""
        return self._event.is_set()


@dataclass(slots=True)
class JobRecord:
    """Represents a background job's state, progress, timestamps, and error summary."""

    id: str
    kind: str
    display_name: str
    status: JobStatus = JobStatus.QUEUED
    progress: int | None = None
    message: str = "Queued"
    created_at: datetime = field(default_factory=utc_now)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    error_summary: str | None = None
    cancellable: bool = True

    @classmethod
    def create(
        cls,
        kind: str,
        display_name: str,
        *,
        cancellable: bool = True,
    ) -> JobRecord:
        """Create a new queued JobRecord with a unique ID."""
        if not kind.strip():
            raise ValidationError("Job kind cannot be empty.")
        if not display_name.strip():
            raise ValidationError("Job display_name cannot be empty.")
        return cls(
            id=str(uuid.uuid4()),
            kind=kind.strip(),
            display_name=display_name.strip(),
            cancellable=cancellable,
        )

    @property
    def is_terminal(self) -> bool:
        """Return True if the job has reached a final state."""
        return self.status in TERMINAL_JOB_STATUSES

    def transition_to(
        self,
        new_status: JobStatus,
        *,
        message: str | None = None,
        error_summary: str | None = None,
    ) -> None:
        """Transition to new_status if valid, otherwise raise ValidationError."""
        allowed = _ALLOWED_TRANSITIONS[self.status]
        if new_status not in allowed:
            raise ValidationError(
                f"Invalid job state transition: {self.status.value} -> {new_status.value}."
            )

        now = utc_now()
        self.status = new_status
        if new_status == JobStatus.RUNNING and self.started_at is None:
            self.started_at = now
        if new_status in TERMINAL_JOB_STATUSES:
            self.finished_at = now
            if new_status == JobStatus.SUCCEEDED and self.progress is not None:
                self.progress = 100

        if message is not None:
            self.message = message
        if error_summary is not None:
            self.error_summary = error_summary

    def update_progress(self, progress: int | None, message: str | None = None) -> None:
        """Update job progress monotonically (0..100 or None for unknown)."""
        if self.is_terminal:
            raise ValidationError("Cannot update progress of a finished job.")
        if progress is not None:
            if progress < 0 or progress > 100:
                raise ValidationError("Job progress must be between 0 and 100.")
            if self.progress is not None and progress < self.progress:
                raise ValidationError(
                    f"Job progress must be monotonic ({progress} < {self.progress})."
                )
            self.progress = progress
        if message is not None:
            self.message = message
