# Termux Docker builds

Termux Docker provides the target Termux userland and Bionic-compatible package/toolchain environment. Android wheels must be built against that environment; building an ordinary Linux wheel on the Ubuntu runner is not a substitute.

The implementation follows the [Termux Docker project’s documented architecture tags and usage](https://github.com/termux/termux-docker#how-to-use). The configured image base is `termux/termux-docker`; the builder replaces the configured tag with the architecture-specific Termux tag (`aarch64`, `arm`, `x86_64`, or `i686`). It pulls with Docker `--platform`, inspects `RepoDigests`, requires a registry digest, and runs that digest.

## Host, target, and QEMU

GitHub jobs run on `ubuntu-latest`, but package compilation occurs inside the target Termux container. ARM targets use QEMU/binfmt setup through the Termux Docker project’s documented `aptman/qus` command. The workflow does not run that setup for `x86_64` or `i686`.

`--platform` selects an image platform. QEMU emulates target instructions where necessary; it is not a cross compiler and does not turn a glibc build into a Bionic build. Each build installs Termux packages and invokes the Termux Python interpreter inside its target image.

The ARM architecture configuration includes `seccomp:unconfined`, matching the project’s Docker workaround. The build container itself is not started with `--privileged`; the separate QEMU registration step is.

## Build container mounts and commands

The work directory is mounted at `/work`. The verified source archive is mounted read-only at `/work/source/<filename>`, while `out/` is writable. The builder runs `pkg update`, installs Termux Python, pip, Clang and recipe system dependencies, installs `termux-pip`, runs `tpip setup`, installs the `build` extra and recipe Python build dependencies, checks Python, builds, and repairs output wheels with `tpip repair`.

The Android API level is not hardcoded in the recipe. The build extracts `__ANDROID_API__` from the target Clang preprocessor output, exports it as `ANDROID_API_LEVEL`, and records it. The validator compares the repaired wheel API tag with that recorded value.

## What a successful container run does not prove

Compilation inside a matching container is necessary but not sufficient. A wheel must also pass archive/tag/ELF checks and installation/import checks in a Termux container. Even those checks do not exercise all real-device Android versions or package features. No real container build has been performed in this workspace because Docker is unavailable.

## Upstream references

- [Termux Docker](https://github.com/termux/termux-docker)
- [Termux-PyPI recipe format](https://github.com/termux-pypi/recipes)
- [termux-pip](https://github.com/termux-pypi/termux-pip)
