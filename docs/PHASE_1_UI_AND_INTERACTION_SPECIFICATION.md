# Phase 1 — UI and Interaction Specification

## 1. Layout

Use a responsive desktop layout with:
- Left navigation rail/sidebar.
- Top header/breadcrumb area.
- Central content workspace.
- Optional right-side inspector only where it adds value.
- Bottom status bar or compact activity indicator.

Avoid adding panels merely to fill space. The central workspace should remain the visual focus.

## 2. Dashboard

Suggested structure:
- Header: product name, current workspace context, settings/profile area if applicable.
- Welcome section: short message and primary Create Project action.
- Recent Projects: compact cards or rows with name, path, last-opened timestamp.
- Quick actions: Open Project and Browse Projects.
- First-run empty state: explain how to create the first project.

## 3. Project workspace

Header:
- Project name.
- Breadcrumb or project context.
- Settings action.

Navigation:
- Overview.
- Art Bible.
- Assets (planned until implemented).
- Jobs / Activity.

Overview:
- Project description.
- Visual defaults summary.
- Recent activity only when backed by real data.
- Clear next-step guidance without fake metrics.

## 4. Settings interaction

- Use grouped sections or tabs.
- Distinguish project defaults from per-asset settings.
- Provide Save and Cancel actions.
- Disable Save when no changes exist.
- Validate inline where practical.
- Preserve user input after validation errors.
- Warn before discarding unsaved changes.
- Do not implement project folder moves or renames unless the operation is fully safe and tested.

## 5. Art Bible interaction

Suggested sections:
- Visual identity.
- Art style.
- Camera and perspective.
- Palette.
- Lighting.
- Outline and edge treatment.
- Texture and detail.
- Character consistency.
- References.

Use independent controls for art style and perspective. Include descriptive helper text. Allow custom notes and save without references.

## 6. Job center

Show:
- Job name/type.
- Current state.
- Progress when known.
- Current status message.
- Start and completion time where available.
- Cancel action only when cancellation is supported.
- Error detail in a safe expandable area.

Completed jobs should not clutter the active queue. Provide a way to inspect recent jobs.

## 7. States

Every view should define:
- Initial/loading state.
- Empty state.
- Normal state.
- Validation error state.
- Recoverable failure state.
- Disabled/planned state.

Never use dummy data that could be mistaken for real project content.

## 8. Visual quality checklist

- Consistent spacing scale.
- Consistent corner radii.
- Clear typography hierarchy.
- Restrained accent color.
- Consistent icon style.
- No clipped text at common Windows scaling settings.
- No broken resizing behavior.
- No excessive empty space or overcrowded panels.
- Dialogs are centered and appropriately sized.
- Buttons have hover, pressed, disabled, and focus states.
- Keyboard focus is visible.
