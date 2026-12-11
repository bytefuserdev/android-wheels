# Testing

## Local commands

From the repository root with Python 3.12 or newer:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest
python -m compileall -q android_wheels scripts tests
python -m android_wheels.cli check-config
```

The `test` extra is declared in `pyproject.toml` and installs pytest. The package runtime dependencies are `packaging` and PyYAML.

## Test coverage represented in the suite

The tests cover architecture mapping, parsing Termux package metadata, stable PyPI release selection, sdist checksums, non-executing archive inspection, recipe parsing, matrix skip behavior, dependency cycles/order, mocked Docker command construction, wheel metadata/ELF/tag validation, append-only archive behavior, simple index generation, and release discovery with mocked API responses.

The synthetic wheel fixture uses a minimal ELF header; it is not a real Android shared object. The Docker build test mocks Docker subprocess calls and does not compile a package.

## YAML and workflow parsing

The project tests load workflow and recipe YAML with PyYAML. A basic manual syntax pass can be run with:

```sh
python - <<'PY'
from pathlib import Path
import yaml
paths = [*Path("config").glob("*.yaml"), *Path("recipes").glob("*.yaml"), *Path(".github/workflows").glob("*.yml")]
for path in paths:
    yaml.safe_load(path.read_text(encoding="utf-8"))
    print("valid", path)
PY
```

This is YAML parsing, not GitHub expression/action-schema validation. `actionlint` is not part of the repository.

## Integration checks not represented by unit tests

A real infrastructure verification still needs:

- A GitHub repository with Actions settings and the required token permissions.
- A successful official Python detection run.
- Docker pulls for all four architecture tags, including ARM QEMU execution.
- At least one actual package build, wheel repair, ELF inspection, install, and import test per supported target.
- Validation of archive commits and a deployed static package index.

The current workspace has no Docker executable and no real build results. A green unit suite does not remove these integration requirements.
