"""Keep Blender's allowlisted bridge alive for headless MCP production jobs."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import bpy


def repository_root() -> Path:
    return Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=9877)
    parser.add_argument("--ready-file", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=180)
    return parser.parse_args(arguments)


def main() -> None:
    args = parse_args()
    sys.path.insert(0, str(repository_root() / "blender_addon"))
    import blender_mcp_bridge as addon

    bpy.ops.wm.read_factory_settings(use_empty=True)
    args.ready_file.parent.mkdir(parents=True, exist_ok=True)
    args.ready_file.unlink(missing_ok=True)
    args.stop_file.unlink(missing_ok=True)

    bridge = addon.BridgeServer("127.0.0.1", args.port, "")
    addon.BRIDGE_SERVER = bridge
    bridge.start()
    args.ready_file.write_text("ready", encoding="utf-8")
    print(f"BLENDER_MCP_BRIDGE_READY=127.0.0.1:{args.port}", flush=True)

    deadline = time.monotonic() + args.timeout
    try:
        while time.monotonic() < deadline and not args.stop_file.exists():
            addon._drain_request_queue()
            time.sleep(0.02)
    finally:
        bridge.stop()
        args.ready_file.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
