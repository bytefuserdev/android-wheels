# Security policy

Report security issues privately to the repository maintainers using GitHub’s private vulnerability reporting feature, if it is enabled for this repository. Do not publish details of an unpatched supply-chain or workflow issue in a public issue.

## Current trust boundaries

- PyPI JSON metadata is used to select source distributions. The selected archive is downloaded over HTTPS and its SHA-256 is checked against the PyPI metadata.
- Source inspection reads archive member names and selected build files. It does not import or execute upstream source.
- Package build backends execute later, inside an architecture-specific Termux Docker container, after a reviewed request is merged or a maintainer dispatches a build. The sdist is mounted read-only; the build work and output directory are mounted for that job.
- The build workflow checks out without persisting checkout credentials and declares `contents: read`. Publishing runs in a separate workflow after validation and is restricted to runs from this repository’s `master` branch.
- The default Git archive uses exclusive file creation and checksum checks. It rejects path traversal and refuses conflicting wheel filenames. The optional GitHub Releases backend also refuses an existing asset name.

Container isolation is a defense-in-depth boundary, not a guarantee that arbitrary build code is harmless. Build jobs need network access to install tool dependencies. Do not merge unreviewed recipes or workflow changes.

## Maintainer controls

- Protect `master` and require review for recipes, build workflows, validation, storage, and publishing changes.
- Enable GitHub Actions permissions for contents writes and pull-request creation as needed. Keep each workflow’s declared token permissions scoped.
- Do not expose publishing permissions or repository secrets to pull-request build code.
- Review source digests, recipe dependencies, logs, Android tags, ELF dependencies, and Termux import results before treating a package as supported.
- No custom secret is required by the default Git backend. The optional GitHub Releases path uses the workflow’s built-in `GITHUB_TOKEN` through `gh`.

See [security details](docs/security.md) and [workflow permissions](docs/github-actions.md).
