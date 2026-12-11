from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import subprocess
from pathlib import Path

from android_wheels.models import Architecture, PackageRecipe
from android_wheels.build_systems.adapters import adapter_for_backend, plan_build
from android_wheels.inspection import inspect_sdist
from android_wheels.pypi import SourceRelease, download_verified


class BuildError(RuntimeError):
    pass


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validated_system_packages(values: list[str]) -> list[str]:
    for item in values:
        if not re.fullmatch(r"[A-Za-z0-9+_.-]+", item):
            raise BuildError(f"unsafe Termux package name in recipe: {item!r}")
    return values


def build_in_termux_docker(release: SourceRelease, recipe: PackageRecipe, architecture: Architecture,
                           python_version: str, abi_tag: str, work_dir: str | Path,
                           image: str = "termux/termux-docker:latest", docker: str = "docker") -> dict:
    """Build verified source inside the architecture-specific Termux Docker image."""
    if recipe.patches:
        raise BuildError("recipe patches are declared but the verified-sdist adapter does not apply patches yet")
    root = Path(work_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    source = download_verified(release, root / "source" / release.filename)
    source_inspection = inspect_sdist(str(source))
    detected_backend = source_inspection["build_backend"]
    if detected_backend != "unknown" and type(adapter_for_backend(detected_backend)) is not type(adapter_for_backend(recipe.build_backend)):
        raise BuildError(f"sdist backend {detected_backend!r} differs from reviewed recipe backend {recipe.build_backend!r}")
    undeclared_languages = sorted(set(source_inspection["native_languages"]) - set(recipe.native_languages))
    if undeclared_languages:
        raise BuildError(f"sdist contains undeclared native languages requiring recipe review: {undeclared_languages}")
    output = root / "out"
    output.mkdir(exist_ok=True)
    output.chmod(0o777)
    for wheel in output.glob("*.whl"):
        wheel.unlink()
    container_image = f"{image.rsplit(':', 1)[0]}:{architecture.termux_arch}" if ":" in image else f"{image}:{architecture.termux_arch}"
    pulled = subprocess.run([docker, "pull", "--platform", architecture.docker_platform, container_image],
                            capture_output=True, text=True, check=False)
    if pulled.returncode:
        raise BuildError(f"could not pull Termux Docker image {container_image}: {pulled.stderr}")
    inspected = subprocess.run([docker, "image", "inspect", container_image, "--format={{json .RepoDigests}}"],
                               capture_output=True, text=True, check=False)
    if inspected.returncode:
        raise BuildError(f"could not inspect Termux Docker image {container_image}: {inspected.stderr}")
    try:
        repository_digests = json.loads(inspected.stdout.strip() or "[]")
    except json.JSONDecodeError as exc:
        raise BuildError("Docker returned invalid image digest metadata") from exc
    immutable_image = next((item for item in repository_digests if "@sha256:" in item), None)
    if not immutable_image:
        raise BuildError(f"Termux Docker image {container_image} has no registry digest; refusing an unpinned build")

    system_packages = _validated_system_packages(recipe.system_dependencies)
    install_system = ["pkg", "install", "-y", *dict.fromkeys(["python", "python-pip", "clang", *system_packages])]
    install_tpip = ["python", "-m", "pip", "install", "termux-pip"]
    setup_tpip = ["tpip", "setup"]
    setup_python = ["python", "-m", "pip", "install", "termux-pip[build]", *recipe.build_dependencies]
    build_plan = plan_build(recipe, "/work/source/" + release.filename, "/work/out")
    for key in recipe.env:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise BuildError(f"invalid environment variable name in recipe: {key!r}")
        if key == "ANDROID_API_LEVEL":
            raise BuildError("ANDROID_API_LEVEL is derived from the Termux clang target and cannot be overridden by a recipe")
    build_environment = " ".join(f"{key}={shlex.quote(str(value))}" for key, value in recipe.env.items())
    api_awk = '$2 == "__ANDROID_API__" {api=$3} $2 == "__ANDROID_MIN_SDK_VERSION__" {min=$3} END {if (api ~ /^[0-9]+$/) print api; else if (api == "__ANDROID_MIN_SDK_VERSION__" && min ~ /^[0-9]+$/) print min}'
    api_detection = (
        "android_api=$(clang -dM -E -x c /dev/null | awk " + shlex.quote(api_awk) + "); "
        + "if ! [[ \"$android_api\" =~ ^[0-9]+$ ]]; then target=$(clang -dumpmachine); android_api=$(printf '%s' \"$target\" | sed -nE 's/.*-android([0-9]+)$/\\1/p'); fi; "
    )
    check_and_build = (
        "set -e; "
        + api_detection
        + "case \"$android_api\" in ''|*[!0-9]*) echo 'could not determine Android API from Termux clang target' >&2; exit 23;; esac; "
        + "export ANDROID_API_LEVEL=\"$android_api\"; "
        + "actual=$(python -c 'import sys; print(f\"{sys.version_info.major}.{sys.version_info.minor}\")'); "
        + f"test \"$actual\" = {shlex.quote(python_version)} || {{ echo \"Termux Python $actual differs from requested {python_version}\" >&2; exit 22; }}; "
        + "python -c 'import json,os,platform,shutil,subprocess; json.dump({\"python\":platform.python_version(),\"machine\":platform.machine(),\"system\":platform.system(),\"android_api_level\":int(os.environ[\"ANDROID_API_LEVEL\"]),\"termux_packages\":subprocess.run([\"pkg\",\"list-installed\"],capture_output=True,text=True).stdout,\"clang\":subprocess.run([\"clang\",\"--version\"],capture_output=True,text=True).stdout.splitlines()[:1],\"cargo\":(subprocess.run([\"cargo\",\"--version\"],capture_output=True,text=True).stdout.strip() if shutil.which(\"cargo\") else None)},open(\"/work/out/build-environment.json\",\"w\"),indent=2)'; "
        + build_environment + " " + " ".join(shlex.quote(arg) for arg in build_plan.build_command)
        + "; for wheel in /work/out/*.whl; do [ -e \"$wheel\" ] || continue; tpip repair \"$wheel\"; done"
    )
    command = [
        docker, "run", "--rm", "--platform", architecture.docker_platform,
        *[item for option in architecture.docker_security_options for item in ("--security-opt", option)],
        "-v", f"{root}:/work", "-v", f"{source}:/work/source/{release.filename}:ro",
        "-w", "/work", immutable_image,
        "bash", "-lc", " && ".join([
            "pkg update -y",
            " ".join(shlex.quote(arg) for arg in install_system),
            " ".join(shlex.quote(arg) for arg in install_tpip),
            " ".join(shlex.quote(arg) for arg in setup_tpip),
            " ".join(shlex.quote(arg) for arg in setup_python),
            check_and_build,
        ]),
    ]
    log_path = root / "build.log"
    with log_path.open("w", encoding="utf-8") as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, text=True, check=False)
    if result.returncode:
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-8000:]
        raise BuildError(f"Termux Docker build failed (exit {result.returncode}); see {log_path}\n{tail}")
    if sha256_file(source) != release.sha256:
        raise BuildError("verified source archive changed while the Docker build was running")
    wheels = sorted(output.glob("*.whl"))
    if not wheels:
        raise BuildError(f"Termux Docker produced no wheel; see {log_path}")
    return {
        "wheel_paths": wheels,
        "source_path": source,
        "source_sha256": release.sha256,
        "docker_image": container_image,
        "docker_image_digest": immutable_image,
        "docker_platform": architecture.docker_platform,
        "termux_arch": architecture.termux_arch,
        "requested_python": python_version,
        "requested_abi": abi_tag,
        "source_inspection": source_inspection,
        "build_log": str(log_path),
        "build_environment": str(output / "build-environment.json"),
    }
