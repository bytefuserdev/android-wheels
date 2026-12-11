from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from android_wheels.architectures import architectures_from_mapping
from android_wheels.build import build_in_termux_docker
from android_wheels.config import load_yaml
from android_wheels.dependencies import build_dependency_graph, topological_order
from android_wheels.index import generate_simple_index
from android_wheels.matrix import generate_matrix, github_matrix, load_python_support
from android_wheels.metadata import read_json, write_json
from android_wheels.metadata_indexes import refresh_global_indexes
from android_wheels.models import PythonSupport
from android_wheels.python_support import discover_current_python
from android_wheels.pypi import download_verified, get_latest_release
from android_wheels.recipes import load_recipe
from android_wheels.releases import discover_configured_releases, release_for_version
from android_wheels.storage.archive import append_archive, append_external_record, github_release_upload
from android_wheels.validation.wheels import validate_wheel


logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
LOG = logging.getLogger("android-wheels")


def _repo(root: str) -> Path:
    return Path(root).resolve()


def _load_base(root: Path):
    settings = load_yaml(root / "config/settings.yaml")
    architectures = architectures_from_mapping(load_yaml(root / "config/architectures.yaml"))
    return settings, architectures


def cmd_detect_python(args) -> int:
    root = _repo(args.root)
    settings, architectures = _load_base(root)
    if args.manual_override:
        from packaging.version import Version
        version = str(Version(args.manual_override))
        cpython_version = ".".join(version.split(".")[:2])
        override_arches = args.override_architecture or []
        if not override_arches:
            raise ValueError("manual Python override requires at least one --override-architecture")
        unknown = sorted(set(override_arches) - set(architectures))
        if unknown:
            raise ValueError(f"unknown override architectures: {unknown}")
        support = PythonSupport(
            package_version=version, cpython_version=cpython_version,
            abi_tag="cp" + "".join(cpython_version.split(".")), architectures=tuple(override_arches),
            detected_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            definition_url="manual override", repository_url="manual override",
        )
        manual_override = True
    else:
        support = discover_current_python(
            settings["termux_python_build_definition"], settings["termux_packages_index"],
            [item.termux_arch for item in architectures.values()],
        )
        manual_override = False
    path = root / "metadata/python-versions.json"
    previous = read_json(path, {"ever_detected": []})
    old_supported = {item.get("abi_tag") for item in previous.get("supported", [])}
    old_ever = {item.get("abi_tag") for item in previous.get("ever_detected", [])}
    history = previous.setdefault("ever_detected", [])
    known = {(item.get("package_version"), item.get("abi_tag")) for item in history}
    if (support.package_version, support.abi_tag) not in known:
        history.append(support.to_dict())
    previous.update({
        "detected_at": support.detected_at,
        "source": {"termux_python_build_definition": support.definition_url, "package_repository": support.repository_url, "manual_override": manual_override},
        "supported": [support.to_dict()],
        "newly_supported_abis": [support.abi_tag] if support.abi_tag not in old_ever else [],
        "discontinued_abis": sorted(old_supported - {support.abi_tag}),
        "ever_detected": history,
    })
    write_json(path, previous)
    print(json.dumps({"supported": [support.to_dict()], "discontinued": previous["discontinued_abis"]}, indent=2))
    return 0


def cmd_discover(args) -> int:
    root = _repo(args.root)
    settings = load_yaml(root / "config/settings.yaml")
    result = discover_configured_releases(root, settings)
    requests_root = root / "build-requests"
    releases = read_json(root / "metadata/releases.json", {"packages": {}})
    for package, package_state in releases.get("packages", {}).items():
        for version, release in package_state.get("versions", {}).items():
            if release.get("status") != "discovered":
                continue
            path = requests_root / package / f"{version}.json"
            if path.exists():
                continue
            write_json(path, {"package": package, "version": version, "recipe": release["recipe"],
                              "source_url": release["source_url"], "source_filename": release["source_filename"],
                              "source_sha256": release["source_sha256"], "source_inspection": release.get("source_inspection"),
                              "status": "awaiting_review",
                              "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    print(json.dumps(result, indent=2))
    return 0


def _request_packages(root: Path, package_filter: str | None = None, version_filter: str | None = None):
    result = {}
    requests = sorted((root / "build-requests").glob("*/*.json"))
    for path in requests:
        request = read_json(path, {})
        if request.get("status") not in {"approved", "awaiting_review"}:
            continue
        name, version = request.get("package"), request.get("version")
        if not isinstance(name, str) or not all(ch.isalnum() or ch in "-_." for ch in name):
            continue
        if package_filter and name != package_filter:
            continue
        if version_filter and version != version_filter:
            continue
        recipe_path = root / "recipes" / f"{name}.yaml"
        if not recipe_path.is_file():
            continue
        recipe = load_recipe(recipe_path)
        if recipe.review_status == "reviewed":
            result[(name, version)] = (version, recipe)
    return result


def _write_github_output(path: str | None, matrix: dict) -> None:
    payload = json.dumps(matrix, separators=(",", ":"))
    if path:
        with Path(path).open("a", encoding="utf-8") as stream:
            stream.write(f"matrix={payload}\n")
            stream.write(f"has_jobs={'true' if matrix['include'] else 'false'}\n")
    else:
        print(payload)


def cmd_matrix(args) -> int:
    root = _repo(args.root)
    _, architectures = _load_base(root)
    support = load_python_support(root / "metadata/python-versions.json")
    if args.python_version:
        selected = [item for item in support if item.cpython_version == args.python_version]
        if not selected:
            raise ValueError(f"Python {args.python_version} is not in current detection metadata; run detect-termux-python first")
        support = selected
    packages = _request_packages(root, args.package, args.version)
    if args.package and args.version and (args.package, args.version) not in packages:
        if not all(ch.isalnum() or ch in "-_." for ch in args.package):
            raise ValueError("unsafe package name")
        from packaging.version import Version
        Version(args.version)
        recipe_path = root / "recipes" / f"{args.package}.yaml"
        if recipe_path.is_file():
            recipe = load_recipe(recipe_path)
            if recipe.review_status != "reviewed":
                raise ValueError(f"recipe {args.package} is not marked reviewed")
            from packaging.specifiers import SpecifierSet
            from packaging.version import Version
            if recipe.version_constraint and not SpecifierSet(recipe.version_constraint).contains(Version(args.version), prereleases=False):
                raise ValueError(f"{args.version} is outside the recipe version constraint")
            packages[(args.package, args.version)] = (args.version, recipe)
    archived_successes = set()
    for metadata_path in (root / "packages").glob("*/*/build-metadata.json"):
        metadata = read_json(metadata_path, {})
        for attempt in metadata.get("build_attempts", []):
            if attempt.get("status") == "validated":
                archived_successes.add((metadata.get("package", ""), metadata.get("version", ""),
                    attempt.get("python_version", ""), attempt.get("architecture", "")))
    entries = generate_matrix(packages, support, architectures, archived_successes)
    if args.architecture:
        entries = [entry for entry in entries if entry.architecture == args.architecture]
    write_json(root / "metadata/last-build-matrix.json", {"run_id": args.run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "entries": [item.to_dict() for item in entries]})
    _write_github_output(args.github_output, github_matrix(entries))
    return 0


def cmd_inspect(args) -> int:
    from android_wheels.inspection import inspect_sdist
    result = inspect_sdist(args.sdist)
    print(json.dumps(result, indent=2))
    if args.output:
        write_json(args.output, result)
    return 0


def cmd_build(args) -> int:
    root = _repo(args.root)
    settings, architectures = _load_base(root)
    if not args.package or not all(ch.isalnum() or ch in "-_." for ch in args.package):
        raise ValueError("unsafe package name")
    from packaging.version import Version
    version = Version(args.version)
    recipe = load_recipe(root / "recipes" / f"{args.package}.yaml")
    if recipe.version_constraint:
        from packaging.specifiers import SpecifierSet
        if not SpecifierSet(recipe.version_constraint).contains(version, prereleases=False):
            raise ValueError(f"{args.version} is outside the recipe version constraint")
    if args.abi_tag != "cp" + args.python_version.replace(".", ""):
        raise ValueError(f"ABI tag {args.abi_tag} does not match Python {args.python_version}")
    if recipe.review_status != "reviewed":
        raise ValueError(f"recipe {args.package} is not marked reviewed")
    if args.architecture not in architectures:
        raise ValueError(f"unknown architecture {args.architecture}")
    if args.revision < 1:
        raise ValueError("build revision must be positive")
    if not all(re.fullmatch(r"[A-Za-z0-9._-]+", str(value)) for value in (args.run_id, args.run_attempt)):
        raise ValueError("run ID and run attempt may contain only letters, digits, dot, underscore, and hyphen")
    release = release_for_version(recipe.name, args.version, settings["pypi_json_url"])
    request_path = root / "build-requests" / args.package / f"{args.version}.json"
    request = read_json(request_path, {})
    expected_sha256 = args.source_sha256 or request.get("source_sha256")
    expected_url = args.source_url or request.get("source_url")
    if expected_sha256 and release.sha256 != expected_sha256:
        raise ValueError("PyPI source checksum differs from reviewed build request")
    if expected_url and release.url != expected_url:
        raise ValueError("PyPI source URL differs from reviewed build request")
    build_id = f"{args.package}-{args.version}-{args.abi_tag}-{args.architecture}-r{args.revision}-run{args.run_id}-try{args.run_attempt}"
    payload = {
        "build_id": build_id,
        "package": recipe.archive_name,
        "pypi_name": recipe.name,
        "version": args.version,
        "build_revision": args.revision,
        "build_timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pypi_url": f"https://pypi.org/project/{recipe.name}/{args.version}/",
        "source_url": release.url,
        "source_commit": None,
        "source_sha256": release.sha256,
        "python_version": args.python_version,
        "python_abi": args.abi_tag,
        "architecture": args.architecture,
        "android_abi": architectures[args.architecture].android_abi,
        "build_backend": recipe.build_backend,
        "native_languages": recipe.native_languages,
        "native_dependencies": recipe.system_dependencies,
        "source_inspection": None,
        "import_names": recipe.import_names,
        "validation_system_dependencies": recipe.validation_system_dependencies,
        "status": "failed",
        "failure_details": "build did not complete",
    }
    work_dir = root / "build-output" / f"{args.package}-{args.version}-{args.python_version}-{args.architecture}"
    try:
        result = build_in_termux_docker(release, recipe, architectures[args.architecture], args.python_version, args.abi_tag,
            work_dir, image=f"{settings['termux_docker_image']}:{settings['termux_docker_tag']}")
    except Exception as exc:
        payload["failure_details"] = str(exc)
        log_path = work_dir / "build.log"
        payload["build_log"] = str(log_path) if log_path.exists() else None
        payload["build_logs_reference"] = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/{args.run_id}" if args.run_id != "local" else payload["build_log"]
        write_json(args.report, payload)
        raise
    payload.update({
        "build_timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "docker_image": result["docker_image"],
        "docker_image_digest": result["docker_image_digest"],
        "docker_platform": result["docker_platform"],
        "source_inspection": result["source_inspection"],
        "build_environment": read_json(result["build_environment"], {}),
        "build_environment_artifact": "build-environment.json",
        "build_log": result["build_log"],
        "build_logs_reference": f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/{args.run_id}" if args.run_id != "local" else result["build_log"],
        "status": "built",
        "failure_details": None,
        "wheels": [str(item) for item in result["wheel_paths"]],
    })
    write_json(args.report, payload)
    print(json.dumps(payload, indent=2))
    return 0


def cmd_validate(args) -> int:
    _, architectures = _load_base(_repo(args.root))
    architecture = architectures[args.architecture]
    result = validate_wheel(args.wheel, architecture, args.abi_tag, args.android_api_level)
    try:
        from packaging.utils import parse_wheel_filename
        distribution = str(parse_wheel_filename(Path(args.wheel).name)[0]).lower().replace("_", "-")
        recipe_path = _repo(args.root) / "recipes" / f"{distribution}.yaml"
        recipe = load_recipe(recipe_path) if recipe_path.is_file() else None
    except Exception:
        recipe = None
    import_names = args.import_name or (recipe.import_names if recipe else [])
    if not import_names and recipe:
        import_names = [recipe.name.lower().replace("-", "_")]
    result["import_names"] = import_names
    result["validation"]["installation"] = "pending Termux container check" if args.termux_check else "not requested"
    if args.termux_check:
        from android_wheels.validation.termux import install_and_import_in_termux
        settings, _ = _load_base(_repo(args.root))
        packages = args.system_package or (recipe.validation_system_dependencies if recipe else [])
        install_and_import_in_termux(args.wheel, architecture, import_names, packages, settings["termux_docker_image"] + ":" + settings["termux_docker_tag"])
        result["validation"]["installation"] = True
        result["validation"]["import_tests"] = True
    if args.output:
        write_json(args.output, result)
    print(json.dumps(result, indent=2))
    return 0


def cmd_archive(args) -> int:
    root = _repo(args.root)
    record = read_json(args.record)
    record["status"] = "validated"
    storage = load_yaml(root / "config/storage.yaml")
    if storage.get("backend", "git") == "git":
        destination = append_archive(args.wheel, args.package, args.version, record, root,
            int(storage["large_file_warning_bytes"]), int(storage["git_file_hard_limit_bytes"]))
        location = str(destination)
    elif storage.get("backend") == "github-releases":
        uri = github_release_upload(args.wheel, args.package, args.version,
            expected_sha256=(record.get("wheel") or {}).get("sha256"))
        append_external_record(args.package, args.version, record, uri, args.wheel, root)
        location = uri
    else:
        raise ValueError(f"unsupported storage backend: {storage.get('backend')}")
    refresh_global_indexes(root)
    generate_simple_index(root)
    print(location)
    return 0


def cmd_index(args) -> int:
    pages = generate_simple_index(args.root, args.base_url)
    print(json.dumps([str(path) for path in pages], indent=2))
    return 0


def cmd_check_config(args) -> int:
    root = _repo(args.root)
    _load_base(root)
    recipes = {path.stem: load_recipe(path) for path in (root / "recipes").glob("*.yaml")}
    graph = build_dependency_graph(recipes)
    order = topological_order(graph)
    if len(recipes) < 4:
        raise ValueError("expected detailed initial recipes for PyYAML, pydantic-core, NumPy, and SciPy")
    print(json.dumps({"recipe_count": len(recipes), "build_order": order}, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="android-wheels")
    parser.add_argument("--root", default=".")
    sub = parser.add_subparsers(dest="command", required=True)
    detect = sub.add_parser("detect-python")
    detect.add_argument("--manual-override", help="explicit CPython major.minor version for emergency/testing use")
    detect.add_argument("--override-architecture", action="append")
    detect.set_defaults(func=cmd_detect_python)
    discover = sub.add_parser("discover")
    discover.set_defaults(func=cmd_discover)
    matrix = sub.add_parser("matrix")
    matrix.add_argument("--package")
    matrix.add_argument("--version")
    matrix.add_argument("--architecture")
    matrix.add_argument("--python-version")
    matrix.add_argument("--github-output")
    matrix.add_argument("--run-id", default="local")
    matrix.set_defaults(func=cmd_matrix)
    inspect = sub.add_parser("inspect-sdist")
    inspect.add_argument("sdist")
    inspect.add_argument("--output")
    inspect.set_defaults(func=cmd_inspect)
    build = sub.add_parser("build")
    build.add_argument("--package", required=True)
    build.add_argument("--version", required=True)
    build.add_argument("--architecture", required=True)
    build.add_argument("--python-version", required=True)
    build.add_argument("--abi-tag", required=True)
    build.add_argument("--source-sha256")
    build.add_argument("--source-url")
    build.add_argument("--revision", type=int, default=1)
    build.add_argument("--run-id", default="local")
    build.add_argument("--run-attempt", default="1")
    build.add_argument("--report", required=True)
    build.set_defaults(func=cmd_build)
    validate = sub.add_parser("validate")
    validate.add_argument("wheel")
    validate.add_argument("--architecture", required=True)
    validate.add_argument("--abi-tag", required=True)
    validate.add_argument("--android-api-level", type=int)
    validate.add_argument("--import-name", action="append")
    validate.add_argument("--system-package", action="append")
    validate.add_argument("--termux-check", action="store_true")
    validate.add_argument("--output")
    validate.set_defaults(func=cmd_validate)
    archive = sub.add_parser("archive")
    archive.add_argument("wheel")
    archive.add_argument("--package", required=True)
    archive.add_argument("--version", required=True)
    archive.add_argument("--record", required=True)
    archive.set_defaults(func=cmd_archive)
    index = sub.add_parser("generate-index")
    index.add_argument("--base-url", default="")
    index.set_defaults(func=cmd_index)
    check = sub.add_parser("check-config")
    check.set_defaults(func=cmd_check_config)
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        code = args.func(args)
    except Exception as exc:
        LOG.error("%s", exc)
        sys.exit(1)
    sys.exit(code)


if __name__ == "__main__":
    main()
