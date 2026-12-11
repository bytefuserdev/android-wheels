from __future__ import annotations

from pathlib import Path
from packaging.version import Version


def current_archived_versions(package_dir: str | Path) -> list[str]:
    root = Path(package_dir)
    return sorted((path.name for path in root.iterdir() if path.is_dir()), key=Version) if root.exists() else []
