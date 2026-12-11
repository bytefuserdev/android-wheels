# GitHub Actions

The checked-in workflows use `master` as the automation and publishing branch. [Run 48763010234](https://github.com/bytefuserdev/android-wheels/actions/runs/48763010234) completed matrix preparation but all four package builds failed. The later push-triggered [run 48768591130](https://github.com/bytefuserdev/android-wheels/actions/runs/48768591130) also prepared its matrix and exposed additional build-report/source-inspection issues. Neither run verified a wheel or publishing handoff.

## Workflow summary

| File and displayed name | Triggers and inputs | Permissions | Main work and handoff |
| --- | --- | --- | --- |
| [`discover-releases.yml`](../.github/workflows/discover-releases.yml), “Discover Python releases” | Daily at `04:23 UTC`; manual dispatch, no inputs | `contents: write`, `pull-requests: write` | Runs discovery and opens/updates branch `bot/discovered-releases` with build requests. |
| [`detect-termux-python.yml`](../.github/workflows/detect-termux-python.yml), “Detect Termux Python support” | Daily at `04:41 UTC`; manual inputs `manual_override`, `override_architectures` | `contents: write` | Updates `metadata/python-versions.json` and pushes a commit if changed. |
| [`build-wheels.yml`](../.github/workflows/build-wheels.yml), “Build Termux wheels” | Push to `master` touching `build-requests/**` or `recipes/**`; manual package, version, architecture, Python version, revision inputs | `contents: read` | Prepares matrix, runs per-combination Docker builds, uploads matrix/build artifacts. |
| [`validate-wheels.yml`](../.github/workflows/validate-wheels.yml), “Validate built wheels” | Completion of build workflow for success/failure; manual `run_id` | `actions: read`, `contents: read` | Downloads build artifacts, configures QEMU, validates and tests wheels, uploads validated wheel/failure records. |
| [`publish-wheels.yml`](../.github/workflows/publish-wheels.yml), “Publish validated wheel archive” | Completion of validation workflow | `actions: read`, `contents: write` | Publishes only after successful validator run, same repository, `master` branch, and a validator run initiated by `workflow_run`. |

The Python detection workflow does not subscribe to upstream Termux GitHub changes. The schedule and manual dispatch are its update mechanisms.

## Build matrix and artifacts

The `prepare` job runs `android_wheels.cli matrix`, writes `metadata/last-build-matrix.json`, and emits a JSON matrix containing scheduled entries. If no jobs are scheduled, build jobs are skipped but the matrix artifact is still available for validation/publishing metadata.

Each build matrix job is independent and sets `fail-fast: false`. ARM jobs configure QEMU with `docker run --rm --privileged aptman/qus -s -- -p aarch64 arm`; each job then runs the build in its architecture-specific Termux Docker image. Build artifacts are named `wheels-*` and retained for 14 days.

The validator downloads all `wheels-*` artifacts from the completed build run. It emits a `validated-wheels-<validator-run-id>` artifact with validated wheels and JSON sidecars, failure records, summary, and optional matrix report. The publisher downloads that artifact using the validator run ID.

The validator returns success when it processed at least one build report or matrix report, even if individual wheels failed. This lets publication preserve passing wheels and append failure attempts from partial runs. The summary file contains the failures.

## Job outputs and failure behavior by workflow

| Workflow | Jobs and dependencies | Outputs and repository changes | Failure behavior |
| --- | --- | --- | --- |
| `discover-releases.yml` | One `discover` job. | No Actions output; discovery updates release metadata and request files in the checkout, then the pull-request action publishes those changes on `bot/discovered-releases`. | A PyPI, download, checksum, inspection, or pull-request step error fails the job. No PR is created if discovery produces no changes. |
| `detect-termux-python.yml` | One `detect` job. | No Actions output; updates `metadata/python-versions.json` and pushes a commit only when it changed. | Source/index fetch or parsing errors fail detection. A failed commit or push fails the job. |
| `build-wheels.yml` | `prepare`; then zero or more `build` matrix jobs that need `prepare`. | `prepare` exposes `matrix` and `has_jobs`; it uploads `wheels-matrix-<run>-<attempt>`. Each build job attempts to upload any report, wheel files, log, and environment JSON it collected as `wheels-*`, even when the build command fails. | `fail-fast: false` lets sibling matrix jobs continue. A failed build cell still makes the build workflow fail; its artifact upload runs with `always()`. With no scheduled entries, the matrix build job is skipped and the matrix report is still uploaded. |
| `validate-wheels.yml` | One `validate` job. | Uploads `validated-wheels-<validator-run-id>` with passing wheel files/sidecars, failure records, summary, and matrix report when available. | Per-wheel failures are written to the summary and do not alone fail the script. The script exits nonzero if it finds neither build reports nor a matrix report, or if an uncaught Docker/step error occurs. The artifact upload requires a non-empty output directory. |
| `publish-wheels.yml` | One conditional `publish` job; it does not run unless all event/repository/branch checks in the workflow expression pass. | Appends archive metadata and wheel bytes, refreshes `metadata/` and `simple/`, updates requests/releases, then pushes a commit if there are staged changes. | Download, validation-record, archive, metadata, or push errors fail the job. A skipped job is expected for manual validation runs and runs outside the publisher’s exact conditions. |

The build, validation, and publishing handoffs use artifacts rather than job outputs for wheel bytes. Discovery uses a pull request as its human-review handoff. Python detection commits its JSON directly.

## Manual dispatch

In GitHub, open **Actions**, select the workflow, choose **Run workflow**, and select the branch. For example, select `pyyaml`, enter the exact version from its reviewed build request, choose `aarch64`, and leave `python_version` blank to use all detected versions. Keep `build_revision=1` for the first attempt; use a later positive revision only when recording another attempt. This describes input selection and does not imply that a particular release is currently requested or verified.

Build inputs are:

- `package`: archive/recipe name; blank selects pending requests.
- `version`: release version; a manually selected package/version can be built historically if it has a reviewed recipe and satisfies its constraint.
- `architecture`: blank or one of `aarch64`, `arm`, `x86_64`, `i686`.
- `python_version`: must be in current detected metadata.
- `build_revision`: positive integer, default `1`.

The workflow selects only versions recorded in Python detection metadata. A build manually dispatched from `master` is still followed by the normal validation workflow and can publish if all publisher conditions hold. Manually dispatching the validator directly is for validation only; the publisher rejects a validation run whose event was not `workflow_run`.

## Repository settings and secrets

- Allow GitHub Actions to write contents and create pull requests in repository Actions settings.
- Protect `master` and require review for recipes, workflows, and storage/publishing changes.
- The default Git backend needs no custom secret; the workflows use the built-in `GITHUB_TOKEN` with declared permissions.
- The optional GitHub Releases backend uses `GH_TOKEN`/`GITHUB_TOKEN` through `gh` and needs release write access.
- Do not expose publishing tokens to pull-request build code. Build and validation workflows declare read-only contents access.

The publisher’s branch filter is literally `master`; a repository using another default branch must update the workflow before expecting archive commits.

The release-discovery workflow can be run manually without inputs. The Python-detection workflow accepts `manual_override` and the comma-separated `override_architectures`; use those only for recovery/testing as described in [Python version discovery](python-versions.md). The validator can be manually run with the required build `run_id`, but its publisher handoff intentionally accepts only validator runs triggered by `workflow_run`.

## Concurrency

Discovery, Python detection, build, validation, and publish workflows declare concurrency groups with `cancel-in-progress: false`. The publisher group prevents simultaneous archive commits, but this does not preserve an unlimited queue: because the workflows do not set `queue: max`, GitHub’s default keeps at most one pending run in each group and replaces an existing pending run when a newer run queues. See [GitHub’s concurrency queue behavior](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency#using-concurrency-in-different-scenarios). This is especially relevant to publishing: if several validations finish while one publisher is active, an older pending publisher can be superseded. Monitor the Actions run list and artifact records; this repository does not provide an automated recovery workflow for a superseded publisher.
