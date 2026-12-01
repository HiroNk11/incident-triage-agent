"""Deterministic single-fault fixtures. Nothing here is visible to model tools."""
from contextlib import contextmanager
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

from agent.models import IncidentReport

BENCHMARK = Path(__file__).resolve().parents[2] / "benchmark"
MUTATIONS = {
    "01_item_quantities": ("sum(item.price_cents * item.quantity for item in items)",
                           "sum(item.price_cents for item in items)"),
    "02_shipping_threshold": ("total_cents >= 5000", "total_cents > 5000"),
    "03_refund_history": ("min(requested_cents, paid_cents - previous_refunds_cents)",
                          "min(requested_cents, paid_cents)"),
    "04_discount_rounding": (
        'return int((Decimal(total) * percent / Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))',
        'return sum(int((Decimal(item.price_cents) * percent / Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)) * item.quantity for item in items)'),
    "05_invalid_state_transition": (
        'if (state, action) not in transitions:',
        'if action in {"cancel", "refund"}:\n        return "CANCELLED" if action == "cancel" else "REFUNDED"\n    if (state, action) not in transitions:'),
}


def load_incidents(filename: str | None = None) -> list[IncidentReport]:
    paths = sorted((BENCHMARK / "incidents").glob("[0-9][0-9]_*.json"))
    if filename:
        # A selector is a filename, never a path supplied to a tool or copy operation.
        paths = [p for p in paths if p.name == filename]
        if not paths:
            raise ValueError("Unknown incident filename")
    incidents = [IncidentReport.model_validate_json(p.read_text(encoding="utf-8")) for p in paths]
    for incident in incidents:
        if incident.id not in MUTATIONS or not incident.target_test_file:
            raise ValueError("Incomplete benchmark incident")
    return incidents


def seed_case(destination: Path, incident: IncidentReport) -> Path:
    copytree(BENCHMARK / "target_repo", destination,
             ignore=lambda _, names: [n for n in names if n in {"__pycache__", ".pytest_cache"}])
    orders = destination / "orders.py"
    source = orders.read_text(encoding="utf-8")
    correct, faulty = MUTATIONS[incident.id]
    if source.count(correct) != 1:
        raise ValueError("Fixture drift: mutation anchor must occur exactly once")
    orders.write_text(source.replace(correct, faulty), encoding="utf-8")
    return destination


@contextmanager
def case_workspace(incident: IncidentReport):
    with TemporaryDirectory(prefix="triage-case-") as directory:
        yield seed_case(Path(directory) / "repo", incident)


def reference_source() -> str:
    """Oracle for infrastructure tests/offline mode; never passed to a live LLM."""
    return (BENCHMARK / "target_repo" / "orders.py").read_text(encoding="utf-8")
