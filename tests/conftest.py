import pytest
from agent.fixtures import load_incidents, seed_case


@pytest.fixture
def target(tmp_path):
    return seed_case(tmp_path / "repo", load_incidents("01_item_quantities.json")[0])
