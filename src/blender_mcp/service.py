"""Application service enforcing policy before requests reach Blender."""

from __future__ import annotations

import re
from typing import Any

from .bridge import BlenderBridgeClient, BridgeOperationError, BridgeUnavailableError
from .config import PathGuard, Settings

IMPORT_EXTENSIONS = {".fbx", ".glb", ".gltf", ".obj"}
EXPORT_EXTENSIONS = {".glb"}
BLEND_EXTENSIONS = {".blend"}
SUPPORTED_ARCHETYPES = {"ether-forger", "ether-forger-v2"}
DEFAULT_REQUIRED_ACTIONS = ["idle", "walk", "run", "attack", "dodge", "hit", "death"]


class BlenderService:
    def __init__(self, settings: Settings | None = None, client: BlenderBridgeClient | None = None):
        self.settings = settings or Settings.from_env()
        self.settings.validate()
        self.client = client or BlenderBridgeClient(self.settings)
        self.paths = PathGuard(self.settings.workspace_roots)

    def status(self) -> dict[str, Any]:
        try:
            result = self.client.request("ping")
            return {
                "connected": True,
                "endpoint": f"{self.settings.host}:{self.settings.port}",
                "authenticated": bool(self.settings.token),
                "bridge": result,
            }
        except BridgeUnavailableError as exc:
            return {
                "connected": False,
                "endpoint": f"{self.settings.host}:{self.settings.port}",
                "authenticated": bool(self.settings.token),
                "message": str(exc),
            }

    def scene_summary(self) -> dict[str, Any]:
        return self._request("scene_summary")

    def list_objects(self, object_type: str | None = None, limit: int = 200) -> dict[str, Any]:
        return self._request("list_objects", {"object_type": object_type, "limit": min(max(limit, 1), 1000)})

    def validate_character(
        self,
        armature_name: str | None = None,
        required_actions: list[str] | None = None,
        triangle_budget: int = 60_000,
        material_budget: int = 12,
    ) -> dict[str, Any]:
        return self._request(
            "validate_character",
            {
                "armature_name": armature_name,
                "required_actions": required_actions or DEFAULT_REQUIRED_ACTIONS,
                "triangle_budget": max(1, triangle_budget),
                "material_budget": max(1, material_budget),
            },
        )

    def import_asset(
        self,
        filepath: str,
        *,
        dry_run: bool = True,
        create_checkpoint: bool = True,
    ) -> dict[str, Any]:
        source = self.paths.resolve_input(filepath, extensions=IMPORT_EXTENSIONS)
        return self._request(
            "import_asset",
            {
                "filepath": str(source),
                "dry_run": dry_run,
                "create_checkpoint": create_checkpoint,
            },
        )

    def create_humanoid_character(
        self,
        name: str = "EtherForger",
        *,
        archetype: str = "ether-forger",
        height_m: float = 1.9,
        blend_filepath: str | None = None,
        dry_run: bool = True,
        create_checkpoint: bool = True,
    ) -> dict[str, Any]:
        clean_name = name.strip()
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]{1,47}", clean_name):
            raise ValueError(
                "name must start with a letter and contain 2-48 letters, digits, spaces, "
                "underscores, or dashes."
            )
        if archetype not in SUPPORTED_ARCHETYPES:
            choices = ", ".join(sorted(SUPPORTED_ARCHETYPES))
            raise ValueError(f"archetype must be one of: {choices}.")
        if not 1.4 <= height_m <= 2.4:
            raise ValueError("height_m must be between 1.4 and 2.4 meters.")
        destination = (
            str(self.paths.resolve_output(blend_filepath, extensions=BLEND_EXTENSIONS))
            if blend_filepath
            else None
        )
        return self._request(
            "create_humanoid_character",
            {
                "name": clean_name,
                "archetype": archetype,
                "height_m": height_m,
                "blend_filepath": destination,
                "dry_run": dry_run,
                "create_checkpoint": create_checkpoint,
            },
        )

    def normalize_character(
        self,
        armature_name: str | None = None,
        *,
        target_height_m: float = 1.8,
        center_xy: bool = True,
        place_on_ground: bool = True,
        dry_run: bool = True,
        create_checkpoint: bool = True,
    ) -> dict[str, Any]:
        if not 0.2 <= target_height_m <= 20:
            raise ValueError("target_height_m must be between 0.2 and 20 meters.")
        return self._request(
            "normalize_character",
            {
                "armature_name": armature_name,
                "target_height_m": target_height_m,
                "center_xy": center_xy,
                "place_on_ground": place_on_ground,
                "dry_run": dry_run,
                "create_checkpoint": create_checkpoint,
            },
        )

    def rename_actions(
        self,
        mapping: dict[str, str],
        *,
        dry_run: bool = True,
        create_checkpoint: bool = True,
    ) -> dict[str, Any]:
        clean_mapping = {
            old.strip(): new.strip() for old, new in mapping.items() if old.strip() and new.strip()
        }
        if not clean_mapping:
            raise ValueError("mapping must contain at least one non-empty action rename.")
        return self._request(
            "rename_actions",
            {
                "mapping": clean_mapping,
                "dry_run": dry_run,
                "create_checkpoint": create_checkpoint,
            },
        )

    def export_glb(
        self,
        filepath: str,
        armature_name: str | None = None,
        *,
        include_animations: bool = True,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        destination = self.paths.resolve_output(filepath, extensions=EXPORT_EXTENSIONS)
        return self._request(
            "export_character_glb",
            {
                "filepath": str(destination),
                "armature_name": armature_name,
                "include_animations": include_animations,
                "dry_run": dry_run,
            },
        )

    def _request(self, action: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            result = self.client.request(action, params)
        except BridgeOperationError:
            raise
        if not isinstance(result, dict):
            raise TypeError(f"Expected a structured result from {action}, received {type(result).__name__}.")
        return result
