from __future__ import annotations

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name


class DependencyCycleError(ValueError):
    pass


def topological_order(graph: dict[str, list[str]]) -> list[str]:
    """Return dependencies before dependents, rejecting cycles."""
    visiting: set[str] = set()
    visited: set[str] = set()
    order: list[str] = []

    def visit(node: str) -> None:
        if node in visiting:
            raise DependencyCycleError(f"dependency cycle includes {node}")
        if node in visited:
            return
        visiting.add(node)
        for dep in sorted(graph.get(node, [])):
            if dep in graph:
                visit(dep)
        visiting.remove(node)
        visited.add(node)
        order.append(node)

    for item in sorted(graph):
        visit(item)
    return order


def build_dependency_graph(recipes: dict[str, object], archive_packages: set[str] | None = None) -> dict[str, list[str]]:
    by_normalized_name = {canonicalize_name(name): name for name in recipes}
    available = {canonicalize_name(name) for name in (archive_packages or set())}
    graph: dict[str, list[str]] = {name: [] for name in recipes}
    for recipe_name, recipe in recipes.items():
        dependencies = getattr(recipe, "build_dependencies", []) + getattr(recipe, "runtime_dependencies", [])
        for dependency in dependencies:
            try:
                normalized = canonicalize_name(Requirement(dependency).name)
            except (InvalidRequirement, TypeError):
                normalized = canonicalize_name(str(dependency))
            target = by_normalized_name.get(normalized)
            if target is not None and normalized not in available and target not in graph[recipe_name]:
                graph[recipe_name].append(target)
    return graph
