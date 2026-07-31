from __future__ import annotations

import json
import socket
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from blender_mcp.bridge import BlenderBridgeClient, BridgeOperationError
from blender_mcp.config import Settings
from blender_mcp.contracts import BRIDGE_PROTOCOL_VERSION


@contextmanager
def fake_bridge(result: Any = None, error: dict[str, Any] | None = None) -> Iterator[int]:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]

    def serve() -> None:
        try:
            connection, _address = listener.accept()
            with connection:
                payload = b""
                while not payload.endswith(b"\n"):
                    payload += connection.recv(65536)
                request = json.loads(payload)
                response = {
                    "id": request["id"],
                    "version": BRIDGE_PROTOCOL_VERSION,
                    "ok": error is None,
                    "result": result if error is None else None,
                    "error": error,
                }
                connection.sendall(json.dumps(response).encode() + b"\n")
        finally:
            listener.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield port
    finally:
        thread.join(timeout=2)


def settings(port: int, workspace: Path) -> Settings:
    return Settings(port=port, timeout_seconds=2, workspace_roots=(workspace,))


def test_bridge_round_trip(tmp_path: Path) -> None:
    with fake_bridge(result={"blender_version": "4.5.0"}) as port:
        client = BlenderBridgeClient(settings(port, tmp_path))
        assert client.request("ping") == {"blender_version": "4.5.0"}


def test_bridge_preserves_operation_error(tmp_path: Path) -> None:
    error = {"code": "armature_not_found", "message": "No armature", "details": {"count": 0}}
    with fake_bridge(error=error) as port:
        client = BlenderBridgeClient(settings(port, tmp_path))
        with pytest.raises(BridgeOperationError) as raised:
            client.request("validate_character")
    assert raised.value.code == "armature_not_found"
    assert raised.value.details == {"count": 0}
