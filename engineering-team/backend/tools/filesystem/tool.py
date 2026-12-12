"""Headless filesystem tools restricted to a configured workspace."""
from __future__ import annotations

from pathlib import Path

from backend.tools import ToolResult

MAX_FILE_BYTES = 64 * 1024
MAX_DIRECTORY_ENTRIES = 500


def _resolve(workspace: Path, requested: str, *, must_exist: bool = True) -> Path:
    if not requested or "\x00" in requested:
        raise ValueError("path is required")
    relative = Path(requested)
    if relative.is_absolute():
        raise PermissionError("absolute paths are forbidden")
    root = workspace.resolve(strict=True)
    candidate = (root / relative).resolve(strict=must_exist)
    if not candidate.is_relative_to(root):
        raise PermissionError("path escapes the restricted workspace")
    return candidate


def read_file(workspace: Path, path: str) -> ToolResult:
    """Read one UTF-8 file within the workspace and return structured data."""
    try:
        candidate = _resolve(workspace, path)
        if not candidate.is_file():
            return ToolResult.fail("not_a_file", "path is not a regular file")
        size = candidate.stat().st_size
        if size > MAX_FILE_BYTES:
            return ToolResult.fail("file_too_large", f"file exceeds {MAX_FILE_BYTES} bytes")
        content = candidate.read_text(encoding="utf-8")
    except PermissionError as exc:
        return ToolResult.fail("permission_denied", str(exc))
    except FileNotFoundError:
        return ToolResult.fail("not_found", "file does not exist")
    except UnicodeDecodeError:
        return ToolResult.fail("unsupported_encoding", "file is not valid UTF-8 text")
    except OSError as exc:
        return ToolResult.fail("filesystem_error", type(exc).__name__)
    return ToolResult.ok({"path": path, "size_bytes": size, "content": content})


def list_directory(workspace: Path, path: str = ".") -> ToolResult:
    """List one directory within the workspace without recursive traversal."""
    try:
        candidate = _resolve(workspace, path)
        if not candidate.is_dir():
            return ToolResult.fail("not_a_directory", "path is not a directory")
        entries = sorted(candidate.iterdir(), key=lambda item: (not item.is_dir(), item.name.casefold()))
        if len(entries) > MAX_DIRECTORY_ENTRIES:
            return ToolResult.fail("directory_too_large", f"directory exceeds {MAX_DIRECTORY_ENTRIES} entries")
        data = [
            {"name": item.name, "type": "directory" if item.is_dir() else "file", "size_bytes": item.stat().st_size if item.is_file() else None}
            for item in entries
        ]
    except PermissionError as exc:
        return ToolResult.fail("permission_denied", str(exc))
    except FileNotFoundError:
        return ToolResult.fail("not_found", "directory does not exist")
    except OSError as exc:
        return ToolResult.fail("filesystem_error", type(exc).__name__)
    return ToolResult.ok({"path": path, "entries": data})
