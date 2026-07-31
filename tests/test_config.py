from pathlib import Path

import pytest

from blender_mcp.config import PathGuard, PathPolicyError, Settings


def test_settings_reject_non_loopback_host(tmp_path: Path) -> None:
    settings = Settings(host="0.0.0.0", workspace_roots=(tmp_path,))
    with pytest.raises(ValueError, match="loopback"):
        settings.validate()


def test_path_guard_accepts_relative_input_inside_workspace(tmp_path: Path) -> None:
    asset = tmp_path / "assets" / "hero.fbx"
    asset.parent.mkdir()
    asset.write_bytes(b"fbx")
    guard = PathGuard((tmp_path,))
    assert guard.resolve_input("assets/hero.fbx", extensions={".fbx"}) == asset.resolve()


def test_path_guard_rejects_escape(tmp_path: Path) -> None:
    guard = PathGuard((tmp_path / "workspace",))
    with pytest.raises(PathPolicyError, match="outside allowed roots"):
        guard.resolve_output(str(tmp_path / "export.glb"), extensions={".glb"})


def test_path_guard_rejects_wrong_extension(tmp_path: Path) -> None:
    target = tmp_path / "character.exe"
    target.write_bytes(b"not a model")
    guard = PathGuard((tmp_path,))
    with pytest.raises(PathPolicyError, match="Unsupported file type"):
        guard.resolve_input(str(target), extensions={".fbx", ".glb"})
