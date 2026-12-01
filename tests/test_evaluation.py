import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
from pydantic import ValidationError

from agent.baseline import single_shot_baseline
from agent.core import Agent
from agent.fixtures import (BENCHMARK, MUTATIONS, case_workspace, load_incidents,
                            reference_source)
from agent.models import AgentRunResult
from benchmark.evaluate import EvaluationReport, evaluate
from benchmark.grading import grade
from benchmark.offline import OfflineProvider
from tools.filesystem import Sandbox, EmptyInput, SearchInput
from tools.runner import run_tests


PROJECT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("incident", load_incidents(), ids=lambda i: i.id)
def test_each_case_has_exactly_one_fault_and_reference_fixes_it(incident, tmp_path):
    pristine = reference_source()
    with case_workspace(incident) as root:
        correct, faulty = MUTATIONS[incident.id]
        assert (root / "orders.py").read_text() == pristine.replace(correct, faulty)
        public = run_tests(root)
        assert public["exit_code"] == 1
        assert "1 failed" in public["stdout"]
        assert Path(incident.target_test_file).name in public["stdout"]
        assert not (root / "hidden_tests").exists()
        # Hidden tests must reject the seeded implementation too.
        result = AgentRunResult(run_id=incident.id, incident=incident)
        grade(result, root, tmp_path / "logs")
        assert result.public_tests_passed is False
        assert result.hidden_tests_passed is False
        (root / "orders.py").write_text(pristine, encoding="utf-8")
        grade(result, root, tmp_path / "logs")
        assert result.public_tests_passed and result.hidden_tests_passed
    assert not root.exists()
    assert reference_source() == pristine


def test_hidden_tests_are_inaccessible_to_tools(target, tmp_path):
    sandbox = Sandbox(target)
    hidden = BENCHMARK / "hidden_tests" / "test_item_quantities_hidden.py"
    for path in [str(hidden), "../hidden_tests/test_item_quantities_hidden.py",
                 "benchmark/hidden_tests/test_item_quantities_hidden.py"]:
        with pytest.raises(ValueError):
            sandbox.read_file(path)
    assert all("hidden" not in p for p in sandbox.list_files()["files"])
    assert sandbox.search_code("test_additional_subtotals")["matches"] == []
    # Listing/search/test execution expose no selectable directory argument.
    for schema in [EmptyInput, SearchInput]:
        with pytest.raises(ValidationError):
            schema.model_validate({"path": str(hidden), "query": "secret"})
    incident = load_incidents()[0]
    result = Agent(target, OfflineProvider(), tmp_path / "logs").run(incident)
    assert result.hidden_tests_passed is None
    assert not any(step.kind == "evaluation" for step in result.steps)
    assert "test_additional_subtotals" not in result.model_dump_json()


def test_hidden_suite_detects_public_test_overfitting(tmp_path):
    incident = load_incidents()[0]
    with case_workspace(incident) as root:
        # Deliberate overfit: only the visible subtotal example is handled correctly.
        source = reference_source().replace(
            "return sum(item.price_cents * item.quantity for item in items)",
            "return 3500 if items and items[0].price_cents == 1000 else sum(item.price_cents for item in items)")
        (root / "orders.py").write_text(source, encoding="utf-8")
        result = AgentRunResult(run_id="overfit", incident=incident)
        grade(result, root, tmp_path / "logs")
        assert result.public_tests_passed is True
        assert result.hidden_tests_passed is False
        assert result.metadata["evaluation_success"] is False


def test_single_shot_gets_only_required_data_and_calls_once(target, tmp_path):
    class CapturingProvider(OfflineProvider):
        def complete(self, *args):
            pytest.fail("Baseline must not call tool-use completion")

        def complete_structured(self, messages, schema, max_tokens):
            self.payload = json.loads(messages[1]["content"])
            return super().complete_structured(messages, schema, max_tokens)

    provider = CapturingProvider()
    incident = load_incidents()[0]
    result = single_shot_baseline(incident, target, provider, tmp_path / "logs")
    assert provider.index == 1
    assert set(provider.payload) == {"description", "orders.py", "public_test"}
    assert provider.payload["description"] == incident.description
    assert result.mode == "single_shot_baseline"
    assert result.public_tests_passed
    assert sum(step.kind == "llm" for step in result.steps) == 1


def test_single_shot_malformed_json_does_not_retry_or_patch(target, tmp_path):
    class BadProvider(OfflineProvider):
        def complete_structured(self, *args):
            self.index += 1
            return {"message": {"role": "assistant", "content": "not JSON"},
                    "input_tokens": 12, "output_tokens": 3}

    provider = BadProvider()
    before = (target / "orders.py").read_bytes()
    result = single_shot_baseline(load_incidents()[0], target, provider, tmp_path)
    assert result.status == "error"
    assert provider.index == 1
    assert (target / "orders.py").read_bytes() == before
    assert result.input_tokens == 12 and result.output_tokens == 3


def test_offline_cli_full_pipeline(tmp_path):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.pop("API_KEY", None)
    env.pop("OPENAI_API_KEY", None)
    completed = subprocess.run([sys.executable, "benchmark/evaluate.py", "--offline",
        "--log-root", str(tmp_path / "logs")], cwd=PROJECT, env=env,
        capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert completed.returncode == 0, completed.stderr
    json_paths = list((tmp_path / "logs" / "benchmarks").glob("*.json"))
    assert len(json_paths) == 1
    report = EvaluationReport.model_validate_json(json_paths[0].read_text(encoding="utf-8"))
    assert report.offline and len(report.results) == 10
    assert len({(r.incident.id, r.mode) for r in report.results}) == 10
    for result in report.results:
        assert result.public_tests_passed and result.hidden_tests_passed
        assert result.input_tokens == result.output_tokens == 0
        assert not result.pricing_configured
        assert sum(s.kind == "llm" for s in result.steps) == (5 if result.mode == "agent" else 1)
        audit = tmp_path / "logs" / "runs" / f"{result.run_id}.json"
        assert AgentRunResult.model_validate_json(audit.read_text(encoding="utf-8")) == result
    md = json_paths[0].with_suffix(".md").read_text(encoding="utf-8")
    assert "Hidden Pass" in md and "N/A" in md and "Yes" in md
    assert "pipeline verification only" in md


def test_selection_and_repetitions(tmp_path):
    report, _, _ = evaluate(runs=2, incident="02_shipping_threshold.json",
                            mode="baseline", offline=True, log_root=tmp_path)
    assert len(report.results) == 2
    assert {r.metadata["repetition"] for r in report.results} == {1, 2}
    with pytest.raises(ValueError):
        evaluate(incident="../hidden_tests/test_secret.py", offline=True, log_root=tmp_path)
