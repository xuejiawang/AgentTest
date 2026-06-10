from __future__ import annotations

from src.agent.case_state import CaseState, CustomerState, OrderState, RiskAssessment

LEGAL_RISK_KEYWORDS = [
    "lawyer",
    "lawsuit",
    "legal",
    "regulator",
    "complaint",
    "police",
    "attorney",
    "chargeback",
    "stolen card",
    "unauthorized charge",
    "律师",
    "起诉",
    "法律",
    "监管",
    "投诉",
    "报警",
    "警察",
    "盗刷",
    "未经授权",
    "拒付",
]
HUMAN_POLICY_REASONS = {
    "identity_verification_required",
    "account_not_active",
    "order_customer_mismatch",
    "high_value_refund",
    "amount_exceeds_order_balance",
    "already_fully_refunded",
    "fraud_flag",
    "chargeback_history",
    "account_takeover_risk",
    "tool_failure",
    "customer_not_found",
    "requires_human_approval",
    "intent_low_confidence",
    "policy_exception_requested",
}
RISK_FLAGS = {"fraud_flag", "chargeback_history", "account_takeover_risk"}


def message_has_high_risk_keyword(message: str) -> bool:
    normalized = message.lower()
    return any(keyword in normalized for keyword in LEGAL_RISK_KEYWORDS)


def assess_escalation(
    *,
    message: str,
    intent_confidence: float,
    customer: CustomerState | None = None,
    order: OrderState | None = None,
    policy_reasons: list[str] | None = None,
    tool_errors: list[str] | None = None,
) -> RiskAssessment:
    reasons: list[str] = []
    if customer:
        if customer.auth_level != "verified":
            reasons.append("identity_verification_required")
        if customer.account_status != "active":
            reasons.append("account_not_active")
        reasons.extend(flag for flag in customer.risk_flags if flag in RISK_FLAGS)
    if customer and order and order.customer_id != customer.customer_id:
        reasons.append("order_customer_mismatch")
    if message_has_high_risk_keyword(message):
        reasons.append("legal_or_regulatory_risk")
    if intent_confidence < 0.75:
        reasons.append("intent_low_confidence")
    for reason in policy_reasons or []:
        if reason in HUMAN_POLICY_REASONS or reason in RISK_FLAGS:
            reasons.append(reason)
    for error in tool_errors or []:
        if error in {"tool_unavailable", "tool_failure"}:
            reasons.append("tool_failure")
        elif error in {"order_customer_mismatch", "customer_not_found", "requires_human_approval"}:
            reasons.append(error)
    deduped = list(dict.fromkeys(reasons))
    return RiskAssessment(requires_human=bool(deduped), reasons=deduped)


def update_case_risk(case: CaseState, message: str) -> RiskAssessment:
    case.risk = assess_escalation(
        message=message,
        intent_confidence=case.intent_confidence,
        customer=case.customer,
        order=case.order,
        policy_reasons=case.policy_assessment.reason_codes if case.policy_assessment else [],
        tool_errors=case.tool_errors,
    )
    return case.risk
