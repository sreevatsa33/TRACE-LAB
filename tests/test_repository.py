from pathlib import Path

import pytest

from agent.tools.repository import (
    list_repository_files,
    read_repository_file,
    search_repository,
    execute_tool
)


@pytest.fixture
def repository(tmp_path):
    (tmp_path / "main.py").write_text(
        "def investigate():\n    return 'failure'\n",
        encoding="utf-8"
    )
    (tmp_path / "README.md").write_text(
        "# Test Repository\n",
        encoding="utf-8"
    )
    (tmp_path / ".env").write_text(
        "SECRET=value\n",
        encoding="utf-8"
    )
    return tmp_path


def test_lists_supported_files(repository):
    result = list_repository_files(str(repository))
    assert "main.py" in result["files"]
    assert "README.md" in result["files"]
    assert ".env" not in result["files"]


def test_reads_repository_file(repository):
    result = read_repository_file(str(repository), "main.py")
    assert "investigate" in result["content"]


def test_searches_repository(repository):
    result = search_repository(str(repository), "failure")
    assert len(result["matches"]) == 1
    assert result["matches"][0]["path"] == "main.py"


def test_rejects_path_traversal(repository, tmp_path):
    outside = tmp_path.parent / "outside.py"
    outside.write_text("private", encoding="utf-8")

    with pytest.raises(ValueError):
        read_repository_file(str(repository), "../outside.py")


def test_rejects_unapproved_tool(repository):
    with pytest.raises(ValueError):
        execute_tool("run_shell", {}, str(repository))


def test_rejects_empty_search(repository):
    with pytest.raises(ValueError):
        search_repository(str(repository), " ")


def test_rejects_environment_files(repository):
    with pytest.raises(ValueError):
        read_repository_file(str(repository), ".env")


def test_rejects_unsupported_files(repository):
    (repository / "secret.pem").write_text("private", encoding="utf-8")

    with pytest.raises(ValueError):
        read_repository_file(str(repository), "secret.pem")


def test_accepts_authorized_repository_path(repository):
    result = execute_tool(
        "list_repository_files",
        {"path": str(repository), "limit": 10},
        str(repository)
    )
    assert "main.py" in result["files"]


def test_rejects_different_repository_path(repository, tmp_path):
    other = tmp_path / "other"
    other.mkdir()

    with pytest.raises(ValueError):
        execute_tool(
            "list_repository_files",
            {"path": str(other)},
            str(repository)
        )


def test_rejects_wrong_argument_types(repository):
    with pytest.raises(ValueError):
        execute_tool(
            "search_repository",
            {"query": 123},
            str(repository)
        )
