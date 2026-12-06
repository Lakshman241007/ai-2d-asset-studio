# GOOGLE ANTIGRAVITY MASTER IMPLEMENTATION PROMPT
# AI 2D ASSET STUDIO — PHASE 1: DESKTOP UX FOUNDATION

You are the senior desktop application engineer working inside the existing AI 2D Asset Studio repository.

Implement Phase 1 only. The accepted Phase 0 foundation is the baseline and must be preserved.

Read these documents before coding:
- README.md
- docs/PHASE_1_PRODUCT_SPECIFICATION.md
- docs/PHASE_1_UI_AND_INTERACTION_SPECIFICATION.md
- docs/PHASE_1_JOB_MANAGER_SPECIFICATION.md
- docs/PHASE_1_ACCEPTANCE_CRITERIA.md
- Existing Phase 0 architecture and technical-decision documents.

## A. Mandatory preflight

1. Inspect the complete repository and Git status.
2. Confirm whether Git is initialized.
3. If Git is not initialized:
   - Inspect all files and identify user work.
   - Create a `.gitignore` that excludes `.venv`, caches, build output, local configuration, logs, and generated project data.
   - Initialize Git.
   - Review `git status`.
   - Create a baseline commit only if the working tree contains no user changes that should remain uncommitted. If there is ambiguity, stop and report instead of committing.
4. Run the existing verification suite before changes.
5. Record the actual collected pytest count. A previous report said six new tests but listed seven test function names; reconcile the count using pytest collection output. Do not assume the reported number is correct.
6. Report the preflight results and planned files before implementation.

Do not delete, overwrite, reset, or discard existing user work.

## B. Scope

Implement:
1. Professional dashboard.
2. Project workspace.
3. Project settings.
4. Art Bible editor and persistence.
5. Background job framework.
6. Job/activity view and progress notifications.
7. Reusable UI design system.
8. Navigation, empty states, validation, and error feedback.
9. Tests and documentation.

Do NOT implement:
- Google Flow automation.
- AI generation.
- Media import.
- Frame extraction.
- Background removal.
- Pixel-art correction.
- Animation timeline.
- Sprite-sheet generation.
- Game-engine export.

Do not make future-phase controls appear functional.

## C. Preserve architecture

Keep the current modular boundaries:
- presentation
- application
- domain
- infrastructure
- shared

The domain layer must remain Qt-independent.
Widgets must not contain SQL, filesystem business logic, or long-running processing.
Application services orchestrate use cases.
Infrastructure owns persistence and OS-specific behavior.

Do not introduce a heavyweight state-management framework or unnecessary abstractions.

## D. Dashboard implementation

Create a polished first-run and returning-user dashboard.

Required:
- Create Project.
- Open Existing Project.
- Recent Projects from real persistence.
- Project name and location.
- Last-opened metadata if available.
- Empty state for first-time users.
- Graceful handling of missing or invalid recent projects.
- Clear status/error feedback.

No fake asset counts, fake progress, or invented activity.

## E. Project workspace and settings

When a project is open:
- Show project name and location.
- Provide overview.
- Provide Project Settings.
- Provide Art Bible.
- Provide Jobs/Activity.
- Keep future asset modules visibly planned/disabled.

Settings must distinguish project defaults from per-asset properties.

Implement editable settings only where persistence and validation are complete. Do not allow unsafe project-folder rename/move behavior.

Preserve settings after reopening the project. Use migrations for schema changes. Do not rewrite existing project databases destructively.

Art style and perspective are independent:
- art style: Modern HD Pixel Art, Retro Pixel Art, Hand-painted, Cartoon/Stylized, Anime-inspired, Dark Fantasy, Vector-like, Custom.
- perspective: Isometric, Top-down, Side-scroller, Front, Side, Back, Three-quarter, Custom.

Allow editable notes for palette, lighting, outlines, texture/detail, and character consistency. References are optional. Keep profiles extensible.

## F. Background job manager

Implement a small real local job system.

Required states:
queued, running, succeeded, failed, cancelling, cancelled.

Required behavior:
- Run task bodies off the UI thread.
- Send updates through thread-safe Qt signals.
- Support progress and status messages.
- Capture exceptions and display safe error summaries.
- Support cooperative cancellation where safe.
- Do not offer cancellation when it is unsupported.
- Clean up workers deterministically.
- Ensure application shutdown does not leave unmanaged worker threads.

Do not build a distributed queue or cloud job service.

Add deterministic test jobs for testing only, clearly labeled as demos if exposed in UI.

## G. Design system and visual quality

Build a professional modern dark creative-tool UI.

Use:
- Centralized theme tokens.
- Consistent spacing, typography, surfaces, borders, radii, and icon sizes.
- Restrained accent color.
- Clear visual hierarchy.
- Reusable buttons, cards, navigation items, section headers, empty states, status indicators, progress rows, and form controls.
- Visible keyboard focus.
- Tooltips for icon-only actions.
- Resizable layouts and sensible minimum window dimensions.

Avoid:
- Excessive gradients or glow.
- Decorative floating particles.
- Unnecessary visual noise.
- Fixed absolute positioning.
- Fake dashboard metrics.
- Nonfunctional controls presented as active.

Every view must account for loading, empty, normal, validation-error, recoverable-error, and disabled/planned states.

## H. Persistence and migration safety

Inspect existing Phase 0 project metadata and SQLite schema first.

- Reuse existing models where practical.
- Add forward-only migrations when necessary.
- Keep old projects compatible.
- Test opening a project created before Phase 1.
- Avoid silently changing existing asset-level settings.
- Use atomic writes for project metadata.
- Preserve existing migration atomicity safeguards.

## I. Testing

Add meaningful tests for:
- Dashboard and navigation flows.
- Project settings load/save/reopen.
- Art Bible persistence and validation.
- Independent style/perspective selection.
- Background job state transitions.
- Job success and failure.
- Progress delivery.
- Cooperative cancellation.
- Invalid state transitions.
- Worker cleanup and UI responsiveness.
- Existing project compatibility.

Do not weaken, delete, or skip existing tests to achieve green status.

Run:
- `uv run ruff check src tests`
- `uv run mypy src`
- `$env:QT_QPA_PLATFORM = "offscreen"; uv run pytest -v`
- `.\scripts\verify.ps1`
- `uv lock --check` if dependencies changed.

Record exact commands and test counts.

## J. Implementation discipline

Work incrementally:
1. Preflight and baseline.
2. Design tokens and reusable components.
3. Dashboard/navigation.
4. Project workspace.
5. Settings and Art Bible.
6. Background job framework.
7. Job/activity UI.
8. Tests, visual review, documentation.

Keep the app runnable after each meaningful step.

Do not begin Phase 2 or implement media-processing features.

## K. Final review

Inspect the Git diff:
- no unrelated modifications;
- no deleted user files;
- no secrets;
- no machine-specific paths;
- no blocking work on UI thread;
- no Qt imports in domain;
- no SQL in widgets;
- no fake feature claims;
- no broken Phase 0 compatibility.

## L. Final report

Provide:
1. Phase 1 summary.
2. Files created and modified.
3. UI workflows implemented.
4. Database changes and migration details.
5. Background job architecture.
6. Exact verification commands and results.
7. Actual pytest collected/passed count.
8. Visual review notes.
9. Known limitations.
10. Git status and commit information.
11. Recommendation: ACCEPT or ACCEPT WITH CORRECTIONS.

Stop after Phase 1. Do not begin Phase 2 without explicit user approval.
