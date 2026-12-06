# Product Requirements

## 1. Product scope

The product is a Windows-first desktop application. Phase 0 delivers the foundation only. Later phases implement production features in the order defined in `DEVELOPMENT_ROADMAP.md`.

## 2. Functional requirements

### FR-001 — Application shell
The application shall launch as a desktop window with a main workspace, navigation area, status area, and a central content region.

### FR-002 — Project lifecycle
The system shall support creating, opening, listing, and closing local projects. Project creation shall establish a predictable directory structure and project metadata file.

### FR-003 — Persistent project metadata
Project metadata shall include a stable project ID, name, schema version, creation timestamp, last-modified timestamp, project root, and user-selected defaults.

### FR-004 — Asset registry foundation
The domain layer shall define an asset record with stable ID, category, name, status, source references, style profile, perspective profile, and timestamps. Full registry UI is not required in Phase 0.

### FR-005 — Configuration
Application settings shall be stored outside source code. The application shall support environment-specific configuration without committing secrets.

### FR-006 — Logging
The application shall create structured logs with timestamps, severity, module, and useful error context. Secrets and sensitive media content must not be logged.

### FR-007 — Database foundation
SQLite shall be initialized through a dedicated persistence layer. Schema changes shall use explicit, versioned migrations.

### FR-008 — Testability
Core business logic shall not depend directly on Qt widgets. Unit tests shall run headlessly where possible.

### FR-009 — Safe file operations
Future import and processing operations shall preserve source files, avoid silent overwrites, and report failures. Phase 0 shall establish these policies and reusable path utilities.

### FR-010 — Provider abstraction
The architecture shall define provider interfaces without requiring a live Google Flow connection in Phase 0.

### FR-011 — Documentation
The repository shall include setup instructions, architecture notes, module boundaries, development roadmap, and acceptance criteria.

## 3. Non-functional requirements

### NFR-001 — Platform
Windows 10/11, 64-bit, is the initial target. Keep platform-specific code isolated to allow later macOS/Linux support.

### NFR-002 — Maintainability
Use typed Python, small modules, clear interfaces, dependency injection where useful, and explicit error types.

### NFR-003 — Responsiveness
Long-running processing must not execute on the Qt UI thread. Future jobs shall use worker threads/processes and progress reporting.

### NFR-004 — Reliability
File operations shall be defensive. Use temporary outputs and atomic replacement where appropriate. Never overwrite original source media.

### NFR-005 — Privacy
Local processing is the default. External provider calls require explicit user action and clear disclosure of what is sent.

### NFR-006 — Extensibility
Adding an art style, perspective, generation provider, processing operation, or export profile should not require rewriting unrelated modules.

### NFR-007 — Accessibility and usability
Use readable typography, clear labels, keyboard-accessible controls, visible status feedback, and non-color-only status indicators.

### NFR-008 — Performance
The UI must remain responsive during file scanning, video probing, extraction, image processing, and export.

## 4. User stories

- As a developer, I can create a project for a game so that all its assets and settings are organized together.
- As a developer, I can import media from Google Flow or another tool without losing the original file.
- As an artist, I can define a project style profile and reuse it across assets.
- As an artist, I can select a perspective independently of the art style.
- As a developer, I can inspect extracted frames before accepting them.
- As a developer, I can see which frames failed validation and why.
- As a developer, I can export assets for a chosen engine without losing the editable source files.

## 5. Phase 0 boundaries

Phase 0 shall implement:
- Repository and package structure.
- Application entry point and basic PySide6 shell.
- Configuration loading.
- Structured logging.
- SQLite connection and initial migration mechanism.
- Project domain model and project create/open service.
- Basic project directory creation.
- Unit tests and developer documentation.

Phase 0 shall not implement:
- AI image/video generation.
- Google Flow browser automation.
- Automated frame extraction.
- Background removal.
- Pixel-art reconstruction.
- Animation timeline.
- Sprite atlas generation.
- Engine export.

Those belong to later phases.
