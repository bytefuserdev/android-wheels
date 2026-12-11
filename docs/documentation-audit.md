# Documentation audit

Audit date: 2026-12-11. This report describes the current checkout and the checks performed while documenting it.

## Files created

- `CHANGELOG.md`
- `docs/index.md`
- `docs/getting-started.md`
- `docs/installation.md`
- `docs/user-guide.md`
- `docs/package-index.md`
- `docs/supported-platforms.md`
- `docs/compatibility.md`
- `docs/troubleshooting.md`
- `docs/faq.md`
- `docs/architecture.md`
- `docs/build-system.md`
- `docs/github-actions.md`
- `docs/termux-docker.md`
- `docs/python-versions.md`
- `docs/package-recipes.md`
- `docs/package-patching.md`
- `docs/build-backends.md`
- `docs/dependency-management.md`
- `docs/wheel-validation.md`
- `docs/artifact-storage.md`
- `docs/publishing.md`
- `docs/testing.md`
- `docs/security.md`
- `docs/reproducible-builds.md`
- `docs/development.md`
- This audit report.

## Files updated

- `README.md`: landing page, actual checkout status, audience navigation, configured targets, and development commands.
- `CONTRIBUTING.md`: environment, package contribution checklist, review and patch limitations.
- `SECURITY.md`: actual trust boundaries and token requirements.
- Workflow investigation follow-up: corrected backend detection, sdist manifest selection, Android API detection, branch filters, and the relevant troubleshooting/build documentation.

## Features documented from implementation

PyPI source selection and SHA-256 verification; non-executing sdist inspection; Termux Python metadata parsing; architecture and matrix generation; generic pip wheel build in a digest-pinned Termux Docker image; `tpip repair`; wheel/tag/ELF checks and Termux import tests; Git and optional GitHub Releases storage; metadata summaries; static index generation; and the five checked-in GitHub workflows.

## Missing or unverified features called out

- No archived wheel, detected Python version, or deployed simple index is present.
- Docker is unavailable in the local workspace. GitHub Actions run [48763010234](https://github.com/bytefuserdev/android-wheels/actions/runs/48763010234) did execute the Termux Docker jobs, but every package build failed before producing a wheel; successful repair, installation, and import behavior remain unverified.
- Recipe patch application is not implemented; non-empty patch lists fail.
- Build backend classes use one generic pip wheel command and have no specialized target/cross-file logic.
- Dependency ordering is not connected to matrix job execution, and dependency compatibility handoff/caching is absent.
- Source inspection does not detect all native dependencies or compiler requirements.
- Wheel ELF checks are heuristic and do not provide a full Bionic symbol/API audit.
- Build dependencies and Termux package repositories are not snapshot locked; byte-for-byte reproducibility is not promised.
- The static package index is generated but not deployed.
- No `CODE_OF_CONDUCT.md` has been added because the repository has not adopted one.

## Uncertainties and environment limits

- A real GitHub Actions run is now available, but it failed in all four build jobs. Validator and publisher handoffs, archive commits, and successful wheel validation have not been exercised end to end.
- The workflow files were parsed as YAML; GitHub expression/action-schema validation depends on an Actions run or `actionlint` and is not claimed here.
- The checked-in Python support metadata is empty. The detector was not run against live Termux repositories, so this audit confirms no live Python version.
- The repository is a Git checkout. The workflow-fix changes are uncommitted and have not been pushed.

## Verification performed for this documentation update

- Parsed all 13 YAML files under `config/`, `recipes/`, and `.github/workflows/` with PyYAML, plus the four YAML examples in the recipe guide.
- Checked local Markdown file links and heading fragments across 30 Markdown files; all resolved.
- Ran `python -m pytest -q`: **33 passed**.
- Ran `python -m compileall -q android_wheels scripts tests`: completed successfully.
- Ran `python -m android_wheels.cli check-config`: loaded four recipes and printed the order `numpy`, `pydantic-core`, `pyyaml`, `scipy`.
- Ran `--help` successfully for all nine documented `android_wheels.cli` subcommands.
- Confirmed Docker and `actionlint` are unavailable in this workspace during the initial documentation audit. The later workflow investigation is recorded below.

## Follow-up checks for the reported workflow run

- Confirmed the repository default branch is `master` and the linked run used `master` at `334420ae02d35be67ff14033628908a63d9dcc58`.
- Inspected the four failed job reports: PyYAML’s PEP 517 wrapper was misclassified, NumPy’s nested vendored `pyproject.toml` overrode its root manifest in inspection, and SciPy plus pydantic-core stopped because Termux Clang exposed the Android API macro as an alias.
- Updated those code paths and aligned the build and publishing branch filters with `master`.
- Confirmed the local Clang API-detection command returns API 24 for target `aarch64-unknown-linux-android24`; `git diff --check` passed. Push-triggered run [48768591130](https://github.com/bytefuserdev/android-wheels/actions/runs/48768591130) passed matrix preparation; completed job reports showed a missing-Cargo metadata probe, NumPy documentation/test source false positives, and package mirror failures on some architectures.
- Inspected the verified NumPy 2.5.5 sdist (SHA-256 `5cddc243c75114ba845f01b1f87aca1572dbf7b6c2d88636ed3e1d2bccd7f1bf`): the build-source languages are C, C++, and Cython; Fortran/Rust are in auxiliary documentation/test paths. The inspector now reports auxiliary languages separately and build metadata records Cargo only when available. The test suite was not rerun, and these newest changes were not included in the push-triggered run.

See [compatibility](compatibility.md) for current availability and [testing](testing.md) for test scope.
