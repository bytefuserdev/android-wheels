# Build system

## Release selection and source handling

`android_wheels.pypi` selects the highest stable PEP 440 version that has a non-yanked sdist and a 64-digit SHA-256 in PyPI JSON. It ignores prereleases and development releases. `download_verified` checks HTTPS, rejects unsafe filenames, downloads to a temporary file, and verifies the advertised digest.

`android_wheels.inspection.inspect_sdist` accepts tar or zip archives, rejects absolute and `..` member paths, notes selected manifest files, and detects C, C++, Rust, Fortran, and Cython files by suffix in build-source paths. Files under documentation, example, and test directories are reported separately as auxiliary native languages and do not block a build. It does not import `setup.py` or run the backend. Its backend parser reads the first simple `build-backend` line in `pyproject.toml`, or labels a source containing `setup.py` as legacy setuptools. It does not parse all dependencies, native library declarations, optional features, or build scripts.

## Request and matrix

Discovery processes only root-level recipes with `review_status: reviewed`. A new release is recorded in `metadata/releases.json` and a missing request is created under `build-requests/`. The request is reviewed through the pull request before its merge to `master` triggers builds.

The matrix combines pending requests, `metadata/python-versions.json`, `config/architectures.yaml`, recipe restrictions, and archived successful attempts. Unsupported combinations have a skip reason in `metadata/last-build-matrix.json`; they are not successes. An empty Python support file yields no scheduled combinations.

## Termux Docker build

The host fetches and verifies the source. The builder resolves the architecture tag from `termux/termux-docker`, pulls using Docker `--platform`, reads the registry digest, and runs the container by digest. The source archive is mounted read-only. Inside Termux it:

1. Updates Termux packages and installs `python`, `python-pip`, `clang`, and recipe system dependencies.
2. Installs `termux-pip`, runs `tpip setup`, and installs `termux-pip[build]` plus recipe build dependencies.
3. Derives `ANDROID_API_LEVEL` from Clang’s `__ANDROID_API__` macro and checks that the installed Python major/minor matches the matrix request.
4. Records the Python, machine, installed Termux packages, Clang, Cargo, and API level.
5. Runs the generic `python -m pip wheel --no-deps --no-build-isolation` command against the verified local sdist.
6. Runs `tpip repair` on `.whl` files found in the output directory.

The Ubuntu runner orchestrates Docker; the source build command runs in Termux Docker.

## Backend selection

The build reads the sdist’s detected backend family and compares its adapter class with the reviewed recipe backend. It also refuses native languages found in the sdist but omitted from the recipe. See [build backends](build-backends.md) for what this means in practice.

## Failures and outputs

The CLI writes a build report on a caught build exception and re-raises the failure. The workflow copies the report, any output wheels, the build log, and environment JSON into a run artifact even when the build command fails. The matrix uses `fail-fast: false`, so one architecture failure does not cancel sibling jobs.

A successful build status means the command produced one or more wheels. It is not archive approval and it is not full package compatibility. The separate validation workflow must pass archive checks and Termux install/import before the publisher archives the wheel.

## Not implemented in the builder

- Applying patches: a non-empty recipe patch list fails.
- Backend-specific CLI options such as a custom Cargo target, Meson cross file, or CMake toolchain.
- Dependency wheel handoff between matrix jobs.
- Build dependency lockfiles or content-addressed caches.
- Source inspection of every native library, optional dependency, or build requirement.
