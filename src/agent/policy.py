from src.agent.case_state import CustomerState, OrderState, PolicyAssessment

MAX_AUTO_REFUND_CENTS = 20000


def assess_refund_policy(customer: CustomerState, order: OrderState, amount_cents: int) -> PolicyAssessment:
    """评估自动退款策略：集中执行身份、订单、金额和风险等硬性业务规则。"""
    reasons: list[str] = []
    # 关键点：身份未验证时禁止自动退款，必须由人工继续处理。
    if customer.auth_level != "verified":
        reasons.append("identity_verification_required")
    if customer.account_status != "active":
        reasons.append("account_not_active")
    # 关键点：订单归属必须与客户一致，避免给非本人订单退款。
    if order.customer_id != customer.customer_id:
        reasons.append("order_customer_mismatch")
    if not order.refund_allowed:
        reasons.append("order_not_refundable")
    if order.return_window != "inside":
        reasons.append("outside_return_window")
    # 关键点：只允许退还剩余可退余额，不能超过订单剩余退款空间。
    balance = max(0, order.max_refund_cents - order.already_refunded_cents)
    if amount_cents > balance:
        reasons.append("amount_exceeds_order_balance")
    # 关键点：超过自动退款阈值的请求必须进入人工升级流程。
    if amount_cents > MAX_AUTO_REFUND_CENTS:
        reasons.append("high_value_refund")
    if customer.risk_flags:
        reasons.extend(flag for flag in customer.risk_flags if flag not in reasons)
    # 关键点：已全额退款的订单不能再次自动退款。
    if order.amount_cents > 0 and order.already_refunded_cents >= order.amount_cents:
        reasons.append("already_fully_refunded")
    if amount_cents <= 0:
        reasons.append("invalid_amount")
    return PolicyAssessment(eligible=not reasons, reason_codes=reasons, max_auto_refund_cents=MAX_AUTO_REFUND_CENTS)
