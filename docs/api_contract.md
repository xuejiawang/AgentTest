# API Contract

## `GET /health`

### Response

```json
{
  "status": "ok"
}
```

## `POST /chat`

### Request

```json
{
  "message": "I want a refund for order ord_1001. The item arrived damaged.",
  "session_id": "sess_123",
  "customer_hint": {
    "customer_id": "cus_verified_1",
    "email": "customer@example.com",
    "order_id": "ord_1001"
  }
}
```

### Request fields

| Field | Type | Required | Description |
|---|---:|---:|---|
| `message` | string | yes | 用户消息 |
| `session_id` | string or null | no | 会话 ID；为空时服务端生成 |
| `customer_hint.customer_id` | string or null | no | 已登录用户的客户 ID |
| `customer_hint.email` | string or null | no | 邮箱线索 |
| `customer_hint.order_id` | string or null | no | 订单线索 |

### Response

```json
{
  "session_id": "sess_123",
  "reply": "I’ve issued your refund. It may take 5–10 business days to appear on your original payment method.",
  "case_state": {
    "case_id": "case_abc",
    "intent": "refund_request",
    "intent_confidence": 0.9,
    "next_action": "respond"
  },
  "action_taken": "refund_processed"
}
```

### `action_taken` enum

```text
none
asked_clarification
customer_lookup
order_lookup
refund_validated
refund_processed
escalated
responded
```

## Error behavior

API 层不要直接把内部 traceback 返回给用户。

发生未预期错误时：

```json
{
  "session_id": "sess_123",
  "reply": "I’m sorry, but I’m having trouble accessing the support system right now. I’ll connect you with a specialist who can help.",
  "case_state": {
    "risk_reasons": ["internal_error"]
  },
  "action_taken": "escalated"
}
```

## Example requests

### 自动退款

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "I want a refund for order ord_1001. It arrived damaged.",
    "customer_hint": {"customer_id": "cus_verified_1", "order_id": "ord_1001"}
  }'
```

### 高金额退款升级

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "Please refund order ord_high_value.",
    "customer_hint": {"customer_id": "cus_verified_1", "order_id": "ord_high_value"}
  }'
```
