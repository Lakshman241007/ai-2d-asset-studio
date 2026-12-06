"""Unit tests for Phase 1 domain models: ArtBibleProfile, ProjectDefaults, and JobRecord."""

from __future__ import annotations

import pytest

from ai_2d_asset_studio.domain.art_bible import ArtBibleProfile
from ai_2d_asset_studio.domain.job import CancellationToken, JobRecord, JobStatus
from ai_2d_asset_studio.domain.project import ProjectDefaults
from ai_2d_asset_studio.shared.errors import CorruptProjectError, ValidationError


@pytest.mark.parametrize(
    ("style", "perspective"),
    [
        ("modern_hd_pixel_art", "isometric"),
        ("hand_painted", "top_down"),
        ("cartoon_stylized", "side_scroller"),
        ("anime_inspired", "three_quarter"),
    ],
)
def test_art_bible_supports_independent_style_and_perspective(
    style: str, perspective: str
) -> None:
    profile = ArtBibleProfile(
        project_id="proj-1",
        art_style=style,
        perspective=perspective,
        palette_notes="Warm highlights, cool shadows",
    )
    assert profile.art_style == style
    assert profile.perspective == perspective
    assert profile.reference_paths == ()


def test_art_bible_validation_rules() -> None:
    custom = ArtBibleProfile(
        project_id="proj-1",
        art_style="custom",
        custom_art_style="Woodcut Ink",
        perspective="custom",
        custom_perspective="Oblique 45",
    )
    assert custom.custom_art_style == "Woodcut Ink"

    with pytest.raises(ValidationError):
        ArtBibleProfile(project_id="proj-1", art_style="unknown_style")

    with pytest.raises(ValidationError):
        ArtBibleProfile(project_id="proj-1", art_style="custom", custom_art_style="  ")

    with pytest.raises(ValidationError):
        ArtBibleProfile(project_id="proj-1", perspective="custom", custom_perspective="")


def test_project_defaults_canvas_and_phase0_backward_compatibility() -> None:
    # Phase 0 project.json without Phase 1 fields
    phase0_dict = {
        "art_style": "pixel_art",
        "perspective": "top_down",
        "target_engine": "roblox",
        "fps": 16,
    }
    loaded = ProjectDefaults.from_dict(phase0_dict)
    assert loaded.description == ""
    assert loaded.canvas_width is None
    assert loaded.canvas_height is None
    assert loaded.transparency_mode == "alpha_rgba"

    with pytest.raises(ValidationError):
        ProjectDefaults(canvas_width=64, canvas_height=None)

    with pytest.raises(CorruptProjectError):
        ProjectDefaults.from_dict({"canvas_width": 0, "canvas_height": 64})


def test_job_state_machine_transitions_and_monotonic_progress() -> None:
    job = JobRecord.create("demo_task", "Test Job")
    assert job.status == JobStatus.QUEUED

    with pytest.raises(ValidationError):
        job.transition_to(JobStatus.SUCCEEDED)

    job.transition_to(JobStatus.RUNNING, message="Working")
    assert job.started_at is not None

    job.update_progress(25, "Quarter done")
    job.update_progress(50, "Half done")
    with pytest.raises(ValidationError):
        job.update_progress(40)

    with pytest.raises(ValidationError):
        job.update_progress(101)

    job.transition_to(JobStatus.CANCELLING)
    job.transition_to(JobStatus.CANCELLED)
    assert job.is_terminal
    assert job.finished_at is not None

    with pytest.raises(ValidationError):
        job.transition_to(JobStatus.RUNNING)


def test_cancellation_token_thread_safe_flag() -> None:
    token = CancellationToken()
    assert not token.is_cancelled
    token.cancel()
    assert token.is_cancelled
