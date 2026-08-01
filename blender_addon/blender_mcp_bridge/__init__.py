"""Blender add-on implementing the allowlisted side of the Blender MCP bridge."""

from __future__ import annotations

import json
import queue
import re
import socket
import threading
import time
import traceback
import uuid
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import bpy
from bpy.props import BoolProperty, IntProperty, StringProperty
from mathutils import Vector

bl_info = {
    "name": "Berrio Blender MCP Bridge",
    "author": "Berrio",
    "version": (0, 3, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > Blender MCP",
    "description": "Allowlisted local bridge for repeatable game-character pipelines",
    "category": "Pipeline",
}

PROTOCOL_VERSION = "1.0"
MAX_MESSAGE_BYTES = 4 * 1024 * 1024
REQUEST_TIMEOUT_SECONDS = 60
SUPPORTED_ACTIONS = {
    "ping",
    "scene_summary",
    "list_objects",
    "validate_character",
    "create_humanoid_character",
    "import_asset",
    "normalize_character",
    "rename_actions",
    "export_character_glb",
}


class OperationError(RuntimeError):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.details = details or {}


@dataclass
class PendingRequest:
    request: dict[str, Any]
    event: threading.Event = field(default_factory=threading.Event)
    response: dict[str, Any] | None = None


REQUEST_QUEUE: queue.Queue[PendingRequest] = queue.Queue(maxsize=128)
BRIDGE_SERVER: BridgeServer | None = None


def _addon_preferences():
    addon = bpy.context.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def _json_response(request_id: str, *, result: Any = None, error: OperationError | None = None) -> dict:
    if error is None:
        return {"id": request_id, "version": PROTOCOL_VERSION, "ok": True, "result": result, "error": None}
    return {
        "id": request_id,
        "version": PROTOCOL_VERSION,
        "ok": False,
        "result": None,
        "error": {"code": error.code, "message": str(error), "details": error.details},
    }


class BridgeServer:
    def __init__(self, host: str, port: int, token: str):
        if host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Bridge host must be loopback.")
        self.host = host
        self.port = port
        self.token = token
        self.running = False
        self.listener: socket.socket | None = None
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        if self.running:
            return
        family = socket.AF_INET6 if self.host == "::1" else socket.AF_INET
        self.listener = socket.socket(family, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind((self.host, self.port))
        self.listener.listen(8)
        self.listener.settimeout(0.5)
        self.running = True
        self.thread = threading.Thread(target=self._accept_loop, name="blender-mcp-bridge", daemon=True)
        self.thread.start()
        if not bpy.app.timers.is_registered(_drain_request_queue):
            bpy.app.timers.register(_drain_request_queue, first_interval=0.05, persistent=True)

    def stop(self) -> None:
        self.running = False
        if self.listener:
            with suppress(OSError):
                self.listener.close()
            self.listener = None

    def _accept_loop(self) -> None:
        while self.running and self.listener:
            try:
                connection, address = self.listener.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            threading.Thread(
                target=self._handle_connection,
                args=(connection, address),
                name="blender-mcp-request",
                daemon=True,
            ).start()

    def _handle_connection(self, connection: socket.socket, address) -> None:
        request_id = "unknown"
        with connection:
            connection.settimeout(REQUEST_TIMEOUT_SECONDS)
            try:
                if address[0] not in {"127.0.0.1", "::1"}:
                    raise OperationError("forbidden", "Only loopback clients are allowed.")
                raw = self._receive_line(connection)
                request = json.loads(raw.decode("utf-8"))
                request_id = str(request.get("id", "unknown"))
                self._validate_request(request)
                pending = PendingRequest(request=request)
                try:
                    REQUEST_QUEUE.put(pending, timeout=1)
                except queue.Full as exc:
                    raise OperationError("busy", "Blender request queue is full.") from exc
                if not pending.event.wait(REQUEST_TIMEOUT_SECONDS):
                    raise OperationError("timeout", "Blender did not finish the operation in time.")
                response = pending.response or _json_response(
                    request_id,
                    error=OperationError("internal_error", "Blender produced no response."),
                )
            except OperationError as exc:
                response = _json_response(request_id, error=exc)
            except Exception as exc:  # Defensive boundary: never crash the listener.
                traceback.print_exc()
                response = _json_response(request_id, error=OperationError("invalid_request", str(exc)))
            connection.sendall(json.dumps(response, ensure_ascii=False).encode("utf-8") + b"\n")

    def _validate_request(self, request: dict[str, Any]) -> None:
        if request.get("version") != PROTOCOL_VERSION:
            raise OperationError("unsupported_version", f"Expected bridge protocol {PROTOCOL_VERSION}.")
        if request.get("action") not in SUPPORTED_ACTIONS:
            raise OperationError("unsupported_action", f"Unsupported action: {request.get('action')!r}")
        if not isinstance(request.get("params", {}), dict):
            raise OperationError("invalid_params", "params must be an object.")
        if self.token and request.get("token", "") != self.token:
            raise OperationError("unauthorized", "Bridge token does not match.")

    @staticmethod
    def _receive_line(connection: socket.socket) -> bytes:
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = connection.recv(min(65536, MAX_MESSAGE_BYTES - total + 1))
            if not chunk:
                raise OperationError("invalid_request", "Connection closed before newline.")
            newline = chunk.find(b"\n")
            if newline >= 0:
                chunks.append(chunk[:newline])
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > MAX_MESSAGE_BYTES:
                raise OperationError("request_too_large", "Request exceeds the message limit.")
        return b"".join(chunks)


def _drain_request_queue() -> float | None:
    processed = 0
    while processed < 8:
        try:
            pending = REQUEST_QUEUE.get_nowait()
        except queue.Empty:
            break
        request = pending.request
        request_id = str(request.get("id", "unknown"))
        try:
            result = _dispatch(str(request["action"]), request.get("params", {}))
            pending.response = _json_response(request_id, result=result)
        except OperationError as exc:
            pending.response = _json_response(request_id, error=exc)
        except Exception as exc:
            traceback.print_exc()
            pending.response = _json_response(
                request_id,
                error=OperationError("blender_error", str(exc), {"type": type(exc).__name__}),
            )
        finally:
            pending.event.set()
            processed += 1
    return 0.05 if BRIDGE_SERVER and BRIDGE_SERVER.running else None


def _dispatch(action: str, params: dict[str, Any]) -> dict[str, Any]:
    handlers = {
        "ping": _ping,
        "scene_summary": _scene_summary,
        "list_objects": _list_objects,
        "validate_character": _validate_character,
        "create_humanoid_character": _create_humanoid_character,
        "import_asset": _import_asset,
        "normalize_character": _normalize_character,
        "rename_actions": _rename_actions,
        "export_character_glb": _export_character_glb,
    }
    return handlers[action](params)


def _ping(_params: dict[str, Any]) -> dict[str, Any]:
    return {
        "addon": "Berrio Blender MCP Bridge",
        "addon_version": ".".join(map(str, bl_info["version"])),
        "protocol_version": PROTOCOL_VERSION,
        "blender_version": bpy.app.version_string,
        "file": bpy.data.filepath or None,
        "security": "token" if BRIDGE_SERVER and BRIDGE_SERVER.token else "loopback-only",
        "actions": sorted(SUPPORTED_ACTIONS),
    }


def _scene_summary(_params: dict[str, Any]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for obj in bpy.context.scene.objects:
        counts[obj.type] = counts.get(obj.type, 0) + 1
    return {
        "file": bpy.data.filepath or None,
        "saved": bool(bpy.data.filepath),
        "dirty": bpy.data.is_dirty,
        "scene": bpy.context.scene.name,
        "objects": len(bpy.context.scene.objects),
        "object_types": counts,
        "armatures": [obj.name for obj in bpy.context.scene.objects if obj.type == "ARMATURE"],
        "meshes": [obj.name for obj in bpy.context.scene.objects if obj.type == "MESH"],
        "actions": [_action_summary(action) for action in bpy.data.actions],
    }


def _list_objects(params: dict[str, Any]) -> dict[str, Any]:
    object_type = params.get("object_type")
    if object_type:
        object_type = str(object_type).upper()
    limit = min(max(int(params.get("limit", 200)), 1), 1000)
    objects = []
    for obj in bpy.context.scene.objects:
        if object_type and obj.type != object_type:
            continue
        objects.append(
            {
                "name": obj.name,
                "type": obj.type,
                "parent": obj.parent.name if obj.parent else None,
                "visible": not obj.hide_get(),
                "selected": obj.select_get(),
                "location": [round(value, 6) for value in obj.location],
                "rotation": [round(value, 6) for value in obj.rotation_euler],
                "scale": [round(value, 6) for value in obj.scale],
            }
        )
        if len(objects) >= limit:
            break
    return {"objects": objects, "count": len(objects), "truncated": len(objects) == limit}


def _find_armature(name: str | None):
    if name:
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != "ARMATURE":
            raise OperationError("armature_not_found", f"Armature not found: {name}")
        return obj
    selected = [obj for obj in bpy.context.selected_objects if obj.type == "ARMATURE"]
    if len(selected) == 1:
        return selected[0]
    armatures = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
    if len(armatures) == 1:
        return armatures[0]
    if not armatures:
        raise OperationError("armature_not_found", "No armature exists in the active scene.")
    raise OperationError(
        "ambiguous_armature",
        "Multiple armatures exist; provide armature_name.",
        {"armatures": [obj.name for obj in armatures]},
    )


def _character_objects(armature) -> list:
    result = [armature]
    seen = {armature.name}
    pending = list(armature.children_recursive)
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH" and any(
            mod.type == "ARMATURE" and mod.object == armature for mod in obj.modifiers
        ):
            pending.append(obj)
    for obj in pending:
        if obj.name not in seen:
            seen.add(obj.name)
            result.append(obj)
    return result


def _world_bounds(objects: list) -> dict[str, list[float] | float]:
    points = [
        obj.matrix_world @ Vector(corner)
        for obj in objects
        if hasattr(obj, "bound_box")
        for corner in obj.bound_box
    ]
    if not points:
        raise OperationError("missing_bounds", "Character objects have no measurable bounds.")
    minimum = Vector(
        (min(point.x for point in points), min(point.y for point in points), min(point.z for point in points))
    )
    maximum = Vector(
        (max(point.x for point in points), max(point.y for point in points), max(point.z for point in points))
    )
    size = maximum - minimum
    return {
        "min": [round(value, 6) for value in minimum],
        "max": [round(value, 6) for value in maximum],
        "size": [round(value, 6) for value in size],
        "height": round(size.z, 6),
    }


def _action_summary(action) -> dict[str, Any]:
    frame_range = action.frame_range
    return {
        "name": action.name,
        "frame_start": round(float(frame_range[0]), 3),
        "frame_end": round(float(frame_range[1]), 3),
    }


def _validate_character(params: dict[str, Any]) -> dict[str, Any]:
    armature = _find_armature(params.get("armature_name"))
    objects = _character_objects(armature)
    meshes = [obj for obj in objects if obj.type == "MESH"]
    required = [str(name).strip().lower() for name in params.get("required_actions", []) if str(name).strip()]
    action_names = [action.name for action in bpy.data.actions]
    lowered_actions = [name.lower() for name in action_names]
    missing_actions = [
        name for name in required if not any(name in available for available in lowered_actions)
    ]
    triangle_count = 0
    vertex_count = 0
    material_names: set[str] = set()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for obj in meshes:
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        try:
            mesh.calc_loop_triangles()
            triangle_count += len(mesh.loop_triangles)
            vertex_count += len(mesh.vertices)
        finally:
            evaluated.to_mesh_clear()
        material_names.update(slot.material.name for slot in obj.material_slots if slot.material)
    triangle_budget = int(params.get("triangle_budget", 60_000))
    material_budget = int(params.get("material_budget", 12))
    warnings = []
    if not meshes:
        warnings.append("No skinned meshes were found under the armature.")
    if missing_actions:
        warnings.append(f"Missing required actions: {', '.join(missing_actions)}")
    if triangle_count > triangle_budget:
        warnings.append(f"Triangle budget exceeded: {triangle_count} > {triangle_budget}.")
    if len(material_names) > material_budget:
        warnings.append(f"Material budget exceeded: {len(material_names)} > {material_budget}.")
    if armature.parent:
        warnings.append(f"Armature has parent {armature.parent.name}; root transforms need review.")
    bounds = _world_bounds(objects)
    return {
        "valid": bool(meshes)
        and not missing_actions
        and triangle_count <= triangle_budget
        and len(material_names) <= material_budget,
        "armature": armature.name,
        "forward_axis": armature.get("mcp_forward_axis"),
        "bones": len(armature.data.bones),
        "meshes": [obj.name for obj in meshes],
        "vertices": vertex_count,
        "triangles": triangle_count,
        "triangle_budget": triangle_budget,
        "materials": sorted(material_names),
        "material_budget": material_budget,
        "actions": action_names,
        "missing_actions": missing_actions,
        "bounds": bounds,
        "warnings": warnings,
    }


def _checkpoint(label: str, enabled: bool) -> str | None:
    if not enabled:
        return None
    if not bpy.data.filepath:
        raise OperationError(
            "unsaved_file",
            "Save the .blend file before requesting a checkpoint, or explicitly set create_checkpoint=false.",
        )
    source = Path(bpy.data.filepath)
    directory = source.parent / ".blender-mcp" / "checkpoints"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    destination = directory / f"{source.stem}-{label}-{stamp}-{uuid.uuid4().hex[:6]}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(destination), copy=True)
    return str(destination)


def _create_humanoid_character(params: dict[str, Any]) -> dict[str, Any]:
    name = str(params.get("name", "EtherForger")).strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]{1,47}", name):
        raise OperationError(
            "invalid_name",
            "name must start with a letter and contain 2-48 letters, digits, spaces, underscores, or dashes.",
        )
    archetype = str(params.get("archetype", "ether-forger"))
    if archetype not in {"ether-forger", "ether-forger-v2"}:
        raise OperationError("unsupported_archetype", f"Unsupported humanoid archetype: {archetype}")
    height_m = float(params.get("height_m", 1.9))
    if not 1.4 <= height_m <= 2.4:
        raise OperationError("invalid_height", "height_m must be between 1.4 and 2.4 meters.")
    blend_filepath_value = params.get("blend_filepath")
    blend_filepath = Path(str(blend_filepath_value)).resolve() if blend_filepath_value else None
    if blend_filepath and blend_filepath.suffix.lower() != ".blend":
        raise OperationError("unsupported_file", "blend_filepath must end in .blend.")
    if blend_filepath and not blend_filepath.parent.is_dir():
        raise OperationError(
            "missing_directory", f"Blend output directory does not exist: {blend_filepath.parent}"
        )
    plan = {
        "operation": "create_humanoid_character",
        "name": name,
        "archetype": archetype,
        "height_m": height_m,
        "blend_filepath": str(blend_filepath) if blend_filepath else None,
        "expected_actions": ["Idle", "Walk", "Run", "Attack", "Dodge", "Hit", "Death"],
        "expected_materials": 12 if archetype == "ether-forger-v2" else 8,
        "dry_run": bool(params.get("dry_run", True)),
    }
    if plan["dry_run"]:
        return {"executed": False, "plan": plan}
    checkpoint = _checkpoint("before-create-character", bool(params.get("create_checkpoint", True)))
    try:
        if archetype == "ether-forger-v2":
            from .character_factory_v2 import create_ether_forger_v2

            created = create_ether_forger_v2(name, height_m)
        else:
            from .character_factory import create_ether_forger

            created = create_ether_forger(name, height_m)
    except ValueError as exc:
        raise OperationError("character_generation_failed", str(exc)) from exc
    if blend_filepath:
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_filepath))
    validation = _validate_character(
        {
            "armature_name": created["armature"],
            "required_actions": ["idle", "walk", "run", "attack", "dodge", "hit", "death"],
            "triangle_budget": 60_000,
            "material_budget": 12,
        }
    )
    return {
        "executed": True,
        "plan": plan,
        "checkpoint": checkpoint,
        "created": created,
        "blend_filepath": str(blend_filepath) if blend_filepath else bpy.data.filepath or None,
        "validation": validation,
    }


def _import_asset(params: dict[str, Any]) -> dict[str, Any]:
    filepath = Path(str(params.get("filepath", ""))).resolve()
    if not filepath.is_file():
        raise OperationError("file_not_found", f"Asset does not exist: {filepath}")
    extension = filepath.suffix.lower()
    if extension not in {".fbx", ".glb", ".gltf", ".obj"}:
        raise OperationError("unsupported_file", f"Unsupported asset extension: {extension}")
    dry_run = bool(params.get("dry_run", True))
    plan = {
        "operation": "import_asset",
        "filepath": str(filepath),
        "format": extension[1:],
        "dry_run": dry_run,
    }
    if dry_run:
        return {"executed": False, "plan": plan}
    checkpoint = _checkpoint("before-import", bool(params.get("create_checkpoint", True)))
    before = set(bpy.data.objects.keys())
    if extension in {".glb", ".gltf"}:
        bpy.ops.import_scene.gltf(filepath=str(filepath))
    elif extension == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(filepath))
    else:
        bpy.ops.wm.obj_import(filepath=str(filepath))
    imported = sorted(set(bpy.data.objects.keys()) - before)
    return {"executed": True, "plan": plan, "checkpoint": checkpoint, "imported_objects": imported}


def _normalize_character(params: dict[str, Any]) -> dict[str, Any]:
    armature = _find_armature(params.get("armature_name"))
    objects = _character_objects(armature)
    before = _world_bounds(objects)
    target_height = float(params.get("target_height_m", 1.8))
    if not 0.2 <= target_height <= 20:
        raise OperationError("invalid_height", "target_height_m must be between 0.2 and 20.")
    current_height = float(before["height"])
    if current_height <= 0.0001:
        raise OperationError("invalid_bounds", "Character height is zero.")
    scale_factor = target_height / current_height
    plan = {
        "operation": "normalize_character",
        "armature": armature.name,
        "current_height_m": current_height,
        "target_height_m": target_height,
        "uniform_scale_factor": round(scale_factor, 8),
        "center_xy": bool(params.get("center_xy", True)),
        "place_on_ground": bool(params.get("place_on_ground", True)),
        "dry_run": bool(params.get("dry_run", True)),
    }
    if plan["dry_run"]:
        return {"executed": False, "plan": plan, "bounds_before": before}
    checkpoint = _checkpoint("before-normalize", bool(params.get("create_checkpoint", True)))
    armature.scale *= scale_factor
    bpy.context.view_layer.update()
    scaled = _world_bounds(objects)
    offset = Vector((0.0, 0.0, 0.0))
    if plan["center_xy"]:
        offset.x = -(float(scaled["min"][0]) + float(scaled["max"][0])) / 2
        offset.y = -(float(scaled["min"][1]) + float(scaled["max"][1])) / 2
    if plan["place_on_ground"]:
        offset.z = -float(scaled["min"][2])
    armature.location += offset
    bpy.context.view_layer.update()
    return {
        "executed": True,
        "plan": plan,
        "checkpoint": checkpoint,
        "translation": [round(value, 8) for value in offset],
        "bounds_before": before,
        "bounds_after": _world_bounds(objects),
    }


def _rename_actions(params: dict[str, Any]) -> dict[str, Any]:
    mapping = params.get("mapping", {})
    if not isinstance(mapping, dict) or not mapping:
        raise OperationError("invalid_mapping", "mapping must be a non-empty object.")
    existing = set(bpy.data.actions.keys())
    missing = sorted(name for name in mapping if name not in existing)
    collisions = sorted(new for old, new in mapping.items() if new in existing and new not in mapping)
    if collisions:
        raise OperationError(
            "name_collision", "Action rename would overwrite existing names.", {"names": collisions}
        )
    plan = {
        "operation": "rename_actions",
        "renames": [{"from": old, "to": new} for old, new in mapping.items() if old in existing],
        "missing": missing,
        "dry_run": bool(params.get("dry_run", True)),
    }
    if plan["dry_run"]:
        return {"executed": False, "plan": plan}
    checkpoint = _checkpoint("before-rename-actions", bool(params.get("create_checkpoint", True)))
    temporary: dict[str, str] = {}
    for old, new in mapping.items():
        action = bpy.data.actions.get(old)
        if action and old != new:
            temp = f"__mcp_{uuid.uuid4().hex}"
            action.name = temp
            temporary[temp] = new
    for temp, new in temporary.items():
        bpy.data.actions[temp].name = new
    return {"executed": True, "plan": plan, "checkpoint": checkpoint}


def _supported_operator_call(operator, **kwargs):
    try:
        supported = {item.identifier for item in operator.get_rna_type().properties}
        filtered = {key: value for key, value in kwargs.items() if key in supported}
    except Exception:
        filtered = kwargs
    return operator(**filtered)


def _export_character_glb(params: dict[str, Any]) -> dict[str, Any]:
    filepath = Path(str(params.get("filepath", ""))).resolve()
    if filepath.suffix.lower() != ".glb":
        raise OperationError("unsupported_file", "Character export destination must end in .glb.")
    if not filepath.parent.is_dir():
        raise OperationError("missing_directory", f"Export directory does not exist: {filepath.parent}")
    armature = _find_armature(params.get("armature_name"))
    objects = _character_objects(armature)
    include_animations = bool(params.get("include_animations", True))
    plan = {
        "operation": "export_character_glb",
        "filepath": str(filepath),
        "armature": armature.name,
        "objects": [obj.name for obj in objects],
        "include_animations": include_animations,
        "dry_run": bool(params.get("dry_run", True)),
    }
    if plan["dry_run"]:
        return {
            "executed": False,
            "plan": plan,
            "validation": _validate_character({"armature_name": armature.name}),
        }

    selected_before = list(bpy.context.selected_objects)
    active_before = bpy.context.view_layer.objects.active
    try:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = armature
        result = _supported_operator_call(
            bpy.ops.export_scene.gltf,
            filepath=str(filepath),
            export_format="GLB",
            use_selection=True,
            export_animations=include_animations,
            export_skins=True,
            export_morph=True,
            export_apply=True,
            export_yup=True,
            export_animation_mode="ACTIONS",
        )
    finally:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in selected_before:
            if obj.name in bpy.data.objects:
                obj.select_set(True)
        if active_before and active_before.name in bpy.data.objects:
            bpy.context.view_layer.objects.active = active_before
    if not filepath.is_file():
        raise OperationError("export_failed", "Blender returned without creating the GLB file.")
    return {
        "executed": True,
        "plan": plan,
        "operator_result": sorted(result),
        "bytes": filepath.stat().st_size,
        "validation": _validate_character({"armature_name": armature.name}),
    }


class BLENDER_MCP_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    host: StringProperty(name="Host", default="127.0.0.1")
    port: IntProperty(name="Port", default=9876, min=1, max=65535)
    auth_token: StringProperty(name="Token", default="", subtype="PASSWORD")
    auto_start: BoolProperty(name="Start bridge when the file opens", default=False)

    def draw(self, _context):
        layout = self.layout
        layout.prop(self, "host")
        layout.prop(self, "port")
        layout.prop(self, "auth_token")
        layout.prop(self, "auto_start")
        layout.label(text="Use loopback only. Configure the same token in your MCP client.")


class BLENDER_MCP_OT_Start(bpy.types.Operator):
    bl_idname = "blender_mcp.start_bridge"
    bl_label = "Start MCP Bridge"

    def execute(self, _context):
        global BRIDGE_SERVER
        preferences = _addon_preferences()
        if preferences is None:
            self.report({"ERROR"}, "Add-on preferences are unavailable.")
            return {"CANCELLED"}
        if BRIDGE_SERVER and BRIDGE_SERVER.running:
            self.report({"INFO"}, "Bridge is already running.")
            return {"FINISHED"}
        try:
            BRIDGE_SERVER = BridgeServer(preferences.host, preferences.port, preferences.auth_token)
            BRIDGE_SERVER.start()
        except Exception as exc:
            BRIDGE_SERVER = None
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Bridge listening on {preferences.host}:{preferences.port}")
        return {"FINISHED"}


class BLENDER_MCP_OT_Stop(bpy.types.Operator):
    bl_idname = "blender_mcp.stop_bridge"
    bl_label = "Stop MCP Bridge"

    def execute(self, _context):
        global BRIDGE_SERVER
        if BRIDGE_SERVER:
            BRIDGE_SERVER.stop()
            BRIDGE_SERVER = None
        self.report({"INFO"}, "Bridge stopped.")
        return {"FINISHED"}


class BLENDER_MCP_PT_Panel(bpy.types.Panel):
    bl_label = "Character Pipeline"
    bl_idname = "BLENDER_MCP_PT_character_pipeline"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Blender MCP"

    def draw(self, _context):
        layout = self.layout
        running = bool(BRIDGE_SERVER and BRIDGE_SERVER.running)
        layout.label(text="Running" if running else "Stopped", icon="CHECKMARK" if running else "CANCEL")
        row = layout.row(align=True)
        row.operator("blender_mcp.start_bridge", icon="PLAY")
        row.operator("blender_mcp.stop_bridge", icon="PAUSE")
        layout.separator()
        layout.label(text="Safe tools only; no arbitrary Python.", icon="LOCKED")


CLASSES = (
    BLENDER_MCP_Preferences,
    BLENDER_MCP_OT_Start,
    BLENDER_MCP_OT_Stop,
    BLENDER_MCP_PT_Panel,
)


def _load_post(_unused) -> None:
    preferences = _addon_preferences()
    if preferences and preferences.auto_start and not (BRIDGE_SERVER and BRIDGE_SERVER.running):
        bpy.ops.blender_mcp.start_bridge()


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if _load_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_load_post)


def unregister() -> None:
    global BRIDGE_SERVER
    if BRIDGE_SERVER:
        BRIDGE_SERVER.stop()
        BRIDGE_SERVER = None
    if _load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_load_post)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
