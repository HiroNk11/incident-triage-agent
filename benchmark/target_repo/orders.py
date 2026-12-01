"""Small order engine. Monetary values use integer cents; no floating point."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


@dataclass(frozen=True)
class Item:
    price_cents: int
    quantity: int


def subtotal(items: list[Item]) -> int:
    if any(item.price_cents < 0 or item.quantity <= 0 for item in items):
        raise ValueError("Invalid price or quantity")
    return sum(item.price_cents * item.quantity for item in items)


def shipping_cents(total_cents: int) -> int:
    if total_cents < 0:
        raise ValueError("Negative total")
    return 0 if total_cents >= 5000 else 500


def refund_cents(paid_cents: int, previous_refunds_cents: int, requested_cents: int) -> int:
    if min(paid_cents, previous_refunds_cents, requested_cents) < 0:
        raise ValueError("Negative amount")
    if previous_refunds_cents > paid_cents:
        raise ValueError("Refund history exceeds payment")
    return min(requested_cents, paid_cents - previous_refunds_cents)


def discount_cents(items: list[Item], percent: Decimal) -> int:
    """Discount in cents: aggregate first, round once, ties ROUND_HALF_UP.

    Coupons are finite Decimal percentages in [0, 100]. Invalid coupons raise
    ValueError. Existing item validation applies even for a zero-percent coupon.
    """
    total = subtotal(items)
    if not isinstance(percent, Decimal) or not percent.is_finite() or not 0 <= percent <= 100:
        raise ValueError("Invalid coupon percentage")
    return int((Decimal(total) * percent / Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


class InvalidTransition(ValueError):
    """Requested order action is not valid for the current state."""


def transition(state: str, action: str) -> str:
    """cancel: PAID -> CANCELLED; refund: PAID/SHIPPED -> REFUNDED.

    Every other pair (including unknown states/actions) raises InvalidTransition.
    DRAFT cannot be cancelled/refunded: no payment has been confirmed.
    """
    transitions = {("PAID", "cancel"): "CANCELLED", ("PAID", "refund"): "REFUNDED",
                   ("SHIPPED", "refund"): "REFUNDED"}
    if (state, action) not in transitions:
        raise InvalidTransition(f"Cannot {action} an order in {state}")
    return transitions[(state, action)]
