# Module Specifications

## Module map

| ID | Module | Responsibility | Planned phase |
|---|---|---|---|
| AS-001 | Application Shell | Desktop lifecycle and navigation | 0–1 |
| AS-002 | Project Manager | Create/open/manage projects | 0–2 |
| AS-003 | Asset Registry | Asset records, categories, status | 0–2 |
| AS-004 | Source Importer | Import images, videos, archives safely | 1–3 |
| AS-005 | Provider Manager | Provider interfaces and configuration | 0, then 7 |
| AS-006 | Prompt & Art Bible | Reusable style/prompt profiles | 0–7 |
| AS-007 | Media Probe | Read image/video metadata | 3 |
| AS-008 | Frame Extraction | Extract and sample video frames | 4 |
| AS-009 | Frame Analysis | Duplicate and scene/motion analysis | 4 |
| AS-010 | Image Refinement | Resize, transparency, cleanup tools | 5 |
| AS-011 | Animation Studio | Timeline, playback, frame editing | 6 |
| AS-012 | Quality Validator | Technical and visual QA checks | 9 |
| AS-013 | Atlas Builder | Generate sprite sheets and maps | 10 |
| AS-014 | Export Manager | Generic and engine-specific exports | 10 |
| AS-015 | Job Manager | Background jobs, progress, cancellation | 1 onward |
| AS-016 | Persistence | SQLite, migrations, repositories | 0 onward |
| AS-017 | Reporting | Logs, validation and processing reports | 0 onward |

## Module contracts

### AS-001 Application Shell
Inputs: application configuration and services.
Outputs: desktop window and navigation.
Rules: UI contains no processing algorithms or direct database logic.

### AS-002 Project Manager
Operations: create_project, open_project, list_recent_projects, close_project.
Rules: validate names and paths; never overwrite an existing project without explicit confirmation; write project metadata safely.

### AS-003 Asset Registry
Operations: register_asset, get_asset, update_status, list_assets.
Rules: stable IDs, valid categories, explicit status transitions, project ownership.

### AS-004 Source Importer
Future operations: import_image, import_video, import_archive, inspect_media.
Rules: copy or reference according to user choice; preserve original bytes; calculate checksum; validate file type and size; protect against archive path traversal.

### AS-005 Provider Manager
Defines provider capability discovery and provider adapters. A provider must declare supported operations, authentication needs, accepted inputs, output formats, and limitations. Provider calls require explicit user consent.

### AS-006 Prompt & Art Bible
Stores project-specific art direction and generation prompt templates. Style and perspective must remain separate profile dimensions.

### AS-007 Media Probe
Reads dimensions, duration, frame rate, codec, alpha support, and other available metadata. Missing metadata must be represented as unknown, not guessed.

### AS-008 Frame Extraction
Extracts frames from video with user-defined sampling rules. Must preserve source video and record extraction parameters. It must support timestamp/frame-index provenance.

### AS-009 Frame Analysis
Detects exact duplicates and near-duplicates with configurable thresholds. Results are suggestions; do not automatically discard frames without user approval.

### AS-010 Image Refinement
Provides non-destructive operations: crop, pad, resize, nearest-neighbor scaling, alpha cleanup, color adjustments, and optional background segmentation adapters. Preserve original and operation history.

### AS-011 Animation Studio
Supports frame ordering, per-frame duration, FPS presets, looping, playback preview, pivot editing, and animation state metadata.

### AS-012 Quality Validator
Runs deterministic checks and reports warnings/errors. Visual consistency checks must be labeled heuristic, not definitive.

### AS-013 Atlas Builder
Packs selected frames into sprite sheets and emits frame maps. Must preserve original individual frames and document padding, cell size, ordering, and transparency behavior.

### AS-014 Export Manager
Uses exporter plugins/profiles. Export must be reproducible and must not mutate source assets.

### AS-015 Job Manager
Runs long tasks off the UI thread. Supports progress, cancellation, structured results, and safe cleanup of temporary files.

### AS-016 Persistence
Owns database connections, schema migrations, repositories, and transaction boundaries. UI must not issue SQL.

### AS-017 Reporting
Produces human-readable processing and validation reports with source references, parameters, warnings, and outputs.

## Required interfaces (future implementation)

Use Python Protocols or abstract base classes for:
- GenerationProvider
- MediaImporter
- FrameExtractor
- ImageProcessor
- AssetValidator
- AtlasExporter
- EngineExporter
- JobRepository
- ProjectRepository

Do not create empty speculative classes for every future module in Phase 0. Establish only interfaces that are needed by implemented foundation code, and document planned interfaces.
