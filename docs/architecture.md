# Architecture and data flow

Android Wheels is a Python host-side CLI plus GitHub Actions orchestration. Actual package compilation is delegated to architecture-specific Termux Docker containers.

## Pipeline

```mermaid
flowchart TD
    A[Reviewed recipe] --> B[PyPI JSON discovery]
    B --> C[Select stable non-yanked sdist]
    C --> D[Download and verify SHA-256]
    D --> E[Read archive metadata without executing it]
    E --> F[Release metadata and awaiting_review request]
    F --> G[Merge reviewed request or dispatch build]
    H[Termux Python detection metadata] --> I[Build matrix]
    F --> I
    I --> J[Architecture-specific Termux Docker]
    J --> K[Generic pip wheel build]
    K --> L[tpip repair]
    L --> M[Wheel metadata and ELF checks]
    M --> N[Install and import in Termux Docker]
    N --> O[Append wheel/attempt metadata]
    O --> P[Global indexes and simple/ pages]
```

The checked-in metadata starts empty for Python support, releases, builds, and archive versions. Therefore the diagram describes a wired path, not a completed production service.

## Component map

| Component | Responsibility | Important limit |
| --- | --- | --- |
| `android_wheels/cli.py` | CLI commands and workflow entry points | Commands require repository-relative config and metadata. |
| `pypi.py`, `releases.py` | Stable sdist selection, download checksum, discovery history | Only recipes in `recipes/` with `review_status: reviewed` are discovered. |
| `inspection.py` | Safe member-path checks, root-manifest selection, and build-source language detection; test/docs/example languages are reported separately | It does not execute source, but it does not infer all native libraries or compiler requirements. |
| `python_support.py` | Parse Termux Python source version and compare current package indexes | Currently recognizes one `python` package and derives CPython minor/ABI from its version string. |
| `architectures.py`, `matrix.py` | Validate four targets and enumerate combinations/skips | Matrix data comes only from recorded Python support and pending requests. |
| `dependencies.py` | Build a recipe dependency graph and topological order | The GitHub matrix does not consume that order or pass wheels between jobs. |
| `build.py`, `build_systems/adapters.py` | Download source, select architecture image, build, repair | Backend adapters currently all produce the same generic pip command. |
| `validation/wheels.py`, `validation/termux.py` | Static wheel/ELF checks and Termux install/import | Bionic and API analysis is heuristic; imports are recipe-defined. |
| `storage/archive.py` | Append wheel or failure attempts | Does not overwrite conflicting wheel paths; external Release asset and metadata writes are separate operations. |
| `metadata_indexes.py`, `index.py` | Refresh JSON summaries and PEP 503-style pages | No hosting/deployment workflow exists. |
| `.github/workflows/` | Discovery, detection, build, validation, publishing | Runs have not been verified in an actual GitHub repository. |

## Metadata handoffs

- `metadata/releases.json` stores discovered version/source facts and build status history.
- `build-requests/<package>/<version>.json` is the human review handoff. New requests begin as `awaiting_review`.
- `metadata/python-versions.json` is the input to matrix generation. Detection keeps an `ever_detected` history.
- `metadata/last-build-matrix.json` records each scheduled and skipped combination. The build workflow uploads it as an artifact so skipped combinations survive the run.
- Build artifacts contain reports, logs, environment information, and wheels. Validation emits wheel records or failure records.
- `packages/<package>/<version>/build-metadata.json` stores successful and failed attempts. Global metadata and static index pages are regenerated from this archive.

## CLI entry points

The console script is `android-wheels` (`pyproject.toml`). The module form is `python -m android_wheels.cli`. Commands include `detect-python`, `discover`, `matrix`, `inspect-sdist`, `build`, `validate`, `archive`, `generate-index`, and `check-config`.
