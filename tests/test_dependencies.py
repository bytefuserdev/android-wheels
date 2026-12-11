import pytest

from android_wheels.dependencies import DependencyCycleError, topological_order


def test_dependency_graph_is_topologically_sorted():
    assert topological_order({"extension": ["runtime"], "runtime": []}) == ["runtime", "extension"]


def test_dependency_cycle_is_rejected():
    with pytest.raises(DependencyCycleError):
        topological_order({"a": ["b"], "b": ["a"]})


def test_dependency_graph_resolves_versioned_requirements_and_includes_roots():
    from android_wheels.dependencies import build_dependency_graph, topological_order
    from android_wheels.models import PackageRecipe

    base = PackageRecipe(name="numpy", archive_name="numpy", build_backend="meson-python", build_adapter="tpip")
    child = PackageRecipe(name="scipy", archive_name="scipy", build_backend="meson-python", build_adapter="tpip",
                          build_dependencies=["numpy>=2.0"])
    recipes = {"numpy": base, "scipy": child, "pyyaml": PackageRecipe(
        name="PyYAML", archive_name="pyyaml", build_backend="setuptools", build_adapter="tpip")}
    graph = build_dependency_graph(recipes)
    assert graph == {"numpy": [], "scipy": ["numpy"], "pyyaml": []}
    assert topological_order(graph) == ["numpy", "pyyaml", "scipy"]
