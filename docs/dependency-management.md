# Dependency management

## Dependency fields

Recipes currently expose:

- `build_dependencies`: pip requirements installed in the Termux build container before building.
- `runtime_dependencies`: included in the recipe dependency graph; not installed separately by the build command.
- `system_dependencies`: Termux package names installed with `pkg install` for the build.
- `validation_system_dependencies`: Termux packages installed before validation imports.
- `compilers`: descriptive recipe metadata; the builder does not derive package installation from this list.

The Termux package dependency names are validated against a conservative character set. Python requirements are shell-quoted before being passed to pip.

## What the resolver does

`android_wheels.dependencies.build_dependency_graph` parses requirement names from recipe build/runtime dependency strings, links them to other recipes present in the provided mapping, and returns a topological order. `topological_order` detects cycles. The `scripts/resolve_dependencies.py` helper loads current root recipes and prints this graph/order. `check-config` also prints a topological order.

For the checked-in recipes, SciPy references NumPy as a runtime dependency, so NumPy precedes SciPy in the resolver output. SciPy’s build container also installs Termux’s `python-numpy` package from its `system_dependencies` declaration.

The graph is planning metadata only. The GitHub build matrix does not consume its order, serialize dependent packages, fetch a previously built wheel, or install an archive wheel into another build. The `archive_packages` argument can exclude package names if a caller supplies them, but current CLI/workflow callers do not perform compatibility checks by Python ABI and architecture.

## What is not implemented

- Resolving whether a dependency can be satisfied by a validated Android wheel for the exact Python/architecture combination.
- Distinguishing optional dependencies from required runtime/build dependencies in the graph.
- Building dependencies before dependents in CI and passing the dependent artifact into the next build.
- Dependency caching. It is disabled because build dependencies are not locked to an immutable environment.
- Proof that a dependency installed from pip or Termux-PyPI is Android-compatible beyond what Termux’s package manager/pip accept.

The container runs `tpip setup` before installing recipe build dependencies. This configures pip for the external Termux-PyPI index. Android Wheels does not itself audit every dependency wheel selected from that index. See [reproducibility](reproducible-builds.md).
