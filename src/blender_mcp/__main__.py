from __future__ import annotations

import argparse

from .server import mcp


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Berrio Blender MCP server.")
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default="stdio",
        help="MCP transport (default: stdio).",
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP host when using streamable-http.")
    parser.add_argument("--port", type=int, default=8000, help="HTTP port when using streamable-http.")
    args = parser.parse_args()
    if args.transport == "streamable-http":
        if args.host not in {"127.0.0.1", "localhost", "::1"}:
            parser.error("HTTP transport is restricted to loopback hosts in v0.1.")
        mcp.settings.host = args.host
        mcp.settings.port = args.port
    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
