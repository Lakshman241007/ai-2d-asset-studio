# Phase 1 Acceptance Criteria

## Baseline protection
- [ ] Existing Phase 0 behavior remains functional.
- [ ] Existing tests remain passing.
- [ ] Current project format remains compatible.
- [ ] Git baseline exists before implementation.
- [ ] Git diff contains only intentional Phase 1 changes.

## Dashboard and navigation
- [ ] Dashboard shows create/open actions.
- [ ] Recent projects display real stored data.
- [ ] Missing recent projects are handled gracefully.
- [ ] Navigation works and active view is clear.
- [ ] Planned features are visibly disabled, not fake.

## Project workspace
- [ ] Existing project opens into workspace.
- [ ] Project context is visible.
- [ ] Overview uses real data only.
- [ ] Settings can be opened and closed safely.

## Project settings
- [ ] General settings load and save.
- [ ] Art style and perspective are independent.
- [ ] Custom dimensions are validated if supported.
- [ ] Invalid values show clear errors.
- [ ] Unsaved changes are handled.
- [ ] Existing asset settings are not silently overwritten.

## Art Bible
- [ ] Art style can be selected.
- [ ] Perspective can be selected independently.
- [ ] Notes can be edited and saved.
- [ ] References are optional.
- [ ] Reopening the project restores saved values.

## Background jobs
- [ ] Job executes off the UI thread.
- [ ] Progress/status updates reach the UI safely.
- [ ] Success and failure are represented correctly.
- [ ] Cancellation is honest and safe.
- [ ] Worker cleanup is tested.
- [ ] UI remains responsive.

## Design system
- [ ] Shared tokens and reusable components exist.
- [ ] Layout resizes correctly.
- [ ] Focus states and keyboard navigation work.
- [ ] Empty/loading/error/disabled states are designed.
- [ ] No decorative clutter or fake metrics.

## Engineering quality
- [ ] Ruff passes.
- [ ] Mypy strict passes.
- [ ] Full pytest suite passes.
- [ ] Database migrations are tested if schema changed.
- [ ] No secrets or machine-specific paths are committed.
- [ ] Documentation and README are updated.

## Final report
Antigravity must provide exact test counts, commands, files changed, screenshots or a UI walkthrough where practical, known limitations, and a recommendation to accept or correct Phase 1.
