# Artifact storage

## Logical archive layout

A successful wheel is stored at:

```text
packages/<archive-name>/<version>/dist/<wheel-file>
packages/<archive-name>/<version>/build-metadata.json
```

A failure-only build attempt can create the version directory and metadata without a `dist/` wheel. `metadata/builds.json` is the global attempt index. The current `packages/` tree has no release directory.

## Git backend

`config/storage.yaml` selects `backend: git` by default. Before a Git archive write, the code checks the wheel size against the configured 100,000,000-byte hard limit and emits a warning above 52,428,800 bytes. The attempt’s `archive_growth_estimate` measures archived wheel bytes before/after; it is not a full repository-size forecast.

The archive writer validates package/version components, checks resolved paths stay under the repository root, rejects metadata symlinks, verifies the wheel digest against the validated record, stages the file, then creates the destination with exclusive `xb` mode. A successful artifact filename is never overwritten by this code. An exact re-run of an already recorded build ID and checksum is idempotent. A different artifact at an occupied filename is refused.

If metadata writing fails after a new wheel file is staged, the writer removes that newly created destination. Failed attempts append to `build-metadata.json` and do not delete successful artifacts.

## GitHub Releases backend

Set `config/storage.yaml:backend` to `github-releases` to select the optional path. The code uses `gh release view/create/upload`, with a tag `wheel-<package>-<version>`, refuses an already present asset filename, verifies the expected wheel SHA-256, and records an HTTPS asset URI in build metadata. The logical package/version metadata remains in the repository; wheel bytes live on the Release.

The `release_backend_enabled` and `external_base_url` keys are present in the sample storage configuration but are not read by the archive implementation. The backend selector is `backend`; external index URLs are passed to the index command separately.

## Recovery and correction

- Matrix generation skips combinations with an archived validated attempt and schedules missing/failed combinations.
- Build revisions and run IDs distinguish attempts in metadata.
- A revision number alone does not permit replacing a wheel. If a corrected wheel has the same filename as an existing artifact, the archive refuses it. The current implementation has no special corrected-artifact alias/version strategy.
- GitHub Release upload and repository metadata recording are separate operations. If upload succeeds and metadata recording later fails, an unindexed Release asset may need manual reconciliation; the code does not delete the external asset.

Git LFS is not enabled. Repository branch protection and GitHub’s normal file/repository limits remain relevant. See [publishing](publishing.md).
