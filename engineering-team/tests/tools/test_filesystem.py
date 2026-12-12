from pathlib import Path

from backend.tools.filesystem import list_directory, read_file


def test_read_file_returns_structured_content(tmp_path: Path):
    (tmp_path / "hello.txt").write_text("hello tool", encoding="utf-8")
    result = read_file(tmp_path, "hello.txt")
    assert result.success is True
    assert result.data == {"path": "hello.txt", "size_bytes": 10, "content": "hello tool"}


def test_list_directory_returns_structured_entries(tmp_path: Path):
    (tmp_path / "folder").mkdir()
    (tmp_path / "hello.txt").write_text("hello", encoding="utf-8")
    result = list_directory(tmp_path)
    assert result.success is True
    assert result.data["entries"] == [
        {"name": "folder", "type": "directory", "size_bytes": None},
        {"name": "hello.txt", "type": "file", "size_bytes": 5},
    ]


def test_read_file_rejects_workspace_escape(tmp_path: Path):
    result = read_file(tmp_path, "../secret.txt")
    assert result.success is False
    assert result.error_code in {"permission_denied", "not_found"}


def test_read_file_reports_missing_file(tmp_path: Path):
    result = read_file(tmp_path, "missing.txt")
    assert result.success is False
    assert result.error_code == "not_found"
