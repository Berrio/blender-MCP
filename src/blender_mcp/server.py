"""MCP surface for the Blender character pipeline."""

from __future__ import annotations

from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from .service import BlenderService

INSTRUCTIONS = """
Use these tools to prepare humanoid game characters in Blender through an allowlisted local bridge.
Start with blender_status, inspect the scene, and validate before mutating it. Mutating tools default
to dry_run=true. Review the returned plan, then repeat with dry_run=false only when the user requested
the change. Keep original source assets and license metadata outside generated export folders.
""".strip()

mcp = FastMCP(
    "Berrio Blender Character Pipeline",
    instructions=INSTRUCTIONS,
    json_response=True,
)
service = BlenderService()


@mcp.tool()
def blender_status() -> dict:
    """Check whether the local Blender add-on bridge is running and report its capabilities."""
    return service.status()


@mcp.tool()
def blender_scene_summary() -> dict:
    """Summarize the open Blender file, object counts, armatures, meshes, actions, and save state."""
    return service.scene_summary()


@mcp.tool()
def blender_list_objects(
    object_type: Annotated[
        str | None, Field(description="Optional Blender type such as MESH or ARMATURE")
    ] = None,
    limit: Annotated[int, Field(ge=1, le=1000)] = 200,
) -> dict:
    """List Blender scene objects without modifying the scene."""
    return service.list_objects(object_type=object_type, limit=limit)


@mcp.tool()
def blender_validate_character(
    armature_name: str | None = None,
    required_actions: list[str] | None = None,
    triangle_budget: Annotated[int, Field(ge=1, le=10_000_000)] = 60_000,
    material_budget: Annotated[int, Field(ge=1, le=10_000)] = 12,
) -> dict:
    """Validate a humanoid for game export: rig, meshes, actions, bounds, triangles, and materials."""
    return service.validate_character(
        armature_name=armature_name,
        required_actions=required_actions,
        triangle_budget=triangle_budget,
        material_budget=material_budget,
    )


@mcp.tool()
def blender_import_asset(
    filepath: Annotated[str, Field(description="FBX, GLB, GLTF, or OBJ path inside an allowed workspace")],
    dry_run: bool = True,
    create_checkpoint: bool = True,
) -> dict:
    """Plan or import a supported character asset. Mutation requires dry_run=false."""
    return service.import_asset(filepath, dry_run=dry_run, create_checkpoint=create_checkpoint)


@mcp.tool()
def blender_create_humanoid_character(
    name: Annotated[
        str,
        Field(
            min_length=2,
            max_length=48,
            pattern=r"^[A-Za-z][A-Za-z0-9 _-]+$",
            description="Stable character name used as the Blender object prefix",
        ),
    ] = "EtherForger",
    archetype: Literal["ether-forger", "ether-forger-v2"] = "ether-forger",
    height_m: Annotated[float, Field(ge=1.4, le=2.4)] = 1.9,
    blend_filepath: Annotated[
        str | None,
        Field(description="Optional destination .blend file inside an allowed workspace"),
    ] = None,
    dry_run: bool = True,
    create_checkpoint: bool = True,
) -> dict:
    """Plan or generate an original rigged humanoid with seven canonical game actions."""
    return service.create_humanoid_character(
        name,
        archetype=archetype,
        height_m=height_m,
        blend_filepath=blend_filepath,
        dry_run=dry_run,
        create_checkpoint=create_checkpoint,
    )


@mcp.tool()
def blender_normalize_character(
    armature_name: str | None = None,
    target_height_m: Annotated[float, Field(ge=0.2, le=20)] = 1.8,
    center_xy: bool = True,
    place_on_ground: bool = True,
    dry_run: bool = True,
    create_checkpoint: bool = True,
) -> dict:
    """Plan or normalize a character's height, horizontal center, and ground placement."""
    return service.normalize_character(
        armature_name=armature_name,
        target_height_m=target_height_m,
        center_xy=center_xy,
        place_on_ground=place_on_ground,
        dry_run=dry_run,
        create_checkpoint=create_checkpoint,
    )


@mcp.tool()
def blender_rename_actions(
    mapping: Annotated[dict[str, str], Field(description="Current action name to canonical action name")],
    dry_run: bool = True,
    create_checkpoint: bool = True,
) -> dict:
    """Plan or rename Blender actions to stable game-facing clip names."""
    return service.rename_actions(mapping, dry_run=dry_run, create_checkpoint=create_checkpoint)


@mcp.tool()
def blender_export_character_glb(
    filepath: Annotated[str, Field(description="Destination .glb path inside an allowed workspace")],
    armature_name: str | None = None,
    include_animations: bool = True,
    dry_run: bool = True,
) -> dict:
    """Plan or export one armature and its bound meshes as an optimized game-ready GLB."""
    return service.export_glb(
        filepath,
        armature_name=armature_name,
        include_animations=include_animations,
        dry_run=dry_run,
    )


@mcp.resource("blender://character-pipeline/workflow")
def character_pipeline_workflow() -> str:
    """Recommended safe workflow for preparing a game character."""
    return """# Character pipeline

1. Call `blender_status` and `blender_scene_summary`.
2. Generate `ether-forger` (compact) or `ether-forger-v2` (semirealistic) with `dry_run=true`;
   review, then repeat with `dry_run=false`.
3. Validate the armature, mesh budgets, and required clips.
4. Normalize with a dry run first; preserve a checkpoint for mutations.
5. Rename actions to `Idle`, `Walk`, `Run`, `Attack`, `Dodge`, `Hit`, and `Death`.
6. Validate again.
7. Export GLB with a dry run first and retain the original source plus its license.
"""


@mcp.resource("blender://character-pipeline/security")
def security_model() -> str:
    """Security model and mutation policy."""
    return """# Security model

- The Blender bridge binds only to loopback.
- No arbitrary Python execution tool exists.
- MCP filesystem paths are restricted to configured workspace roots.
- Mutating tools default to dry-run mode.
- Scene mutations support a `.blend` checkpoint when the current file has been saved.
- Set the same `BLENDER_MCP_TOKEN` in the MCP process and Blender add-on for authenticated requests.
"""


@mcp.prompt()
def prepare_game_character(asset_path: str, output_path: str, armature_name: str = "") -> str:
    """Generate a safe execution checklist for importing and exporting one character."""
    target = f" using armature `{armature_name}`" if armature_name else " using the detected armature"
    return (
        f"Prepare `{asset_path}` as a game character{target} and export it to `{output_path}`. "
        "Inspect first. Run every mutation as a dry run, explain the plan, then execute only after "
        "the user has requested the mutation. Validate before and after export."
    )
