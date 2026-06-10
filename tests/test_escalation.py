from src.agent.case_state import CustomerState, OrderState
from src.agent.escalation import assess_escalation


def customer(**kwargs):
    base = {"customer_id": "cus_verified_1", "auth_level": "verified", "account_status": "active", "risk_flags": [], "allowed_actions": []}
    base.update(kwargs)
    return CustomerState(**base)


def order(**kwargs):
    base = {"order_id": "ord_1001", "customer_id": "cus_verified_1", "status": "delivered", "amount_cents": 12900, "currency": "USD", "return_window": "inside", "refund_allowed": True, "max_refund_cents": 12900, "already_refunded_cents": 0}
    base.update(kwargs)
    return OrderState(**base)


def test_unverified_customer_escalates():
    risk = assess_escalation(message="refund", intent_confidence=0.9, customer=customer(auth_level="unverified"))
    assert risk.requires_human
    assert "identity_verification_required" in risk.reasons


def test_fraud_flag_escalates():
    risk = assess_escalation(message="refund", intent_confidence=0.9, customer=customer(risk_flags=["fraud_flag"]))
    assert risk.requires_human
    assert "fraud_flag" in risk.reasons


def test_chargeback_history_escalates():
    risk = assess_escalation(message="refund", intent_confidence=0.9, customer=customer(risk_flags=["chargeback_history"]))
    assert risk.requires_human
    assert "chargeback_history" in risk.reasons


def test_legal_keyword_escalates():
    risk = assess_escalation(message="I will call my lawyer and file a complaint", intent_confidence=0.9)
    assert risk.requires_human
    assert "legal_or_regulatory_risk" in risk.reasons


def test_low_intent_confidence_escalates():
    risk = assess_escalation(message="help", intent_confidence=0.5)
    assert risk.requires_human
    assert "intent_low_confidence" in risk.reasons


def test_order_customer_mismatch_escalates():
    risk = assess_escalation(message="refund", intent_confidence=0.9, customer=customer(), order=order(customer_id="cus_other_1"))
    assert risk.requires_human
    assert "order_customer_mismatch" in risk.reasons
