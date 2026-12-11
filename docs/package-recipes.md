# Package recipes

Recipes are YAML files directly under `recipes/`, one file per archive name. The loader in `android_wheels.recipes` accepts a `pypi_name`, `archive_name`, and a `build` mapping. Current recipes are `pyyaml.yaml`, `pydantic-core.yaml`, `numpy.yaml`, and `scipy.yaml`.

## Fields read by the recipe loader

| Field | Location | Effect in current code |
| --- | --- | --- |
| `pypi_name` | Top level | PyPI project queried and recorded. Must be a safe package-name string. |
| `archive_name` | Top level | Lowercased archive and request name; defaults to the recipe name. |
| `source_dir_name` | Top level | Stored on the recipe model and available to the TPIP mapping helper. The generic builder does not check the sdist root against it. |
| `version_constraint` | Top level | PEP 440 specifier used for release discovery and manual build checks. Empty means unrestricted. |
| `review_status` | Top level | Only `reviewed` recipes are considered by discovery and matrix selection. |
| `import_names` | Top level | Module names imported in Termux validation. |
| `build.backend` | Build mapping | Expected backend family compared with source inspection. |
| `build.adapter` | Build mapping | Only the value `tpip` is accepted by the recipe loader. It does not select a different `pip wheel` command. |
| `native_languages` | Build mapping | Languages the recipe declares; the build rejects detected languages omitted here. |
| `build_dependencies` | Build mapping | Passed to `python -m pip install` inside the Termux container. |
| `system_dependencies` | Build mapping | Passed to Termux `pkg install`, together with the builder’s base packages. |
| `runtime_dependencies` | Build mapping | Used in the recipe dependency graph; not separately installed by the builder. |
| `compilers` | Build mapping | Descriptive recipe metadata. Actual installation is driven by `system_dependencies`. |
| `validation_system_dependencies` | Build mapping | Installed by the Termux validation container before import checks. |
| `env` | Build mapping | String values are safely quoted and applied to the pip wheel build command. `ANDROID_API_LEVEL` is reserved and rejected. |
| `pip_args` | Build mapping | Appended to the generic `pip wheel` command. |
| `exclude_arches`, `only_arches` | Build mapping | Matrix restrictions. |
| `python_versions`, `exclude_python_versions` | Build mapping | CPython major/minor matrix restrictions. |
| `patches` | Build mapping | Parsed, but any non-empty list makes the build fail; patches are not applied. |
| `priority`, `experimental` | Build mapping | Stored on the model but not used to schedule or reject matrix jobs. |

Source URL and source SHA-256 are recorded from PyPI release metadata and build requests; they are not recipe YAML fields. There are no implemented per-wheel repair settings or recipe-specific validation command fields.

## Existing recipes

| Recipe | Backend declaration | Native languages | Termux system dependencies | Architecture rule |
| --- | --- | --- | --- | --- |
| `pyyaml.yaml` | `setuptools` | C, Cython | `clang`, `libyaml` | all configured architectures |
| `pydantic-core.yaml` | `maturin` | Rust | `clang`, `rust` | all configured architectures |
| `numpy.yaml` | `meson-python` | C, C++, Cython | `clang`, `libopenblas`, `pkg-config` | all configured architectures |
| `scipy.yaml` | `meson-python` | C, C++, Fortran, Cython | `clang`, `flang`, `libopenblas`, `pkg-config`, `python-numpy` | excludes `arm` and `i686` |

All four recipes currently use empty version constraints, empty environment maps, and no patches. They are marked `reviewed` so discovery can create requests; they are not verified build results.

For example, the pydantic-core recipe declares a Maturin backend, Rust, the `maturin` Python build dependency, and Termux `rust`/`clang` packages. The generic pip invocation may call Maturin through PEP 517, but the adapter does not add a custom Cargo target or cross-compilation configuration. PyYAML declares `_pyyaml_pep517`, a thin wrapper around `setuptools.build_meta`; the adapter classifies that known wrapper as setuptools. Its Cython build requirement is included explicitly because this builder disables pip build isolation.

These abbreviated excerpts are copied from the checked-in recipes:

```yaml
# recipes/pyyaml.yaml
pypi_name: PyYAML
archive_name: pyyaml
import_names: [yaml]
review_status: reviewed
build:
  backend: setuptools
  adapter: tpip
  native_languages: [C, Cython]
  build_dependencies: ["setuptools>=68", "wheel", "Cython>=3.0"]
  system_dependencies: [clang, libyaml]
  validation_system_dependencies: [libyaml]
```

```yaml
# recipes/numpy.yaml (selected fields)
pypi_name: numpy
build:
  backend: meson-python
  native_languages: [C, C++, Cython]
  build_dependencies: ["Cython>=3.1.0", "meson-python>=0.18.0", "meson>=1.5", "ninja", build, wheel]
  system_dependencies: [clang, libopenblas, pkg-config]
  runtime_dependencies: [libopenblas]
```

```yaml
# recipes/scipy.yaml (selected fields)
pypi_name: scipy
build:
  backend: meson-python
  native_languages: [C, C++, Fortran, Cython]
  system_dependencies: [clang, flang, libopenblas, pkg-config, python-numpy]
  runtime_dependencies: [numpy, libopenblas]
  exclude_arches: [arm, i686]
```

```yaml
# recipes/pydantic-core.yaml (selected fields)
pypi_name: pydantic-core
build:
  backend: maturin
  native_languages: [Rust]
  build_dependencies: ["maturin>=1.8,<2"]
  system_dependencies: [clang, rust]
```

The `build` mapping groups build-time declarations. Python `build_dependencies` are installed with pip, Termux `system_dependencies` are installed with `pkg`, and `runtime_dependencies` currently influence only the recipe graph. `validation_system_dependencies` are installed for import checks. `exclude_arches` constrains matrix generation. The excerpts are examples of declarations; they are not evidence that those builds pass.

## Recipe review process

1. Inspect the exact sdist with `python -m android_wheels.cli inspect-sdist /path/to/source.tar.gz`, replacing the example path with the verified archive path; this reads metadata and file names without executing package code.
2. Compare the detected backend/languages with the recipe and upstream/Termux build instructions.
3. Add or adjust dependencies and architecture restrictions based on evidence.
4. Keep the recipe unreviewed until maintainer review is complete.
5. Run `python -m android_wheels.cli check-config`, the test suite, and YAML parsing.
6. After merge, inspect a real build’s logs, wheel tags, ELF dependencies, and Termux import results before calling the recipe supported.

The static inspector is intentionally incomplete. It does not discover every compiler, native library, optional dependency, or runtime constraint. A reviewer must not treat an empty finding as proof that a package is pure Python or portable.
