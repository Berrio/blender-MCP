"""Build the installable Blender add-on archive."""

from __future__ import annotations

import zipfile
from pathlib import Path


def build_addon(source: Path, destination: Path) -> Path:
    init_file = source / "__init__.py"
    if not init_file.is_file():
        raise FileNotFoundError(f"Blender add-on entry point not found: {init_file}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for filepath in sorted(source.rglob("*")):
            if filepath.is_file() and "__pycache__" not in filepath.parts:
                archive.write(filepath, Path(source.name) / filepath.relative_to(source))
    return destination
