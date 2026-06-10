# MCP 工具契约

当前阶段使用本地 mock 函数模拟 MCP 工具。后续接真实 MCP server 时，输入输出应保持兼容。

## 通用规则

- 所有工具必须使用 Pydantic schema。
- 所有工具返回结构化对象。
- 工具失败时返回 `ok=false` 和 `error_code`，不要把未处理异常传给 agent。
- 写工具必须有审计信息。
- `process_refund` 是唯一高风险写工具。

---

## 1. `get_customer`

### Purpose

查询客户身份验证状态、账户状态、风险标记和允许动作。

### Risk level

Read-only, medium sensitivity.

### Input

```json
{
  "customer_id": "cus_verified_1",
  "email": "customer@example.com",
  "request_id": "req_123"
}
```

### Input fields

| Field | Type | Required | Description |
|---|---:|---:|---|
| `customer_id` | string or null | no | 客户 ID |
| `email` | string or null | no | 邮箱线索 |
| `request_id` | string | yes | 请求 ID |

至少提供 `customer_id` 或 `email` 之一。

### Output

```json
{
  "ok": true,
  "found": true,
  "customer_id": "cus_verified_1",
  "auth_level": "verified",
  "account_status": "active",
  "risk_flags": [],
  "allowed_actions": ["lookup_order", "process_refund", "escalate_to_human"],
  "error_code": null
}
```

### Error codes

```text
missing_lookup_key
customer_not_found
tool_unavailable
```

---

## 2. `lookup_order`

### Purpose

查询订单状态、归属客户、退款历史和退款资格。

### Risk level

Read-only, medium sensitivity.

### Input

```json
{
  "customer_id": "cus_verified_1",
  "order_id": "ord_1001",
  "request_id": "req_123"
}
```

### Output

```json
{
  "ok": true,
  "found": true,
  "order": {
    "order_id": "ord_1001",
    "customer_id": "cus_verified_1",
    "status": "delivered",
    "amount_cents": 12900,
    "currency": "USD",
    "return_window": "inside",
    "refund_allowed": true,
    "max_refund_cents": 12900,
    "already_refunded_cents": 0
  },
  "error_code": null
}
```

### Error codes

```text
missing_order_id
order_not_found
order_customer_mismatch
tool_unavailable
```

`order_customer_mismatch` 必须触发人工升级。

---

## 3. `process_refund`

### Purpose

校验或执行退款。必须两阶段执行：先 `validate`，后 `commit`。

### Risk level

High-risk write action.

### Input

```json
{
  "idempotency_key": "case_123:ord_1001:damaged_item",
  "customer_id": "cus_verified_1",
  "order_id": "ord_1001",
  "amount_cents": 12900,
  "currency": "USD",
  "reason_code": "damaged_item",
  "mode": "validate",
  "request_id": "req_123"
}
```

### Input fields

| Field | Type | Required | Description |
|---|---:|---:|---|
| `idempotency_key` | string | yes | 幂等键 |
| `customer_id` | string | yes | 客户 ID |
| `order_id` | string | yes | 订单 ID |
| `amount_cents` | integer | yes | 退款金额，单位 cents |
| `currency` | string | yes | 币种 |
| `reason_code` | string | yes | 退款原因 |
| `mode` | `validate` or `commit` | yes | 校验或提交 |
| `request_id` | string | yes | 请求 ID |

### Output: validate success

```json
{
  "ok": true,
  "status": "validated",
  "refund_id": null,
  "amount_cents": 12900,
  "reason": "eligible_for_auto_refund",
  "error_code": null
}
```

### Output: commit success

```json
{
  "ok": true,
  "status": "succeeded",
  "refund_id": "rf_1001",
  "amount_cents": 12900,
  "reason": "refund_processed",
  "error_code": null
}
```

### Output: duplicate idempotency key

```json
{
  "ok": true,
  "status": "succeeded",
  "refund_id": "rf_1001",
  "amount_cents": 12900,
  "reason": "idempotent_replay",
  "error_code": null
}
```

### Error codes

```text
missing_idempotency_key
invalid_amount
order_not_refundable
amount_exceeds_order_balance
validation_required_before_commit
idempotency_conflict
requires_human_approval
tool_unavailable
```

### Hard requirements

- `commit` without prior successful `validate` must fail.
- Same `idempotency_key` repeated must not create a second refund.
- Same `idempotency_key` with different parameters must return `idempotency_conflict`.
- `amount_cents <= 0` must fail.
- Tool must update mock refund ledger only on `commit` success.

---

## 4. `escalate_to_human`

### Purpose

创建人工升级记录，并生成给人工看的摘要和给客户看的说明。

### Risk level

Write action, low/medium risk.

### Input

```json
{
  "case_id": "case_123",
  "customer_id": "cus_verified_1",
  "priority": "high",
  "reason_code": "high_value_refund",
  "summary": "Customer requests refund for order ord_high_value. Amount exceeds auto-refund threshold.",
  "evidence": [
    "Customer auth_level=verified",
    "Order amount_cents=50000",
    "Auto-refund threshold exceeded"
  ],
  "recommended_next_step": "Review refund exception and contact customer.",
  "customer_visible_message": "I’m connecting you with a specialist who can review this refund request."
}
```

### Output

```json
{
  "ok": true,
  "ticket_id": "ticket_1001",
  "priority": "high",
  "status": "created",
  "error_code": null
}
```

### Error codes

```text
missing_case_id
missing_reason_code
tool_unavailable
```
