from pathlib import Path
import stat
from pydantic import Field
from agent.models import StrictModel


class PathInput(StrictModel):
    path: str = Field(max_length=500)


class SearchInput(StrictModel):
    query: str = Field(min_length=1, max_length=200)


class EmptyInput(StrictModel):
    pass


class Sandbox:
    """Path boundary for a trusted, local evaluation fixture (not OS isolation)."""
    def __init__(self, root: Path):
        self.root = root.resolve(strict=True)

    def resolve(self, path: str) -> Path:
        relative = Path(path)
        if "hidden_tests" in {part.casefold() for part in relative.parts}:
            raise ValueError("Evaluation-only paths are forbidden")
        if relative.is_absolute() or relative.drive or ".." in relative.parts:
            raise ValueError("Only relative paths without traversal are allowed")
        target = self.root / relative
        for item in [target, *target.parents]:
            if item == self.root:
                break
            attributes = getattr(item.lstat(), "st_file_attributes", 0) if item.exists() else 0
            if item.is_symlink() or attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                raise ValueError("Links are forbidden")
        resolved = target.resolve()
        if not resolved.is_relative_to(self.root):
            raise ValueError("Path escapes sandbox")
        if resolved.is_file() and resolved.stat().st_nlink > 1:
            raise ValueError("Hard links are forbidden")
        return resolved

    def list_files(self) -> dict:
        paths = []
        for p in sorted(self.root.rglob("*.py")):
            relative = p.relative_to(self.root).as_posix()
            self.resolve(relative)
            if "__pycache__" not in p.parts:
                paths.append(relative)
        return {"files": paths[:200], "truncated": len(paths) > 200}

    def read_file(self, path: str) -> dict:
        p = self.resolve(path)
        if p.suffix not in {".py", ".md", ".toml", ".json", ".txt"}:
            raise ValueError("File type not allowed")
        if p.stat().st_size > 32000:
            raise ValueError("File exceeds 32 KB")
        return {"path": path, "content": p.read_text(encoding="utf-8")}

    def search_code(self, query: str) -> dict:
        hits = []
        for path in self.list_files()["files"]:
            for number, line in enumerate(self.read_file(path)["content"].splitlines(), 1):
                if query in line:
                    hits.append({"path": path, "line": number, "text": line[:500]})
                    if len(hits) == 100:
                        return {"matches": hits, "truncated": True}
        return {"matches": hits, "truncated": False}
