# AI 2D Asset Studio

**Working title:** AI 2D Asset Studio  
**Platform:** Windows desktop first  
**Development environment:** Google Antigravity IDE  
**Phase:** 0 — Product foundation and architecture

AI 2D Asset Studio is a local-first desktop application that helps game developers transform raw AI-generated images and videos into organized, editable, validated 2D game assets.

It is designed to support multiple art styles, camera perspectives, asset categories, animation workflows, and game-engine export profiles.

## Phase 0 purpose

Phase 0 establishes the product's documented requirements, architecture, development standards, repository structure, and a testable application foundation. It does **not** attempt to deliver the complete AI generation, frame reconstruction, animation, or export feature set.

## Core principles

1. Preserve original source media.
2. Never silently destroy or overwrite user assets.
3. Keep processing local by default.
4. Treat AI-generated output as untrusted and subject to review.
5. Separate art style, camera perspective, asset category, and technical output settings.
6. Make processing reproducible through project settings and metadata.
7. Require human approval before an asset becomes production-approved.
8. Do not depend on undocumented Google Flow interfaces or assume a public Flow API exists.

## Documentation

- `docs/PRODUCT_VISION.md`
- `docs/PRODUCT_REQUIREMENTS.md`
- `docs/SYSTEM_ARCHITECTURE.md`
- `docs/MODULE_SPECIFICATIONS.md`
- `docs/ASSET_PIPELINE_SPECIFICATION.md`
- `docs/ART_STYLE_STANDARDS.md`
- `docs/DEVELOPMENT_ROADMAP.md`
- `docs/TECHNICAL_DECISIONS.md`
- `docs/PHASE_0_ACCEPTANCE_CRITERIA.md`
- `ANTIGRAVITY_MASTER_PROMPT.md`
- `docs/PHASE_1_PRODUCT_SPECIFICATION.md`
- `docs/PHASE_1_UI_AND_INTERACTION_SPECIFICATION.md`
- `docs/PHASE_1_JOB_MANAGER_SPECIFICATION.md`
- `docs/PHASE_1_ACCEPTANCE_CRITERIA.md`
- `ANTIGRAVITY_PHASE_1_MASTER_PROMPT.md`
- `docs/PHASE_2_PRODUCT_SPECIFICATION.md`
- `docs/PHASE_2_ARCHITECTURE_SPECIFICATION.md`
- `docs/PHASE_2_MEDIA_INGESTION_SPECIFICATION.md`
- `docs/PHASE_2_ASSET_LIBRARY_UI_SPECIFICATION.md`
- `docs/PHASE_2_DATA_MODEL_AND_MIGRATION_SPECIFICATION.md`
- `docs/PHASE_2_ACCEPTANCE_CRITERIA.md`
- `docs/PHASE_2_MASTER_PROMPT.md`

## Phase 0 outcome

A documented, installable-on-a-developer-machine project foundation with a launchable desktop shell, configuration/logging, SQLite initialization and migrations, project-domain models, module boundaries, automated tests, and clear extension points. All future feature modules must be introduced incrementally.

## Setup, Run, and Verification (Windows)

Requires Python 3.12+ and [`uv`](https://docs.astral.sh/uv/).

```powershell
# 1. Create the virtual environment and install dependencies (including dev tools)
uv sync --extra dev

# 2. Launch the desktop application
uv run ai-2d-asset-studio

# 3. Run tests (headless offscreen Qt)
$env:QT_QPA_PLATFORM = "offscreen"
uv run pytest -v

# 4. Run linting and static type checking
uv run ruff check src tests
uv run mypy src

# Or run all verification checks together:
./scripts/verify.ps1
```
