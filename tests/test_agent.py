import json
from agent.core import Agent
from agent.models import AgentRunResult, IncidentReport


INCIDENT = IncidentReport(id="test", title="Order failures", description="Fix the order engine")


class ScriptedProvider:
    def __init__(self, messages):
        self.messages = iter(messages)

    def complete(self, messages, schemas, max_tokens):
        return {"message": next(self.messages), "input_tokens": 10, "output_tokens": 10}


def call(name, arguments):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": "call1", "type": "function", "function": {
            "name": name, "arguments": json.dumps(arguments)}}]}


def fixed_source(target):
    from agent.fixtures import reference_source
    return reference_source()


def test_full_offline_run_and_audit(target, tmp_path):
    provider = ScriptedProvider([call("run_tests", {}),
        call("write_file", {"path": "orders.py", "content": fixed_source(target)}),
        call("run_tests", {}), {"role": "assistant", "content": "Fixed three root causes."}])
    result = Agent(target, provider, tmp_path / "logs").run(INCIDENT)
    assert result.status == "validated"
    assert result.input_tokens == result.output_tokens == 40
    saved = AgentRunResult.model_validate_json((tmp_path / "logs" / f"{result.run_id}.json").read_text())
    assert saved == result
    assert [s.sequence for s in result.steps] == list(range(1, len(result.steps) + 1))
    assert result.metadata["initial_sha256"] != result.metadata["final_sha256"]


def test_false_success_is_unverified(target, tmp_path):
    result = Agent(target, ScriptedProvider([{"role": "assistant", "content": "All fixed!"}]), tmp_path).run(INCIDENT)
    assert result.status == "unverified"


def test_budget_stops_before_provider(target, tmp_path):
    result = Agent(target, ScriptedProvider([]), tmp_path, token_budget=1).run(INCIDENT)
    assert result.status == "budget_exhausted"
    assert not result.steps


def test_invalid_tool_and_iteration_limit(target, tmp_path):
    result = Agent(target, ScriptedProvider([call("shell", {"command": "whoami"})]),
                   tmp_path, max_iterations=1).run(INCIDENT)
    assert result.status == "iteration_limit"
    assert result.steps[-1].output["error"] == "KeyError"


def test_schema_denies_extra_fields(target, tmp_path):
    result = Agent(target, ScriptedProvider([call("run_tests", {"command": "anything"})]),
                   tmp_path, max_iterations=1).run(INCIDENT)
    assert result.steps[-1].output["error"] == "ValidationError"


def test_provider_error_is_persisted(target, tmp_path):
    result = Agent(target, ScriptedProvider([]), tmp_path).run(INCIDENT)
    assert result.status == "error"
    assert result.steps[-1].name == "StopIteration"
