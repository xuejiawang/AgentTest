# Test Plan

Codex 必须实现 pytest 测试。测试应离线运行，不依赖外部 API。

## Required tests

### `tests/test_policy.py`

测试：

- verified customer + refundable order + amount <= threshold => eligible
- amount > threshold => not eligible, reason high_value_refund
- risk flag present => not eligible
- order outside return window => not eligible
- already fully refunded => not eligible

### `tests/test_escalation.py`

测试：

- unverified customer => escalate
- fraud_flag => escalate
- chargeback_history => escalate
- legal keyword => escalate
- intent_confidence < 0.75 => escalate
- order_customer_mismatch => escalate

### `tests/test_refund_flow.py`

测试：

- validate success
- commit without validate fails
- commit after validate succeeds
- duplicate idempotency_key returns same refund_id
- same idempotency_key with different params returns idempotency_conflict
- invalid amount rejected

### `tests/test_agent_flows.py`

测试：

- low-risk refund is processed
- high-value refund is escalated
- unverified customer is not refunded
- legal keyword escalates
- missing order asks clarification
- tool failure escalates

### `tests/test_api_contract.py`

测试：

- `/health` returns ok
- `/chat` response contains session_id, reply, case_state, action_taken
- unknown errors do not leak traceback

## Acceptance command

```bash
pytest
```

## Coverage priorities

优先覆盖确定性业务规则和高风险动作，而不是自然语言回复的精确措辞。

自然语言断言可以使用 contains 方式，例如：

- 包含 `refund`
- 包含 `specialist`
- 包含 `order number`

不要要求回复完全逐字一致。
