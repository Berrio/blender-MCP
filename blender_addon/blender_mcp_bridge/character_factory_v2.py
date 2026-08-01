"""Semirealistic, deterministic Ether Forger V2 character factory.

The factory intentionally uses only Blender primitives and allowlisted code that
ships with the add-on.  It creates an original, game-sized asset without
downloading or executing third-party models or scripts.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import bpy

from .character_factory import (
    ACTION_NAMES,
    _bind,
    _box,
    _cone,
    _create_actions,
    _ellipsoid,
    _limb,
    _material,
    _mesh_height,
    _move_to_collection,
)


def create_ether_forger_v2(name: str, height_m: float) -> dict[str, Any]:
    """Create a detailed semirealistic humanoid for a top-down action RPG."""
    prefix = name.replace(" ", "_")
    collection_name = f"MCP_{prefix}"
    if bpy.data.collections.get(collection_name):
        raise ValueError(f"A generated character named {name!r} already exists.")
    if any(bpy.data.actions.get(action_name) for action_name in ACTION_NAMES):
        raise ValueError("Canonical character actions already exist in this Blender file.")

    collection = bpy.data.collections.new(collection_name)
    bpy.context.scene.collection.children.link(collection)
    materials = _create_v2_materials(prefix)
    armature = _create_v2_armature(prefix, collection)
    _create_anatomy(prefix, armature, collection, materials)
    _create_face_and_hair(prefix, armature, collection, materials)
    _create_costume(prefix, armature, collection, materials)
    _create_actions(armature)

    meshes = [obj for obj in collection.objects if obj.type == "MESH"]
    current_height = _mesh_height(meshes)
    scale = height_m / current_height
    armature.scale = (scale, scale, scale)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature

    triangles = 0
    vertices = 0
    for obj in meshes:
        obj.data.calc_loop_triangles()
        triangles += len(obj.data.loop_triangles)
        vertices += len(obj.data.vertices)
    return {
        "armature": armature.name,
        "collection": collection.name,
        "archetype": "ether-forger-v2",
        "quality": "semirealistic-game",
        "meshes": len(meshes),
        "bones": len(armature.data.bones),
        "vertices": vertices,
        "triangles": triangles,
        "materials": sorted(material.name for material in materials.values()),
        "actions": list(ACTION_NAMES),
        "height_m": height_m,
    }


def _create_v2_materials(prefix: str) -> dict[str, Any]:
    materials = {
        "skin": _material(f"{prefix}_Skin", (0.43, 0.215, 0.125, 1), 0.58),
        "skin_detail": _material(f"{prefix}_SkinDetail", (0.30, 0.105, 0.062, 1), 0.62),
        "cloth": _material(f"{prefix}_ForestCloth", (0.018, 0.105, 0.082, 1), 0.9),
        "cloth_light": _material(f"{prefix}_AgedTealCloth", (0.025, 0.20, 0.18, 1), 0.86),
        "cloth_dark": _material(f"{prefix}_Undercloth", (0.018, 0.025, 0.024, 1), 0.94),
        "leather": _material(f"{prefix}_WornLeather", (0.105, 0.038, 0.015, 1), 0.72),
        "metal": _material(f"{prefix}_AgedSteel", (0.20, 0.25, 0.24, 1), 0.26, 0.82),
        "metal_dark": _material(f"{prefix}_BlackenedSteel", (0.045, 0.060, 0.058, 1), 0.31, 0.88),
        "accent": _material(
            f"{prefix}_Ether", (0.015, 0.72, 0.79, 1), 0.20, 0.24, emission=(0.01, 0.9, 1.0, 1)
        ),
        "hair": _material(f"{prefix}_Hair", (0.025, 0.014, 0.009, 1), 0.78),
        "eye": _material(f"{prefix}_Sclera", (0.66, 0.69, 0.62, 1), 0.24),
        "iris": _material(f"{prefix}_Iris", (0.028, 0.22, 0.19, 1), 0.18),
    }
    for key in ("skin", "cloth", "cloth_light", "leather", "metal"):
        _add_micro_surface(
            materials[key], scale={"skin": 34, "cloth": 75, "cloth_light": 68, "leather": 18, "metal": 9}[key]
        )
    return materials


def _add_micro_surface(material, scale: float) -> None:
    """Add restrained procedural roughness for Blender renders; scalar PBR stays export-safe."""
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled = nodes.get("Principled BSDF")
    if not principled:
        return
    noise = nodes.new("ShaderNodeTexNoise")
    noise.name = "MCP Micro Surface"
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 3.0
    noise.inputs["Roughness"].default_value = 0.72
    bump = nodes.new("ShaderNodeBump")
    bump.name = "MCP Micro Bump"
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.025
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], principled.inputs["Normal"])


def _create_v2_armature(prefix: str, collection):
    data = bpy.data.armatures.new(f"{prefix}_RigData")
    armature = bpy.data.objects.new(f"{prefix}_Rig", data)
    collection.objects.link(armature)
    armature.show_in_front = True
    armature["mcp_forward_axis"] = "-Y"
    armature["mcp_archetype"] = "ether-forger-v2"
    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    bones: dict[str, Any] = {}

    def add(
        bone_name: str,
        head: tuple[float, float, float],
        tail: tuple[float, float, float],
        parent: str | None = None,
        connected: bool = False,
    ) -> None:
        bone = data.edit_bones.new(bone_name)
        bone.head = head
        bone.tail = tail
        if parent:
            bone.parent = bones[parent]
            bone.use_connect = connected
        bones[bone_name] = bone

    add("Root", (0, 0, 0.02), (0, 0, 0.16))
    add("Hips", (0, 0, 0.93), (0, 0, 1.07), "Root")
    add("Spine", (0, 0, 1.05), (0, 0, 1.25), "Hips")
    add("Spine2", (0, 0, 1.25), (0, 0, 1.40), "Spine", True)
    add("Chest", (0, 0, 1.40), (0, 0, 1.54), "Spine2", True)
    add("Neck", (0, 0, 1.54), (0, 0, 1.65), "Chest", True)
    add("Head", (0, 0, 1.65), (0, 0, 1.89), "Neck", True)

    for side, sign in (("L", -1), ("R", 1)):
        add(f"clavicle.{side}", (0.03 * sign, 0, 1.51), (0.22 * sign, 0, 1.50), "Chest")
        add(f"upper_arm.{side}", (0.22 * sign, 0, 1.50), (0.43 * sign, 0, 1.30), f"clavicle.{side}")
        add(
            f"upper_arm_twist.{side}",
            (0.32 * sign, 0, 1.40),
            (0.43 * sign, 0, 1.30),
            f"upper_arm.{side}",
        )
        add(f"forearm.{side}", (0.43 * sign, 0, 1.30), (0.55 * sign, -0.01, 1.09), f"upper_arm.{side}", True)
        add(
            f"forearm_twist.{side}",
            (0.49 * sign, -0.005, 1.20),
            (0.55 * sign, -0.01, 1.09),
            f"forearm.{side}",
        )
        add(f"hand.{side}", (0.55 * sign, -0.01, 1.09), (0.61 * sign, -0.04, 1.00), f"forearm.{side}", True)
        add(f"thumb.01.{side}", (0.58 * sign, -0.045, 1.055), (0.64 * sign, -0.07, 1.02), f"hand.{side}")
        for finger, offset in (("index", -0.025), ("middle", -0.008), ("ring", 0.010), ("pinky", 0.027)):
            add(
                f"{finger}.01.{side}",
                (0.605 * sign, -0.045 + offset, 1.02),
                (0.625 * sign, -0.055 + offset, 0.955),
                f"hand.{side}",
            )
        add(f"thigh.{side}", (0.13 * sign, 0, 0.98), (0.14 * sign, 0, 0.58), "Hips")
        add(f"shin.{side}", (0.14 * sign, 0, 0.58), (0.14 * sign, 0, 0.17), f"thigh.{side}", True)
        add(f"foot.{side}", (0.14 * sign, 0, 0.17), (0.14 * sign, -0.25, 0.09), f"shin.{side}", True)
        add(f"toe.{side}", (0.14 * sign, -0.20, 0.09), (0.14 * sign, -0.31, 0.075), f"foot.{side}")

    add("coat.L", (-0.12, 0.05, 1.08), (-0.20, 0.11, 0.50), "Hips")
    add("coat.R", (0.12, 0.05, 1.08), (0.20, 0.11, 0.50), "Hips")
    bpy.ops.object.mode_set(mode="OBJECT")
    return armature


def _create_anatomy(prefix: str, armature, collection, m: Mapping[str, Any]) -> None:
    _ellipsoid(
        prefix,
        "Pelvis",
        (0, 0, 1.00),
        (0.235, 0.155, 0.18),
        m["cloth_dark"],
        "Hips",
        armature,
        collection,
        28,
        16,
    )
    _ellipsoid(
        prefix,
        "Waist",
        (0, 0, 1.18),
        (0.225, 0.145, 0.20),
        m["cloth_dark"],
        "Spine",
        armature,
        collection,
        28,
        16,
    )
    _ellipsoid(
        prefix,
        "Ribcage",
        (0, 0, 1.40),
        (0.315, 0.175, 0.27),
        m["cloth_dark"],
        "Chest",
        armature,
        collection,
        32,
        18,
    )
    _ellipsoid(
        prefix, "Neck", (0, 0, 1.61), (0.082, 0.078, 0.125), m["skin"], "Neck", armature, collection, 24, 14
    )
    _ellipsoid(
        prefix,
        "Cranium",
        (0, 0.006, 1.80),
        (0.135, 0.119, 0.175),
        m["skin"],
        "Head",
        armature,
        collection,
        32,
        20,
    )
    _ellipsoid(
        prefix,
        "Jaw",
        (0, -0.038, 1.716),
        (0.113, 0.105, 0.105),
        m["skin"],
        "Head",
        armature,
        collection,
        28,
        16,
    )

    for side, sign in (("L", -1), ("R", 1)):
        _ellipsoid(
            prefix,
            f"Deltoid.{side}",
            (0.275 * sign, 0, 1.475),
            (0.115, 0.11, 0.13),
            m["cloth_dark"],
            f"upper_arm.{side}",
            armature,
            collection,
            24,
            14,
        )
        _limb(
            prefix,
            f"UpperArm.{side}",
            (0.29 * sign, 0, 1.43),
            (0.425 * sign, 0, 1.30),
            0.088,
            m["cloth_dark"],
            f"upper_arm.{side}",
            armature,
            collection,
        )
        _ellipsoid(
            prefix,
            f"Elbow.{side}",
            (0.435 * sign, 0, 1.285),
            (0.085, 0.082, 0.087),
            m["skin"],
            f"forearm.{side}",
            armature,
            collection,
            22,
            12,
        )
        _limb(
            prefix,
            f"Forearm.{side}",
            (0.44 * sign, 0, 1.27),
            (0.545 * sign, -0.01, 1.09),
            0.077,
            m["skin"],
            f"forearm.{side}",
            armature,
            collection,
        )
        _ellipsoid(
            prefix,
            f"Palm.{side}",
            (0.58 * sign, -0.03, 1.045),
            (0.067, 0.052, 0.090),
            m["skin"],
            f"hand.{side}",
            armature,
            collection,
            22,
            12,
        )
        _create_hand(prefix, side, sign, armature, collection, m)

        _ellipsoid(
            prefix,
            f"Glute.{side}",
            (0.12 * sign, 0.035, 0.96),
            (0.145, 0.14, 0.16),
            m["cloth_dark"],
            f"thigh.{side}",
            armature,
            collection,
            24,
            14,
        )
        _limb(
            prefix,
            f"Thigh.{side}",
            (0.13 * sign, 0, 0.91),
            (0.14 * sign, 0, 0.59),
            0.125,
            m["cloth_dark"],
            f"thigh.{side}",
            armature,
            collection,
        )
        _ellipsoid(
            prefix,
            f"Knee.{side}",
            (0.14 * sign, -0.005, 0.57),
            (0.105, 0.10, 0.115),
            m["cloth_dark"],
            f"shin.{side}",
            armature,
            collection,
            22,
            12,
        )
        _limb(
            prefix,
            f"Calf.{side}",
            (0.14 * sign, 0.015, 0.53),
            (0.14 * sign, 0, 0.19),
            0.098,
            m["cloth_dark"],
            f"shin.{side}",
            armature,
            collection,
        )


def _create_hand(prefix: str, side: str, sign: int, armature, collection, m: Mapping[str, Any]) -> None:
    finger_specs = (("index", -0.050), ("middle", -0.017), ("ring", 0.017), ("pinky", 0.050))
    for index, (finger, y_offset) in enumerate(finger_specs):
        length = 0.080 - index * 0.007
        start = (0.602 * sign, -0.035 + y_offset, 1.015)
        end = ((0.602 + length * 0.38) * sign, -0.04 + y_offset, 1.015 - length)
        _limb(
            prefix,
            f"{finger.title()}.{side}",
            start,
            end,
            0.014 - index * 0.001,
            m["skin"],
            f"{finger}.01.{side}",
            armature,
            collection,
        )
    _limb(
        prefix,
        f"Thumb.{side}",
        (0.58 * sign, -0.075, 1.05),
        (0.635 * sign, -0.085, 1.015),
        0.017,
        m["skin"],
        f"thumb.01.{side}",
        armature,
        collection,
    )


def _create_face_and_hair(prefix: str, armature, collection, m: Mapping[str, Any]) -> None:
    for side, sign in (("L", -1), ("R", 1)):
        _ellipsoid(
            prefix,
            f"Cheek.{side}",
            (0.057 * sign, -0.108, 1.765),
            (0.062, 0.032, 0.050),
            m["skin"],
            "Head",
            armature,
            collection,
            20,
            12,
        )
        _ellipsoid(
            prefix,
            f"Ear.{side}",
            (0.135 * sign, 0, 1.795),
            (0.024, 0.017, 0.046),
            m["skin"],
            "Head",
            armature,
            collection,
            18,
            10,
        )
        _ellipsoid(
            prefix,
            f"Sclera.{side}",
            (0.047 * sign, -0.116, 1.818),
            (0.030, 0.014, 0.016),
            m["eye"],
            "Head",
            armature,
            collection,
            20,
            10,
        )
        _ellipsoid(
            prefix,
            f"Iris.{side}",
            (0.047 * sign, -0.129, 1.818),
            (0.010, 0.005, 0.010),
            m["iris"],
            "Head",
            armature,
            collection,
            16,
            8,
        )
        _ellipsoid(
            prefix,
            f"Pupil.{side}",
            (0.047 * sign, -0.134, 1.818),
            (0.004, 0.003, 0.004),
            m["hair"],
            "Head",
            armature,
            collection,
            12,
            6,
        )
        _ellipsoid(
            prefix,
            f"UpperLid.{side}",
            (0.047 * sign, -0.124, 1.830),
            (0.034, 0.008, 0.010),
            m["skin_detail"],
            "Head",
            armature,
            collection,
            16,
            8,
        )
        _ellipsoid(
            prefix,
            f"Brow.{side}",
            (0.050 * sign, -0.125, 1.858),
            (0.046, 0.008, 0.010),
            m["hair"],
            "Head",
            armature,
            collection,
            16,
            8,
        )

    _ellipsoid(
        prefix,
        "NoseBridge",
        (0, -0.118, 1.805),
        (0.028, 0.028, 0.060),
        m["skin"],
        "Head",
        armature,
        collection,
        20,
        12,
    )
    _ellipsoid(
        prefix,
        "NoseTip",
        (0, -0.143, 1.775),
        (0.034, 0.027, 0.028),
        m["skin"],
        "Head",
        armature,
        collection,
        18,
        10,
    )
    _ellipsoid(
        prefix,
        "UpperLip",
        (0, -0.128, 1.738),
        (0.043, 0.013, 0.010),
        m["skin_detail"],
        "Head",
        armature,
        collection,
        18,
        8,
    )
    _ellipsoid(
        prefix,
        "LowerLip",
        (0, -0.127, 1.724),
        (0.040, 0.014, 0.012),
        m["skin_detail"],
        "Head",
        armature,
        collection,
        18,
        8,
    )
    _ellipsoid(
        prefix,
        "Chin",
        (0, -0.103, 1.690),
        (0.057, 0.035, 0.038),
        m["skin"],
        "Head",
        armature,
        collection,
        18,
        10,
    )
    _ellipsoid(
        prefix,
        "HairMass",
        (0, 0.025, 1.895),
        (0.145, 0.125, 0.105),
        m["hair"],
        "Head",
        armature,
        collection,
        28,
        16,
    )
    for index, x in enumerate((-0.105, -0.075, -0.04, 0.0, 0.04, 0.075, 0.105)):
        height = 1.948 + (0.026 if abs(x) < 0.05 else 0)
        _cone(
            prefix,
            f"HairLock.{index:02d}",
            (x, -0.055, height),
            0.030,
            0.11,
            m["hair"],
            "Head",
            armature,
            collection,
            rotation=(0.10, 0, -0.18 * x),
            vertices=12,
        )
    _ellipsoid(
        prefix,
        "BeardJaw",
        (0, -0.112, 1.690),
        (0.105, 0.032, 0.083),
        m["hair"],
        "Head",
        armature,
        collection,
        24,
        12,
    )
    _ellipsoid(
        prefix,
        "Moustache",
        (0, -0.143, 1.750),
        (0.064, 0.012, 0.018),
        m["hair"],
        "Head",
        armature,
        collection,
        20,
        8,
    )


def _create_costume(prefix: str, armature, collection, m: Mapping[str, Any]) -> None:
    _ellipsoid(
        prefix,
        "CoatTorso",
        (0, 0.005, 1.38),
        (0.335, 0.19, 0.285),
        m["cloth"],
        "Chest",
        armature,
        collection,
        30,
        18,
    )
    _box(
        prefix,
        "WaistBelt",
        (0, -0.015, 1.095),
        (0.50, 0.24, 0.072),
        m["leather"],
        "Spine",
        armature,
        collection,
        bevel=0.018,
    )
    _box(
        prefix,
        "BeltBuckle",
        (0, -0.148, 1.095),
        (0.09, 0.025, 0.066),
        m["metal"],
        "Spine",
        armature,
        collection,
        bevel=0.009,
    )

    # Layered sternum armor and its readable ether focus.
    _panel(
        prefix,
        "Breastplate",
        [
            (-0.19, -0.195, 1.54),
            (0.19, -0.195, 1.54),
            (0.22, -0.205, 1.34),
            (0, -0.225, 1.25),
            (-0.22, -0.205, 1.34),
        ],
        m["metal_dark"],
        "Chest",
        armature,
        collection,
        0.022,
    )
    for index, z in enumerate((1.47, 1.40, 1.33)):
        width = 0.18 - index * 0.018
        _box(
            prefix,
            f"ChestLamella.{index}",
            (0, -0.228, z),
            (width * 2, 0.035, 0.070),
            m["metal"],
            "Chest",
            armature,
            collection,
            bevel=0.012,
        )
    _torus(
        prefix, "EtherCoreRing", (0, -0.263, 1.475), 0.062, 0.010, m["metal"], "Chest", armature, collection
    )
    _ellipsoid(
        prefix,
        "EtherCore",
        (0, -0.271, 1.475),
        (0.041, 0.014, 0.041),
        m["accent"],
        "Chest",
        armature,
        collection,
        20,
        12,
    )
    for index, z in enumerate((1.39, 1.335, 1.28)):
        _box(
            prefix,
            f"EtherRune.{index}",
            (0, -0.253, z),
            (0.018, 0.012, 0.035),
            m["accent"],
            "Chest",
            armature,
            collection,
            bevel=0.004,
        )

    # Structured collar and lapels, based on the generated production concept.
    _panel(
        prefix,
        "Collar.L",
        [(-0.02, -0.10, 1.57), (-0.24, -0.09, 1.55), (-0.27, -0.01, 1.66), (-0.07, -0.02, 1.62)],
        m["cloth_light"],
        "Chest",
        armature,
        collection,
        0.018,
    )
    _panel(
        prefix,
        "Collar.R",
        [(0.02, -0.10, 1.57), (0.24, -0.09, 1.55), (0.27, -0.01, 1.66), (0.07, -0.02, 1.62)],
        m["cloth_light"],
        "Chest",
        armature,
        collection,
        0.018,
    )
    _panel(
        prefix,
        "Lapel.L",
        [(-0.02, -0.218, 1.55), (-0.20, -0.205, 1.51), (-0.12, -0.224, 1.24), (-0.035, -0.23, 1.34)],
        m["cloth_light"],
        "Chest",
        armature,
        collection,
        0.012,
    )
    _panel(
        prefix,
        "Lapel.R",
        [(0.02, -0.218, 1.55), (0.20, -0.205, 1.51), (0.12, -0.224, 1.24), (0.035, -0.23, 1.34)],
        m["cloth_light"],
        "Chest",
        armature,
        collection,
        0.012,
    )

    # Split coat tails keep the legs readable and permit later cloth-bone animation.
    _coat_panel(prefix, "CoatTailFront.L", -1, -0.12, m["cloth"], "coat.L", armature, collection)
    _coat_panel(prefix, "CoatTailFront.R", 1, -0.12, m["cloth"], "coat.R", armature, collection)
    _coat_panel(prefix, "CoatTailBack.L", -1, 0.13, m["cloth_light"], "coat.L", armature, collection)
    _coat_panel(prefix, "CoatTailBack.R", 1, 0.13, m["cloth_light"], "coat.R", armature, collection)

    for side, sign in (("L", -1), ("R", 1)):
        _ellipsoid(
            prefix,
            f"SleeveUpper.{side}",
            (0.34 * sign, 0, 1.39),
            (0.105, 0.105, 0.17),
            m["cloth"],
            f"upper_arm.{side}",
            armature,
            collection,
            24,
            14,
        )
        _box(
            prefix,
            f"Bracer.{side}",
            (0.495 * sign, -0.01, 1.19),
            (0.145, 0.145, 0.225),
            m["leather"],
            f"forearm.{side}",
            armature,
            collection,
            bevel=0.025,
        )
        for band, z in enumerate((1.265, 1.19, 1.115)):
            _torus(
                prefix,
                f"BracerBand.{side}.{band}",
                (0.49 * sign, -0.005, z),
                0.072,
                0.010,
                m["metal"],
                f"forearm.{side}",
                armature,
                collection,
                rotation=(0, math.pi / 2, 0),
            )
        _ellipsoid(
            prefix,
            f"KneeGuard.{side}",
            (0.14 * sign, -0.10, 0.57),
            (0.115, 0.048, 0.13),
            m["metal"],
            f"shin.{side}",
            armature,
            collection,
            22,
            12,
        )
        _box(
            prefix,
            f"BootShaft.{side}",
            (0.14 * sign, 0.005, 0.31),
            (0.205, 0.205, 0.34),
            m["leather"],
            f"shin.{side}",
            armature,
            collection,
            bevel=0.030,
        )
        _box(
            prefix,
            f"BootFoot.{side}",
            (0.14 * sign, -0.095, 0.105),
            (0.205, 0.36, 0.17),
            m["leather"],
            f"foot.{side}",
            armature,
            collection,
            bevel=0.038,
        )
        _box(
            prefix,
            f"BootToe.{side}",
            (0.14 * sign, -0.235, 0.105),
            (0.20, 0.16, 0.14),
            m["metal_dark"],
            f"toe.{side}",
            armature,
            collection,
            bevel=0.030,
        )
        for band, z in enumerate((0.23, 0.34, 0.45)):
            _box(
                prefix,
                f"BootBand.{side}.{band}",
                (0.14 * sign, -0.105, z),
                (0.215, 0.035, 0.033),
                m["metal"],
                f"shin.{side}",
                armature,
                collection,
                bevel=0.008,
            )

    # The left shoulder is deliberately asymmetric and readable from the game camera.
    for layer, (scale, offset) in enumerate(((0.155, 0.0), (0.135, 0.038), (0.112, 0.070))):
        _ellipsoid(
            prefix,
            f"Pauldron.L.{layer}",
            (-0.305 - offset, 0.005, 1.515 - layer * 0.018),
            (scale, 0.155, 0.085),
            m["metal" if layer < 2 else "metal_dark"],
            "upper_arm.L",
            armature,
            collection,
            24,
            14,
        )
    _box(
        prefix,
        "ShoulderStrap.R",
        (0.285, -0.035, 1.49),
        (0.19, 0.16, 0.055),
        m["leather"],
        "upper_arm.R",
        armature,
        collection,
        bevel=0.018,
    )

    # Small pouches and fasteners sell construction without consuming the silhouette.
    for side, sign in (("L", -1), ("R", 1)):
        _box(
            prefix,
            f"Pouch.{side}",
            (0.235 * sign, -0.13, 1.02),
            (0.12, 0.07, 0.13),
            m["leather"],
            "Hips",
            armature,
            collection,
            bevel=0.018,
        )
        for rivet in (-0.035, 0.035):
            _ellipsoid(
                prefix,
                f"PouchRivet.{side}.{rivet:+.3f}",
                ((0.235 + rivet) * sign, -0.169, 1.055),
                (0.009, 0.006, 0.009),
                m["metal"],
                "Hips",
                armature,
                collection,
                12,
                6,
            )


def _panel(prefix, label, vertices, material, bone, armature, collection, thickness: float):
    mesh = bpy.data.meshes.new(f"{prefix}_{label}Data")
    mesh.from_pydata(vertices, [], [tuple(range(len(vertices)))])
    mesh.update()
    obj = bpy.data.objects.new(f"{prefix}_{label}", mesh)
    collection.objects.link(obj)
    mesh.materials.append(material)
    solidify = obj.modifiers.new(name="Tailored thickness", type="SOLIDIFY")
    solidify.thickness = thickness
    bevel = obj.modifiers.new(name="Tailored edges", type="BEVEL")
    bevel.width = max(0.003, thickness * 0.45)
    bevel.segments = 2
    _bind(obj, armature, bone)
    return obj


def _coat_panel(prefix, label, sign, y, material, bone, armature, collection) -> None:
    inner = 0.025 * sign
    outer = 0.265 * sign
    vertices = [
        (inner, y, 1.12),
        (outer, y, 1.10),
        (0.31 * sign, y + 0.035, 0.55),
        (0.19 * sign, y + 0.055, 0.44),
        (0.04 * sign, y + 0.02, 0.58),
    ]
    _panel(prefix, label, vertices, material, bone, armature, collection, 0.018)


def _torus(
    prefix,
    label,
    location,
    major_radius,
    minor_radius,
    material,
    bone,
    armature,
    collection,
    rotation=(math.pi / 2, 0, 0),
):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_radius,
        minor_radius=minor_radius,
        major_segments=24,
        minor_segments=8,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.object
    obj.name = f"{prefix}_{label}"
    obj.data.materials.append(material)
    _move_to_collection(obj, collection)
    _bind(obj, armature, bone)
    return obj
