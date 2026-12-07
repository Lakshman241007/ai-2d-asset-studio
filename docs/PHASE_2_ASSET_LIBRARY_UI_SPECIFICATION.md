# Phase 2 Asset Library UI Specification

## 1. UX principles

- Follow Phase 1 design tokens, dark creative-tool visual language, spacing, typography, and reusable components.
- Keep the interface professional and calm; the asset grid is the main working surface.
- Avoid decorative metrics or fake content.
- Show actual project data only.
- Use clear loading, empty, error, and no-results states.
- Keep Import Media easy to discover.
- Make original-vs-preview distinction clear.
- No destructive source-file actions.

## 2. Navigation

Enable the Phase 1 `Asset Library` planned navigation item. Keep future modules disabled.

Within Asset Library:
- page title and active project context
- `Import Media` primary action
- search input
- media-kind filter
- category filter
- import-status filter
- sort control
- grid/list toggle
- results count
- main content
- optional right-side inspector panel

## 3. Grid view

Each tile should show:
- generated thumbnail or neutral fallback
- original filename (truncated with tooltip/full detail)
- media kind badge
- dimensions for image/video when known
- duration for video when known
- warning/unavailable indicator when relevant

Avoid excessive metadata on each tile. Selecting a tile opens inspector. Selection and keyboard focus must be visible.

Grid should use lazy thumbnail loading and bounded memory. Scrolling must remain responsive.

## 4. List view

Suggested columns:
- Name
- Type
- Dimensions
- Duration
- File size
- Imported
- Status

Columns should be sortable only where the underlying metadata supports it. Unknown values should display `—`, not fabricated values.

## 5. Inspector

When an asset is selected, show:
- preview or fallback
- original filename
- media type and detected format
- dimensions
- duration/frame rate/codec where applicable
- byte size
- imported timestamp
- category
- SHA-256 (copyable)
- source managed path (read-only display)
- preview status
- import warnings/errors
- missing-source warning if source is unavailable

No destructive rename, move, delete, or replace controls in Phase 2.

## 6. Import flow

1. User clicks Import Media.
2. Native file picker allows multiple selection.
3. Application validates/probes in background and presents import summary.
4. User confirms.
5. Jobs view shows per-file/batch progress.
6. Completion summary reports imported, duplicate, rejected, cancelled, and failed counts.
7. Library refreshes and newly imported assets are discoverable.

Do not block the UI while probing or copying.

## 7. Empty and error states

- Empty library: explain how to import the first media file and show Import Media action.
- No search results: show reset filters.
- Import unavailable: explain the reason (for example, video probing capability not installed).
- Thumbnail failure: show a neutral fallback and retain asset access.
- Missing source: show warning without hiding the asset.
- Project not open: follow Phase 1 navigation guard behavior.

## 8. Accessibility and interaction

- Keyboard navigation across toolbar, grid/list, and inspector.
- Enter/Space activates selected asset.
- Escape closes dialogs/selection where appropriate.
- Tooltips for truncated names and icon-only controls.
- Accessible names for buttons and filters.
- Visible focus indication.
- Do not communicate state by color alone.
- Respect resizable window layouts and reasonable minimum sizes.

## 9. Performance

- Paginate or incrementally load if asset count grows.
- Lazy-load and cache thumbnails.
- Avoid decoding full-resolution media in the grid.
- Avoid rebuilding every tile on each job progress event; update by asset ID.
- Keep UI-thread work limited to presentation and lightweight model updates.
