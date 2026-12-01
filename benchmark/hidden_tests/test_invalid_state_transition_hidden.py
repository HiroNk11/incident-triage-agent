import pytest
from orders import InvalidTransition, transition


@pytest.mark.parametrize("state,action,expected", [("PAID", "cancel", "CANCELLED"),
    ("PAID", "refund", "REFUNDED"), ("SHIPPED", "refund", "REFUNDED")])
def test_valid_transitions(state, action, expected):
    assert transition(state, action) == expected


@pytest.mark.parametrize("state,action", [
    (state, action)
    for state in ["DRAFT", "PAID", "SHIPPED", "CANCELLED", "REFUNDED", "UNKNOWN"]
    for action in ["cancel", "refund", "unknown"]
    if (state, action) not in {("PAID", "cancel"), ("PAID", "refund"), ("SHIPPED", "refund")}
])
def test_invalid_pairs(state, action):
    with pytest.raises(InvalidTransition):
        transition(state, action)


def test_repeated_action():
    state = transition("PAID", "refund")
    with pytest.raises(InvalidTransition):
        transition(state, "refund")
