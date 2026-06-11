from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ToolErrorMixin(BaseModel):
    ok: bool
    error_code: str | None = None


class GetCustomerInput(BaseModel):
    customer_id: str | None = None
    email: str | None = None
    request_id: str

    @model_validator(mode="after")
    def has_lookup_key(self):
        """校验客户查询条件：customer_id 和 email 至少需要提供一个。"""
        # 关键点：缺少查询键时直接阻止工具执行，避免无条件扫描客户数据。
        if not self.customer_id and not self.email:
            raise ValueError("customer_id or email is required")
        return self


class GetCustomerOutput(ToolErrorMixin):
    found: bool = False
    customer_id: str | None = None
    auth_level: Literal["verified", "partial", "unverified"] | None = None
    account_status: Literal["active", "locked", "closed", "suspended"] | None = None
    risk_flags: list[str] = Field(default_factory=list)
    allowed_actions: list[str] = Field(default_factory=list)


class LookupOrderInput(BaseModel):
    customer_id: str
    order_id: str | None = None
    request_id: str


class OrderData(BaseModel):
    order_id: str
    customer_id: str
    status: str
    amount_cents: int
    currency: str = "USD"
    return_window: Literal["inside", "outside", "unknown"]
    refund_allowed: bool
    max_refund_cents: int
    already_refunded_cents: int = 0


class LookupOrderOutput(ToolErrorMixin):
    found: bool = False
    order: OrderData | None = None


class ProcessRefundInput(BaseModel):
    idempotency_key: str
    customer_id: str
    order_id: str
    amount_cents: int
    currency: str
    reason_code: str
    mode: Literal["validate", "commit"]
    request_id: str


class ProcessRefundOutput(ToolErrorMixin):
    status: Literal["validated", "succeeded", "rejected"]
    refund_id: str | None = None
    amount_cents: int | None = None
    reason: str


class EscalateToHumanInput(BaseModel):
    case_id: str
    customer_id: str | None = None
    priority: Literal["normal", "high", "urgent"] = "normal"
    reason_code: str
    summary: str
    evidence: list[str] = Field(default_factory=list)
    recommended_next_step: str
    customer_visible_message: str
    request_id: str | None = None


class EscalateToHumanOutput(ToolErrorMixin):
    ticket_id: str | None = None
    priority: Literal["normal", "high", "urgent"] | None = None
    status: Literal["created", "failed"]
