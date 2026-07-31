"""Environment configuration and filesystem policy."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


class PathPolicyError(ValueError):
    """Raised when a requested path escapes configured workspace roots."""


@dataclass(frozen=True, slots=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 9876
    token: str = ""
    timeout_seconds: float = 8.0
    max_message_bytes: int = 4 * 1024 * 1024
    workspace_roots: tuple[Path, ...] = (Path.cwd(),)

    @classmethod
    def from_env(cls) -> Settings:
        roots_value = os.getenv("BLENDER_MCP_WORKSPACE_ROOTS", "").strip()
        roots = tuple(
            Path(item).expanduser().resolve() for item in roots_value.split(os.pathsep) if item.strip()
        ) or (Path.cwd().resolve(),)
        return cls(
            host=os.getenv("BLENDER_MCP_HOST", "127.0.0.1"),
            port=int(os.getenv("BLENDER_MCP_PORT", "9876")),
            token=os.getenv("BLENDER_MCP_TOKEN", ""),
            timeout_seconds=float(os.getenv("BLENDER_MCP_TIMEOUT_SECONDS", "8")),
            max_message_bytes=int(os.getenv("BLENDER_MCP_MAX_MESSAGE_BYTES", str(4 * 1024 * 1024))),
            workspace_roots=roots,
        )

    def validate(self) -> None:
        if self.host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("The Blender bridge must bind to a loopback host.")
        if not 1 <= self.port <= 65535:
            raise ValueError("BLENDER_MCP_PORT must be between 1 and 65535.")
        if self.timeout_seconds <= 0:
            raise ValueError("BLENDER_MCP_TIMEOUT_SECONDS must be positive.")


class PathGuard:
    def __init__(self, roots: tuple[Path, ...]):
        self.roots = tuple(root.expanduser().resolve() for root in roots)
        if not self.roots:
            raise ValueError("At least one workspace root is required.")

    def resolve_input(self, value: str, *, extensions: set[str] | None = None) -> Path:
        path = self._resolve(value)
        if not path.is_file():
            raise PathPolicyError(f"Input file does not exist: {path}")
        self._check_extension(path, extensions)
        return path

    def resolve_output(self, value: str, *, extensions: set[str] | None = None) -> Path:
        path = self._resolve(value)
        self._check_extension(path, extensions)
        if not path.parent.exists():
            raise PathPolicyError(f"Output directory does not exist: {path.parent}")
        return path

    def _resolve(self, value: str) -> Path:
        if not value.strip():
            raise PathPolicyError("Path cannot be empty.")
        candidate = Path(value).expanduser()
        if not candidate.is_absolute():
            candidate = self.roots[0] / candidate
        candidate = candidate.resolve()
        if not any(candidate == root or candidate.is_relative_to(root) for root in self.roots):
            allowed = ", ".join(str(root) for root in self.roots)
            raise PathPolicyError(f"Path is outside allowed roots ({allowed}): {candidate}")
        return candidate

    @staticmethod
    def _check_extension(path: Path, extensions: set[str] | None) -> None:
        if extensions and path.suffix.lower() not in extensions:
            expected = ", ".join(sorted(extensions))
            raise PathPolicyError(f"Unsupported file type {path.suffix!r}; expected one of: {expected}")
