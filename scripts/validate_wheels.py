from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from android_wheels.architectures import architectures_from_mapping
from android_wheels.config import load_yaml
from android_wheels.metadata import write_json
from android_wheels.recipes import load_recipe
from android_wheels.validation.termux import install_and_import_in_termux
from android_wheels.validation.wheels import validate_wheel


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate built Android wheels and install/import them in Termux Docker")
    parser.add_argument("--artifacts-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    artifacts = Path(args.artifacts_dir)
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    settings = load_yaml(root / "config/settings.yaml")
    architectures = architectures_from_mapping(load_yaml(root / "config/architectures.yaml"))
    failures = []
    passed = 0
    reports = sorted(artifacts.glob("**/build-report.json"))
    matrix_paths = sorted(artifacts.glob("**/last-build-matrix.json"))
    if matrix_paths:
        shutil.copy2(matrix_paths[0], output / "matrix-report.json")
    for report_path in reports:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        target_dir = output / "failure-records"
        try:
            if report.get("status") != "built":
                raise ValueError(report.get("failure_details", "build did not produce a wheel"))
            architecture = architectures[report["architecture"]]
            recipe = load_recipe(root / "recipes" / f"{report['package']}.yaml")
            wheel_files = sorted(report_path.parent.glob("*.whl"))
            if not wheel_files:
                raise ValueError(f"no wheel artifact found beside {report_path}")
            for wheel in wheel_files:
                try:
                    build_environment = report.get("build_environment") or {}
                    android_api = build_environment.get("android_api_level")
                    validation = validate_wheel(wheel, architecture, report["python_abi"], android_api)
                    if validation["version"] != report["version"]:
                        raise ValueError(f"wheel version {validation['version']} differs from requested {report['version']}")
                    if validation["distribution"].lower().replace("_", "-") != report["pypi_name"].lower().replace("_", "-"):
                        raise ValueError("wheel distribution name differs from build request")
                    install_and_import_in_termux(wheel, architecture, recipe.import_names,
                        recipe.validation_system_dependencies,
                        report.get("docker_image_digest") or f"{settings['termux_docker_image']}:{settings['termux_docker_tag']}")
                    record = dict(report)
                    record["status"] = "validated"
                    record["validation"] = {**validation["validation"], "installation": True, "import_tests": True,
                                             "shared_libraries": validation["shared_libraries"], "platform_tags": validation["platform_tags"]}
                    record["wheel"] = {key: value for key, value in validation.items() if key not in {"validation", "shared_libraries", "platform_tags"}}
                    wheel_target_dir = output / f"{report['package']}-{report['version']}-{report['architecture']}-{report['python_abi']}"
                    wheel_target_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(wheel, wheel_target_dir / wheel.name)
                    write_json(wheel_target_dir / f"{wheel.name}.json", record)
                    passed += 1
                except Exception as exc:
                    failed_record = dict(report)
                    failed_record.update({"status": "failed", "failure_details": str(exc)})
                    target_dir.mkdir(parents=True, exist_ok=True)
                    write_json(target_dir / f"{report.get('build_id','unknown')}.json", failed_record)
                    failures.append({"report": str(report_path), "wheel": wheel.name, "error": str(exc)})
        except Exception as exc:
            failed_record = dict(report)
            failed_record.update({"status": "failed", "failure_details": str(exc)})
            target_dir.mkdir(parents=True, exist_ok=True)
            write_json(target_dir / f"{report.get('build_id','unknown')}.json", failed_record)
            failures.append({"report": str(report_path), "error": str(exc)})
    write_json(output / "validation-summary.json", {"passed_wheels": passed, "failures": failures})
    print(json.dumps({"passed_wheels": passed, "failures": failures}, indent=2))
    return 0 if reports or matrix_paths else 1


if __name__ == "__main__":
    raise SystemExit(main())
