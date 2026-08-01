from __future__ import annotations

from pathlib import Path
from typing import Any

from blender_mcp.config import Settings
from blender_mcp.service import BlenderService


class RecordingClient:
    def __init__(self, result: dict[str, Any] | None = None):
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.result = result or {"ok": True}

    def request(self, action: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self.calls.append((action, params or {}))
        return self.result


def service(tmp_path: Path, client: RecordingClient) -> BlenderService:
    return BlenderService(Settings(workspace_roots=(tmp_path,)), client=client)  # type: ignore[arg-type]


def test_import_defaults_to_dry_run(tmp_path: Path) -> None:
    asset = tmp_path / "hero.fbx"
    asset.write_bytes(b"fbx")
    client = RecordingClient()
    service(tmp_path, client).import_asset(str(asset))
    action, params = client.calls[0]
    assert action == "import_asset"
    assert params["dry_run"] is True
    assert params["create_checkpoint"] is True


def test_export_requires_glb_and_stays_in_workspace(tmp_path: Path) -> None:
    client = RecordingClient()
    destination = tmp_path / "hero.glb"
    service(tmp_path, client).export_glb(str(destination), armature_name="HeroRig")
    action, params = client.calls[0]
    assert action == "export_character_glb"
    assert params["filepath"] == str(destination.resolve())
    assert params["dry_run"] is True


def test_validation_has_game_action_defaults(tmp_path: Path) -> None:
    client = RecordingClient()
    service(tmp_path, client).validate_character()
    _action, params = client.calls[0]
    assert params["required_actions"] == ["idle", "walk", "run", "attack", "dodge", "hit", "death"]


def test_character_generation_defaults_to_dry_run_and_guards_blend_path(tmp_path: Path) -> None:
    client = RecordingClient()
    destination = tmp_path / "ether-forger.blend"

    service(tmp_path, client).create_humanoid_character(
        "EtherForger",
        height_m=1.9,
        blend_filepath=str(destination),
    )

    action, params = client.calls[0]
    assert action == "create_humanoid_character"
    assert params == {
        "name": "EtherForger",
        "archetype": "ether-forger",
        "height_m": 1.9,
        "blend_filepath": str(destination.resolve()),
        "dry_run": True,
        "create_checkpoint": True,
    }


def test_character_generation_accepts_semirealistic_v2(tmp_path: Path) -> None:
    client = RecordingClient()
    destination = tmp_path / "ether-forger-v2.blend"

    service(tmp_path, client).create_humanoid_character(
        "EtherForgerV2",
        archetype="ether-forger-v2",
        height_m=1.9,
        blend_filepath=str(destination),
        dry_run=False,
        create_checkpoint=False,
    )

    action, params = client.calls[0]
    assert action == "create_humanoid_character"
    assert params["archetype"] == "ether-forger-v2"
    assert params["dry_run"] is False
    assert params["create_checkpoint"] is False
