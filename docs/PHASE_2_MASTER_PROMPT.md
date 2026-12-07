# Google Antigravity Master Prompt — Phase 2

You are implementing Phase 2 of the existing Windows desktop application **AI 2D Asset Studio**.

Read all Phase 2 specification documents before changing code:
- `docs/PHASE_2_PRODUCT_SPECIFICATION.md`
- `docs/PHASE_2_ARCHITECTURE_SPECIFICATION.md`
- `docs/PHASE_2_MEDIA_INGESTION_SPECIFICATION.md`
- `docs/PHASE_2_ASSET_LIBRARY_UI_SPECIFICATION.md`
- `docs/PHASE_2_DATA_MODEL_AND_MIGRATION_SPECIFICATION.md`
- `docs/PHASE_2_ACCEPTANCE_CRITERIA.md`

Treat those documents as the product contract. If two requirements conflict, stop and report the conflict rather than silently choosing.

## 1. Repository preflight — mandatory

Before editing:
1. Inspect repository root and all Phase 0/1 documentation.
2. Run `git status --short`, `git log -3 --oneline`, and inspect `git diff`.
3. Confirm accepted Phase 1 commit `4c18d77` is present (or identify a later user-approved commit).
4. Confirm the working tree is clean. If it is not clean, do not stash, reset, clean, checkout, overwrite, or discard anything. Report and wait.
5. Inspect `pyproject.toml`, dependency lock, current module structure, migration registry, `LATEST_DB_SCHEMA_VERSION`, repository contracts, ProjectService, JobService, QtJobRunner, current Asset model/category, MainWindow, design tokens, and all tests.
6. Run the existing verification suite and record the true baseline counts/results.
7. Do not assume a migration number or project database filename; inspect the actual implementation.

## 2. Implementation objective

Implement only Phase 2: Asset Import & Media Foundation.

Deliver:
- Asset domain model and typed metadata.
- Forward-only atomic database migration.
- Asset repository.
- Safe project-managed source storage.
- Image media probing and thumbnail generation.
- Video metadata probing only when FFprobe is available and verified.
- Import validation and summary.
- Background import jobs using the Phase 1 Job Manager.
- Asset Library grid/list, search, filters, and inspector.
- Missing-source and preview-failure handling.
- Non-destructive consistency/recovery checks.
- Automated tests and documented manual smoke test.

## 3. Non-negotiable rules

### Preserve Phase 0/1
- Do not rewrite accepted architecture.
- Do not break existing project formats, project settings, Art Bible, navigation, or Job Manager.
- Do not remove or weaken existing tests.
- Preserve the Phase 1 baseline and all existing user work.

### Original media immutability
- Never modify, overwrite, rename, or delete external source files.
- Copy source bytes into project-managed storage.
- Store derivatives separately.
- Hash and verify source copy.
- Use generated internal IDs for managed paths.
- Use safe temporary files and atomic finalization.
- Never trust filenames or database paths as filesystem paths without containment checks.

### Architecture
- Domain remains free of Qt, SQLite, Pillow, OpenCV, and FFmpeg imports.
- Widgets contain no SQL, hashing, copying, or decoding.
- Reuse Phase 1 QtJobRunner and JobService.
- UI updates happen only on Qt main thread.
- Use protocols/interfaces for infrastructure boundaries where consistent with existing architecture.
- Keep style and perspective independent; no global art-style/camera assumptions.

### Media capabilities
- Images must work without FFmpeg.
- Video metadata import is capability-gated on verified FFprobe.
- Do not claim all codecs are supported.
- Use subprocess argument arrays, timeouts, and bounded output.
- Never shell-concatenate external file paths.
- Treat media and embedded metadata as untrusted.
- Use bounded dimensions, pixel counts, file size, and duration.
- Do not send media to cloud services.

### Scope restrictions
Do not implement:
- Google Flow automation
- AI generation
- Frame extraction
- Image editing/refinement
- Background removal
- Pixel-art correction/upscaling
- Animation timeline or assembly
- Sprite sheets/atlas
- Engine export

Video thumbnails should be neutral placeholders in Phase 2; do not introduce frame extraction.

## 4. Dependency decisions

Inspect existing dependencies first.
- Prefer Pillow for image metadata and thumbnail generation if absent and justified.
- FFprobe is optional and must be detected at runtime.
- Do not bundle FFmpeg without reviewing licensing/distribution implications.
- Avoid adding OpenCV unless a demonstrated Phase 2 requirement needs it.
- Update lockfile only if dependencies change.
- Keep all dependency additions minimal and explain each.

## 5. Implementation sequence

Work incrementally and verify after each logical slice:

A. Domain metadata and Asset model  
B. Migration and repository  
C. Managed asset storage and hashing  
D. Image probe and thumbnail adapter  
E. Optional FFprobe video metadata adapter  
F. Import validation and orchestration  
G. Job integration, progress, cancellation, recovery  
H. Asset Library grid/list and inspector  
I. Search/filter/sort  
J. Regression and acceptance tests

Do not implement the whole phase in one giant edit. Keep modules cohesive and typed.

## 6. Import transaction and failure semantics

Use a staged import workflow:
1. Validate selected source.
2. Probe metadata with bounded resource use.
3. Hash source using streaming reads.
4. Check project-scoped duplicate.
5. Copy to unique staging path with cancellation checks.
6. Verify copied size/hash.
7. Atomically finalize to generated managed path.
8. Persist asset record in a DB transaction.
9. If DB persistence fails, compensate by deleting only the newly created file owned by this import. If cleanup fails, log/report orphan recovery; never delete unrelated files.
10. Generate thumbnail separately. Thumbnail failure does not invalidate original import.
11. Report precise result and refresh UI.

Do not claim an import is cancelled if finalization/DB commit already completed. Define and test the critical section.

## 7. Testing expectations

Test at minimum:
- Fresh DB and Phase 1 DB migration.
- Migration rollback and repeated open.
- Preservation of project settings and Art Bible.
- Valid PNG/JPEG/WebP and each supported format that backend genuinely supports.
- Corrupt, empty, mislabeled, unsupported, and oversized files.
- Unicode, spaces, long paths, reserved names, traversal-like filenames.
- Exact duplicates and same filename/different content.
- Source hash equality before/after import.
- External source unchanged.
- Cancellation during chunked copy.
- Database failure compensation.
- Thumbnail failure independent from import.
- FFprobe absent, timeout, malformed output, and successful probe where available.
- Search/filter/sort.
- Missing source and orphan detection.
- UI responsiveness/thread affinity.
- Job progress/cancellation/shutdown.
- Project reopen persistence.
- Regression tests for every Phase 0/1 behavior.

Use temporary directories and generated fixtures; do not depend on the user's personal media library.

## 8. Verification commands

Run:
- `uv run ruff check src tests`
- `uv run mypy src`
- `$env:QT_QPA_PLATFORM = "offscreen"; uv run pytest -v`
- `.\scripts\verify.ps1`
- `uv lock --check`

Run manual app smoke tests where automated UI tests cannot establish behavior. Report exact collected, passed, failed, skipped, and xfailed counts.

## 9. Git policy

- Do not commit Phase 2.
- Do not amend Phase 1.
- Do not rebase or rewrite history.
- Do not reset, clean, or discard user changes.
- Keep Phase 2 changes in the working tree for review.

## 10. Final report

Include:
1. Summary of implemented functionality.
2. Files created/modified.
3. Migration version and schema details.
4. Supported image formats actually verified.
5. Video/FFprobe capability and limitations.
6. Original preservation/hash verification evidence.
7. Duplicate and cancellation semantics.
8. UI workflows manually tested.
9. Test names and exact counts.
10. Ruff/mypy/verify/lock results.
11. Git history/status and diff summary.
12. Known limitations and deferred items.
13. Acceptance recommendation against every Phase 2 criterion.

Stop after Phase 2. Do not begin Phase 3. Wait for explicit approval.
