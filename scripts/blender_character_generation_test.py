"""Run inside Blender to generate, validate, export, and render the Ether Forger."""

from __future__ import annotations

import argparse
import json
import sys
from contextlib import suppress
from pathlib import Path

import bpy
from mathutils import Vector


def repository_root() -> Path:
    return Path(__file__).resolve().parents[1]


def load_addon():
    sys.path.insert(0, str(repository_root() / "blender_addon"))
    import blender_mcp_bridge

    return blender_mcp_bridge


def parse_args() -> argparse.Namespace:
    arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="EtherForger")
    parser.add_argument("--archetype", choices=("ether-forger", "ether-forger-v2"), default="ether-forger")
    parser.add_argument("--output-stem", default="ether-forger")
    parser.add_argument("--triangle-budget", type=int, default=60_000)
    return parser.parse_args(arguments)


def reset_file() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for action in tuple(bpy.data.actions):
        bpy.data.actions.remove(action)
    for collection in tuple(bpy.data.collections):
        if collection.name != bpy.context.scene.collection.name:
            with suppress(RuntimeError):
                bpy.data.collections.remove(collection)


def add_preview_stage(preview_path: Path) -> None:
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "PreviewGround"
    ground_material = bpy.data.materials.new("PreviewGroundMaterial")
    ground_material.diffuse_color = (0.012, 0.028, 0.022, 1)
    ground.data.materials.append(ground_material)

    bpy.ops.object.light_add(type="AREA", location=(-3.4, -4.2, 5.4))
    key = bpy.context.object
    key.name = "PreviewKey"
    key.data.energy = 900
    key.data.shape = "DISK"
    key.data.size = 4.0
    key.data.color = (0.62, 1.0, 0.82)

    bpy.ops.object.light_add(type="AREA", location=(3.2, 1.5, 3.4))
    rim = bpy.context.object
    rim.name = "PreviewRim"
    rim.data.energy = 1100
    rim.data.size = 3.0
    rim.data.color = (0.18, 0.62, 1.0)

    bpy.ops.object.camera_add(location=(3.3, -5.2, 2.45))
    camera = bpy.context.object
    camera.name = "PreviewCamera"
    camera.data.lens = 58
    direction = Vector((0, 0, 1.05)) - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = camera

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 640
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(preview_path)
    scene.render.film_transparent = False
    scene.world.color = (0.006, 0.012, 0.009)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    args = parse_args()
    addon = load_addon()
    reset_file()
    artifact_dir = repository_root() / "artifacts"
    artifact_dir.mkdir(exist_ok=True)
    blend_path = artifact_dir / f"{args.output_stem}.blend"
    glb_path = artifact_dir / f"{args.output_stem}.glb"
    preview_path = artifact_dir / f"{args.output_stem}-preview.png"

    plan = addon._dispatch(
        "create_humanoid_character",
        {
            "name": args.name,
            "archetype": args.archetype,
            "height_m": 1.9,
            "blend_filepath": str(blend_path),
            "dry_run": True,
            "create_checkpoint": False,
        },
    )
    created = addon._dispatch(
        "create_humanoid_character",
        {
            "name": args.name,
            "archetype": args.archetype,
            "height_m": 1.9,
            "blend_filepath": str(blend_path),
            "dry_run": False,
            "create_checkpoint": False,
        },
    )
    validation = addon._dispatch(
        "validate_character",
        {
            "armature_name": created["created"]["armature"],
            "required_actions": ["idle", "walk", "run", "attack", "dodge", "hit", "death"],
            "triangle_budget": args.triangle_budget,
            "material_budget": 12,
        },
    )
    export = addon._dispatch(
        "export_character_glb",
        {
            "filepath": str(glb_path),
            "armature_name": created["created"]["armature"],
            "include_animations": True,
            "dry_run": False,
        },
    )
    add_preview_stage(preview_path)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    if plan["executed"] or not created["executed"]:
        raise RuntimeError("Character generation did not respect its dry-run contract.")
    if not validation["valid"]:
        raise RuntimeError(f"Generated character failed validation: {validation}")
    if abs(float(validation["bounds"]["height"]) - 1.9) > 0.002:
        raise RuntimeError(f"Generated height is not 1.9 m: {validation['bounds']}")
    if not glb_path.is_file() or not preview_path.is_file():
        raise RuntimeError("Character artifacts were not produced.")

    report = {
        "status": "ok",
        "archetype": args.archetype,
        "blender": bpy.app.version_string,
        "armature": validation["armature"],
        "bones": validation["bones"],
        "meshes": len(validation["meshes"]),
        "triangles": validation["triangles"],
        "materials": len(validation["materials"]),
        "actions": validation["actions"],
        "height_m": validation["bounds"]["height"],
        "blend": str(blend_path),
        "glb": str(glb_path),
        "glb_bytes": export["bytes"],
        "preview": str(preview_path),
    }
    print("BLENDER_CHARACTER_GENERATION=" + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
