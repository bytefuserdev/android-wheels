# Publishing

Publishing is the final `workflow_run` handoff, not part of a successful compile.

## Automatic path

1. The build workflow uploads per-matrix reports, wheels, logs, environment JSON, and a matrix report.
2. The validator workflow downloads the build artifacts. It emits sidecar JSON only for wheels that pass static checks and Termux install/import; failures become `failure-records/*.json`.
3. The validator uploads `validated-wheels-<validator-run-id>`.
4. `publish-wheels.yml` runs only after successful completion of the validation workflow, when the validation run event was `workflow_run`, its head repository is this repository, and its branch is `master`.
5. The publisher downloads the validated artifact, appends validated wheels or failed attempts, refreshes metadata and static index pages, updates request/release status, then commits `packages`, `metadata`, `simple`, and `build-requests` with the GitHub Actions identity.

Partial validation runs can publish valid architectures and failure attempts together. The build request becomes `completed` only when all currently eligible and already archived supported combinations are validated; otherwise it is `partial`.

Manually dispatching the validator directly does not publish. Manually dispatching a build from `master` runs validation through `workflow_run`, so it can publish if it passes the other conditions.

## Token and repository settings

The default Git archive uses the built-in `GITHUB_TOKEN` with `contents: write`; cross-run artifact downloads use `actions: read`. No custom secret is required. The optional Releases backend uses `GH_TOKEN` from the same token and needs permission to create/upload releases.

Repository Actions settings must allow the required write operations. Protect `master`; restrict who can merge reviewed build requests and changes to workflows/storage. The publisher checks for staged changes before committing. It uses fixed branch `master`.

## Limits

The workflow does not publish to PyPI and does not deploy the generated `simple/` directory to a hosting provider. It commits the static index pages to this repository. There is no automated recovery for a failed Git push or an external Release upload that succeeded before metadata recording failed. See [artifact storage](artifact-storage.md) and [GitHub Actions](github-actions.md).
