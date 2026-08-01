"""Produce the Ether Forger through a real MCP stdio session and Blender bridge."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def structured_payload(result) -> dict:
    if result.structuredContent:
        return result.structuredContent
    for item in result.content:
        if getattr(item, "type", None) == "text":
            parsed = json.loads(item.text)
            if isinstance(parsed, dict):
                return parsed
    raise RuntimeError(f"Tool returned no structured object: {result.content}")


async def call(session: ClientSession, name: str, arguments: dict) -> dict:
    result = await session.call_tool(name, arguments)
    if result.isError:
        raise RuntimeError(f"{name} failed: {result.content}")
    return structured_payload(result)


async def produce(args: argparse.Namespace) -> dict:
    env = os.environ.copy()
    env["BLENDER_MCP_PORT"] = str(args.port)
    env["BLENDER_MCP_WORKSPACE_ROOTS"] = str(args.workspace_root.resolve())
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "blender_mcp"],
        env=env,
    )
    async with (
        stdio_client(parameters) as (read_stream, write_stream),
        ClientSession(read_stream, write_stream) as session,
    ):
        await session.initialize()
        status = await call(session, "blender_status", {})
        if not status.get("connected"):
            raise RuntimeError(f"Blender bridge is unavailable: {status}")
        baseline = await call(session, "blender_scene_summary", {})

        creation_arguments = {
            "name": args.name,
            "archetype": args.archetype,
            "height_m": args.height,
            "blend_filepath": str(args.blend_output.resolve()),
            "create_checkpoint": False,
        }
        plan = await call(
            session,
            "blender_create_humanoid_character",
            {**creation_arguments, "dry_run": True},
        )
        if plan.get("executed") is not False:
            raise RuntimeError(f"Creation dry-run contract failed: {plan}")
        created = await call(
            session,
            "blender_create_humanoid_character",
            {**creation_arguments, "dry_run": False},
        )
        armature = created["created"]["armature"]
        validation = await call(
            session,
            "blender_validate_character",
            {
                "armature_name": armature,
                "required_actions": ["Idle", "Walk", "Run", "Attack", "Dodge", "Hit", "Death"],
                "triangle_budget": args.triangle_budget,
                "material_budget": 12,
            },
        )
        if not validation.get("valid"):
            raise RuntimeError(f"Generated character is invalid: {validation}")

        export_arguments = {
            "filepath": str(args.glb_output.resolve()),
            "armature_name": armature,
            "include_animations": True,
        }
        export_plan = await call(
            session,
            "blender_export_character_glb",
            {**export_arguments, "dry_run": True},
        )
        if export_plan.get("executed") is not False:
            raise RuntimeError(f"Export dry-run contract failed: {export_plan}")
        exported = await call(
            session,
            "blender_export_character_glb",
            {**export_arguments, "dry_run": False},
        )
        return {
            "status": "ok",
            "archetype": args.archetype,
            "bridge": status["bridge"],
            "baseline_objects": baseline["objects"],
            "creation_plan": plan["plan"],
            "armature": armature,
            "bones": validation["bones"],
            "meshes": len(validation["meshes"]),
            "triangles": validation["triangles"],
            "materials": len(validation["materials"]),
            "actions": validation["actions"],
            "height_m": validation["bounds"]["height"],
            "blend": str(args.blend_output.resolve()),
            "glb": str(args.glb_output.resolve()),
            "glb_bytes": exported["bytes"],
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=9877)
    parser.add_argument("--name", default="EtherForger")
    parser.add_argument("--archetype", choices=("ether-forger", "ether-forger-v2"), default="ether-forger")
    parser.add_argument("--height", type=float, default=1.9)
    parser.add_argument("--triangle-budget", type=int, default=60_000)
    parser.add_argument("--workspace-root", type=Path, required=True)
    parser.add_argument("--blend-output", type=Path, required=True)
    parser.add_argument("--glb-output", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.blend_output.parent.mkdir(parents=True, exist_ok=True)
    args.glb_output.parent.mkdir(parents=True, exist_ok=True)
    try:
        report = asyncio.run(produce(args))
        print("ETHER_FORGER_MCP=" + json.dumps(report, ensure_ascii=False))
    finally:
        args.stop_file.parent.mkdir(parents=True, exist_ok=True)
        args.stop_file.write_text("stop", encoding="utf-8")


if __name__ == "__main__":
    main()
