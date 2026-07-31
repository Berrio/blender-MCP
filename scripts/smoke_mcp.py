from __future__ import annotations

import asyncio
import json
import os
import socket
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def structured_payload(result) -> dict:
    if result.structuredContent:
        return result.structuredContent
    for item in result.content:
        if getattr(item, "type", None) == "text":
            parsed = json.loads(item.text)
            if isinstance(parsed, dict):
                return parsed
    raise RuntimeError(f"Tool returned no structured object: {result.content}")


@contextmanager
def fake_blender_bridge() -> Iterator[int]:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(8)
    listener.settimeout(0.2)
    port = listener.getsockname()[1]
    running = True

    def serve() -> None:
        while running:
            try:
                connection, _address = listener.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            with connection:
                payload = b""
                while not payload.endswith(b"\n"):
                    chunk = connection.recv(65536)
                    if not chunk:
                        break
                    payload += chunk
                request = json.loads(payload)
                action = request["action"]
                if action == "ping":
                    result = {
                        "addon": "Mock Blender MCP Bridge",
                        "protocol_version": "1.0",
                        "blender_version": "4.5-test",
                        "actions": ["ping", "scene_summary"],
                    }
                elif action == "scene_summary":
                    result = {
                        "scene": "SmokeTest",
                        "objects": 2,
                        "armatures": ["HeroRig"],
                        "meshes": ["Hero"],
                    }
                else:
                    result = {"mocked": True, "action": action}
                response = {
                    "id": request["id"],
                    "version": "1.0",
                    "ok": True,
                    "result": result,
                    "error": None,
                }
                connection.sendall(json.dumps(response).encode() + b"\n")

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield port
    finally:
        running = False
        listener.close()
        thread.join(timeout=2)


async def smoke(port: int) -> dict:
    env = os.environ.copy()
    env["BLENDER_MCP_PORT"] = str(port)
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "blender_mcp"],
        env=env,
    )
    async with (
        stdio_client(parameters) as (read_stream, write_stream),
        ClientSession(read_stream, write_stream) as session,
    ):
        await session.initialize()
        listed = await session.list_tools()
        names = sorted(tool.name for tool in listed.tools)
        status = await session.call_tool("blender_status", {})
        if status.isError:
            raise RuntimeError(f"blender_status failed: {status.content}")
        status_payload = structured_payload(status)
        if not status_payload.get("connected"):
            raise RuntimeError(f"MCP did not connect to the simulated Blender bridge: {status.content}")
        scene = await session.call_tool("blender_scene_summary", {})
        scene_payload = structured_payload(scene)
        if scene.isError or scene_payload.get("scene") != "SmokeTest":
            raise RuntimeError(f"Scene summary did not cross both protocol layers: {scene.content}")
        expected = {
            "blender_status",
            "blender_scene_summary",
            "blender_list_objects",
            "blender_validate_character",
            "blender_import_asset",
            "blender_create_humanoid_character",
            "blender_normalize_character",
            "blender_rename_actions",
            "blender_export_character_glb",
        }
        missing = sorted(expected - set(names))
        if missing:
            raise RuntimeError(f"Missing MCP tools: {missing}")
        return {
            "status": "ok",
            "bridge": "connected",
            "scene": scene_payload["scene"],
            "tool_count": len(names),
            "tools": names,
        }


if __name__ == "__main__":
    with fake_blender_bridge() as bridge_port:
        print(json.dumps(asyncio.run(smoke(bridge_port)), indent=2))
