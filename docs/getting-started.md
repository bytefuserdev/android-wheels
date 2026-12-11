# Getting started

This guide is for contributors and maintainers. It does not install a wheel on Android; the current archive has no built wheels.

## Host requirements

- Python 3.12 or newer.
- `pip` and a virtual-environment module.
- Docker is required only for real build and Termux install/import jobs.

The automation package depends on `packaging` and PyYAML. The optional `test` extra installs pytest.

## Install the development package

Run from the repository root:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
```

Run the checks currently available in the repository:

```sh
python -m pytest
python -m compileall -q android_wheels scripts tests
python -m android_wheels.cli check-config
```

`check-config` loads architecture and recipe YAML, validates the recipe set, detects dependency cycles, and prints a topological order. The order is informational; the GitHub matrix does not use it to schedule dependent build stages.

## Discover current Termux Python support

The official detection command fetches the configured upstream Python package definition and the configured binary repository indexes. It fails when an index fetch fails or when the source version does not match any current package entry:

```sh
python -m android_wheels.cli detect-python
```

This writes `metadata/python-versions.json`. Its checked-in `supported` list is currently empty. Do not run the matrix until detection metadata contains the intended targets.

A manual override is available for controlled testing, and requires explicit architectures:

```sh
python -m android_wheels.cli detect-python \
  --manual-override MAJOR.MINOR \
  --override-architecture aarch64
```

Replace `MAJOR.MINOR` with the explicit CPython major.minor value you are testing; the placeholder is not a valid version by itself. This manual value is not a configured or verified project target. A manual override replaces the current `supported` list in that metadata file; the prior entries remain in `ever_detected`. Read [Python version discovery](python-versions.md) before using it.

## Discover releases

```sh
python -m android_wheels.cli discover
```

This contacts PyPI for each reviewed recipe, records newly found release metadata, downloads and inspects new sdists, and creates missing `build-requests/<package>/<version>.json` request files with status `awaiting_review`. The workflow opens a pull request for review. Merging the request to `master` triggers the build workflow.

## Try a real build

A real build requires Docker with the required architecture support, current Python detection metadata, and a reviewed recipe/request. The canonical maintainer interface is the `Build Termux wheels` GitHub Actions workflow. Its input names are documented in [GitHub Actions](github-actions.md).

The local CLI has a `build` command, but it directly contacts PyPI, expects a package recipe, needs a matching architecture and ABI, and executes Docker. Its full arguments are shown by:

```sh
python -m android_wheels.cli build --help
```

Do not use a host-native `pip wheel` command to produce an Android wheel.
