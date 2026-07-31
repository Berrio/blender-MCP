"""Deterministic, allowlisted game-character generation for the Blender bridge."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import bpy
from mathutils import Vector

ACTION_NAMES = ("Idle", "Walk", "Run", "Attack", "Dodge", "Hit", "Death")


def create_ether_forger(name: str, height_m: float) -> dict[str, Any]:
    """Create an original mid-poly humanoid, its rig, materials, and game actions."""
    prefix = name.replace(" ", "_")
    collection_name = f"MCP_{prefix}"
    if bpy.data.collections.get(collection_name):
        raise ValueError(f"A generated character named {name!r} already exists.")
    if any(bpy.data.actions.get(action_name) for action_name in ACTION_NAMES):
        raise ValueError("Canonical character actions already exist in this Blender file.")

    collection = bpy.data.collections.new(collection_name)
    bpy.context.scene.collection.children.link(collection)
    materials = _create_materials(prefix)
    armature = _create_armature(prefix, collection)
    _create_body(prefix, armature, collection, materials)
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
        "meshes": len(meshes),
        "bones": len(armature.data.bones),
        "vertices": vertices,
        "triangles": triangles,
        "materials": sorted(material.name for material in materials.values()),
        "actions": list(ACTION_NAMES),
        "height_m": height_m,
    }


def _mesh_height(meshes: list[Any]) -> float:
    points = [obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    if not points:
        raise ValueError("Generated character has no measurable mesh bounds.")
    return max(point.z for point in points) - min(point.z for point in points)


def _create_materials(prefix: str) -> dict[str, Any]:
    return {
        "skin": _material(f"{prefix}_Skin", (0.48, 0.25, 0.15, 1), 0.62),
        "cloth": _material(f"{prefix}_VerdantCloth", (0.025, 0.16, 0.105, 1), 0.88),
        "cloth_light": _material(f"{prefix}_Linen", (0.52, 0.48, 0.34, 1), 0.92),
        "leather": _material(f"{prefix}_Leather", (0.12, 0.055, 0.025, 1), 0.72),
        "metal": _material(f"{prefix}_AgedSteel", (0.24, 0.34, 0.32, 1), 0.28, 0.78),
        "accent": _material(
            f"{prefix}_Ether", (0.08, 0.72, 0.52, 1), 0.24, 0.32, emission=(0.02, 0.8, 0.52, 1)
        ),
        "hair": _material(f"{prefix}_Hair", (0.018, 0.012, 0.01, 1), 0.82),
        "eye": _material(f"{prefix}_Eyes", (0.72, 0.88, 0.79, 1), 0.18),
    }


def _material(
    name: str,
    color: tuple[float, float, float, float],
    roughness: float,
    metallic: float = 0.0,
    emission: tuple[float, float, float, float] | None = None,
):
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    principled = material.node_tree.nodes.get("Principled BSDF")
    if principled:
        principled.inputs["Base Color"].default_value = color
        principled.inputs["Roughness"].default_value = roughness
        principled.inputs["Metallic"].default_value = metallic
        if emission:
            emission_input = principled.inputs.get("Emission Color") or principled.inputs.get("Emission")
            strength_input = principled.inputs.get("Emission Strength")
            if emission_input:
                emission_input.default_value = emission
            if strength_input:
                strength_input.default_value = 2.5
    return material


def _create_armature(prefix: str, collection):
    data = bpy.data.armatures.new(f"{prefix}_RigData")
    armature = bpy.data.objects.new(f"{prefix}_Rig", data)
    collection.objects.link(armature)
    armature.show_in_front = True
    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    bones: dict[str, Any] = {}

    def add_bone(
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

    add_bone("Root", (0, 0, 0.02), (0, 0, 0.16))
    add_bone("Hips", (0, 0, 0.93), (0, 0, 1.08), "Root")
    add_bone("Spine", (0, 0, 1.04), (0, 0, 1.30), "Hips")
    add_bone("Chest", (0, 0, 1.30), (0, 0, 1.53), "Spine", True)
    add_bone("Neck", (0, 0, 1.53), (0, 0, 1.66), "Chest", True)
    add_bone("Head", (0, 0, 1.66), (0, 0, 1.88), "Neck", True)
    add_bone("upper_arm.L", (-0.22, 0, 1.49), (-0.42, 0, 1.28), "Chest")
    add_bone("forearm.L", (-0.42, 0, 1.28), (-0.52, -0.015, 1.06), "upper_arm.L", True)
    add_bone("hand.L", (-0.52, -0.015, 1.06), (-0.58, -0.06, 0.98), "forearm.L", True)
    add_bone("upper_arm.R", (0.22, 0, 1.49), (0.42, 0, 1.28), "Chest")
    add_bone("forearm.R", (0.42, 0, 1.28), (0.52, -0.015, 1.06), "upper_arm.R", True)
    add_bone("hand.R", (0.52, -0.015, 1.06), (0.58, -0.06, 0.98), "forearm.R", True)
    add_bone("thigh.L", (-0.13, 0, 0.98), (-0.14, 0, 0.58), "Hips")
    add_bone("shin.L", (-0.14, 0, 0.58), (-0.14, 0, 0.16), "thigh.L", True)
    add_bone("foot.L", (-0.14, 0, 0.16), (-0.14, -0.25, 0.08), "shin.L", True)
    add_bone("thigh.R", (0.13, 0, 0.98), (0.14, 0, 0.58), "Hips")
    add_bone("shin.R", (0.14, 0, 0.58), (0.14, 0, 0.16), "thigh.R", True)
    add_bone("foot.R", (0.14, 0, 0.16), (0.14, -0.25, 0.08), "shin.R", True)

    bpy.ops.object.mode_set(mode="OBJECT")
    return armature


def _create_body(prefix: str, armature, collection, materials: Mapping[str, Any]) -> None:
    # Anatomical volumes.
    _ellipsoid(
        prefix,
        "Pelvis",
        (0, 0, 0.98),
        (0.24, 0.17, 0.18),
        materials["cloth_light"],
        "Hips",
        armature,
        collection,
    )
    _ellipsoid(
        prefix, "Abdomen", (0, 0, 1.20), (0.25, 0.16, 0.25), materials["cloth"], "Spine", armature, collection
    )
    _ellipsoid(
        prefix, "Chest", (0, 0, 1.43), (0.34, 0.19, 0.28), materials["cloth"], "Chest", armature, collection
    )
    _ellipsoid(
        prefix,
        "Neck",
        (0, 0, 1.61),
        (0.09, 0.085, 0.13),
        materials["skin"],
        "Neck",
        armature,
        collection,
        20,
        12,
    )
    _ellipsoid(
        prefix,
        "Head",
        (0, -0.012, 1.79),
        (0.145, 0.13, 0.19),
        materials["skin"],
        "Head",
        armature,
        collection,
    )
    _ellipsoid(
        prefix,
        "Jaw",
        (0, -0.035, 1.72),
        (0.12, 0.115, 0.10),
        materials["skin"],
        "Head",
        armature,
        collection,
        20,
        12,
    )

    for side, sign in (("L", -1), ("R", 1)):
        _limb(
            prefix,
            f"UpperArm.{side}",
            (0.26 * sign, 0, 1.47),
            (0.42 * sign, 0, 1.29),
            0.105,
            materials["cloth"],
            f"upper_arm.{side}",
            armature,
            collection,
        )
        _limb(
            prefix,
            f"Forearm.{side}",
            (0.43 * sign, 0, 1.27),
            (0.52 * sign, -0.015, 1.08),
            0.085,
            materials["skin"],
            f"forearm.{side}",
            armature,
            collection,
        )
        _ellipsoid(
            prefix,
            f"Hand.{side}",
            (0.555 * sign, -0.04, 1.02),
            (0.075, 0.055, 0.095),
            materials["skin"],
            f"hand.{side}",
            armature,
            collection,
            18,
            10,
        )
        _limb(
            prefix,
            f"Thigh.{side}",
            (0.13 * sign, 0, 0.92),
            (0.14 * sign, 0, 0.59),
            0.14,
            materials["cloth_light"],
            f"thigh.{side}",
            armature,
            collection,
        )
        _limb(
            prefix,
            f"Shin.{side}",
            (0.14 * sign, 0, 0.54),
            (0.14 * sign, 0, 0.19),
            0.115,
            materials["leather"],
            f"shin.{side}",
            armature,
            collection,
        )
        _box(
            prefix,
            f"Boot.{side}",
            (0.14 * sign, -0.075, 0.10),
            (0.19, 0.33, 0.16),
            materials["leather"],
            f"foot.{side}",
            armature,
            collection,
            bevel=0.045,
        )

    # Face, hair, and silhouette details.
    for side, sign in (("L", -1), ("R", 1)):
        _ellipsoid(
            prefix,
            f"Eye.{side}",
            (0.052 * sign, -0.126, 1.815),
            (0.028, 0.018, 0.018),
            materials["eye"],
            "Head",
            armature,
            collection,
            16,
            8,
        )
        _ellipsoid(
            prefix,
            f"Iris.{side}",
            (0.052 * sign, -0.143, 1.815),
            (0.011, 0.007, 0.011),
            materials["accent"],
            "Head",
            armature,
            collection,
            12,
            6,
        )
        _ellipsoid(
            prefix,
            f"Ear.{side}",
            (0.145 * sign, -0.005, 1.79),
            (0.025, 0.018, 0.045),
            materials["skin"],
            "Head",
            armature,
            collection,
            14,
            8,
        )
        _ellipsoid(
            prefix,
            f"Brow.{side}",
            (0.055 * sign, -0.139, 1.855),
            (0.044, 0.009, 0.012),
            materials["hair"],
            "Head",
            armature,
            collection,
            12,
            6,
        )
    _cone(
        prefix,
        "Nose",
        (0, -0.151, 1.785),
        0.027,
        0.085,
        materials["skin"],
        "Head",
        armature,
        collection,
        rotation=(1.5708, 0, 0),
    )
    _ellipsoid(
        prefix,
        "HairCap",
        (0, 0.018, 1.88),
        (0.154, 0.137, 0.12),
        materials["hair"],
        "Head",
        armature,
        collection,
        24,
        12,
    )
    _ellipsoid(
        prefix,
        "Beard",
        (0, -0.118, 1.70),
        (0.105, 0.035, 0.10),
        materials["hair"],
        "Head",
        armature,
        collection,
        20,
        10,
    )

    # Layered costume and armor, designed for a readable top-down silhouette.
    _box(
        prefix,
        "ChestPlate",
        (0, -0.17, 1.43),
        (0.42, 0.07, 0.30),
        materials["metal"],
        "Chest",
        armature,
        collection,
        bevel=0.035,
    )
    _box(
        prefix,
        "Belt",
        (0, -0.01, 1.08),
        (0.49, 0.24, 0.075),
        materials["leather"],
        "Spine",
        armature,
        collection,
        bevel=0.025,
    )
    _ellipsoid(
        prefix,
        "ShoulderPlate.L",
        (-0.31, -0.005, 1.51),
        (0.16, 0.18, 0.11),
        materials["metal"],
        "upper_arm.L",
        armature,
        collection,
        20,
        12,
    )
    for side, sign in (("L", -1), ("R", 1)):
        _box(
            prefix,
            f"Bracer.{side}",
            (0.48 * sign, -0.012, 1.16),
            (0.14, 0.15, 0.22),
            materials["leather"],
            f"forearm.{side}",
            armature,
            collection,
            bevel=0.025,
        )
        _ellipsoid(
            prefix,
            f"KneeGuard.{side}",
            (0.14 * sign, -0.105, 0.57),
            (0.11, 0.045, 0.12),
            materials["metal"],
            f"shin.{side}",
            armature,
            collection,
            18,
            10,
        )
    _cone(
        prefix,
        "EtherCore",
        (0, -0.235, 1.45),
        0.055,
        0.16,
        materials["accent"],
        "Chest",
        armature,
        collection,
        rotation=(1.5708, 0, 0),
        vertices=6,
    )
    _cape(prefix, armature, collection, materials["cloth"])


def _move_to_collection(obj, collection) -> None:
    for owner in tuple(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)


def _bind(obj, armature, bone_name: str) -> None:
    obj.parent = armature
    obj.matrix_parent_inverse = armature.matrix_world.inverted()
    group = obj.vertex_groups.new(name=bone_name)
    group.add(range(len(obj.data.vertices)), 1.0, "REPLACE")
    modifier = obj.modifiers.new(name="MCP Armature", type="ARMATURE")
    modifier.object = armature
    for polygon in obj.data.polygons:
        polygon.use_smooth = True


def _ellipsoid(prefix, label, location, scale, material, bone, armature, collection, segments=24, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=location)
    obj = bpy.context.object
    obj.name = f"{prefix}_{label}"
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    _move_to_collection(obj, collection)
    _bind(obj, armature, bone)
    return obj


def _limb(prefix, label, start, end, radius, material, bone, armature, collection):
    start_vector = Vector(start)
    end_vector = Vector(end)
    direction = end_vector - start_vector
    obj = _ellipsoid(
        prefix,
        label,
        (start_vector + end_vector) / 2,
        (radius, radius, direction.length / 2 + radius * 0.35),
        material,
        bone,
        armature,
        collection,
        20,
        12,
    )
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(direction.normalized())
    return obj


def _box(prefix, label, location, dimensions, material, bone, armature, collection, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.object
    obj.name = f"{prefix}_{label}"
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        modifier = obj.modifiers.new(name="Soft edges", type="BEVEL")
        modifier.width = bevel
        modifier.segments = 3
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.data.materials.append(material)
    _move_to_collection(obj, collection)
    _bind(obj, armature, bone)
    return obj


def _cone(
    prefix,
    label,
    location,
    radius,
    depth,
    material,
    bone,
    armature,
    collection,
    rotation=(0, 0, 0),
    vertices=16,
):
    bpy.ops.mesh.primitive_cone_add(
        vertices=vertices, radius1=radius, radius2=0, depth=depth, location=location, rotation=rotation
    )
    obj = bpy.context.object
    obj.name = f"{prefix}_{label}"
    obj.data.materials.append(material)
    _move_to_collection(obj, collection)
    _bind(obj, armature, bone)
    return obj


def _cape(prefix: str, armature, collection, material) -> None:
    mesh = bpy.data.meshes.new(f"{prefix}_CapeData")
    vertices = [
        (-0.29, 0.17, 1.52),
        (0.29, 0.17, 1.52),
        (-0.36, 0.25, 0.92),
        (0.36, 0.25, 0.92),
        (-0.29, 0.34, 0.48),
        (0.29, 0.34, 0.48),
    ]
    faces = [(0, 1, 3, 2), (2, 3, 5, 4)]
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(f"{prefix}_Cape", mesh)
    collection.objects.link(obj)
    mesh.materials.append(material)
    solidify = obj.modifiers.new(name="Cape thickness", type="SOLIDIFY")
    solidify.thickness = 0.014
    bevel = obj.modifiers.new(name="Cape edges", type="BEVEL")
    bevel.width = 0.018
    bevel.segments = 2
    _bind(obj, armature, "Chest")


def _create_actions(armature) -> None:
    armature.animation_data_create()
    for pose_bone in armature.pose.bones:
        pose_bone.rotation_mode = "XYZ"

    action_poses: dict[
        str, list[tuple[int, dict[str, tuple[float, float, float]], dict[str, tuple[float, float, float]]]]
    ] = {
        "Idle": [
            (
                1,
                {"Chest": (0.015, 0, 0), "Head": (0, 0, -0.025)},
                {},
            ),
            (
                20,
                {"Chest": (-0.015, 0, 0), "Head": (0, 0, 0.025)},
                {"Chest": (0, 0, 0.012)},
            ),
            (
                40,
                {"Chest": (0.015, 0, 0), "Head": (0, 0, -0.025)},
                {},
            ),
        ],
        "Walk": [
            (
                1,
                {
                    "thigh.L": (0.55, 0, 0),
                    "thigh.R": (-0.55, 0, 0),
                    "upper_arm.L": (-0.4, 0, 0),
                    "upper_arm.R": (0.4, 0, 0),
                },
                {},
            ),
            (
                7,
                {"thigh.L": (0, 0, 0), "thigh.R": (0, 0, 0), "shin.L": (0.42, 0, 0)},
                {"Hips": (0, 0, 0.025)},
            ),
            (
                13,
                {
                    "thigh.L": (-0.55, 0, 0),
                    "thigh.R": (0.55, 0, 0),
                    "upper_arm.L": (0.4, 0, 0),
                    "upper_arm.R": (-0.4, 0, 0),
                },
                {},
            ),
            (
                19,
                {"thigh.L": (0, 0, 0), "thigh.R": (0, 0, 0), "shin.R": (0.42, 0, 0)},
                {"Hips": (0, 0, 0.025)},
            ),
            (
                25,
                {
                    "thigh.L": (0.55, 0, 0),
                    "thigh.R": (-0.55, 0, 0),
                    "upper_arm.L": (-0.4, 0, 0),
                    "upper_arm.R": (0.4, 0, 0),
                },
                {},
            ),
        ],
        "Run": [
            (
                1,
                {
                    "Chest": (0.16, 0, 0),
                    "thigh.L": (0.82, 0, 0),
                    "thigh.R": (-0.68, 0, 0),
                    "upper_arm.L": (-0.68, 0, 0),
                    "upper_arm.R": (0.68, 0, 0),
                },
                {},
            ),
            (5, {"Chest": (0.18, 0, 0), "shin.L": (0.75, 0, 0)}, {"Hips": (0, 0, 0.055)}),
            (
                10,
                {
                    "Chest": (0.16, 0, 0),
                    "thigh.L": (-0.68, 0, 0),
                    "thigh.R": (0.82, 0, 0),
                    "upper_arm.L": (0.68, 0, 0),
                    "upper_arm.R": (-0.68, 0, 0),
                },
                {},
            ),
            (14, {"Chest": (0.18, 0, 0), "shin.R": (0.75, 0, 0)}, {"Hips": (0, 0, 0.055)}),
            (
                19,
                {
                    "Chest": (0.16, 0, 0),
                    "thigh.L": (0.82, 0, 0),
                    "thigh.R": (-0.68, 0, 0),
                    "upper_arm.L": (-0.68, 0, 0),
                    "upper_arm.R": (0.68, 0, 0),
                },
                {},
            ),
        ],
        "Attack": [
            (
                1,
                {"Chest": (0, 0, -0.12), "upper_arm.R": (-0.35, -0.25, -0.35), "forearm.R": (0.45, 0, 0)},
                {},
            ),
            (
                7,
                {
                    "Chest": (0, 0, 0.32),
                    "upper_arm.R": (0.45, 0.2, 1.1),
                    "forearm.R": (-0.65, 0, 0.25),
                    "upper_arm.L": (-0.2, 0, -0.35),
                },
                {},
            ),
            (
                13,
                {"Chest": (0, 0, -0.22), "upper_arm.R": (1.15, -0.2, -0.45), "forearm.R": (0.15, 0, 0.1)},
                {},
            ),
            (21, {}, {}),
        ],
        "Dodge": [
            (1, {"Chest": (0.1, 0, 0)}, {}),
            (
                6,
                {"Chest": (0.42, 0, -0.18), "thigh.L": (-0.45, 0, 0), "thigh.R": (0.55, 0, 0)},
                {"Root": (0.48, 0, 0.03)},
            ),
            (13, {"Chest": (0.18, 0, 0.12)}, {"Root": (0.95, 0, 0)}),
            (20, {}, {"Root": (0.98, 0, 0)}),
        ],
        "Hit": [
            (1, {}, {}),
            (
                4,
                {
                    "Chest": (-0.28, 0, 0.18),
                    "Head": (0.18, 0, -0.12),
                    "upper_arm.L": (0.2, 0, 0.2),
                    "upper_arm.R": (0.2, 0, -0.2),
                },
                {},
            ),
            (11, {}, {}),
        ],
        "Death": [
            (1, {}, {}),
            (12, {"Hips": (0.28, 0, 0.16), "Chest": (-0.35, 0, -0.15)}, {"Root": (0, 0.05, -0.12)}),
            (
                25,
                {"Hips": (1.25, 0.05, 0.12), "Chest": (-0.45, 0, -0.12), "Head": (0.28, 0, 0.1)},
                {"Root": (0, 0.18, -0.70)},
            ),
            (40, {"Hips": (1.48, 0, 0.08), "Chest": (-0.22, 0, 0)}, {"Root": (0, 0.25, -0.86)}),
        ],
    }

    for action_name, poses in action_poses.items():
        action = bpy.data.actions.new(name=action_name)
        action.use_fake_user = True
        armature.animation_data.action = action
        for frame, rotations, locations in poses:
            _key_pose(armature, frame, rotations, locations)

    armature.animation_data.action = bpy.data.actions["Idle"]
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 40
    bpy.context.scene.frame_set(1)


def _key_pose(
    armature,
    frame: int,
    rotations: Mapping[str, tuple[float, float, float]],
    locations: Mapping[str, tuple[float, float, float]],
) -> None:
    for bone in armature.pose.bones:
        bone.rotation_euler = rotations.get(bone.name, (0, 0, 0))
        bone.location = locations.get(bone.name, (0, 0, 0))
        bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone.name)
        bone.keyframe_insert(data_path="location", frame=frame, group=bone.name)
