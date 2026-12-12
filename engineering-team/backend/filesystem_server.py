"""Restricted read-only filesystem MCP server used by AgentForge."""
import argparse
from pathlib import Path

from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from backend.tools.filesystem import read_file


def build_server(workspace: Path) -> MCPServer:
    root = workspace.resolve(strict=True)
    server = MCPServer("agentforge-filesystem", version="1.0.0")

    @server.tool(
        name="read_text_file",
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        ),
        structured_output=False,
    )
    def read_text_file(path: str) -> str:
        """Read one UTF-8 text file inside the restricted workspace."""
        result = read_file(root, path)
        if not result.success:
            raise ValueError(result.error_message or result.error_code or "read failed")
        return str(result.data["content"])

    return server


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True, type=Path)
    args = parser.parse_args()
    build_server(args.workspace).run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
