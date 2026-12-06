"""Qt-based off-UI-thread background job runner with cooperative cancellation."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from ai_2d_asset_studio.domain.job import CancellationToken, JobRecord, JobStatus

logger = logging.getLogger(__name__)


class JobCancelledException(Exception):
    """Internal control-flow exception raised when a cooperative task observes cancellation."""


class JobContext:
    """Execution context passed to background job callables."""

    def __init__(
        self,
        job_id: str,
        token: CancellationToken,
        progress_emitter: Callable[[int | None, str | None], None],
    ) -> None:
        self.job_id = job_id
        self._token = token
        self._progress_emitter = progress_emitter

    @property
    def is_cancelled(self) -> bool:
        """Return True if cooperative cancellation has been requested."""
        return self._token.is_cancelled

    def check_cancelled(self) -> None:
        """Raise JobCancelledException if cancellation was requested."""
        if self._token.is_cancelled:
            raise JobCancelledException()

    def report_progress(self, progress: int | None, message: str | None = None) -> None:
        """Emit a thread-safe progress/status update."""
        self._progress_emitter(progress, message)


class _WorkerSignals(QObject):
    started = Signal(str)
    progress = Signal(str, object, object)
    succeeded = Signal(str)
    failed = Signal(str, str)
    cancelled = Signal(str)


class _JobRunnable(QRunnable):
    def __init__(
        self,
        job_id: str,
        token: CancellationToken,
        task: Callable[[JobContext], Any],
        signals: _WorkerSignals,
    ) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self._job_id = job_id
        self._token = token
        self._task = task
        self._signals = signals

    def run(self) -> None:
        if self._token.is_cancelled:
            self._signals.cancelled.emit(self._job_id)
            return

        self._signals.started.emit(self._job_id)
        ctx = JobContext(
            job_id=self._job_id,
            token=self._token,
            progress_emitter=lambda pct, msg: self._signals.progress.emit(self._job_id, pct, msg),
        )
        try:
            self._task(ctx)
        except JobCancelledException:
            self._signals.cancelled.emit(self._job_id)
        except Exception as exc:
            logger.exception("Background job %s failed", self._job_id)
            self._signals.failed.emit(self._job_id, f"{type(exc).__name__}: {exc}")
        else:
            if self._token.is_cancelled:
                self._signals.cancelled.emit(self._job_id)
            else:
                self._signals.succeeded.emit(self._job_id)


class QtJobRunner(QObject):
    """Runs background jobs on a QThreadPool and dispatches updates on the Qt main thread."""

    job_updated = Signal(str)

    def __init__(self, max_threads: int = 2, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(max(1, max_threads))
        self._jobs: dict[str, JobRecord] = {}
        self._tokens: dict[str, CancellationToken] = {}
        self._order: list[str] = []

        self._signals = _WorkerSignals(self)
        self._signals.started.connect(self._on_started)
        self._signals.progress.connect(self._on_progress)
        self._signals.succeeded.connect(self._on_succeeded)
        self._signals.failed.connect(self._on_failed)
        self._signals.cancelled.connect(self._on_cancelled)

    def submit(self, job: JobRecord, task: Callable[[JobContext], Any]) -> JobRecord:
        """Queue a job for background execution."""
        token = CancellationToken()
        self._jobs[job.id] = job
        self._tokens[job.id] = token
        self._order.append(job.id)
        self.job_updated.emit(job.id)

        runnable = _JobRunnable(job.id, token, task, self._signals)
        self._pool.start(runnable)
        return job

    def cancel(self, job_id: str) -> bool:
        """Request cooperative cancellation if supported and the job is active."""
        job = self._jobs.get(job_id)
        token = self._tokens.get(job_id)
        if job is None or token is None or job.is_terminal or not job.cancellable:
            return False

        token.cancel()
        if job.status == JobStatus.QUEUED:
            job.transition_to(JobStatus.CANCELLED, message="Cancelled before start")
            self.job_updated.emit(job_id)
            return True

        if job.status == JobStatus.RUNNING:
            job.transition_to(JobStatus.CANCELLING, message="Cancelling...")
            self.job_updated.emit(job_id)
            return True

        return False

    def get_job(self, job_id: str) -> JobRecord | None:
        """Return a job record by ID."""
        return self._jobs.get(job_id)

    def list_jobs(self) -> list[JobRecord]:
        """Return all jobs newest-first."""
        return [self._jobs[jid] for jid in reversed(self._order) if jid in self._jobs]

    def wait_for_all(self, timeout_ms: int = 5000) -> bool:
        """Wait for queued/running workers to finish."""
        return self._pool.waitForDone(timeout_ms)

    def shutdown(self, timeout_ms: int = 3000) -> bool:
        """Cancel active cancellable jobs and wait for worker threads up to timeout_ms.

        Non-cancellable tasks cannot be interrupted cooperatively; if they do not finish
        within timeout_ms, this method logs a warning, returns False, and leaves the
        thread pool and signal bridge alive rather than destroying active dependencies.
        Repeated calls are safe and idempotent.
        """
        for jid, job in self._jobs.items():
            if not job.is_terminal and job.cancellable:
                token = self._tokens.get(jid)
                if token is not None:
                    token.cancel()

        finished = self._pool.waitForDone(timeout_ms)
        if not finished:
            logger.warning(
                "Timed out after %d ms waiting for background workers; "
                "non-cancellable or long-running tasks may still be executing.",
                timeout_ms,
            )
        return finished

    def _on_started(self, job_id: str) -> None:
        job = self._jobs.get(job_id)
        if job is None or job.is_terminal:
            return
        if job.status == JobStatus.QUEUED:
            job.transition_to(JobStatus.RUNNING, message="Running")
            self.job_updated.emit(job_id)

    def _on_progress(self, job_id: str, progress: object, message: object) -> None:
        job = self._jobs.get(job_id)
        if job is None or job.is_terminal:
            return
        pct = progress if isinstance(progress, int) else None
        msg = message if isinstance(message, str) else None
        try:
            job.update_progress(pct, msg)
        except Exception as exc:
            logger.warning("Ignoring invalid progress update for job %s: %s", job_id, exc)
            return
        self.job_updated.emit(job_id)

    def _on_succeeded(self, job_id: str) -> None:
        job = self._jobs.get(job_id)
        if job is None or job.is_terminal:
            return
        job.transition_to(JobStatus.SUCCEEDED, message="Completed")
        self.job_updated.emit(job_id)

    def _on_failed(self, job_id: str, error_summary: str) -> None:
        job = self._jobs.get(job_id)
        if job is None or job.is_terminal:
            return
        job.transition_to(
            JobStatus.FAILED,
            message="Failed",
            error_summary=error_summary,
        )
        self.job_updated.emit(job_id)

    def _on_cancelled(self, job_id: str) -> None:
        job = self._jobs.get(job_id)
        if job is None or job.is_terminal:
            return
        job.transition_to(JobStatus.CANCELLED, message="Cancelled")
        self.job_updated.emit(job_id)
