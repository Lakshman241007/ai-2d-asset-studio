"""Application-level background job orchestration service."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import SignalInstance

from ai_2d_asset_studio.domain.job import JobRecord
from ai_2d_asset_studio.infrastructure.job_runner import JobContext, QtJobRunner


class JobService:
    """Provides a stable application boundary for submitting and managing background jobs."""

    def __init__(self, runner: QtJobRunner | None = None) -> None:
        self._runner = runner or QtJobRunner()

    @property
    def job_updated(self) -> SignalInstance:
        """Signal emitted on the Qt main thread whenever a job's state or progress changes."""
        return self._runner.job_updated

    def submit_job(
        self,
        kind: str,
        display_name: str,
        task: Callable[[JobContext], Any],
        *,
        cancellable: bool = True,
    ) -> JobRecord:
        """Create and enqueue a new background job."""
        job = JobRecord.create(kind=kind, display_name=display_name, cancellable=cancellable)
        return self._runner.submit(job, task)

    def submit_demo_job(
        self,
        *,
        should_fail: bool = False,
        cancellable: bool = True,
        steps: int = 5,
        step_delay_s: float = 0.08,
    ) -> JobRecord:
        """Submit a deterministic demonstration job (for Phase 1 verification only)."""
        label = (
            "[Demo] Simulated Failure Job"
            if should_fail
            else "[Demo] Sample Background Task"
        )

        def _run_demo(ctx: JobContext) -> None:
            total = max(1, steps)
            for idx in range(1, total + 1):
                ctx.check_cancelled()
                time.sleep(step_delay_s)
                ctx.check_cancelled()
                pct = int((idx / total) * 100)
                ctx.report_progress(pct, f"Demo step {idx}/{total}")
                if should_fail and idx == max(1, total // 2):
                    raise RuntimeError("Simulated background task error")

        return self.submit_job(
            kind="demo_task",
            display_name=label,
            task=_run_demo,
            cancellable=cancellable,
        )

    def cancel_job(self, job_id: str) -> bool:
        """Request cooperative cancellation for a job if supported."""
        return self._runner.cancel(job_id)

    def get_job(self, job_id: str) -> JobRecord | None:
        """Return a job record by ID."""
        return self._runner.get_job(job_id)

    def list_jobs(self) -> list[JobRecord]:
        """Return all jobs newest-first."""
        return self._runner.list_jobs()

    def wait_for_all(self, timeout_ms: int = 5000) -> bool:
        """Wait for all queued and running jobs to complete."""
        return self._runner.wait_for_all(timeout_ms)

    def shutdown(self, timeout_ms: int = 3000) -> bool:
        """Cleanly cancel active cancellable jobs and wait for worker threads."""
        return self._runner.shutdown(timeout_ms)
