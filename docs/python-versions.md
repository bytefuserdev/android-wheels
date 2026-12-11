# Termux Python version discovery

## Sources

`config/settings.yaml` points to:

- `packages/python/build.sh` in the official [`termux/termux-packages`](https://github.com/termux/termux-packages/blob/master/packages/python/build.sh) repository.
- The official Termux stable package indexes under `packages.termux.dev`, one `Packages` file per configured architecture.

The detector extracts `TERMUX_PKG_VERSION`, downloads every configured index, finds package `python`, strips the Debian package revision after `-`, and compares the remaining version to the source definition. If no architecture matches, it fails. If any index fetch fails, it fails rather than treating that architecture as unavailable.

## Current mapping behavior and limitations

The current code derives `cpython_version` as the first two numeric components of the Termux package source version and forms an ABI such as `cpXY`. It does not read ABI metadata from the installed interpreter during discovery, discover several differently named Python packages, or enumerate historical repository suites. The builder later checks the container interpreter’s major/minor against the request.

This is suitable only while the official Termux `python` package version tracks its CPython source version. If that relationship or package layout changes, update the detector based on Termux’s actual metadata before relying on the generated matrix.

## Metadata lifecycle

`metadata/python-versions.json` contains:

- `supported`: the current detected entry used by matrix generation.
- `ever_detected`: historical version/ABI entries that are not removed by detection.
- `detected_at`, source URLs, newly supported ABI values, and discontinued ABI values.

The current checked-in `supported` list is empty. The scheduled `Detect Termux Python support` workflow runs daily at 04:41 UTC; a manual run can also detect and commit a change. It does not delete old package archives when Python support changes.

A manual override takes a Python version plus one or more explicit architectures. It is intended for testing or emergency use, writes a manual source marker, and replaces `supported` in the JSON. It remains in effect until the next official detection run. Do not interpret it as repository-confirmed support.

## Matrix effect

`android_wheels.matrix.load_python_support` reads only `supported`. For every pending package/version it combines each detected Python entry with the four configured architectures and recipe restrictions. Unsupported architecture and recipe combinations get explicit `skipped` records. Without detection metadata, the result contains no Python combinations.

Inspect the metadata file before dispatching a build. See [GitHub Actions](github-actions.md) for manual input requirements.
