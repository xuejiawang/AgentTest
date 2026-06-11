from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class Intent(str, Enum):
    refund_request = "refund_request"
    return_request = "return_request"
    billing_dispute = "billing_dispute"
    account_issue = "account_issue"
    order_status = "order_status"
    unknown = "unknown"


class NextAction(str, Enum):
    ask_clarification = "ask_clarification"
    lookup_customer = "lookup_customer"
    lookup_order = "lookup_order"
    validate_refund = "validate_refund"
    process_refund = "process_refund"
    escalate_to_human = "escalate_to_human"
    respond = "respond"


class CustomerState(BaseModel):
    customer_id: str
    auth_level: Literal["verified", "partial", "unverified"]
    account_status: Literal["active", "locked", "closed", "suspended"]
    risk_flags: list[str] = Field(default_factory=list)
    allowed_actions: list[str] = Field(default_factory=list)


class OrderState(BaseModel):
    order_id: str
    customer_id: str
    status: str
    amount_cents: int
    currency: str = "USD"
    return_window: Literal["inside", "outside", "unknown"]
    refund_allowed: bool
    max_refund_cents: int
    already_refunded_cents: int = 0


class PolicyAssessment(BaseModel):
    eligible: bool
    reason_codes: list[str] = Field(default_factory=list)
    max_auto_refund_cents: int = 20000


class RiskAssessment(BaseModel):
    requires_human: bool = False
    reasons: list[str] = Field(default_factory=list)


class CaseState(BaseModel):
    case_id: str
    session_id: str
    intent: Intent = Intent.unknown
    intent_confidence: float = 0.0
    customer: CustomerState | None = None
    order: OrderState | None = None
    requested_action: str | None = None
    requested_amount_cents: int | None = None
    missing_fields: list[str] = Field(default_factory=list)
    policy_assessment: PolicyAssessment | None = None
    risk: RiskAssessment = Field(default_factory=RiskAssessment)
    tool_errors: list[str] = Field(default_factory=list)
    next_action: NextAction = NextAction.ask_clarification
    metadata: dict[str, Any] = Field(default_factory=dict)

    def public_dict(self) -> dict[str, Any]:
        """生成可对外返回的案件状态：移除内部授权动作等不应暴露字段。"""
        data = self.model_dump(mode="json")
        # 关键点：allowed_actions 属于内部工具/权限信息，不能直接返回给客户侧。
        if data.get("customer"):
            data["customer"].pop("allowed_actions", None)
        return data
