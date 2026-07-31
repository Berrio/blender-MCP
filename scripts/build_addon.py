from __future__ import annotations

import argparse
from pathlib import Path

from blender_mcp.addon_package import build_addon


def main() -> None:
    repository = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Build the installable Blender add-on zip.")
    parser.add_argument(
        "--output",
        type=Path,
        default=repository / "dist" / "blender_mcp_bridge-0.1.0.zip",
    )
    args = parser.parse_args()
    result = build_addon(repository / "blender_addon" / "blender_mcp_bridge", args.output.resolve())
    print(result)


if __name__ == "__main__":
    main()
