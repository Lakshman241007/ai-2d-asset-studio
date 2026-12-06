"""Art Bible domain model and independent style/perspective presets (Qt-independent)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from ai_2d_asset_studio.domain.project import utc_now
from ai_2d_asset_studio.shared.errors import ValidationError

ART_STYLE_PRESETS: dict[str, str] = {
    "modern_hd_pixel_art": "Modern HD Pixel Art",
    "retro_pixel_art": "Retro Pixel Art",
    "hand_painted": "Hand-painted",
    "cartoon_stylized": "Cartoon / Stylized",
    "anime_inspired": "Anime-inspired",
    "dark_fantasy": "Dark Fantasy",
    "vector_like": "Vector-like",
    "custom": "Custom",
}

PERSPECTIVE_PRESETS: dict[str, str] = {
    "isometric": "Isometric",
    "top_down": "Top-down",
    "side_scroller": "Side-scroller",
    "front": "Front",
    "side": "Side",
    "back": "Back",
    "three_quarter": "Three-quarter",
    "custom": "Custom",
}


@dataclass(slots=True)
class ArtBibleProfile:
    """Project-level Art Bible keeping art style and perspective independent."""

    project_id: str
    visual_direction: str = ""
    art_style: str = "modern_hd_pixel_art"
    custom_art_style: str = ""
    perspective: str = "side_scroller"
    custom_perspective: str = ""
    palette_notes: str = ""
    lighting_notes: str = ""
    outline_notes: str = ""
    texture_notes: str = ""
    character_consistency_notes: str = ""
    reference_paths: tuple[str, ...] = ()
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if not self.project_id.strip():
            raise ValidationError("Art Bible project_id cannot be empty.")
        if self.art_style not in ART_STYLE_PRESETS:
            raise ValidationError(f"Unsupported art style preset: '{self.art_style}'.")
        if self.perspective not in PERSPECTIVE_PRESETS:
            raise ValidationError(f"Unsupported perspective preset: '{self.perspective}'.")
        if self.art_style == "custom" and not self.custom_art_style.strip():
            raise ValidationError("Custom art style name is required when 'Custom' is selected.")
        if self.perspective == "custom" and not self.custom_perspective.strip():
            raise ValidationError(
                "Custom perspective name is required when 'Custom' is selected."
            )
