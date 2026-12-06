"""Off-UI-thread execution, progress, failure, cancellation, and cleanup tests."""

from __future__ import annotations

import logging
import os
import threading
import time

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

from ai_2d_asset_studio.application.job_service import JobService
from ai_2d_asset_studio.domain.job import JobStatus
from ai_2d_asset_studio.infrastructure.job_runner import JobContext, QtJobRunner


def _ensure_qt_app() -> QCoreApplication:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _pump_until(predicate: object, timeout_s: float = 3.0) -> bool:
    app = _ensure_qt_app()
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        app.processEvents()
        if callable(predicate) and predicate():
            return True
        time.sleep(0.01)
    app.processEvents()
    return bool(callable(predicate) and predicate())


def test_job_runs_off_ui_thread_and_delivers_progress() -> None:
    _ensure_qt_app()
    main_thread_id = threading.get_ident()
    worker_thread_ids: list[int] = []

    runner = QtJobRunner(max_threads=1)
    service = JobService(runner=runner)

    def _task(ctx: JobContext) -> None:
        worker_thread_ids.append(threading.get_ident())
        ctx.report_progress(50, "Halfway")
        ctx.report_progress(100, "Done")

    job = service.submit_job("test_job", "Off-thread Test", _task)
    assert _pump_until(lambda: job.status == JobStatus.SUCCEEDED)
    assert worker_thread_ids and worker_thread_ids[0] != main_thread_id
    assert job.progress == 100
    service.shutdown()


def test_job_failure_captures_safe_error_summary() -> None:
    _ensure_qt_app()
    service = JobService(QtJobRunner(max_threads=1))

    def _failing_task(_ctx: JobContext) -> None:
        raise ValueError("Corrupt input frame")

    job = service.submit_job("fail_job", "Failing Test", _failing_task)
    assert _pump_until(lambda: job.status == JobStatus.FAILED)
    assert job.error_summary is not None
    assert "Corrupt input frame" in job.error_summary
    service.shutdown()


def test_job_cooperative_cancellation_and_queued_cancellation() -> None:
    _ensure_qt_app()
    service = JobService(QtJobRunner(max_threads=1))

    started = threading.Event()
    release = threading.Event()

    def _blocking_cancellable(ctx: JobContext) -> None:
        started.set()
        while not ctx.is_cancelled:
            if release.wait(timeout=0.02):
                break
        ctx.check_cancelled()

    running_job = service.submit_job("block", "Running Cancellable", _blocking_cancellable)
    queued_job = service.submit_job("queued", "Queued Job", lambda _ctx: None)

    assert started.wait(timeout=2.0)
    assert _pump_until(lambda: running_job.status == JobStatus.RUNNING)

    # Cancel queued job before it starts
    assert service.cancel_job(queued_job.id) is True
    assert queued_job.status == JobStatus.CANCELLED

    # Cancel running job cooperatively
    assert service.cancel_job(running_job.id) is True
    assert running_job.status in {JobStatus.CANCELLING, JobStatus.CANCELLED}
    assert _pump_until(lambda: running_job.status == JobStatus.CANCELLED)

    # Non-cancellable job rejects cancellation
    non_cancel = service.submit_job(
        "nocancel", "Non-cancellable", lambda _ctx: None, cancellable=False
    )
    assert service.cancel_job(non_cancel.id) is False
    assert _pump_until(lambda: non_cancel.is_terminal)

    assert service.shutdown() is True
    # Repeated shutdown calls remain safe and idempotent
    assert service.shutdown() is True


def test_job_runner_shutdown_timeout_logs_warning_and_stays_alive(
    caplog: pytest.LogCaptureFixture,
) -> None:
    _ensure_qt_app()
    caplog.set_level(logging.WARNING, logger="ai_2d_asset_studio.infrastructure.job_runner")

    started = threading.Event()
    release = threading.Event()
    runner = QtJobRunner(max_threads=1)
    service = JobService(runner=runner)

    def _non_cancellable_slow(_ctx: JobContext) -> None:
        started.set()
        release.wait(timeout=2.0)

    job = service.submit_job(
        "slow", "Slow Non-Cancellable", _non_cancellable_slow, cancellable=False
    )
    assert started.wait(timeout=2.0)

    # Short timeout expires because non-cancellable task is still running
    assert service.shutdown(timeout_ms=30) is False
    assert any("Timed out" in rec.message for rec in caplog.records)

    # Release worker and allow clean completion while runner is still alive
    release.set()
    assert _pump_until(lambda: job.status == JobStatus.SUCCEEDED)
    assert service.shutdown(timeout_ms=2000) is True
