# Android Wheels

Android Wheels is an early-stage project for discovering, building, validating, and archiving Python wheels for Termux on Android. It is designed for native packages that need C, C++, Rust, Fortran, Cython, or other compiled components. It does not rename ordinary Linux wheels to make them appear Android-compatible.

> **Current status:** this checkout contains host-side automation, four starter recipes, and GitHub Actions workflows, but it contains no archived wheels, no detected Termux Python versions, and no deployed package index. The recipes and Docker workflow have not yet been verified by a real build in this workspace. See [project status](docs/compatibility.md) before attempting installation.

## What is implemented

- PyPI stable source-release discovery with SHA-256 verification and non-executing archive inspection.
- Termux Python discovery from the current `termux-packages` Python build definition and the configured binary package indexes.
- Central architecture mapping for `aarch64`, `arm`, `x86_64`, and `i686`.
- A matrix generator that records scheduled and skipped combinations.
- Termux Docker build orchestration, Termux-specific `tpip repair`, and build-environment reports.
- Static wheel checks plus installation and import checks in Termux Docker.
- Append-only Git or optional GitHub Releases artifact storage, build metadata, and a PEP 503-style static index generator.

These are implemented code paths, not evidence that a particular package recipe works. See [the compatibility notes](docs/compatibility.md) and [the implementation audit](docs/documentation-audit.md).

## Package and platform status

`config/package-catalog.yaml` is a candidate list, not a list of installable wheels. Detailed recipes currently exist for PyYAML, pydantic-core, NumPy, and SciPy. In the checked-in metadata, every candidate has an empty `versions` list, `metadata/python-versions.json` has an empty `supported` list, and `packages/` contains no wheel releases.

The four configured targets are:

| Termux architecture | Android ABI | Wheel architecture suffix |
| --- | --- | --- |
| `aarch64` | `arm64-v8a` | `arm64_v8a` |
| `arm` | `armeabi-v7a` | `armeabi_v7a` |
| `x86_64` | `x86_64` | `x86_64` |
| `i686` | `x86` | `x86` |

Python versions are discovered at runtime. No Python version is currently recorded as supported in this checkout. Configured architectures and recipes must not be read as proof of successful builds on those targets.

## How the pipeline is intended to work

```mermaid
flowchart LR
    A[PyPI stable release] --> B[Verified source and inspection]
    B --> C[Reviewed build request]
    C --> D[Detected Python and architecture matrix]
    D --> E[Termux Docker build]
    E --> F[tpip repair]
    F --> G[Wheel and Termux import validation]
    G --> H[Append-only archive]
    H --> I[Static package index files]
```

The repository implements these stages, but no completed Android wheel is present yet. Build and validation code runs in Termux Docker; the Ubuntu GitHub runner orchestrates Docker and performs archive-level checks.

## Start here

- Termux users: [availability and installation](docs/installation.md), [user guide](docs/user-guide.md), [supported platforms](docs/supported-platforms.md), and [troubleshooting](docs/troubleshooting.md).
- Contributors: [development setup](docs/getting-started.md), [recipes](docs/package-recipes.md), and [build backends](docs/build-backends.md).
- Infrastructure maintainers: [architecture](docs/architecture.md), [GitHub Actions](docs/github-actions.md), [artifact storage](docs/artifact-storage.md), and [publishing](docs/publishing.md).
- Full documentation index: [docs/index.md](docs/index.md).

## Development checks

The host automation requires Python 3.12 or newer:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest
python -m compileall -q android_wheels scripts tests
python -m android_wheels.cli check-config
```

The actual build command requires Docker and a detected Python entry in `metadata/python-versions.json`. Follow [getting started](docs/getting-started.md) and [Termux Docker](docs/termux-docker.md) before trying a build.

## License and contributions

The repository is licensed under the [MIT License](LICENSE). Contributions are welcome under the review and archive rules in [CONTRIBUTING.md](CONTRIBUTING.md). New package recipes are not enabled for automated release discovery unless they are marked reviewed and merged.
