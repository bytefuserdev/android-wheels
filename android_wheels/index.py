from __future__ import annotations

import html
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from android_wheels.metadata import read_json
from android_wheels.pypi import normalize_package_name


def generate_simple_index(root: str | Path = ".", base_url: str = "") -> list[Path]:
    root = Path(root)
    simple_root = root / "simple"
    packages_root = root / "packages"
    package_links: dict[str, list[str]] = {}
    if packages_root.exists():
        for metadata_path in sorted(packages_root.glob("*/*/build-metadata.json")):
            metadata = read_json(metadata_path, {})
            for attempt in metadata.get("build_attempts", []):
                if attempt.get("status") != "validated":
                    continue
                wheel = attempt.get("wheel", {})
                filename = wheel.get("filename")
                if not filename or PurePosixPath(filename).name != filename or "\\" in filename:
                    continue
                artifact = metadata_path.parent / "dist" / filename
                uri = wheel.get("uri")
                if uri and not str(uri).startswith(("https://github.com/", "https://")):
                    continue
                if not uri and not artifact.is_file():
                    continue
                if artifact.is_file() and not artifact.resolve().is_relative_to(root.resolve()):
                    continue
                package = normalize_package_name(metadata.get("package", ""))
                relative = artifact.relative_to(root).as_posix() if artifact.is_file() else ""
                href = uri or ((base_url.rstrip("/") + "/" + quote(relative)) if base_url else "../../" + quote(relative))
                package_links.setdefault(package, []).append(f'<a href="{html.escape(href, quote=True)}#sha256={html.escape(wheel.get("sha256", ""), quote=True)}">{html.escape(filename)}</a><br/>')
    generated: list[Path] = []
    simple_root.mkdir(parents=True, exist_ok=True)
    for package, links in sorted(package_links.items()):
        page_dir = simple_root / package
        page_dir.mkdir(parents=True, exist_ok=True)
        page = page_dir / "index.html"
        page.write_text("<!DOCTYPE html>\n<html><body>\n" + "\n".join(sorted(set(links))) + "\n</body></html>\n", encoding="utf-8")
        generated.append(page)
    root_page = simple_root / "index.html"
    root_page.write_text("<!DOCTYPE html>\n<html><body>\n" + "\n".join(f'<a href="{quote(name)}/">{html.escape(name)}</a><br/>' for name in sorted(package_links)) + "\n</body></html>\n", encoding="utf-8")
    generated.append(root_page)
    return generated
