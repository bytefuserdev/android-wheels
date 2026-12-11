# Development guide

## Setup

See [getting started](getting-started.md) for the editable install and test commands. Run commands from the repository root because configuration and recipe paths are repository-relative.

## Project layout

- `android_wheels/`: host CLI, models, PyPI/Termux metadata readers, matrix and dependency helpers, Docker build orchestration, validation, and storage.
- `config/`: the four architecture mappings, candidate catalog, upstream endpoints, and storage thresholds/backend.
- `recipes/`: reviewed package build declarations. Only these recipe files are considered by release discovery.
- `metadata/`: current Python support, candidate/archived package summaries, release history, build summaries, and architecture mapping.
- `build-requests/`: release review handoffs.
- `packages/`: append-only wheel archive and per-version build metadata.
- `scripts/`: thin CLI wrappers plus validation and archive handoff scripts.
- `.github/workflows/`: scheduled/manual discovery, detection, build, validation, and publishing workflows.
- `tests/`: unit tests using fixtures and mocks; they do not run Docker builds.

## Adding a package

1. Add the name to the candidate catalog if desired.
2. Add `recipes/<archive-name>.yaml` with `review_status: unreviewed`, an inspected backend and languages, build/runtime/system dependencies, validation imports, and target restrictions.
3. Run the sdist inspection command against a specific verified source archive. The inspector is not a full package classifier; read upstream manifests and Termux recipes as well.
4. Run tests, YAML parsing, and `check-config`.
5. Open a PR. Maintainers set/approve the recipe’s reviewed state only after reviewing assumptions.
6. After the first CI build, review logs and all wheel validation details. Do not mark package support from compilation alone.

See [recipe fields](package-recipes.md), [backend limits](build-backends.md), and [dependency behavior](dependency-management.md).

## Reporting failures

Include package/version, recipe, Python ABI, architecture, build revision, workflow run URL, build log, and validation summary. State whether the failure happened during Termux package install, Python dependency install, compile, repair, static wheel checks, Termux install, or import. Avoid posting secrets or private source archives.

## Code style

The project uses Python type hints, pathlib, dataclasses, explicit subprocess argument lists, deterministic JSON writing, and pytest. There is no configured formatter or linter in `pyproject.toml`. Keep new commands and recipe fields documented and tested. Do not claim a test passed if it only mocks the platform operation.
