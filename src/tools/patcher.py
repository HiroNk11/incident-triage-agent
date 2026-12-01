import hashlib
from pydantic import Field
from agent.models import StrictModel
from tools.filesystem import Sandbox


class WriteInput(StrictModel):
    path: str = Field(max_length=500)
    content: str = Field(max_length=32000)


class Patcher:
    def __init__(self, sandbox: Sandbox, allowed: set[str]):
        self.sandbox, self.allowed = sandbox, frozenset(allowed)

    def write_file(self, path: str, content: str) -> dict:
        if path not in self.allowed:
            raise ValueError("File is not in the exact write allowlist")
        target = self.sandbox.resolve(path)
        before = target.read_bytes()
        after = content.encode("utf-8")
        if len(after) > 32000:
            raise ValueError("File exceeds 32 KB")
        target.write_bytes(after)
        return {"path": path, "before_sha256": hashlib.sha256(before).hexdigest(),
                "after_sha256": hashlib.sha256(after).hexdigest(), "bytes": len(after)}
