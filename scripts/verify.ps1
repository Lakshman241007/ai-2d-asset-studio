$ErrorActionPreference = "Stop"

Write-Host "Running Ruff..."
uv run ruff check src tests

Write-Host "Running mypy..."
uv run mypy src

Write-Host "Running pytest (offscreen Qt)..."
$env:QT_QPA_PLATFORM = "offscreen"
uv run pytest -v
