import json
import os
from pathlib import Path
from agent.models import AgentRunResult


class AuditLogger:
    def __init__(self, directory: Path):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)

    def save(self, result: AgentRunResult) -> Path:
        target = self.directory / f"{result.run_id}.json"
        temporary = target.with_suffix(".tmp")
        temporary.write_text(json.dumps(result.model_dump(), ensure_ascii=False,
                                        sort_keys=True, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, target)
        return target
