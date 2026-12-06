# Phase 0 Acceptance Criteria

Phase 0 is complete only when all applicable criteria pass.

## Documentation
- [ ] Product vision and scope are documented.
- [ ] Functional and non-functional requirements are documented.
- [ ] Layered architecture and module boundaries are documented.
- [ ] Asset pipeline and art-style standards are documented.
- [ ] Roadmap and technical decisions are documented.
- [ ] Phase 0 limitations are explicit.

## Repository
- [ ] Clear source, tests, docs, config, scripts structure exists.
- [ ] Dependency files are present and reproducible.
- [ ] `.gitignore` excludes virtual environments, caches, secrets, and generated build output.
- [ ] README includes setup and run instructions.

## Application foundation
- [ ] PySide6 application launches on Windows.
- [ ] Main window displays a usable Phase 0 shell.
- [ ] App closes cleanly.
- [ ] UI does not contain database or processing logic.

## Configuration and logging
- [ ] Configuration has safe defaults.
- [ ] Local configuration is not committed.
- [ ] Logging is initialized once.
- [ ] Logs include timestamp, level, and module.
- [ ] Secrets are not logged.

## Persistence
- [ ] SQLite database can be initialized.
- [ ] Schema version is tracked.
- [ ] Migration mechanism is explicit and tested.
- [ ] Database access is isolated behind persistence code.

## Project lifecycle
- [ ] Project name/path validation works.
- [ ] New project structure is created.
- [ ] Project metadata is written safely.
- [ ] Existing projects can be opened.
- [ ] Existing project data is not overwritten accidentally.
- [ ] Invalid/corrupt project metadata produces an actionable error.

## Domain and tests
- [ ] Project domain model is independent of Qt.
- [ ] Unit tests cover project validation and creation.
- [ ] Tests cover persistence initialization/migration.
- [ ] Tests cover invalid inputs and failure paths.
- [ ] Test suite passes in the documented environment.

## Quality
- [ ] Ruff or equivalent linting is configured.
- [ ] Type-checking approach is documented.
- [ ] No placeholder feature is falsely represented as implemented.
- [ ] No unapproved external network calls are made.
- [ ] All Phase 0 changes are reviewed and summarized.

## Final report required
Antigravity must provide:
- Implemented files/modules.
- Commands executed.
- Test results with exact counts.
- Known limitations.
- Deviations from this specification.
- Recommended next phase.
