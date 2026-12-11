# Build backend status

The backend adapter registry is in `android_wheels/build_systems/adapters.py`. It recognizes backend names for comparison with sdist inspection, but every adapter currently returns the same command:

```text
python -m pip wheel --no-deps --no-build-isolation -w <output> <verified-sdist> <recipe-pip-args>
```

The recipe’s `build_dependencies` are installed before this command, so pip can invoke the declared PEP 517 backend. The adapter does not currently add backend-specific build flags, target triples, cross files, or command selection.

| Backend/family | Registry status | Current execution behavior |
| --- | --- | --- |
| setuptools | Explicit adapter | Generic pip wheel command; legacy `setup.py` inspection maps to setuptools. PyYAML’s `_pyyaml_pep517` wrapper is classified in this family because it bridges to `setuptools.build_meta`. |
| Maturin | Explicit adapter | Generic pip wheel command. No Cargo target is set by this adapter. The build exports the detected `ANDROID_API_LEVEL`. |
| meson-python | Explicit adapter | Generic pip wheel command; no Termux Meson cross file is created. |
| scikit-build-core | Explicit adapter | Generic pip wheel command; no custom CMake toolchain is passed. |
| custom/unknown PEP 517 | Generic fallback | Generic pip wheel command. An unknown inspected backend is not independently sufficient evidence of compatibility. |
| setuptools-rust | No named adapter | May be reached through a setuptools PEP 517 backend if its dependencies are declared, but no separate adapter exists. |

Cython and pybind11 are build technologies or extension mechanisms, not entries in this backend registry. The recipes can list them as build dependencies/native languages, but that does not create specialized adapter behavior.

The comparison currently groups backends by adapter class. A detected backend may proceed when it maps to the same family as the recipe. The build also rejects native languages found in an sdist but missing from the recipe. This is a review safeguard, not a comprehensive backend detector.

To add specialized support, implement and test a distinct build plan that operates on the verified local source, sets and records target configuration, preserves source provenance, and produces a wheel that passes the existing Termux validation path. Do not label a backend supported solely because its class is present in the registry.
