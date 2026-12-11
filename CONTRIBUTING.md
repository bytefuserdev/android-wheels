# Contributing

Thank you for helping improve Android Wheels. The project is early-stage: recipes and workflow paths need real Termux Docker results before they can be called supported. Use the detailed guides in [`docs/`](docs/index.md) alongside this checklist.

## Development setup

Use Python 3.12 or newer from the host environment:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest
python -m compileall -q android_wheels scripts tests
python -m android_wheels.cli check-config
```

The tests use mocked PyPI data, synthetic wheels, and mocked Docker commands. They do not prove that a recipe builds in Termux. See [testing](docs/testing.md).

## Package contribution checklist

1. Add a candidate to `config/package-catalog.yaml` only if it belongs in the project’s candidate list. A catalog entry does not enable builds.
2. Inspect the exact PyPI sdist and relevant upstream and Termux build definitions. Do not execute upstream source during discovery.
3. Record the backend, compiled languages, Python build requirements, Termux package requirements, imports, and architecture limits in `recipes/<archive-name>.yaml`.
4. Keep `review_status: unreviewed` until maintainers have inspected the recipe. The discovery command processes only reviewed recipes.
5. Run `python -m android_wheels.cli check-config`, the unit tests, and YAML parsing.
6. Open a pull request and include source references, build logs, and actual Termux validation results when available.
7. Do not describe a recipe as supported until its built wheel has passed validation and the relevant compatibility limits are documented.

See [package recipes](docs/package-recipes.md) for the fields the loader accepts and [dependency management](docs/dependency-management.md) for the current limits of dependency ordering.

## Android patches

Recipes have a `patches` field, but the current builder rejects every non-empty patch list. There is no patch directory, manifest, checksum, conditional patch application, or patch test command in this repository. Do not add a patch expecting it to be applied. Read [package patching](docs/package-patching.md) for the current boundary and the requirements a future patch implementation must meet.

## Code and documentation changes

- Keep source checksums and artifact records auditable.
- Preserve the append-only archive; never delete or replace a successful wheel.
- Make platform claims only from actual validation evidence.
- Update documentation when a command, workflow, config field, or limitation changes.
- Do not add credentials to recipes, workflows, tests, or artifacts.

## Pull requests

Use a focused title and describe the behavior change, its evidence, tests run, and any unverified platform or recipe assumptions. Workflow, recipe, storage, and publishing changes need maintainer review before merging.
