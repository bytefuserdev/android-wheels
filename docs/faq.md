# FAQ

## Can I install a package from this repository today?

No. The checked-in archive has no wheels and no static index is deployed. See [availability](installation.md).

## Are the four architectures fully supported?

They are configured and the validator has architecture mappings for all four. No actual package wheel has been built and validated in this checkout. Recipes may exclude targets; SciPy excludes `arm` and `i686`.

## Does Android Wheels provide manylinux wheels?

No. It is intended to build Android/Termux wheels in Termux Docker and validate Android tags and ELF architecture. It does not rename Linux wheels.

## Is `config/package-catalog.yaml` a package list I can install?

No. It is a candidate allowlist. The checked-in package metadata shows no archived versions.

## Does `tpip setup` configure Android Wheels?

No. It configures the external Termux-PyPI index. Android Wheels can generate static `simple/` files, but hosting and deployment are not implemented.

## Can recipes apply Android patches?

Not currently. The recipe model has a `patches` list, but the builder fails if that list is non-empty. There are no patch files or manifest in the repository.

## Which build backends work?

The code recognizes setuptools, Maturin, meson-python, scikit-build-core, and a generic fallback for adapter comparison. Every adapter currently plans the same `pip wheel --no-deps --no-build-isolation` command. There is no real-build evidence yet; see [backend status](build-backends.md).

## Does a passing import test mean the package is production ready?

No. The workflow checks a small configured import set and does not exercise every native feature or runtime path. Read [validation limits](wheel-validation.md).

## Are builds reproducible?

Not yet. Source and image digests are recorded, but Termux packages and pip build dependencies are not locked to snapshots. See [reproducibility](reproducible-builds.md).
