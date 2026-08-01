from pathlib import Path

from blender_mcp.addon_package import build_addon


def test_addon_source_compiles() -> None:
    repository = Path(__file__).resolve().parents[1]
    source_root = repository / "blender_addon" / "blender_mcp_bridge"
    for source in source_root.glob("*.py"):
        compile(source.read_text(encoding="utf-8"), str(source), "exec")


def test_addon_zip_has_installable_layout(tmp_path: Path) -> None:
    repository = Path(__file__).resolve().parents[1]
    destination = build_addon(repository / "blender_addon" / "blender_mcp_bridge", tmp_path / "addon.zip")
    assert destination.is_file()
    import zipfile

    with zipfile.ZipFile(destination) as archive:
        assert "blender_mcp_bridge/__init__.py" in archive.namelist()
        assert "blender_mcp_bridge/character_factory.py" in archive.namelist()
        assert "blender_mcp_bridge/character_factory_v2.py" in archive.namelist()
