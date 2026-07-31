"""Synchronous, bounded client for the loopback Blender add-on bridge."""

from __future__ import annotations

import socket
import uuid
from typing import Any

from .config import Settings
from .contracts import BridgeRequest, BridgeResponse


class BridgeUnavailableError(ConnectionError):
    """The Blender add-on is not listening."""


class BridgeProtocolError(RuntimeError):
    """The bridge returned malformed or mismatched data."""


class BridgeOperationError(RuntimeError):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.details = details or {}


class BlenderBridgeClient:
    def __init__(self, settings: Settings):
        settings.validate()
        self.settings = settings

    def request(self, action: str, params: dict[str, Any] | None = None) -> Any:
        request = BridgeRequest(
            id=uuid.uuid4().hex,
            action=action,
            params=params or {},
            token=self.settings.token,
        )
        payload = request.model_dump_json().encode("utf-8") + b"\n"
        if len(payload) > self.settings.max_message_bytes:
            raise BridgeProtocolError("Request exceeds the configured message limit.")

        try:
            with socket.create_connection(
                (self.settings.host, self.settings.port),
                timeout=self.settings.timeout_seconds,
            ) as connection:
                connection.settimeout(self.settings.timeout_seconds)
                connection.sendall(payload)
                raw = self._receive_line(connection)
        except (ConnectionError, OSError, TimeoutError) as exc:
            raise BridgeUnavailableError(
                f"Blender bridge is unavailable at {self.settings.host}:{self.settings.port}."
            ) from exc

        try:
            response = BridgeResponse.model_validate_json(raw)
        except ValueError as exc:
            raise BridgeProtocolError("Blender returned an invalid bridge response.") from exc
        if response.id != request.id:
            raise BridgeProtocolError("Blender response id does not match the request id.")
        if not response.ok:
            if response.error is None:
                raise BridgeProtocolError("Blender rejected the request without an error payload.")
            raise BridgeOperationError(
                response.error.code,
                response.error.message,
                response.error.details,
            )
        return response.result

    def _receive_line(self, connection: socket.socket) -> bytes:
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = connection.recv(min(65536, self.settings.max_message_bytes - total + 1))
            if not chunk:
                raise BridgeProtocolError("Blender closed the connection before returning a response.")
            newline = chunk.find(b"\n")
            if newline >= 0:
                chunks.append(chunk[:newline])
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > self.settings.max_message_bytes:
                raise BridgeProtocolError("Blender response exceeds the configured message limit.")
        return b"".join(chunks)
