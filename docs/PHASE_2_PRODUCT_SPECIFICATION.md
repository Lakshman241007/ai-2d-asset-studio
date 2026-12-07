# Phase 2 Product Specification — Asset Import & Media Foundation

## 1. Objective

Deliver a dependable source-media ingestion workflow and a usable Asset Library. A user must be able to import supported images and videos into a project, receive useful validation and metadata, preview the imported source, and find it again through search and filters.

Phase 2 is infrastructure and workflow foundation. It is not an image editor or animation tool.

## 2. Primary user outcomes

- Import one or multiple supported files through a file picker.
- Optionally drag supported files into the application if reliable Qt support is available.
- See a pre-import summary and validation results.
- Import files without changing the source file.
- See progress, completion, warnings, and actionable errors.
- Browse assets as thumbnails or a list.
- Inspect metadata and source provenance.
- Search and filter assets.
- Reopen a project and see the same library.
- Recover gracefully from missing files, corrupt media, duplicate files, and interrupted imports.

## 3. Scope

### In scope

1. Asset Library view with grid/list presentation.
2. Single-file and multi-file import.
3. Import from local filesystem using explicit user selection.
4. Supported image and video format detection.
5. Media metadata probing.
6. Safe internal copy into project-managed storage.
7. Original-source immutability and source hashing.
8. Duplicate detection and explicit duplicate policy.
9. Thumbnail/preview derivative generation.
10. Asset records and metadata persistence.
11. Search, sorting, and filters.
12. Asset details/inspector.
13. Import jobs integrated with Phase 1 Job Manager.
14. Clear error, warning, cancellation, and recovery behavior.
15. Migration from the accepted Phase 1 database schema.

### Out of scope

- Google Flow automation or direct Flow API assumptions.
- AI image/video generation.
- Prompt writing or prompt library.
- Video-to-frame extraction or animation frame sequencing.
- Image cleanup, background removal, resizing, palette conversion, pixel-art correction, upscaling, or editing.
- Animation timeline, sprite-sheet generation, atlas packing, or export.
- Roblox/Godot/Unity-specific asset export.
- Cloud sync, accounts, collaboration, remote asset stores.
- Automatic deletion or modification of external source files.
- Automatic destructive replacement of duplicate assets.

## 4. Supported media formats

The implementation must use installed, maintained libraries and probe actual content where possible; file extensions alone are insufficient.

### Images — initial required formats

- PNG
- JPEG/JPG
- WebP
- BMP
- GIF (preserve animated nature in metadata; Phase 2 preview may show a representative frame or native animation only if safe and supported)
- TIFF/TIF (only if the selected image backend supports it reliably)

### Video — initial required formats

- MP4
- MOV
- WebM
- AVI
- MKV

Video support is conditional on a verified local FFmpeg installation or a bundled, legally distributable FFmpeg build. The application must not assume FFmpeg exists. If unavailable, image importing must continue to work and video import must explain the missing capability.

### Format policy

- Detect MIME/content and actual decoder/probe success, not just suffix.
- Unknown, unsupported, corrupt, or mislabeled files must be rejected with a clear reason.
- Do not silently rename unsupported formats to supported extensions.
- Preserve original extension and bytes.
- Document codec/container limitations.
- Never claim every codec inside a supported container is supported.

## 5. User journeys

### Journey A — Import files

1. User opens a project and selects `Import Media`.
2. File dialog supports multiple selection and filters for supported formats/all files.
3. Application checks selected paths, readability, file size, extension/content plausibility, and supported media probe.
4. User sees an import summary: accepted, warning, rejected, duplicate.
5. User confirms import.
6. Each file is processed as a background job or a batch with per-file status.
7. The app copies original bytes into project-managed source storage using a safe temporary-file + atomic-finalize process.
8. The app calculates a cryptographic hash and probes metadata.
9. A thumbnail/preview derivative is generated separately.
10. Asset metadata is persisted.
11. The library refreshes and highlights imported assets.

### Journey B — Browse and inspect

1. User opens Asset Library.
2. Grid view displays thumbnail, filename, media type, and concise dimensions/duration.
3. List view exposes sortable columns.
4. Selecting an asset opens an inspector with source path, original filename, media properties, hash/size, import time, status, and warnings.
5. Preview errors do not make the whole project unusable.

### Journey C — Find assets

- Search by filename and supported text metadata.
- Filter by media kind, import status, and category.
- Sort by name, imported date, file size, dimensions, and media type where applicable.
- Empty results have a useful reset-filter action.

### Journey D — Handle duplicates

- Compare content hashes.
- Never overwrite an existing source automatically.
- Present a clear choice: skip duplicate or import another library record referencing a separately stored copy only if the data model explicitly supports it.
- Recommended Phase 2 default: skip exact duplicates and report the existing asset.
- Same filename with different content is not a duplicate.

### Journey E — Missing source

- If a managed source file is missing, mark the asset as `missing`/unavailable in a recoverable way.
- Keep its database record and metadata.
- Do not silently delete it.
- Show a warning in the inspector and library.
- A relink workflow is optional only if it can verify the source hash before updating the managed copy; otherwise defer relinking.

## 6. Functional requirements

### Import

- FR-IMP-001: Import one or multiple local files.
- FR-IMP-002: Validate files before copying.
- FR-IMP-003: Display per-file import outcomes.
- FR-IMP-004: Preserve original bytes.
- FR-IMP-005: Copy into project-managed source storage.
- FR-IMP-006: Calculate SHA-256 (or stronger standard-library supported hash).
- FR-IMP-007: Detect exact duplicates by hash.
- FR-IMP-008: Support cancellation safely.
- FR-IMP-009: Clean up incomplete temporary files after failure/cancellation.
- FR-IMP-010: Never delete or modify external source files.
- FR-IMP-011: Recover from partial batch failures without losing successful imports.
- FR-IMP-012: Make import idempotency behavior explicit.

### Metadata

- FR-MET-001: Store media kind, original filename, extension, MIME/type guess, byte size, dimensions where applicable, color mode/channels where safely available, transparency where safely detectable, duration/frame count/FPS where available for animated/video media, codec/container where available, hash, and import timestamp.
- FR-MET-002: Unknown metadata fields must be nullable, not fabricated.
- FR-MET-003: Preserve raw probe information only when bounded and useful; do not store enormous or untrusted blobs.
- FR-MET-004: Probe failures must be represented as asset warnings/errors, not silently replaced with guessed values.

### Library

- FR-LIB-001: Show imported assets for the active project.
- FR-LIB-002: Grid and list views.
- FR-LIB-003: Search and filters.
- FR-LIB-004: Sort by supported metadata.
- FR-LIB-005: Asset detail inspector.
- FR-LIB-006: Missing/unavailable status.
- FR-LIB-007: Refresh after imports and on project reopen.
- FR-LIB-008: No fake data or decorative controls that imply unavailable behavior.

### Preview and thumbnails

- FR-PRE-001: Generate thumbnails as derived files, never overwrite source.
- FR-PRE-002: Preserve aspect ratio; fit within bounded thumbnail dimensions.
- FR-PRE-003: Use a neutral checker/transparent visualization only in the preview surface; do not flatten transparency into the stored source.
- FR-PRE-004: Clearly distinguish a preview derivative from the original.
- FR-PRE-005: Handle huge dimensions, malformed files, and decoder failures safely.
- FR-PRE-006: Lazy-load thumbnails for large libraries.
- FR-PRE-007: Provide a fallback tile when preview generation fails.
- FR-PRE-008: Avoid loading full-resolution video/image content into the grid.

### Jobs

- FR-JOB-001: Use Phase 1 Job Manager and state model.
- FR-JOB-002: Report batch and per-file progress without blocking the UI.
- FR-JOB-003: Cancellation must be cooperative and safe.
- FR-JOB-004: Failed files must not invalidate successful imports in the same batch.
- FR-JOB-005: Errors must be actionable and safe to display.
- FR-JOB-006: Job completion must refresh the library.

## 7. Data integrity and storage

- Store source originals inside the project, in a clearly named managed directory.
- Store previews/thumbnails separately from source originals.
- Use generated internal IDs, never user filenames as trusted paths.
- Sanitize filenames for display and storage; guard against traversal, absolute paths, reserved Windows names, collisions, Unicode normalization issues, and excessively long names.
- Use atomic copy: write to a unique temporary file within the destination filesystem, flush/close, verify size/hash, then atomically rename.
- Persist database records only after source finalization, with compensating cleanup if the database transaction fails.
- On application startup/project open, provide a consistency scan or bounded integrity check that can detect missing referenced files and orphan temporary files.
- Do not silently delete orphaned files; report or quarantine them for later review.
- Do not use symlink/hardlink behavior as a substitute for preserving a managed copy unless explicitly justified and documented.

## 8. Non-functional requirements

- NFR-001: Import/probing/thumbnail work must not block the Qt UI thread.
- NFR-002: Project-local storage and metadata must survive restart.
- NFR-003: A failed import must not corrupt the project database.
- NFR-004: A cancelled import must leave no incomplete final asset record or partial source file.
- NFR-005: The application must handle file paths with spaces, Unicode, and long names within platform limits.
- NFR-006: Errors must be logged with context but must not expose sensitive full paths unnecessarily in user-facing messages.
- NFR-007: Resource usage must be bounded for large files and high-resolution media.
- NFR-008: No network access is required for core import workflows.
- NFR-009: Maintain strict typing, Ruff cleanliness, and existing architectural boundaries.
- NFR-010: Existing Phase 0/1 projects must open without manual conversion.

## 9. Security and trust boundaries

- Treat filenames, file metadata, embedded metadata, codec strings, and media contents as untrusted.
- Never execute imported files or embedded scripts.
- Do not trust declared dimensions/duration until validated by decoder/probe.
- Enforce configurable safety limits for file size, dimensions/pixel count, duration, and metadata payload.
- Avoid decompression-bomb and resource-exhaustion risks.
- Use subprocess argument arrays (never shell-concatenated commands) for FFmpeg.
- Set timeouts and bounded output for external probe processes.
- Do not send imported media to cloud services.
- No automatic telemetry or upload.

## 10. Phase 2 completion definition

A user can reliably import, inspect, preview, search, filter, and reopen image/video assets in a project, with originals preserved, useful metadata stored, safe failure recovery, and no UI blocking. Phase 2 must not implement editing, frame extraction, animation, or export.
