# Development Roadmap

## Phase 0 — Product foundation
Deliver:
- Complete product and architecture documentation.
- Python project scaffold.
- PySide6 application shell.
- Configuration and structured logging.
- SQLite initialization and migration mechanism.
- Project create/open service.
- Domain models and tests.
- Developer setup instructions.

Exit: application launches, creates/opens a project, initializes storage, and passes tests.

## Phase 1 — Desktop UX foundation
- Main navigation and workspace layout.
- Recent projects screen.
- Project settings.
- Empty-state and error-state UX.
- Theme and keyboard shortcuts.
- Background job framework.

## Phase 2 — Project and asset management
- Asset registry UI.
- Categories and IDs.
- Style and perspective profiles.
- Search, filters, status and tags.
- Asset detail view.

## Phase 3 — Source media importer
- Image/video import.
- Safe archive import.
- Source preservation and checksum.
- Media probing and thumbnails.
- Google Flow manual import workflow.

## Phase 4 — Frame extraction intelligence
- FFmpeg integration.
- FPS/time-range extraction.
- Timestamp and frame selection.
- Duplicate/near-duplicate suggestions.
- Contact sheets and review UI.

## Phase 5 — Image refinement engine
- Crop, trim, pad, resize.
- Style-aware resampling.
- Alpha inspection and cleanup.
- Pivot and anchor tools.
- Non-destructive operation history.

## Phase 6 — Animation studio
- Timeline and frame list.
- Reorder, duplicate, remove, replace.
- Per-frame duration and FPS.
- Loop and one-shot playback.
- Animation previews and manifests.

## Phase 7 — AI generation integrations
- Provider interface.
- Gemini API integration where officially supported.
- Other provider adapters.
- Prompt builder using Art Bible.
- Explicit user consent for cloud requests.
- Google Flow workflow remains import/export unless an official supported integration becomes available.

## Phase 8 — Multi-view and multi-style intelligence
- View profiles and directional variants.
- Style profiles and style-specific processing.
- Reference comparison.
- Consistency warnings and confidence indicators.

## Phase 9 — Quality assurance
- Technical validation.
- Heuristic visual checks.
- Validation reports.
- Approval workflow.
- Batch validation.

## Phase 10 — Export
- Generic PNG/JSON package.
- Sprite atlas builder.
- Roblox export profile.
- Godot export profile.
- Unity export profile.
- Export verification.

## Phase 11 — Release hardening
- Performance and memory testing.
- Large project testing.
- Recovery and crash safety.
- Packaging and installer.
- Documentation and sample project.
- Regression test suite.

## Delivery discipline

- Work one phase at a time.
- Keep `main` or the designated stable branch runnable.
- Use feature branches for substantial modules.
- Do not mark a phase complete without its acceptance criteria and tests.
- Record decisions and deviations.
- Avoid implementing future phases early unless a documented dependency requires it.
