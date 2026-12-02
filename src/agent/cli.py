import argparse
import json
import os
from pathlib import Path
from shutil import copytree

from agent.core import Agent
from agent.models import IncidentReport
from agent.provider import OpenAIProvider
from agent.fixtures import seed_case, MUTATIONS


def main():
    parser = argparse.ArgumentParser(description="Investigate an incident in an isolated fixture copy")
    parser.add_argument("incident", type=Path)
    parser.add_argument("--target", type=Path, help="Optional custom trusted fixture; otherwise seed this benchmark incident")
    parser.add_argument("--logs", type=Path, default=Path("logs/runs"))
    parser.add_argument("--max-iterations", type=int, default=15)
    parser.add_argument("--token-budget", type=int, default=100000)
    args = parser.parse_args()
    incident = IncidentReport.model_validate_json(args.incident.read_text(encoding="utf-8"))
    from benchmark.offline import OfflineProvider
    provider = OpenAIProvider() if os.getenv("USE_REAL_LLM", "false") == "true" else OfflineProvider()
    import uuid
    workspace = args.logs.parent / "workspaces" / uuid.uuid4().hex
    if args.target is None:
        if incident.id not in MUTATIONS:
            parser.error("Unknown benchmark incident; supply --target for a custom trusted fixture")
        seed_case(workspace, incident)
    else:
        copytree(args.target, workspace, ignore=lambda _, names: [n for n in names if n in {"__pycache__", ".pytest_cache"}])
    result = Agent(workspace, provider, args.logs, max_iterations=args.max_iterations,
                   token_budget=args.token_budget,
                   input_rate=float(os.getenv("INPUT_COST_PER_MILLION", "0")),
                   output_rate=float(os.getenv("OUTPUT_COST_PER_MILLION", "0"))).run(incident)
    print(json.dumps({"run_id": result.run_id, "status": result.status,
                      "summary": result.summary, "workspace": str(workspace.resolve())}, indent=2))
    raise SystemExit(0 if result.status == "validated" else 1)
