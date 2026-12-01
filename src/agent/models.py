from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class IncidentReport(StrictModel):
    id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=500)
    description: str = Field(min_length=1, max_length=10000)
    target_test_file: str | None = Field(default=None, pattern=r"^tests/test_[a-z_]+\.py$")


class FilesOutput(StrictModel):
    files: list[str]
    truncated: bool


class ReadOutput(StrictModel):
    path: str
    content: str


class SearchMatch(StrictModel):
    path: str
    line: int = Field(ge=1)
    text: str


class SearchOutput(StrictModel):
    matches: list[SearchMatch]
    truncated: bool


class WriteOutput(StrictModel):
    path: str
    before_sha256: str
    after_sha256: str
    bytes: int = Field(ge=0)


class TestsOutput(StrictModel):
    exit_code: int
    timed_out: bool
    stdout: str
    stderr: str


class ToolCallTrace(StrictModel):
    sequence: int
    kind: Literal["llm", "tool", "validation", "evaluation", "error"]
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)
    latency_ms: float = Field(ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)


class AgentRunResult(StrictModel):
    run_id: str
    incident: IncidentReport
    mode: Literal["agent", "single_shot_baseline"] = "agent"
    public_tests_passed: bool | None = None
    hidden_tests_passed: bool | None = None
    status: Literal["running", "validated", "unverified", "budget_exhausted", "iteration_limit", "error"] = "running"
    summary: str = ""
    steps: list[ToolCallTrace] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0
    pricing_configured: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)
