import hashlib
import json
import time
import uuid
from pathlib import Path

from agent.models import (AgentRunResult, IncidentReport, ToolCallTrace, FilesOutput,
                          ReadOutput, SearchOutput, WriteOutput, TestsOutput)
from agent.prompts import SYSTEM_PROMPT
from agent.provider import request_reserve
from telemetry.audit_logger import AuditLogger
from tools.filesystem import EmptyInput, PathInput, Sandbox, SearchInput
from tools.patcher import Patcher, WriteInput
from tools.runner import run_tests


class Agent:
    def __init__(self, root: Path, provider, log_dir: Path, *, max_iterations=15,
                 token_budget=100000, input_rate=0.0, output_rate=0.0):
        if max_iterations < 1 or token_budget < 1 or min(input_rate, output_rate) < 0:
            raise ValueError("Invalid limits or pricing")
        self.sandbox = Sandbox(root)
        self.provider = provider
        self.logger = AuditLogger(log_dir)
        self.max_iterations, self.token_budget = max_iterations, token_budget
        self.input_rate, self.output_rate = input_rate, output_rate
        patcher = Patcher(self.sandbox, {"orders.py"})
        self.registry = {
            "list_files": (EmptyInput, self.sandbox.list_files),
            "read_file": (PathInput, self.sandbox.read_file),
            "search_code": (SearchInput, self.sandbox.search_code),
            "write_file": (WriteInput, patcher.write_file),
            "run_tests": (EmptyInput, lambda: run_tests(self.sandbox.root)),
        }
        self.output_schemas = dict(zip(self.registry, [FilesOutput, ReadOutput,
                                                      SearchOutput, WriteOutput, TestsOutput]))

    def run(self, incident: IncidentReport) -> AgentRunResult:
        result = AgentRunResult(run_id=uuid.uuid4().hex, incident=incident,
                                pricing_configured=bool(self.input_rate or self.output_rate))
        result.metadata = {
            "model": getattr(self.provider, "model", "scripted"),
            "max_iterations": self.max_iterations, "token_budget": self.token_budget,
            "input_rate": self.input_rate, "output_rate": self.output_rate,
            "initial_sha256": self._hashes(),
        }
        schemas = [{"type": "function", "function": {"name": name,
                    "description": name.replace("_", " "), "parameters": schema.model_json_schema()}}
                   for name, (schema, _) in self.registry.items()]
        messages = [{"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": incident.model_dump_json()}]

        def record(kind, name, started, arguments=None, output=None, usage=None):
            usage = usage or {}
            result.steps.append(ToolCallTrace(
                sequence=len(result.steps) + 1, kind=kind, name=name,
                latency_ms=round((time.perf_counter() - started) * 1000, 3),
                arguments=arguments or {}, output=output or {}, **usage))
            result.estimated_cost_usd = (
                result.input_tokens * self.input_rate + result.output_tokens * self.output_rate) / 1e6
            self.logger.save(result)

        self.logger.save(result)
        try:
            for _ in range(self.max_iterations):
                remaining = self.token_budget - result.input_tokens - result.output_tokens
                available = remaining - request_reserve(messages, schemas)
                if available < 1:
                    result.status = "budget_exhausted"
                    break
                started = time.perf_counter()
                reply = self.provider.complete(messages, schemas, min(2048, available))
                result.input_tokens += reply["input_tokens"]
                result.output_tokens += reply["output_tokens"]
                message = reply["message"]
                record("llm", "complete", started, output={"message": message},
                       usage={"input_tokens": reply["input_tokens"],
                              "output_tokens": reply["output_tokens"]})
                if result.input_tokens + result.output_tokens > self.token_budget:
                    result.status = "budget_exhausted"
                    break
                messages.append(message)
                calls = message.get("tool_calls") or []
                if not calls:
                    result.summary = message.get("content") or ""
                    started = time.perf_counter()
                    validation = TestsOutput.model_validate(run_tests(self.sandbox.root)).model_dump()
                    record("validation", "run_tests", started, output=validation)
                    result.public_tests_passed = validation["exit_code"] == 0 and not validation["timed_out"]
                    result.status = "validated" if result.public_tests_passed else "unverified"
                    break
                for call in calls:
                    started = time.perf_counter()
                    name = call["function"]["name"]
                    arguments = {"raw": call["function"]["arguments"]}
                    try:
                        schema, function = self.registry[name]
                        validated = schema.model_validate_json(call["function"]["arguments"])
                        arguments = validated.model_dump()
                        output = self.output_schemas[name].model_validate(function(**arguments)).model_dump()
                    except (ValueError, KeyError, OSError) as exc:
                        output = {"error": type(exc).__name__, "message": str(exc)[:1000]}
                    record("tool", name, started, arguments, output)
                    messages.append({"role": "tool", "tool_call_id": call["id"],
                                     "content": json.dumps(output)})
            else:
                result.status = "iteration_limit"
        except Exception as exc:
            result.status = "error"
            # SDK exceptions can contain HTTP payloads; do not log credentials or headers.
            record("error", type(exc).__name__, time.perf_counter(),
                   output={"message": "Execution failed; inspect local configuration/provider."})
        finally:
            result.metadata["final_sha256"] = self._hashes()
            self.logger.save(result)
        return result

    def _hashes(self):
        return {p: hashlib.sha256(self.sandbox.resolve(p).read_bytes()).hexdigest()
                for p in self.sandbox.list_files()["files"]}
