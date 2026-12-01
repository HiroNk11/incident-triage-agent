import pytest
from orders import InvalidTransition, transition


def test_reject_unpaid_or_cancelled():
    with pytest.raises(InvalidTransition):
        transition("DRAFT", "cancel")
    with pytest.raises(InvalidTransition):
        transition("CANCELLED", "refund")


def test_paid_cancel():
    assert transition("PAID", "cancel") == "CANCELLED"
