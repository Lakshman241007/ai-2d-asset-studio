# Asset Pipeline Specification

## 1. Pipeline overview

```text
User brief
  ↓
Project Art Bible + Asset Specification
  ↓
Generation source (Google Flow / other provider / manual)
  ↓
Immutable source import
  ↓
Media inspection
  ↓
Frame extraction and candidate selection
  ↓
Frame cleanup and normalization
  ↓
Animation assembly
  ↓
Technical + visual validation
  ↓
Human approval
  ↓
Sprite atlas / engine package / individual PNG export
```

## 2. Asset specification

Every asset should define:
- Stable asset ID and name.
- Category.
- Art style profile.
- Perspective profile.
- Intended view directions.
- Source media.
- Canvas dimensions or sizing profile.
- Transparency requirement.
- Animation clips and frame timing.
- Pivot/anchor convention.
- Export targets.
- Approval state.

## 3. Frame extraction

Input: source video, time range, sampling strategy, target FPS or explicit timestamps.
Output: individual image frames and an extraction manifest.

Supported extraction strategies:
- Fixed-FPS sampling.
- Fixed time interval.
- Explicit timestamp list.
- Manual frame selection.
- Future motion-aware/keyframe suggestions.

Rules:
- Keep the original video unchanged.
- Record exact FFmpeg arguments/version where possible.
- Record source timestamp and extracted frame index.
- Do not assume source video FPS is constant without probing.
- Do not treat every extracted frame as a unique animation pose.
- Do not automatically delete near-duplicates; mark them for review.

## 4. Frame normalization

Possible operations:
- Canvas resize and padding.
- Nearest-neighbor scaling for pixel art.
- High-quality resampling for painted artwork.
- Alpha channel inspection and cleanup.
- Crop/trim transparent borders.
- Consistent canvas placement.
- Pivot and ground-contact alignment.
- Palette analysis and optional controlled quantization.

Rules:
- The processing profile must be selected based on art style.
- Do not apply pixel-art quantization to painted or anime-style assets by default.
- Do not upscale low-resolution art and claim that new detail is authentic.
- Keep the source image and operation history.
- Show before/after comparisons for destructive-looking operations.

## 5. Animation assembly

Animation clip metadata:
- clip_id
- name
- fps or per-frame durations
- loop
- playback_mode
- frame sequence
- pivot/anchor convention
- events/markers (future)

Support:
- Looping clips.
- One-shot clips.
- Per-frame duration.
- Reordering and frame replacement.
- Duplicate frame warnings.
- Preview at actual playback timing.
- Exported animation manifest.

At 6 FPS, a constant-duration frame is approximately 166.67 ms. This is a configurable profile, not a global requirement. Different art styles and actions may require different rates.

## 6. Multi-view handling

Views are explicit metadata, not inferred solely from filenames.

Possible direction labels:
- front
- front_left
- left
- back_left
- back
- back_right
- right
- front_right
- top
- custom

The selected perspective profile defines which directions are valid. An isometric strategy-game character may need a smaller directional set than a top-down RPG character.

The application may compare visual references across views, but must report identity matching as a confidence-based suggestion. It cannot guarantee identical character design across separately generated views.

## 7. Art-style-aware processing

Each style profile defines:
- preferred resampling method.
- alpha-edge policy.
- palette policy.
- outline policy.
- texture/detail policy.
- anti-aliasing policy.
- suggested preview background.
- validation checks.

Example:
- Modern HD pixel art: preserve crisp pixel clusters, use nearest-neighbor for integer scaling, avoid unintended smoothing, inspect outline and cluster consistency.
- Hand-painted: preserve brush texture and gradients, use high-quality resampling, avoid palette reduction by default.
- Vector-like raster art: preserve clean edges and transparency; consider high-resolution source and appropriate downsampling.

## 8. Validation categories

### Deterministic technical checks
- File readable.
- Supported format.
- Expected dimensions.
- Alpha channel presence where required.
- Frame sequence completeness.
- Metadata validity.
- No missing output files.
- Atlas bounds and frame-map correctness.

### Heuristic visual checks
- Duplicate/near-duplicate frames.
- Character bounding-box drift.
- Sudden scale changes.
- Palette shifts.
- Possible silhouette changes.
- Possible clipping.
- Pivot/ground-contact movement.
- Animation loop discontinuity.

Heuristic checks must show confidence or severity and allow human override.

## 9. Approval states

- draft
- imported
- processing
- needs_review
- approved
- rejected
- archived

Only approved assets can be included in a production export by default. Users may explicitly override this with a warning.

## 10. Export package

A generic asset package should include:
- Individual PNG frames.
- Optional sprite atlas.
- Animation manifest.
- Asset manifest.
- Source/provenance summary.
- Validation report.
- Preview image/GIF where supported.

The export must be deterministic for identical inputs and settings.
