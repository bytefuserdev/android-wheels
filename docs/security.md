# Security and supply-chain model

## Source intake

PyPI JSON selects stable, non-yanked sdists with SHA-256 metadata. Downloads require HTTPS and are written only after hash verification. The archive inspector rejects absolute and parent-traversal members and reads small build manifests without importing or executing package source.

The inspector is not a full static analyzer. It can miss dynamically generated build requirements, native libraries, scripts, and platform assumptions. A human-reviewed recipe remains necessary.

## Build isolation

Build backends execute only in the Termux Docker container after a reviewed request/recipe reaches the build workflow or a maintainer dispatches it. The verified archive is mounted read-only; the per-build work/output directory is mounted for artifacts. The build container does not receive the workflow token through an explicit Docker environment pass. The build workflow uses checkout with `persist-credentials: false` and declares contents read permission.

The build still has network access for Termux packages and pip requirements. Build dependencies are not locked, and the image’s architecture tag is resolved at each run before the resulting digest is used. The separate ARM QEMU registration step is privileged and executes the documented `aptman/qus` image.

## Validation and publishing

Build output is not trusted as validated. The validator parses wheel metadata and ELF data, checks tags and architecture, then installs/imports inside Termux Docker. The publisher only receives a successful validation workflow artifact from the same repository’s `master` branch and rechecks the wheel checksum before archiving.

The Git archive uses exclusive creation and rejects path escapes and conflicting artifacts. These controls do not prevent a maintainer or a separately privileged process from editing the Git repository manually; use protected branches and review.

## Credentials

The default Git backend requires no custom secret. Workflows use the built-in `GITHUB_TOKEN` with explicit permissions. The optional GitHub Releases backend uses `GH_TOKEN` for `gh release` operations. Never add a long-lived publishing token to recipe/build jobs or expose publishing credentials to pull-request code.

See the repository-level [security policy](../SECURITY.md) and [GitHub Actions guide](github-actions.md).
