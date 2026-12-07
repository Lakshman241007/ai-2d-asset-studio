# Phase 2 Acceptance Criteria

Phase 2 is complete only when every required criterion below is demonstrated. A passing test suite alone does not substitute for workflow verification.

## A. Baseline and safety

- [ ] Git baseline is `4c18d77` (or a later explicitly approved commit).
- [ ] Working tree inspected before implementation.
- [ ] No user changes discarded.
- [ ] Phase 0 and Phase 1 workflows remain operational.
- [ ] Existing projects open without manual migration.
- [ ] No Phase 3+ features implemented.

## B. Import workflow

- [ ] Single image import works.
- [ ] Multiple image import works.
- [ ] Supported video import works when FFprobe capability is available.
- [ ] Video capability absence is clearly reported; image import still works.
- [ ] Unsupported, corrupt, empty, inaccessible, and mislabeled files are handled safely.
- [ ] Import summary accurately categorizes accepted, warned, rejected, and duplicate files.
- [ ] Batch partial failure does not invalidate successful items.
- [ ] Cancellation leaves no partial final asset or orphan DB row.
- [ ] Import runs without freezing the UI.

## C. Original preservation

- [ ] External source file remains byte-for-byte unchanged.
- [ ] Managed source copy matches source SHA-256.
- [ ] Existing managed assets are never overwritten.
- [ ] Stored path is generated and contained within project root.
- [ ] Traversal and path collision tests pass.
- [ ] DB failure compensation is tested.
- [ ] Interrupted staging recovery is non-destructive.

## D. Metadata

- [ ] Image dimensions and file size are correct.
- [ ] Transparency/color mode are reported only when actually detected.
- [ ] Animated image metadata is captured when backend supports it.
- [ ] Video duration/dimensions/codecs/FPS are captured when probe supports them.
- [ ] Unknown metadata is null/—, never fabricated.
- [ ] Metadata survives close/reopen.

## E. Asset Library

- [ ] Grid view works with actual imported data.
- [ ] List view works with actual imported data.
- [ ] Search works.
- [ ] Media-kind/category/status filters work.
- [ ] Sorting works and uses allowlisted fields.
- [ ] Inspector shows actual asset details.
- [ ] Empty, no-results, missing-source, and preview-failed states work.
- [ ] Large libraries use lazy thumbnails/incremental loading or a documented safe bound.
- [ ] Selection and keyboard navigation work.

## F. Preview and derivatives

- [ ] Thumbnails are generated as separate derivative files.
- [ ] Source originals remain untouched.
- [ ] Aspect ratio is preserved.
- [ ] Transparency is previewed without flattening source.
- [ ] Thumbnail failures do not invalidate source assets.
- [ ] Cache keys include a profile/algorithm version.
- [ ] Video frame extraction is not implemented in this phase.

## G. Jobs and threading

- [ ] Existing Phase 1 Job Manager is reused.
- [ ] Import/probe/hash/copy/thumbnail work does not block UI.
- [ ] UI updates occur on main thread.
- [ ] Progress is monotonic and meaningful.
- [ ] Cancellation behavior is safe at each stage.
- [ ] Failure and partial-batch outcomes are visible.
- [ ] Shutdown behavior is safe.

## H. Database and recovery

- [ ] Forward migration is atomic.
- [ ] Phase 1 projects migrate successfully.
- [ ] Existing project settings and Art Bible records remain intact.
- [ ] Foreign keys are enforced.
- [ ] Duplicate lookup is race-safe.
- [ ] Missing DB-referenced source is detected.
- [ ] Orphan source/staging files are reported non-destructively.
- [ ] Repeated project open does not duplicate records or damage data.

## I. Quality verification

- [ ] `uv run ruff check src tests`
- [ ] `uv run mypy src`
- [ ] `$env:QT_QPA_PLATFORM = "offscreen"; uv run pytest -v`
- [ ] `.\scripts\verify.ps1`
- [ ] `uv lock --check`
- [ ] Exact collected/passed/failed/skipped counts reported.
- [ ] No unexplained skips or xfails.
- [ ] Manual UI smoke test documented.
- [ ] Git diff and final status reviewed.

## J. Scope boundary

Explicitly confirm none of these were implemented:
- AI generation
- Google Flow automation
- Video frame extraction
- Image refinement/editing
- Background removal
- Pixel-art correction
- Animation timeline/assembly
- Sprite sheets/atlas packing
- Engine export

## Final decision

Antigravity must recommend one:
- `ACCEPT`
- `ACCEPT WITH CORRECTIONS`
- `REJECT`

Do not commit Phase 2 or begin Phase 3 without explicit user approval.
