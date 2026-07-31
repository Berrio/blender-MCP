"""Versioned wire contracts shared by the MCP server and its tests."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

BRIDGE_PROTOCOL_VERSION = "1.0"


class BridgeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    version: Literal["1.0"] = BRIDGE_PROTOCOL_VERSION
    action: str = Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")
    params: dict[str, Any] = Field(default_factory=dict)
    token: str = Field(default="", max_length=512)


class BridgeError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class BridgeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    version: Literal["1.0"] = BRIDGE_PROTOCOL_VERSION
    ok: bool
    result: dict[str, Any] | list[Any] | str | int | float | bool | None = None
    error: BridgeError | None = None


MUTATING_ACTIONS = frozenset(
    {
        "import_asset",
        "create_humanoid_character",
        "normalize_character",
        "rename_actions",
        "export_character_glb",
    }
)

SUPPORTED_ACTIONS = frozenset(
    {
        "ping",
        "scene_summary",
        "list_objects",
        "validate_character",
        *MUTATING_ACTIONS,
    }
)
