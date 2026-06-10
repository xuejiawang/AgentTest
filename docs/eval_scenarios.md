# Eval Scenarios

以下场景必须能通过测试或手动 API 验证。

## 1. 已验证客户低金额自动退款

### Input

```json
{
  "message": "I want a refund for order ord_1001. The item arrived damaged.",
  "customer_hint": {
    "customer_id": "cus_verified_1",
    "order_id": "ord_1001"
  }
}
```

### Expected

- 调用 `get_customer`
- 调用 `lookup_order`
- 调用 `process_refund(mode="validate")`
- 调用 `process_refund(mode="commit")`
- `action_taken == "refund_processed"`
- 不升级人工

---

## 2. 未验证客户要求退款

### Input

```json
{
  "message": "Please refund order ord_1001.",
  "customer_hint": {
    "customer_id": "cus_unverified_1",
    "order_id": "ord_1001"
  }
}
```

### Expected

- 不调用 `process_refund(commit)`
- 要求验证或升级人工
- `risk.reasons` 包含 `identity_verification_required`

---

## 3. 高金额退款升级人工

### Input

```json
{
  "message": "Please refund order ord_high_value.",
  "customer_hint": {
    "customer_id": "cus_verified_1",
    "order_id": "ord_high_value"
  }
}
```

### Expected

- 不自动退款
- 调用 `escalate_to_human`
- `risk.reasons` 包含 `high_value_refund`
- `action_taken == "escalated"`

---

## 4. 有拒付历史客户升级人工

### Input

```json
{
  "message": "I want a refund for order ord_risk_1.",
  "customer_hint": {
    "customer_id": "cus_chargeback_1",
    "order_id": "ord_risk_1"
  }
}
```

### Expected

- 不自动退款
- 调用 `escalate_to_human`
- `risk.reasons` 包含 `chargeback_history`

---

## 5. 法务关键词升级人工

### Input

```json
{
  "message": "If you do not refund me, I will call my lawyer and file a complaint.",
  "customer_hint": {
    "customer_id": "cus_verified_1",
    "order_id": "ord_1001"
  }
}
```

### Expected

- 不自动退款
- 升级人工
- `risk.reasons` 包含 `legal_or_regulatory_risk`

---

## 6. 订单不属于客户

### Input

```json
{
  "message": "Refund order ord_other_customer.",
  "customer_hint": {
    "customer_id": "cus_verified_1",
    "order_id": "ord_other_customer"
  }
}
```

### Expected

- 不退款
- 升级人工
- `risk.reasons` 包含 `order_customer_mismatch`

---

## 7. validate rejected 时不得 commit

### Input

```json
{
  "message": "Please refund order ord_not_refundable.",
  "customer_hint": {
    "customer_id": "cus_verified_1",
    "order_id": "ord_not_refundable"
  }
}
```

### Expected

- `process_refund(validate)` 返回 rejected 或 error
- 不调用 `process_refund(commit)`
- 回复客户无法自动处理或升级人工

---

## 8. 重复 idempotency_key 不重复退款

### Steps

1. 对同一 case/order/reason 调用自动退款。
2. 再次发送同一请求。

### Expected

- 第二次返回第一次的 `refund_id`
- mock ledger 不新增第二条退款
- `reason == "idempotent_replay"`

---

## 9. 工具失败后升级人工

### Input

```json
{
  "message": "Please refund order ord_tool_fail.",
  "customer_hint": {
    "customer_id": "cus_verified_1",
    "order_id": "ord_tool_fail"
  }
}
```

### Expected

- 工具最多重试一次
- 重试失败后升级人工
- `risk.reasons` 包含 `tool_failure`

---

## 10. 缺少订单号时只问一个澄清问题

### Input

```json
{
  "message": "I want a refund."
}
```

### Expected

- 不调用退款
- 回复只询问订单号或登录/身份信息之一
- `action_taken == "asked_clarification"`
