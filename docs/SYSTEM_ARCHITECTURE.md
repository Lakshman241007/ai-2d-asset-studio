# System Architecture

## 1. Architecture goals

- Modular monolith first; avoid premature microservices.
- Desktop UI separated from domain and processing logic.
- Local-first data and media storage.
- Provider-neutral interfaces.
- Background job execution for expensive work.
- Traceable, non-destructive asset transformations.

## 2. High-level architecture

```text
┌──────────────────────────────────────────────────────┐
│                  PySide6 Desktop UI                  │
│ Main Window | Project Views | Import | Timeline      │
└──────────────────────────┬───────────────────────────┘
                           │ application services
┌──────────────────────────▼───────────────────────────┐
│                 Application Layer                    │
│ Project Service | Asset Service | Job Orchestrator   │
│ Import Workflow | Validation Workflow | Export Flow  │
└──────────────┬───────────────────────────┬───────────┘
               │                           │
┌──────────────▼─────────────┐  ┌──────────▼───────────┐
│       Domain Layer         │  │   Infrastructure     │
│ Project, Asset, Profiles   │  │ SQLite, Filesystem   │
│ Jobs, Frames, Animations   │  │ FFmpeg, Pillow, CV   │
│ Statuses, Validation      │  │ Provider adapters    │
└──────────────┬─────────────┘  └──────────────────────┘
               │
┌──────────────▼───────────────────────────────────────┐
│             Local Project Storage                    │
│ Originals | Working | Approved | Exports | Metadata  │
└──────────────────────────────────────────────────────┘
```

## 3. Technology decisions

- Language: Python 3.12 or newer compatible stable release, pinned and tested by the project.
- UI: PySide6.
- Image processing: Pillow and OpenCV.
- Video processing: FFmpeg executable invoked through a safe subprocess wrapper.
- Persistence: SQLite.
- Data validation: Pydantic is recommended for external/configuration schemas; standard dataclasses may be used for simple internal domain objects.
- Tests: pytest.
- Formatting/linting: Ruff.
- Type checking: mypy or pyright; choose one and configure it consistently.
- Packaging: PyInstaller after the application foundation is stable.
- Version control: Git.

Use dependency versions compatible with the selected Python version. Record exact versions in the lock/requirements files. Do not invent package versions.

## 4. Layer responsibilities

### Presentation layer
PySide6 windows, widgets, dialogs, view models/controllers, and UI state. It must not contain image-processing algorithms or SQL queries.

### Application layer
Coordinates use cases. Examples: create project, open project, import source media, run extraction job, validate asset, export package. It calls interfaces rather than concrete UI components.

### Domain layer
Defines core entities, value objects, enums, invariants, and business rules. It should have minimal external dependencies.

### Infrastructure layer
Implements persistence, filesystem operations, FFmpeg integration, image processing, external provider adapters, and platform-specific services.

## 5. Core domain entities

### Project
- id: UUID string
- name
- root_path
- schema_version
- created_at
- updated_at
- defaults: project preferences

### Asset
- id: stable ID, e.g. CH-001
- project_id
- name
- category
- status
- art_style_profile_id
- perspective_profile_id
- source_media_ids
- created_at
- updated_at

### SourceMedia
- id
- asset_id (optional until assigned)
- original_path
- media_type
- file_size
- checksum
- imported_at
- source_provider (optional)
- source_metadata (JSON)

### ProcessingJob
- id
- project_id
- job_type
- status
- input references
- output references
- progress
- started_at
- completed_at
- error summary

### StyleProfile
- id
- name
- art_style
- palette guidance
- outline guidance
- texture/detail guidance
- lighting guidance
- pixel-art settings (optional)

### PerspectiveProfile
- id
- name
- projection type
- view directions
- orientation conventions
- ground plane / anchor conventions

### Frame
- id
- asset_id
- animation_id (optional)
- sequence_index
- image_path
- width
- height
- pivot_x
- pivot_y
- duration_ms
- validation_status

### Animation
- id
- asset_id
- name
- fps
- loop
- frame_ids
- playback_mode

## 6. Project storage layout

```text
<ProjectName>/
├── project.json
├── database/
│   └── project.sqlite
├── source/
│   ├── images/
│   ├── videos/
│   └── references/
├── working/
│   ├── extracted_frames/
│   ├── cleaned_frames/
│   └── previews/
├── assets/
│   ├── characters/
│   ├── buildings/
│   ├── environment/
│   ├── terrain/
│   ├── effects/
│   ├── items/
│   └── ui/
├── exports/
│   ├── generic/
│   ├── roblox/
│   ├── godot/
│   └── unity/
└── reports/
```

Create directories only when needed, but document the canonical layout.

## 7. Job execution

Long-running work must be represented as a job:
- queued
- running
- succeeded
- failed
- cancelled

Jobs shall expose progress, cancellation where safe, and structured error information. UI code shall receive updates through Qt signals or an equivalent thread-safe mechanism.

Never run FFmpeg, large image batches, or AI network calls synchronously on the UI thread.

## 8. Error handling

- Use domain-specific exceptions for expected failures.
- Convert low-level exceptions into actionable application errors at service boundaries.
- Preserve original exception context in logs.
- Show concise, useful user messages.
- Do not swallow exceptions silently.
- Avoid logging API keys, tokens, or full sensitive paths when not necessary.

## 9. Security and privacy

- Store API credentials in OS-appropriate secure storage when implemented; never commit secrets.
- Do not automate Google Flow's private UI or use undocumented endpoints.
- External provider requests must be user initiated and disclose the content being transmitted.
- Validate paths and prevent path traversal in archive extraction.
- Treat imported archives and media as untrusted input.
- Invoke subprocesses with argument arrays, not shell-concatenated strings.
- Apply file size and duration limits to prevent accidental resource exhaustion.
