from android_wheels.config import load_yaml
from android_wheels.matrix import generate_matrix
from android_wheels.models import PythonSupport
from android_wheels.recipes import load_recipe, tpip_recipe_mapping
from android_wheels.architectures import architectures_from_mapping


def support():
    return PythonSupport("3.14.10", "3.14", "cp314", ("aarch64", "arm", "x86_64", "i686"), "now", "source", "repo")


def test_initial_recipes_parse_and_emit_documented_tpip_fields():
    recipe = load_recipe("recipes/pydantic-core.yaml")
    assert recipe.build_backend == "maturin"
    assert recipe.source_dir_name == "pydantic_core"
    rendered = tpip_recipe_mapping(recipe, "2.0.0", recipe.source_dir_name)
    assert rendered["metadata"]["name"] == "pydantic_core"
    assert rendered["build"]["system_dependencies"] == ["clang", "rust"]


def test_matrix_skips_recipe_excluded_and_already_archived_combinations():
    recipe = load_recipe("recipes/scipy.yaml")
    architectures = architectures_from_mapping(load_yaml("config/architectures.yaml"))
    entries = generate_matrix({("scipy", "1.0"): ("1.0", recipe)}, [support()], architectures,
                              {("scipy", "1.0", "3.14", "aarch64")})
    assert next(item for item in entries if item.architecture == "arm").skip_reason == "excluded by package recipe"
    assert next(item for item in entries if item.architecture == "i686").status == "skipped"
    assert next(item for item in entries if item.architecture == "aarch64").skip_reason.startswith("a validated artifact")
    assert next(item for item in entries if item.architecture == "x86_64").status == "scheduled"
