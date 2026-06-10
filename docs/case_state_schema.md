# CaseState Schema

`CaseState` 是智能体的核心上下文对象。所有工具结果、风险判断和下一步动作都应该写入该对象。

## Python schema 目标

Codex 应在 `src/agent/case_state.py` 中实现类似以下结构。

```python
from enum import Enum
from pydantic import BaseModel, Field
from typing import Literal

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
    missing_fields: list[str] = Field(default_factory=list)
    policy_assessment: PolicyAssessment | None = None
    risk: RiskAssessment = Field(default_factory=RiskAssessment)
    tool_errors: list[str] = Field(default_factory=list)
    next_action: NextAction = NextAction.ask_clarification
```

## 设计要求

- `CaseState` 可以 JSON 序列化。
- API response 中可以返回脱敏后的 `case_state`。
- 不要在 `CaseState` 中保存完整信用卡号、完整地址、完整身份文件号码。
- 工具错误只记录错误码，不记录堆栈和敏感参数。
