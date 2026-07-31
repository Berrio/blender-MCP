"""Run inside Blender to verify the add-on against the real bpy API."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy


def repository_root() -> Path:
    script = Path(__file__).resolve()
    return script.parents[1]


def load_addon():
    addon_root = repository_root() / "blender_addon"
    sys.path.insert(0, str(addon_root))
    import blender_mcp_bridge

    return blender_mcp_bridge


def create_test_character() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    bpy.ops.object.armature_add(enter_editmode=False, location=(0, 0, 0))
    armature = bpy.context.object
    armature.name = "HeroRig"
    armature.data.name = "HeroRigData"

    mesh_data = bpy.data.meshes.new("HeroMeshData")
    vertices = [
        (-0.35, -0.2, 0.0),
        (0.35, -0.2, 0.0),
        (0.35, 0.2, 0.0),
        (-0.35, 0.2, 0.0),
        (-0.35, -0.2, 1.8),
        (0.35, -0.2, 1.8),
        (0.35, 0.2, 1.8),
        (-0.35, 0.2, 1.8),
    ]
    faces = [
        (0, 1, 2, 3),
        (4, 7, 6, 5),
        (0, 4, 5, 1),
        (1, 5, 6, 2),
        (2, 6, 7, 3),
        (4, 0, 3, 7),
    ]
    mesh_data.from_pydata(vertices, [], faces)
    mesh_data.update()
    mesh_object = bpy.data.objects.new("Hero", mesh_data)
    bpy.context.collection.objects.link(mesh_object)
    mesh_object.parent = armature
    modifier = mesh_object.modifiers.new(name="HeroRig", type="ARMATURE")
    modifier.object = armature
    weights = mesh_object.vertex_groups.new(name="Bone")
    weights.add(list(range(len(vertices))), 1.0, "REPLACE")

    material = bpy.data.materials.new("HeroMaterial")
    material.diffuse_color = (0.12, 0.42, 0.32, 1.0)
    mesh_data.materials.append(material)

    for name in ("Idle", "Walk", "Run", "Attack", "Dodge", "Hit", "Death"):
        bpy.data.actions.new(name=name)

    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)


def main() -> None:
    addon = load_addon()
    create_test_character()
    status = addon._dispatch("ping", {})
    summary = addon._dispatch("scene_summary", {})
    validation = addon._dispatch(
        "validate_character",
        {
            "armature_name": "HeroRig",
            "required_actions": ["idle", "walk", "run", "attack", "dodge", "hit", "death"],
            "triangle_budget": 100,
            "material_budget": 2,
        },
    )
    normalization_plan = addon._dispatch(
        "normalize_character",
        {"armature_name": "HeroRig", "target_height_m": 1.9, "dry_run": True},
    )
    normalization = addon._dispatch(
        "normalize_character",
        {
            "armature_name": "HeroRig",
            "target_height_m": 1.9,
            "dry_run": False,
            "create_checkpoint": False,
        },
    )
    rename_plan = addon._dispatch(
        "rename_actions",
        {"mapping": {"Attack": "AttackLight"}, "dry_run": True},
    )
    renames = addon._dispatch(
        "rename_actions",
        {
            "mapping": {"Attack": "AttackLight"},
            "dry_run": False,
            "create_checkpoint": False,
        },
    )
    artifact_dir = repository_root() / "artifacts"
    artifact_dir.mkdir(exist_ok=True)
    export_path = artifact_dir / "integration-character.glb"
    export_result = addon._dispatch(
        "export_character_glb",
        {
            "filepath": str(export_path),
            "armature_name": "HeroRig",
            "include_animations": False,
            "dry_run": False,
        },
    )
    if not validation["valid"]:
        raise RuntimeError(f"Character validation failed: {validation}")
    if normalization_plan["executed"] or not normalization["executed"]:
        raise RuntimeError("Normalization dry-run or execution contract failed.")
    if abs(normalization["bounds_after"]["height"] - 1.9) > 0.001:
        raise RuntimeError(f"Normalization produced wrong height: {normalization['bounds_after']}")
    if rename_plan["executed"] or not renames["executed"] or bpy.data.actions.get("AttackLight") is None:
        raise RuntimeError("Action rename dry-run or execution contract failed.")
    if not export_path.is_file() or export_path.stat().st_size == 0:
        raise RuntimeError("Blender integration did not create a GLB.")
    report = {
        "status": "ok",
        "blender": status["blender_version"],
        "objects": summary["objects"],
        "triangles": validation["triangles"],
        "normalized_height_m": normalization["bounds_after"]["height"],
        "renamed_action": "AttackLight",
        "glb": str(export_path),
        "glb_bytes": export_result["bytes"],
    }
    print("BLENDER_MCP_INTEGRATION=" + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
