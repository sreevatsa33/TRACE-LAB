import os
from pathlib import Path

IGNORED_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__",
    ".next", "dist", "build", ".pytest_cache", ".mypy_cache"
}

TEXT_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".json", ".md",
    ".txt", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".html", ".css", ".scss", ".sh", ".sql", ".go",
    ".rs", ".java", ".c", ".cpp", ".h", ".hpp"
}

MAX_FILE_SIZE = 500_000
MAX_READ_CHARS = 20_000


def repository_root(root: str) -> Path:
    path = Path(root).expanduser().resolve(strict=True)
    if not path.is_dir():
        raise ValueError("Repository path must be a directory")
    return path


def safe_path(root: Path, relative_path: str) -> Path:
    requested = Path(relative_path)

    if requested.is_absolute():
        raise ValueError("Absolute paths are not permitted")

    if any(part in IGNORED_DIRS or part in {".ssh", ".aws"} for part in requested.parts):
        raise ValueError("Access to restricted directories is prohibited")

    candidate = (root / requested).resolve(strict=True)

    if not candidate.is_relative_to(root):
        raise ValueError("Path escapes repository boundary")

    if not candidate.is_file():
        raise ValueError("Path must reference a file")

    name = candidate.name.lower()

    if (
        name == ".env"
        or name.startswith(".env.")
        or name in {"id_rsa", "id_ed25519", "credentials", "secrets.json"}
        or candidate.suffix.lower() in {".pem", ".key", ".p12", ".pfx"}
        or candidate.suffix.lower() not in TEXT_EXTENSIONS
    ):
        raise ValueError("Access to sensitive or unsupported files is prohibited")

    if candidate.stat().st_size > MAX_FILE_SIZE:
        raise ValueError("File exceeds the permitted size")

    return candidate


def list_repository_files(root: str, limit: int = 200) -> dict:
    base = repository_root(root)
    files = []

    for current, directories, filenames in os.walk(base, followlinks=False):
        directories[:] = [
            name for name in directories
            if name not in IGNORED_DIRS
            and not (Path(current) / name).is_symlink()
        ]

        for filename in filenames:
            path = Path(current) / filename

            if path.is_symlink():
                continue

            if path.suffix.lower() not in TEXT_EXTENSIONS:
                continue

            try:
                if path.stat().st_size <= MAX_FILE_SIZE:
                    files.append(str(path.relative_to(base)))
            except OSError:
                continue

            if len(files) >= min(max(limit, 1), 500):
                return {"files": files, "truncated": True}

    return {"files": files, "truncated": False}


def read_repository_file(root: str, path: str) -> dict:
    base = repository_root(root)
    target = safe_path(base, path)
    content = target.read_text(encoding="utf-8", errors="replace")
    truncated = len(content) > MAX_READ_CHARS

    return {
        "path": str(target.relative_to(base)),
        "content": content[:MAX_READ_CHARS],
        "truncated": truncated
    }


def search_repository(root: str, query: str, limit: int = 30) -> dict:
    if not query.strip():
        raise ValueError("Search query cannot be empty")

    base = repository_root(root)
    matches = []
    max_matches = min(max(limit, 1), 100)

    for current, directories, filenames in os.walk(base, followlinks=False):
        directories[:] = [
            name for name in directories
            if name not in IGNORED_DIRS
            and not (Path(current) / name).is_symlink()
        ]

        for filename in filenames:
            path = Path(current) / filename

            if path.is_symlink():
                continue

            try:
                target = safe_path(base, str(path.relative_to(base)))
                lines = target.read_text(
                    encoding="utf-8",
                    errors="replace"
                ).splitlines()

                for number, line in enumerate(lines, 1):
                    if query.casefold() in line.casefold():
                        matches.append({
                            "path": str(path.relative_to(base)),
                            "line": number,
                            "text": line[:500]
                        })

                        if len(matches) >= max_matches:
                            return {"matches": matches, "truncated": True}

            except (OSError, UnicodeError, ValueError):
                continue

    return {"matches": matches, "truncated": False}


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "list_repository_files",
            "description": "List supported source and documentation files in the repository.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Must match the repository root supplied by the backend."},
                    "limit": {"type": "integer"}
                },
                "required": [],
                "additionalProperties": False
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_repository",
            "description": "Search repository text files for an exact case-insensitive substring.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "limit": {"type": "integer"}
                },
                "required": ["query"],
                "additionalProperties": False
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_repository_file",
            "description": "Read a supported text file using its repository-relative path.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"}
                },
                "required": ["path"],
                "additionalProperties": False
            }
        }
    }
]


def execute_tool(name: str, arguments: dict, root: str) -> dict:
    schemas = {
        "list_repository_files": {
            "allowed": {"path", "limit"},
            "required": set(),
            "types": {"path": str, "limit": int}
        },
        "search_repository": {
            "allowed": {"query", "limit"},
            "required": {"query"},
            "types": {"query": str, "limit": int}
        },
        "read_repository_file": {
            "allowed": {"path"},
            "required": {"path"},
            "types": {"path": str}
        }
    }

    if name not in schemas:
        raise ValueError("Tool is not approved")

    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object")

    arguments = {
        key: value
        for key, value in arguments.items()
        if value is not None
    }

    schema = schemas[name]
    unknown = set(arguments) - schema["allowed"]
    missing = schema["required"] - set(arguments)

    if unknown:
        raise ValueError(f"Unexpected tool arguments: {sorted(unknown)}")

    if missing:
        raise ValueError(f"Missing tool arguments: {sorted(missing)}")

    for key, value in arguments.items():
        expected = schema["types"][key]

        if not isinstance(value, expected) or (
            expected is int and isinstance(value, bool)
        ):
            raise ValueError(f"Invalid type for argument: {key}")

    if name == "list_repository_files":
        arguments = dict(arguments)
        requested_root = arguments.pop("path", None)

        if requested_root is not None:
            if repository_root(requested_root) != repository_root(root):
                raise ValueError("Requested path does not match the authorized repository root")

        return list_repository_files(root, **arguments)

    if name == "search_repository":
        return search_repository(root, **arguments)

    return read_repository_file(root, **arguments)
