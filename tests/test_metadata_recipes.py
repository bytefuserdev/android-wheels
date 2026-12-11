from android_wheels.config import load_yaml
from android_wheels.metadata import read_json, write_json
from android_wheels.cli import cmd_check_config


def test_deterministic_json_output(tmp_path):
    path = tmp_path / "data.json"
    write_json(path, {"z": 1, "a": [2]})
    first = path.read_bytes()
    write_json(path, {"a": [2], "z": 1})
    assert path.read_bytes() == first
    assert read_json(path)["z"] == 1


def test_all_required_workflow_and_package_configs_are_well_formed():
    workflows = ["discover-releases.yml", "detect-termux-python.yml", "build-wheels.yml", "validate-wheels.yml", "publish-wheels.yml"]
    for filename in workflows:
        data = load_yaml(f".github/workflows/{filename}")
        assert "jobs" in data
    settings = load_yaml("config/settings.yaml")
    assert settings["termux_docker_image"] == "termux/termux-docker"
    assert len(load_yaml("config/package-catalog.yaml")["packages"]) >= 50
