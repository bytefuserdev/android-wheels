from __future__ import annotations

from pathlib import Path

from packaging.version import Version

from android_wheels.metadata import read_json, write_json


def refresh_global_indexes(root: str | Path = ".") -> None:
    root = Path(root)
    catalog_data = read_json(root / "metadata/packages.json", {"packages": {}})
    packages: dict[str, dict] = catalog_data.get("packages", {})
    catalog_path = root / "config/package-catalog.yaml"
    if catalog_path.is_file():
        import yaml
        catalog = yaml.safe_load(catalog_path.read_text(encoding="utf-8")) or {}
        experimental = set(catalog.get("experimental", []))
        for name in catalog.get("packages", []):
            packages.setdefault(name, {"status": "experimental" if name in experimental else "candidate", "versions": []})
    builds: list[dict] = []
    releases = read_json(root / "metadata/releases.json", {"packages": {}, "history": []})
    for metadata_path in sorted((root / "packages").glob("*/*/build-metadata.json")):
        metadata = read_json(metadata_path, {})
        name = metadata.get("package", metadata_path.parent.parent.name)
        version = metadata.get("version", metadata_path.parent.name)
        packages.setdefault(name, {"versions": []})["versions"].append(version)
        packages[name]["status"] = "archived"
        for attempt in metadata.get("build_attempts", []):
            builds.append({"package": name, "version": version, **attempt})
    for item in packages.values():
        item["versions"] = sorted(set(item["versions"]), key=Version)
    for name, info in packages.items():
        info["versions"] = sorted(set(info.get("versions", [])), key=Version)
        info.setdefault("status", "candidate")
    write_json(root / "metadata/packages.json", {"packages": packages})
    write_json(root / "metadata/builds.json", {"builds": builds})
    write_json(root / "metadata/releases.json", releases)
