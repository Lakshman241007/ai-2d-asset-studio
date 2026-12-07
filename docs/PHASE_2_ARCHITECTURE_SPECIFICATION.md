# Phase 2 Architecture Specification

## 1. Architecture principles

Continue the accepted Phase 0/1 modular-monolith architecture:

`presentation -> application -> domain`
`presentation -> application -> infrastructure (through application abstractions)`
`infrastructure -> domain/shared`
`domain` remains Qt-free and independent of Pillow, OpenCV, FFmpeg, and SQLite.

Do not rewrite the architecture or introduce a plugin framework prematurely.

## 2. Proposed modules

### Domain

- `domain/asset.py` — extend or adapt the existing Asset model with stable identity, media kind, lifecycle/import status, and validated metadata.
- `domain/media_metadata.py` — immutable, typed metadata value object with nullable fields.
- `domain/import_job.py` — optional import-specific progress/result contracts only if the existing JobRecord is insufficient.
- `domain/asset_category.py` — use existing category if already present; avoid duplicate category enums.
- Domain must not import Qt, Pillow, OpenCV, FFmpeg wrappers, or SQLite.

### Application

- `application/asset_service.py` — list/get/search/filter assets, update non-destructive organizational metadata, mark missing.
- `application/media_import_service.py` — coordinate validation, staging, source finalization, metadata, persistence, and rollback.
- `application/media_probe_service.py` — application-facing probe abstraction.
- `application/thumbnail_service.py` — request derivative generation and cache lifecycle.
- `application/ports/` or existing repository interfaces — define narrow protocols for asset repository, media probe, thumbnail generator, and managed storage.
- Reuse Phase 1 ProjectService and JobService. Do not duplicate job state management.

### Infrastructure

- `infrastructure/database.py` — forward migration, asset repository implementation, transactional operations.
- `infrastructure/media/` — image and video probe adapters.
- `infrastructure/media/image_probe.py` — Pillow-backed image probing and thumbnail generation if dependency is selected.
- `infrastructure/media/video_probe.py` — FFprobe adapter; unavailable capability must be explicit.
- `infrastructure/managed_asset_storage.py` — safe project-local paths, atomic copies, hashing, cleanup/recovery.
- `infrastructure/thumbnail_cache.py` — derived thumbnail storage and cache naming/versioning.
- `infrastructure/job_runner.py` — reuse Phase 1 QtJobRunner; no second worker framework.

### Presentation

- `presentation/views/asset_library_view.py` — grid/list and search/filter.
- `presentation/views/asset_inspector_view.py` or reusable inspector panel.
- `presentation/dialogs.py` — import selection/summary only; avoid bloating existing dialogs.
- `presentation/components.py` — reusable asset tile, metadata row, import status, preview placeholder.
- `presentation/main_window.py` — enable Asset Library and connect Import Media action.
- Keep widgets focused on display and user input. No SQL, file copying, hashing, decoding, or FFmpeg execution in widgets.

## 3. Import orchestration sequence

1. UI obtains selected paths.
2. Application service creates an import request and validates basic path/readability constraints.
3. Media probe adapter inspects the source under bounded resource/time limits.
4. Validation returns accepted/warning/rejected result.
5. Exact content hash is calculated (streaming chunks).
6. Duplicate lookup occurs inside a transaction-safe workflow.
7. User confirms import summary where required.
8. Managed storage copies source into a temporary destination.
9. Copy is verified and atomically finalized.
10. Asset repository persists the record transactionally.
11. Thumbnail derivative is generated asynchronously and recorded as ready/failed.
12. Job state reports final outcome and UI refreshes.

If thumbnail generation fails after source and asset persistence, the asset remains imported with `preview_status=failed`; it must not be rolled back as though the source import failed.

## 4. Consistency and recovery

Preferred sequence is managed file staging followed by database commit:
- Stage file in project-managed temp area.
- Verify hash/size.
- Atomically rename to final generated asset path.
- Insert asset record in DB transaction.
- If DB insert fails, remove only the newly finalized managed copy, provided ownership is certain.
- If cleanup fails, log and mark the orphan for recovery; never delete unrelated files.
- On restart, scan known temporary import area and report/quarantine abandoned files. Do not silently delete.

The final path must be derived from an internal UUID or content-addressed identifier, not directly from an untrusted filename.

## 5. Database

Add a forward-only migration after the current Phase 1 schema. Migration version must be derived from the central latest schema constant, not hard-coded in tests.

Suggested `assets` fields:
- `id` primary key
- `project_id` FK with intended delete behavior consistent with current project model
- `original_filename`
- `stored_filename` or managed relative path
- `media_kind`
- `extension`
- `mime_type` nullable
- `byte_size`
- `sha256`
- `width`, `height`
- `color_mode`, `has_alpha`
- `duration_ms`, `frame_count`, `fps_num`, `fps_den`
- `container_format`, `video_codec`, `audio_codec`
- `import_status`, `preview_status`
- `category`
- `created_at`, `updated_at`, `imported_at`
- `metadata_json` only for bounded extension data
- `error_summary` nullable

Add indexes for project_id, sha256, media_kind, imported_at, category, and filename search as appropriate. Avoid redundant indexes.

Use parameterized SQL and explicit transaction boundaries.

## 6. Managed project directory

Recommended layout (final names can follow existing project conventions):

```text
<Project>/
  project.json
  project.sqlite
  assets/
    originals/
      <asset-id>.<original-extension>
    thumbnails/
      <asset-id>_<profile-version>.jpg
    previews/
      <asset-id>_<profile-version>.<preview-extension>
    .staging/
      <unique-import-id>.part
    .recovery/
      <orphan-id>.json
```

Keep source originals distinct from derived thumbnails/previews. Do not store thumbnail data in SQLite blobs.

## 7. Media adapter strategy

### Images
- Pillow is the preferred initial image metadata/thumbnail dependency.
- Verify actual decoder behavior for each supported format.
- Use safe limits for dimensions and pixel count.
- Handle decompression-bomb warnings/errors explicitly.
- Preserve source bytes exactly; Pillow must only read source and write a separate thumbnail.

### Video
- Use FFprobe if present and verified.
- Probe with subprocess argument arrays, timeout, bounded output, and explicit error handling.
- Do not require FFmpeg for image-only workflows.
- If FFprobe is missing, show video import as unavailable with a clear installation/capability message, or reject video with an actionable explanation.
- Do not extract frames in Phase 2. A video poster/thumbnail may be deferred if it would require frame extraction; alternatively use a bounded FFmpeg preview operation only if explicitly scoped, tested, and kept separate from the later frame-extraction pipeline. Preferred Phase 2 behavior: show video metadata and a neutral video placeholder rather than implement frame extraction.

## 8. UI-thread and job behavior

- All probing, hashing, copying, thumbnail generation, and DB-intensive batch orchestration must execute off the UI thread where work can be long-running.
- Qt objects/widgets are created and updated only on the main thread.
- Worker results must be plain domain/application data.
- Use Phase 1 JobRecord/QtJobRunner signals.
- Avoid passing QWidget/QPixmap across worker boundaries. Worker may return bytes or a path; create QPixmap on UI thread.
- Cancellation checks between safe stages and during chunked copies.
- Atomic finalization is a critical section: cancellation must not leave ambiguous partial state.
