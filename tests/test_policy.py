from src.agent.case_state import CustomerState, OrderState
from src.agent.policy import assess_refund_policy


def customer(**kwargs):
    base = {"customer_id": "cus_verified_1", "auth_level": "verified", "account_status": "active", "risk_flags": [], "allowed_actions": []}
    base.update(kwargs)
    return CustomerState(**base)


def order(**kwargs):
    base = {"order_id": "ord_1001", "customer_id": "cus_verified_1", "status": "delivered", "amount_cents": 12900, "currency": "USD", "return_window": "inside", "refund_allowed": True, "max_refund_cents": 12900, "already_refunded_cents": 0}
    base.update(kwargs)
    return OrderState(**base)


def test_verified_refundable_low_amount_is_eligible():
    assert assess_refund_policy(customer(), order(), 12900).eligible


def test_high_amount_not_eligible():
    assessment = assess_refund_policy(customer(), order(amount_cents=50000, max_refund_cents=50000), 50000)
    assert not assessment.eligible
    assert "high_value_refund" in assessment.reason_codes


def test_risk_flag_not_eligible():
    assessment = assess_refund_policy(customer(risk_flags=["fraud_flag"]), order(), 12900)
    assert not assessment.eligible
    assert "fraud_flag" in assessment.reason_codes


def test_outside_return_window_not_eligible():
    assessment = assess_refund_policy(customer(), order(return_window="outside"), 12900)
    assert not assessment.eligible
    assert "outside_return_window" in assessment.reason_codes


def test_already_fully_refunded_not_eligible():
    assessment = assess_refund_policy(customer(), order(refund_allowed=False, already_refunded_cents=12900, max_refund_cents=0), 12900)
    assert not assessment.eligible
    assert "already_fully_refunded" in assessment.reason_codes
