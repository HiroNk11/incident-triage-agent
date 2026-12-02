"""Compare tool agent vs single-shot LLM on fresh deterministic single-fault cases."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
import uuid

# Support `python benchmark/evaluate.py` without depending on the current cwd.
if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.baseline import single_shot_baseline
from agent.core import Agent
from agent.models import StrictModel, AgentRunResult
from agent.provider import OpenAIProvider
from benchmark.cases import case_workspace, load_incidents
from benchmark.grading import grade
from benchmark.offline import OfflineProvider
from telemetry.audit_logger import AuditLogger


class EvaluationReport(StrictModel):
    schema_version: int = 1
    created_at: str
    offline: bool
    repetitions: int
    results: list[AgentRunResult]


def markdown(report: EvaluationReport) -> str:
    lines = ["# Incident triage evaluation", "",
        "Offline oracle: pipeline verification only; not LLM performance." if report.offline else "Live LLM execution; measured results.",
        "", "| Incident | Mode | Public Pass | Hidden Pass | Steps | Tokens | Cost USD | Latency (s) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for result in report.results:
        mode = "agent" if result.mode == "agent" else "baseline"
        calls = sum(step.kind == "llm" for step in result.steps)
        cost = f"{result.estimated_cost_usd:.4f}" if result.pricing_configured else "N/A"
        public = "Yes" if result.public_tests_passed else "No"
        hidden = "Yes" if result.hidden_tests_passed else "No"
        lines.append(f"| {result.incident.id} | {mode} | {public} | {hidden} | {calls} | "
            f"{result.input_tokens + result.output_tokens} | {cost} | {result.metadata['latency_s']:.3f} |")
    return "\n".join(lines) + "\n"


def evaluate(*, runs=1, incident=None, mode="all", offline=None, log_root=Path("logs"),
             max_iterations=15, token_budget=100000) -> tuple[EvaluationReport, Path, Path]:
    if offline is None:
        offline = os.getenv("USE_REAL_LLM", "false") != "true"
    if runs < 1 or mode not in {"all", "agent", "baseline"}:
        raise ValueError("Invalid repetitions or mode")
    if max_iterations < 1 or token_budget < 1:
        raise ValueError("Limits must be positive")
    incidents = load_incidents(incident)
    modes = ["agent", "baseline"] if mode == "all" else [mode]
    input_rate = 0.0 if offline else float(os.getenv("INPUT_COST_PER_MILLION", "0"))
    output_rate = 0.0 if offline else float(os.getenv("OUTPUT_COST_PER_MILLION", "0"))
    if min(input_rate, output_rate) < 0:
        raise ValueError("Prices cannot be negative")
    results = []
    for repetition in range(1, runs + 1):
        for case in incidents:
            for current_mode in modes:
                provider = OfflineProvider() if offline else OpenAIProvider()
                with case_workspace(case) as workspace:
                    started = time.perf_counter()
                    if current_mode == "agent":
                        result = Agent(workspace, provider, log_root / "runs",
                            max_iterations=max_iterations, token_budget=token_budget,
                            input_rate=input_rate, output_rate=output_rate).run(case)
                    else:
                        result = single_shot_baseline(case, workspace, provider, log_root / "runs",
                            token_budget=token_budget, input_rate=input_rate, output_rate=output_rate)
                    result.metadata.update(offline=offline, repetition=repetition,
                        public_tests_at_completion=result.public_tests_passed,
                        inference_latency_s=round(time.perf_counter() - started, 6))
                    # Interaction has ended. Grading data is never sent back to either provider.
                    grade(result, workspace, log_root / "runs")
                    result.metadata["latency_s"] = round(time.perf_counter() - started, 6)
                    AuditLogger(log_root / "runs").save(result)
                    results.append(result)
    now = datetime.now(timezone.utc)
    report = EvaluationReport(created_at=now.isoformat(), offline=offline, repetitions=runs, results=results)
    directory = log_root / "benchmarks"
    directory.mkdir(parents=True, exist_ok=True)
    stem = f"eval_{now.strftime('%Y%m%dT%H%M%S%fZ')}_{uuid.uuid4().hex[:8]}"
    json_path, md_path = directory / f"{stem}.json", directory / f"{stem}.md"
    json_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    md_path.write_text(markdown(report), encoding="utf-8")
    return report, json_path, md_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--incident")
    parser.add_argument("--mode", choices=["all", "agent", "baseline"], default="all")
    parser.add_argument("--offline", action="store_true", default=None)
    parser.add_argument("--log-root", type=Path, default=Path("logs"))
    parser.add_argument("--max-iterations", type=int, default=15)
    parser.add_argument("--token-budget", type=int, default=100000)
    args = parser.parse_args()
    try:
        report, json_path, md_path = evaluate(**vars(args))
    except (ValueError, KeyError) as exc:
        parser.error(str(exc))
    # Windows terminals can use cp1252; the saved artifacts always use UTF-8.
    print(markdown(report))
    print(f"JSON: {json_path.resolve()}\nMarkdown: {md_path.resolve()}")


if __name__ == "__main__":
    main()
