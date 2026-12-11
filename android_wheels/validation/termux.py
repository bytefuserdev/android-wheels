from __future__ import annotations

import re
import shlex
import subprocess
from pathlib import Path

from android_wheels.models import Architecture


class TermuxInstallError(RuntimeError):
    pass


def install_and_import_in_termux(wheel: str | Path, architecture: Architecture, import_names: list[str],
                                system_packages: list[str] | None = None,
                                image: str = "termux/termux-docker:latest", docker: str = "docker") -> str:
    wheel = Path(wheel).resolve()
    wheel.chmod(0o644)
    if "@sha256:" in image:
        container_image = image
    else:
        container_image = f"{image.rsplit(':', 1)[0]}:{architecture.termux_arch}" if ":" in image else f"{image}:{architecture.termux_arch}"
    packages = ["python", "python-pip", *(system_packages or [])]
    if any(not re.fullmatch(r"[A-Za-z0-9+_.-]+", item) for item in packages):
        raise TermuxInstallError("invalid Termux dependency name")
    imports = "; ".join(f"__import__({name!r})" for name in import_names)
    command = " && ".join([
        "pkg update -y",
        "pkg install -y " + " ".join(shlex.quote(item) for item in packages),
        "python -m pip install --no-deps /wheel/" + shlex.quote(wheel.name),
        "python -c " + shlex.quote(imports or "print('no import names configured')"),
    ])
    result = subprocess.run([docker, "run", "--rm", "--platform", architecture.docker_platform,
        *[item for option in architecture.docker_security_options for item in ("--security-opt", option)],
        "-v", f"{wheel.parent}:/wheel:ro", container_image, "bash", "-lc", command],
        capture_output=True, text=True, check=False)
    if result.returncode:
        raise TermuxInstallError(f"Termux installation/import check failed: {result.stdout}\n{result.stderr}")
    return result.stdout
