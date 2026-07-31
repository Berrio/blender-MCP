"""Safe MCP tooling for repeatable Blender character workflows."""

from .config import Settings
from .service import BlenderService

__all__ = ["BlenderService", "Settings"]
__version__ = "0.1.0"
