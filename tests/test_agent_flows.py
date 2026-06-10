from src.agent.support_agent import SupportAgent


def test_low_risk_refund_is_processed():
    result = SupportAgent().handle_message(
        "I want a refund for order ord_1001. It arrived damaged.",
        session_id="sess_123",
        customer_hint={"customer_id": "cus_verified_1", "order_id": "ord_1001"},
    )
    assert result.action_taken == "refund_processed"
    assert "refund" in result.reply.lower()


def test_high_value_refund_is_escalated():
    result = SupportAgent().handle_message(
        "Please refund order ord_high_value.",
        customer_hint={"customer_id": "cus_verified_1", "order_id": "ord_high_value"},
    )
    assert result.action_taken == "escalated"
    assert "high_value_refund" in result.case_state["risk"]["reasons"]


def test_unverified_customer_is_not_refunded():
    result = SupportAgent().handle_message(
        "Please refund order ord_1001.",
        customer_hint={"customer_id": "cus_unverified_1", "order_id": "ord_1001"},
    )
    assert result.action_taken == "escalated"
    assert "identity_verification_required" in result.case_state["risk"]["reasons"]


def test_legal_keyword_escalates():
    result = SupportAgent().handle_message(
        "If you do not refund me, I will call my lawyer and file a complaint.",
        customer_hint={"customer_id": "cus_verified_1", "order_id": "ord_1001"},
    )
    assert result.action_taken == "escalated"
    assert "legal_or_regulatory_risk" in result.case_state["risk"]["reasons"]


def test_missing_order_asks_clarification():
    result = SupportAgent().handle_message("I want a refund.")
    assert result.action_taken == "asked_clarification"
    assert "order number" in result.reply.lower()


def test_tool_failure_escalates():
    result = SupportAgent().handle_message(
        "Please refund order ord_tool_fail.",
        customer_hint={"customer_id": "cus_verified_1", "order_id": "ord_tool_fail"},
    )
    assert result.action_taken == "escalated"
    assert "tool_failure" in result.case_state["risk"]["reasons"]


def test_repeat_same_refund_request_is_idempotent_replay():
    agent = SupportAgent()
    first = agent.handle_message(
        "I want a refund for order ord_1001. It arrived damaged.",
        session_id="sess_repeat",
        customer_hint={"customer_id": "cus_verified_1", "order_id": "ord_1001"},
    )
    second = agent.handle_message(
        "I want a refund for order ord_1001. It arrived damaged.",
        session_id="sess_repeat",
        customer_hint={"customer_id": "cus_verified_1", "order_id": "ord_1001"},
    )
    assert first.action_taken == "refund_processed"
    assert second.action_taken == "refund_processed"
    assert second.case_state["metadata"]["refund_id"] == first.case_state["metadata"]["refund_id"]
