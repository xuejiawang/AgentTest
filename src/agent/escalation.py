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
    """检查客户消息是否包含法律、监管、盗刷等必须人工介入的高风险词。"""
    normalized = message.lower()
    # 关键点：中英文关键词统一走同一套命中逻辑，避免遗漏明显风险表达。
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
    """汇总人工升级风险：根据客户、订单、策略原因和工具错误生成升级判断。"""
    reasons: list[str] = []
    if customer:
        # 关键点：客户身份、账户状态和风控标签是人工升级的基础信号。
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
    # 关键点：策略层已经判定的高风险原因会被透传到升级层。
    for reason in policy_reasons or []:
        if reason in HUMAN_POLICY_REASONS or reason in RISK_FLAGS:
            reasons.append(reason)
    # 关键点：工具不可用或冲突类错误不能继续自动处理，统一升级人工。
    for error in tool_errors or []:
        if error in {"tool_unavailable", "tool_failure"}:
            reasons.append("tool_failure")
        elif error in {"order_customer_mismatch", "customer_not_found", "requires_human_approval"}:
            reasons.append(error)
    # 关键点：去重但保持首次出现顺序，便于测试和工单阅读。
    deduped = list(dict.fromkeys(reasons))
    return RiskAssessment(requires_human=bool(deduped), reasons=deduped)


def update_case_risk(case: CaseState, message: str) -> RiskAssessment:
    """刷新案件风险状态：把当前案件上下文重新送入升级判断。"""
    case.risk = assess_escalation(
        message=message,
        intent_confidence=case.intent_confidence,
        customer=case.customer,
        order=case.order,
        policy_reasons=case.policy_assessment.reason_codes if case.policy_assessment else [],
        tool_errors=case.tool_errors,
    )
    return case.risk
