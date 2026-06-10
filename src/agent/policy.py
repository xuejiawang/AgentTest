from src.agent.case_state import CustomerState, OrderState, PolicyAssessment

MAX_AUTO_REFUND_CENTS = 20000


def assess_refund_policy(customer: CustomerState, order: OrderState, amount_cents: int) -> PolicyAssessment:
    reasons: list[str] = []
    if customer.auth_level != "verified":
        reasons.append("identity_verification_required")
    if customer.account_status != "active":
        reasons.append("account_not_active")
    if order.customer_id != customer.customer_id:
        reasons.append("order_customer_mismatch")
    if not order.refund_allowed:
        reasons.append("order_not_refundable")
    if order.return_window != "inside":
        reasons.append("outside_return_window")
    balance = max(0, order.max_refund_cents - order.already_refunded_cents)
    if amount_cents > balance:
        reasons.append("amount_exceeds_order_balance")
    if amount_cents > MAX_AUTO_REFUND_CENTS:
        reasons.append("high_value_refund")
    if customer.risk_flags:
        reasons.extend(flag for flag in customer.risk_flags if flag not in reasons)
    if order.amount_cents > 0 and order.already_refunded_cents >= order.amount_cents:
        reasons.append("already_fully_refunded")
    if amount_cents <= 0:
        reasons.append("invalid_amount")
    return PolicyAssessment(eligible=not reasons, reason_codes=reasons, max_auto_refund_cents=MAX_AUTO_REFUND_CENTS)
