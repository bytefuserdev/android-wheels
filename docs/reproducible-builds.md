# Reproducibility status

Android Wheels records useful provenance, but the current implementation does not promise byte-for-byte reproducible wheels.

## What is recorded or checked

- Source archive filename, URL, and SHA-256 from PyPI.
- Architecture-specific Termux Docker tag, resolved registry digest, and Docker platform.
- Termux package listing, Python version, machine/system strings, Clang version line, Cargo version output when Cargo is installed (otherwise null), and derived Android API level when the build reaches environment capture.
- Build timestamp, revision, run IDs, Python ABI, architecture, logs reference, wheel filename, checksum, and validation results.

The source archive is mounted read-only during the build and its SHA-256 is checked again after the Docker process completes.

## Why output may differ

- Termux `pkg update` and package installation use the live repository; no repository snapshot is pinned.
- Recipe pip requirements include ranges or minimum versions, not a complete hash-locked environment.
- `termux-pip[build]` and transitive backend dependencies are not pinned by a lockfile.
- Dependency caching is disabled.
- QEMU registration uses the floating `aptman/qus` image reference.
- The Termux Docker tag is mutable, although the pulled build image is run by its resolved registry digest.
- The build record does not store a source commit for PyPI archives (`source_commit` is currently null) or a complete toolchain lock.

The build timestamp, host orchestration, and repository package state can therefore affect results. Rebuilds should be treated as new attempts and should not replace earlier artifacts.

## Practical review

Compare source and image digests, package list, Python/Clang/Cargo versions, environment values, logs, wheel tags, and wheel checksum for every attempt. Do not use a build revision as a claim of reproducibility; it is an attempt identifier and correction marker.
