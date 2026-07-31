import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "skills" / "blender-character-pipeline"


def test_skill_frontmatter_and_references() -> None:
    skill_path = SKILL_ROOT / "SKILL.md"
    content = skill_path.read_text(encoding="utf-8")
    _, frontmatter, body = content.split("---", maxsplit=2)
    metadata = yaml.safe_load(frontmatter)

    assert metadata.keys() == {"name", "description"}
    assert metadata["name"] == "blender-character-pipeline"
    assert all(token in metadata["description"] for token in ("FBX", "GLB", "orientación"))
    assert "TODO" not in content
    assert len(body.splitlines()) < 500

    links = re.findall(r"\[[^]]+]\((references/[^)]+)\)", body)
    assert links
    assert all((SKILL_ROOT / link).is_file() for link in links)


def test_skill_ui_metadata_declares_mcp_dependency() -> None:
    metadata = yaml.safe_load(
        (SKILL_ROOT / "agents" / "openai.yaml").read_text(encoding="utf-8")
    )

    interface = metadata["interface"]
    assert 25 <= len(interface["short_description"]) <= 64
    assert "$blender-character-pipeline" in interface["default_prompt"]

    tools = metadata["dependencies"]["tools"]
    assert tools == [
        {
            "type": "mcp",
            "value": "blender-character-pipeline",
            "description": "Servidor MCP local y seguro para preparar personajes en Blender",
        }
    ]
