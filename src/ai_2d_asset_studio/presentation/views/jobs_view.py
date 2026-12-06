"""Jobs / Activity view backed by JobService with in-place row updates."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ai_2d_asset_studio.application.job_service import JobService
from ai_2d_asset_studio.domain.job import JobRecord, JobStatus
from ai_2d_asset_studio.presentation.components import (
    CardFrame,
    EmptyStateWidget,
    SectionHeader,
    StatusBadge,
)


def _badge_variant(status: JobStatus) -> str:
    return {
        JobStatus.QUEUED: "neutral",
        JobStatus.RUNNING: "info",
        JobStatus.SUCCEEDED: "success",
        JobStatus.FAILED: "error",
        JobStatus.CANCELLING: "warning",
        JobStatus.CANCELLED: "warning",
    }[status]


class _JobRowWidget(CardFrame):
    """Reusable job row that updates in place without widget recreation."""

    def __init__(self, job: JobRecord, job_service: JobService) -> None:
        super().__init__()
        self._job_id = job.id
        self._job_service = job_service
        self._is_terminal = job.is_terminal
        self._error_expanded = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        top = QHBoxLayout()
        self._title_label = QLabel(job.display_name)
        self._title_label.setObjectName("CardTitleLabel")
        top.addWidget(self._title_label, stretch=1)

        self._badge = StatusBadge()
        top.addWidget(self._badge)

        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.clicked.connect(lambda: self._job_service.cancel_job(self._job_id))
        top.addWidget(self._cancel_btn)

        layout.addLayout(top)

        self._progress = QProgressBar()
        layout.addWidget(self._progress)

        self._meta_label = QLabel()
        self._meta_label.setObjectName("SubtitleLabel")
        self._meta_label.setWordWrap(True)
        layout.addWidget(self._meta_label)

        self._toggle_error_btn = QPushButton("Show Error Details")
        self._toggle_error_btn.setObjectName("TertiaryButton")
        self._toggle_error_btn.clicked.connect(self._toggle_error_details)
        layout.addWidget(self._toggle_error_btn, alignment=Qt.AlignmentFlag.AlignLeft)

        self._error_label = QLabel()
        self._error_label.setObjectName("MutedLabel")
        self._error_label.setWordWrap(True)
        self._error_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._error_label.setVisible(False)
        layout.addWidget(self._error_label)

        self.update_from_job(job)

    @property
    def is_terminal(self) -> bool:
        """Return whether this row currently represents a terminal job."""
        return self._is_terminal

    def _toggle_error_details(self) -> None:
        self._error_expanded = not self._error_expanded
        self._error_label.setVisible(self._error_expanded)
        self._toggle_error_btn.setText(
            "Hide Error Details" if self._error_expanded else "Show Error Details"
        )

    def update_from_job(self, job: JobRecord) -> None:
        """Update row widgets in place from the latest JobRecord state."""
        self._is_terminal = job.is_terminal
        self._title_label.setText(job.display_name)

        self._badge.setText(job.status.value.upper())
        self._badge.set_variant(_badge_variant(job.status))

        show_cancel = job.cancellable and not job.is_terminal
        self._cancel_btn.setVisible(show_cancel)
        self._cancel_btn.setEnabled(show_cancel and job.status != JobStatus.CANCELLING)

        if job.progress is None:
            if job.is_terminal:
                self._progress.setRange(0, 100)
                self._progress.setValue(100 if job.status == JobStatus.SUCCEEDED else 0)
            else:
                self._progress.setRange(0, 0)
        else:
            self._progress.setRange(0, 100)
            self._progress.setValue(job.progress)

        self._meta_label.setText(f"{job.kind}  •  {job.message}")

        has_error = bool(job.error_summary)
        self._toggle_error_btn.setVisible(has_error)
        if has_error:
            self._error_label.setText(f"Error: {job.error_summary}")
            self._error_label.setVisible(self._error_expanded)
        else:
            self._error_label.clear()
            self._error_label.setVisible(False)


class JobsView(QWidget):
    """Displays active and completed/recent background jobs with in-place updates."""

    def __init__(self, job_service: JobService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._job_service = job_service
        self._rows: dict[str, _JobRowWidget] = {}
        self._job_service.job_updated.connect(self._on_job_updated)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)

        layout.addWidget(
            SectionHeader(
                "Jobs / Activity",
                "Local background task queue. Long-running work executes off the UI thread.",
            )
        )

        demo_row = QHBoxLayout()
        demo_ok_btn = QPushButton("[Demo] Run Sample Job")
        demo_ok_btn.setToolTip("Runs a deterministic demonstration job off the UI thread")
        demo_ok_btn.clicked.connect(lambda: self._job_service.submit_demo_job(should_fail=False))

        demo_fail_btn = QPushButton("[Demo] Run Failing Job")
        demo_fail_btn.setToolTip("Runs a demonstration job that simulates a safe failure")
        demo_fail_btn.clicked.connect(lambda: self._job_service.submit_demo_job(should_fail=True))

        demo_row.addWidget(demo_ok_btn)
        demo_row.addWidget(demo_fail_btn)
        demo_row.addStretch(1)
        layout.addLayout(demo_row)

        self._empty_state = EmptyStateWidget(
            "No Background Jobs Yet",
            "Future media imports, frame extraction, and exports will appear here. You can run "
            "a clearly labeled [Demo] job above to test background execution.",
        )
        layout.addWidget(self._empty_state)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._list_container = QWidget()
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(0, 0, 8, 0)
        self._list_layout.setSpacing(12)

        self._active_header = QLabel("ACTIVE JOBS")
        self._active_header.setObjectName("SectionHeader")
        self._list_layout.addWidget(self._active_header)

        self._active_layout = QVBoxLayout()
        self._active_layout.setSpacing(8)
        self._list_layout.addLayout(self._active_layout)

        self._completed_header = QLabel("RECENT / COMPLETED JOBS")
        self._completed_header.setObjectName("SectionHeader")
        self._list_layout.addWidget(self._completed_header)

        self._completed_layout = QVBoxLayout()
        self._completed_layout.setSpacing(8)
        self._list_layout.addLayout(self._completed_layout)

        self._list_layout.addStretch(1)
        self._scroll.setWidget(self._list_container)
        layout.addWidget(self._scroll, stretch=1)

        self.refresh()

    def _on_job_updated(self, job_id: str) -> None:
        job = self._job_service.get_job(job_id)
        if job is None:
            self.refresh()
            return

        existing_row = self._rows.get(job_id)
        if existing_row is None:
            self._insert_new_row(job)
        else:
            was_terminal = existing_row.is_terminal
            existing_row.update_from_job(job)
            if not was_terminal and job.is_terminal:
                self._active_layout.removeWidget(existing_row)
                self._completed_layout.insertWidget(0, existing_row)

        self._update_section_visibility()

    def _insert_new_row(self, job: JobRecord) -> None:
        row = _JobRowWidget(job, self._job_service)
        self._rows[job.id] = row
        target = self._completed_layout if job.is_terminal else self._active_layout
        target.insertWidget(0, row)

    def _update_section_visibility(self) -> None:
        has_active = self._active_layout.count() > 0
        has_completed = self._completed_layout.count() > 0
        has_any = has_active or has_completed

        self._empty_state.setVisible(not has_any)
        self._scroll.setVisible(has_any)
        self._active_header.setVisible(has_active)
        self._completed_header.setVisible(has_completed)

    def refresh(self) -> None:
        """Synchronize rows with JobService, updating existing rows in place."""
        jobs = self._job_service.list_jobs()
        for job in reversed(jobs):
            existing = self._rows.get(job.id)
            if existing is None:
                self._insert_new_row(job)
            else:
                was_terminal = existing.is_terminal
                existing.update_from_job(job)
                if not was_terminal and job.is_terminal:
                    self._active_layout.removeWidget(existing)
                    self._completed_layout.insertWidget(0, existing)

        self._update_section_visibility()
