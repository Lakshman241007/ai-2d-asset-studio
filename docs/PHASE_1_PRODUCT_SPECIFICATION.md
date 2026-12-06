# Phase 1 — Desktop UX Foundation Product Specification

## 1. Objective

Transform the Phase 0 desktop shell into a polished, navigable, dependable desktop workspace. Phase 1 establishes the interaction patterns and UI foundations required by later asset-production modules.

This phase must not implement media processing or AI generation.

## 2. Phase 1 goals

1. Give users a clear dashboard after launching the application.
2. Make project creation, opening, switching, and settings accessible.
3. Introduce the project's Art Bible as a first-class workspace.
4. Establish a safe background-job abstraction and UI progress reporting.
5. Create reusable design-system components and consistent visual behavior.
6. Provide honest empty, loading, error, disabled, and success states.
7. Preserve Phase 0 domain and infrastructure boundaries.

## 3. Primary navigation

Recommended navigation:
- Home / Dashboard
- Project Workspace
- Asset Library (planned/disabled)
- Art Bible
- Jobs / Activity
- Settings

Navigation items for unimplemented features must be clearly marked as planned or disabled. Do not make nonfunctional controls look operational.

## 4. Dashboard requirements

The dashboard shall provide:
- Product identity and clear welcome area.
- Create Project action.
- Open Existing Project action.
- Recent Projects list/cards.
- Project name and location.
- Last-opened information when available.
- Empty state for first-time users.
- Clear errors for unavailable or invalid recent projects.
- Refresh/reload behavior where appropriate.

Recent project entries must use the existing project service/recent-project persistence. Do not duplicate project business logic in widgets.

## 5. Project workspace

When a project is open, show:
- Project name.
- Project location, with sensible truncation and tooltip.
- Project status.
- Navigation for project sections.
- Project overview.
- Quick access to Project Settings and Art Bible.
- Clear indication when the project has unsaved settings changes.

Do not display fake asset counts or fabricated project statistics. If data is unavailable, show a truthful empty state.

## 6. Project settings

Settings should be grouped and validated.

### General
- Project name (editable only if safe rename behavior is implemented; otherwise read-only with clear explanation).
- Project location (read-only in Phase 1 unless safe move behavior is implemented).
- Project description (optional).
- Default export target preference (preference only; no export implementation).

### Visual defaults
- Default art style.
- Default perspective.
- Default canvas profile or custom dimensions.
- Default frame rate preset.
- Transparency preference where applicable.

### Safety
- Changes must be validated.
- Persist settings through the project service/repository.
- Avoid silently changing existing asset-level settings.
- Show save/cancel feedback.
- Warn on unsaved changes when closing or switching projects.

The project defaults must be extensible and schema-versioned. Avoid introducing hard-coded assumptions that every asset uses one resolution or one frame rate.

## 7. Art Bible workspace

Phase 1 implements the profile editor and persistence foundation, not an AI prompt-generation engine.

The Art Bible shall support:
- Project visual direction summary.
- Art style selection.
- Perspective selection.
- Palette notes (text-based in Phase 1).
- Lighting notes.
- Outline/edge notes.
- Texture/detail notes.
- Character consistency notes.
- Reference image paths or references selected from local project files, if safe and practical.
- Save and cancel.
- Reusable style-profile records where justified by the current data model.

Style and perspective must remain independent. Example combinations include modern HD pixel art + isometric, hand-painted + top-down, or cartoon + side-scroller.

Do not require a reference image to save an Art Bible.

## 8. Background job framework

Implement a minimal but real job framework suitable for later media processing.

### Job states
- queued
- running
- succeeded
- failed
- cancelling
- cancelled

### Job data
- job ID
- job type
- display name
- status
- progress percentage (optional/unknown until reported)
- status message
- created/started/finished timestamps
- error summary (safe for UI)
- cancellation capability

### Requirements
- Long-running tasks must not run on the Qt main thread.
- Use Qt worker/thread mechanisms or a well-justified safe abstraction.
- UI updates must be delivered through thread-safe signals.
- Support cancellation where the operation can safely stop.
- Do not claim cancellation if a task cannot be interrupted.
- Do not create a large distributed task system.
- Include a deterministic demo/test job only if clearly labeled as a demonstration, not a production asset operation.
- Test success, failure, progress, cancellation, and UI responsiveness where practical.

## 9. Notifications and activity

Provide concise notifications for:
- Project opened/created.
- Settings saved.
- Job started/completed/failed/cancelled.
- Recoverable errors.

Avoid intrusive popups for routine activity. Use status messages, toast-like feedback, or an activity panel with accessible text.

## 10. Design system

Create centralized reusable tokens and components.

### Visual direction
- Modern professional creative-tool interface.
- Dark theme as default.
- Calm neutral surfaces.
- One restrained accent color.
- Clear hierarchy and readable typography.
- Consistent spacing, radii, borders, icon sizes, and focus states.
- Avoid excessive gradients, glow, decorative particles, and visual clutter.

### Required reusable components
- Primary/secondary/tertiary buttons.
- Navigation item.
- Section header.
- Card/surface.
- Empty state.
- Status badge.
- Progress row/bar.
- Form field and validation message.
- Confirmation dialog.
- Notification/status message.

Use Qt layouts and scalable sizing. Do not position widgets with fragile absolute coordinates.

## 11. Accessibility and usability
- Keyboard navigation.
- Visible focus indicators.
- Tooltips for icon-only actions.
- Text labels alongside status colors.
- Sensible minimum window size.
- Resizable layouts.
- Readable contrast.
- Avoid relying on color alone to communicate errors or status.

## 12. Persistence and migration

Before adding fields or tables:
- Inspect existing Phase 0 models and database schema.
- Reuse existing project defaults where possible.
- Add explicit forward migrations if schema changes are required.
- Never rewrite or delete existing user databases.
- Test opening an existing Phase 0 project.
- Preserve compatibility with current project metadata.

## 13. Phase 1 non-goals
- Google Flow integration.
- Gemini or other AI generation.
- Browser automation.
- Image/video import.
- FFmpeg frame extraction.
- Background removal.
- Image enhancement.
- Pixel-art editing.
- Animation timeline.
- Sprite-sheet generation.
- Roblox/Godot/Unity export.
- Cloud accounts or collaboration.

## 14. Phase 1 success definition

A user can launch the app, create/open a project, navigate the workspace, edit and save project defaults, edit and save the Art Bible, view background job status, and receive clear feedback. The application remains responsive, existing projects remain compatible, and all tests pass.
