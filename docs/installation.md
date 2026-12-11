# Availability and installation

## Current availability

There is currently nothing from this checkout that a Termux user can install as an Android Wheels wheel:

- `packages/` contains only its placeholder file; no wheel releases are archived.
- `metadata/packages.json` lists catalog candidates, each with an empty `versions` array.
- `metadata/python-versions.json` has no detected supported Python entry.
- No `simple/` package index is checked in or deployed.

The four recipe files are build plans awaiting real CI evidence. They are not downloadable package releases.

## When a validated wheel exists

Check `metadata/packages.json`, the package/version archive directory, and its `build-metadata.json`. A wheel should be installed only when its build attempt has status `validated` and the file is available from the configured archive or static host.

For a wheel file you have downloaded and whose dependency set you manage separately, the direct command is:

```sh
python -m pip install --no-deps /path/to/package.whl
```

`--no-deps` avoids silently resolving unrelated packages during this direct artifact check. It does not install the wheel’s runtime dependencies.

## When a static index is deployed

The repository can generate a PEP 503-style index, but it does not publish or host one. Once a maintainer deploys the generated `simple/` directory, configure pip with that deployment’s URL, for example:

```sh
python -m pip install \
  --index-url https://wheels.example.invalid/simple/ \
  --only-binary=:all: \
  package-name==package-version
```

Replace the example URL and package/version with a real deployment and a version listed in its index. This command is not usable against the current checkout. `--only-binary=:all:` prevents pip from falling back to a source build when no compatible wheel exists.

If the index contains only some dependencies, choose a dependency strategy deliberately. The static index currently does not implement dependency mirroring or resolver rules.

## Termux-PyPI is separate

`tpip setup` configures the external Termux-PyPI index. It does not configure an Android Wheels deployment. See the [termux-pip project](https://github.com/termux-pypi/termux-pip) for that service.

For Python/ABI and architecture requirements, see [supported platforms](supported-platforms.md) and [compatibility](compatibility.md).
