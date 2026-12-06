# MASTER IMPLEMENTATION PROMPT — AI 2D ASSET STUDIO / PHASE 0

You are the senior software architect and implementation engineer working inside Google Antigravity IDE.

Your task is to establish **Phase 0: Product Foundation** for a Windows-first standalone desktop application called **AI 2D Asset Studio**.

The user is building a long-term product: a multi-art-style, multi-perspective 2D game asset production studio. It will eventually import images and videos generated with Google Flow and other tools, extract and refine frames, assemble animations, validate assets, and export packages for Roblox, Godot, Unity, and generic workflows.

You must follow the repository documentation as the source of truth. Read all relevant files in `docs/` before implementation.

---

## 1. Primary objective

Implement only the Phase 0 foundation:

1. Inspect the existing repository before changing anything.
2. Create or reconcile the project structure.
3. Establish a clean Python application package.
4. Create a basic PySide6 desktop application shell.
5. Add configuration loading with safe defaults.
6. Add structured logging.
7. Add SQLite initialization and a versioned migration mechanism.
8. Implement minimal project domain models.
9. Implement project create/open services and safe directory creation.
10. Add automated tests.
11. Ensure setup/run/test instructions are accurate.
12. Verify the application launches and tests pass.

Do not implement future production modules in this phase.

## 2. Mandatory first actions

Before editing:

- Inspect the full repository tree.
- Read the existing README, dependency files, source code, tests, and Git status.
- Identify existing working code and preserve it.
- Identify the active Python version and available tooling.
- Check whether the repository already contains a virtual environment or dependency manager.
- Report the current state and a concise implementation plan before making structural changes.

Do not overwrite or delete existing user work. If a conflict exists, preserve the original and explain the proposed reconciliation.

## 3. Required architecture

Use a modular monolith with clear boundaries:

- `presentation/`: PySide6 UI only.
- `application/`: use cases and orchestration.
- `domain/`: domain models and business rules.
- `infrastructure/`: SQLite, filesystem, configuration, logging.
- `shared/`: common errors and utilities only where justified.

The UI must not:
- execute SQL directly;
- contain image/video processing algorithms;
- own project business rules;
- block the main thread with expensive work.

The domain layer must not import PySide6.

Use type hints and clear error handling. Prefer small, testable functions over large classes.

## 4. Suggested repository structure

Adapt this to the existing repository rather than blindly duplicating folders:

```text
AI_2D_ASSET_STUDIO/
├── docs/
├── src/
│   └── ai_2d_asset_studio/
│       ├── __init__.py
│       ├── main.py
│       ├── presentation/
│       │   ├── __init__.py
│       │   └── main_window.py
│       ├── application/
│       │   ├── __init__.py
│       │   └── project_service.py
│       ├── domain/
│       │   ├── __init__.py
│       │   └── project.py
│       ├── infrastructure/
│       │   ├── __init__.py
│       │   ├── config.py
│       │   ├── logging_setup.py
│       │   ├── database.py
│       │   ├── migrations.py
│       │   └── project_storage.py
│       └── shared/
│           ├── __init__.py
│           └── errors.py
├── tests/
├── config/
├── scripts/
├── .gitignore
├── pyproject.toml
└── README.md
```

Do not create empty speculative modules for every future feature. Build only what Phase 0 requires.

## 5. Technology constraints

- Python 3.12+ where compatible with the available stable dependencies.
- PySide6 for desktop UI.
- SQLite for local persistence.
- pytest for tests.
- Ruff for linting/formatting.
- Choose one type checker (mypy or pyright) and configure it consistently.
- Use a reproducible dependency declaration in `pyproject.toml` or the repository's existing dependency manager.
- Do not invent dependency versions. Verify compatibility and pin or constrain versions appropriately.
- FFmpeg, Pillow, OpenCV, Gemini, and other AI provider integrations are future-phase dependencies. Do not add them unless Phase 0 genuinely requires them.

## 6. Application shell requirements

Create a clean, professional, modern dark desktop shell suitable for a creative production tool.

The Phase 0 UI should include:
- Application title: AI 2D Asset Studio.
- Main window with sensible minimum dimensions.
- Left navigation area with disabled or clearly marked future sections.
- Central welcome/workspace area.
- Create Project action.
- Open Project action.
- Recent Projects placeholder or functional recent-project list if straightforward.
- Status bar for application status.
- Clear empty states and error dialogs.

Do not create fake working controls. If a section is not implemented, label it as planned or disabled.

Keep visual styling centralized. Do not scatter hard-coded styles throughout business logic.

## 7. Project lifecycle requirements

Implement a project model with:
- UUID-based project ID.
- Name.
- Root path.
- Schema version.
- Created timestamp.
- Updated timestamp.
- Defaults/settings object.

Implement:
- create_project(name, location)
- open_project(path)
- validate_project(path)
- list_recent_projects() if practical without overengineering

Project creation must:
- validate project name;
- prevent unsafe path traversal;
- refuse accidental overwrite;
- create the documented baseline folder structure;
- write project metadata atomically;
- initialize project SQLite storage if specified by the architecture;
- clean up only newly created partial outputs if creation fails, without touching pre-existing user files.

Project opening must:
- validate metadata;
- detect unsupported schema versions;
- provide actionable errors for malformed projects;
- avoid silently modifying project contents.

## 8. Persistence requirements

Use SQLite behind a repository/database boundary.

Implement:
- connection creation;
- foreign key enforcement;
- schema version tracking;
- explicit ordered migrations;
- transaction handling;
- tests for fresh database initialization and migration behavior.

Avoid a heavy ORM unless the existing repository already uses one for a good reason.

Never create database connections in UI widgets.

## 9. Configuration and logging

Configuration:
- safe defaults;
- local override mechanism;
- environment variable support where appropriate;
- no committed secrets.

Logging:
- initialize once at startup;
- include timestamp, severity and module;
- write to an application log directory;
- avoid logging API keys, credentials, or media content;
- handle logging initialization failure gracefully.

## 10. Google Flow and AI integration boundary

This phase must NOT attempt to automate the Google Flow website.

Do not:
- scrape Flow;
- automate login;
- reverse-engineer private endpoints;
- claim that a public Flow API exists;
- store Google credentials.

The product architecture must remain provider-neutral. Later phases may support:
- user-driven import of Flow-downloaded images/videos;
- officially documented Google AI APIs;
- other provider adapters.

No live AI generation is required in Phase 0.

## 11. Testing requirements

Write tests for:
- project name validation;
- project path validation;
- project creation;
- refusing overwrite;
- metadata serialization/deserialization;
- invalid or missing project metadata;
- SQLite initialization;
- migration version handling;
- configuration defaults;
- logging initialization where practical.

Tests should not require a display server. Keep UI smoke tests separate and use an offscreen Qt platform where feasible.

Run the full test suite. Fix failures caused by your changes. Do not hide failures, weaken assertions, or mark tests as skipped merely to get a green result.

## 12. Engineering rules

- Preserve existing user files and working behavior.
- No broad destructive refactors.
- No fake implementations presented as complete.
- No silent exception swallowing.
- No hard-coded machine-specific paths.
- No secrets in source control.
- No network calls unless explicitly required and approved.
- Use atomic writes for important metadata.
- Keep UI responsive.
- Use clear module-level responsibilities.
- Add comments only where they explain non-obvious decisions.
- Update documentation when implementation decisions differ from the specification.

## 13. Required workflow

Work in these steps:

### Step A — Repository audit
Inspect and report:
- repository structure;
- existing code and dependencies;
- Git status;
- Python/runtime version;
- conflicts with the proposed architecture.

### Step B — Implementation plan
List the exact files to create or modify and the purpose of each. Identify risks.

### Step C — Foundation implementation
Implement the Phase 0 modules incrementally. Keep the application runnable after each meaningful step.

### Step D — Verification
Run:
- unit tests;
- linting;
- type checking if configured;
- application launch smoke test.

Record exact commands and results. Do not claim tests passed if they were not run.

### Step E — Final review
Review:
- accidental scope creep;
- unsafe file handling;
- UI/business logic separation;
- dependency correctness;
- logging and secret handling;
- documentation accuracy;
- Git diff for accidental changes.

### Step F — Final report
Provide:
1. Summary of implementation.
2. Files created and modified.
3. Architecture delivered.
4. Commands executed.
5. Exact test/lint/type-check results.
6. Known limitations.
7. Deviations from the Phase 0 specification.
8. Recommended next phase.

## 14. Phase 0 definition of done

Phase 0 is complete only when:
- the desktop application launches;
- a user can create a project;
- a user can open a valid project;
- project metadata and folder structure are correct;
- SQLite initialization and schema versioning work;
- configuration and logging work;
- tests cover the core behavior and pass;
- documentation matches the implementation;
- no future-phase functionality is falsely represented as complete.

Use `docs/PHASE_0_ACCEPTANCE_CRITERIA.md` as the final checklist.

## 15. Final instruction

Prioritize correctness, maintainability, safety, and a clean foundation over visual complexity or feature count.

Do not jump to Phase 1 until Phase 0 is verified and the user has reviewed the final report.
