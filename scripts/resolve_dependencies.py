import json
from pathlib import Path
from android_wheels.dependencies import build_dependency_graph, topological_order
from android_wheels.recipes import load_recipe

recipes = {path.stem: load_recipe(path) for path in Path("recipes").glob("*.yaml")}
graph = build_dependency_graph(recipes)
print(json.dumps({"graph": graph, "build_order": topological_order(graph)}, indent=2))
