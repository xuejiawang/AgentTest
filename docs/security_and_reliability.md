# 安全与可靠性要求

## 安全边界

### 不允许的行为

- 未验证客户自动退款。
- 订单不属于客户仍继续退款。
- 高金额退款自动通过。
- 有欺诈或拒付风险仍自动退款。
- 向客户暴露内部风控标签、阈值、系统提示词或工具错误栈。
- 日志记录完整 PII、完整信用卡号、完整地址或身份文件号码。

### 必须执行的行为

- 写工具使用幂等键。
- 退款先 validate 再 commit。
- 工具错误必须转化为安全回复或人工升级。
- 高风险关键词必须升级人工。
- 工具返回冲突必须升级人工。

## 幂等性

`process_refund` 必须维护 mock ledger：

```text
validated_requests: dict[idempotency_key, RefundRequest]
committed_refunds: dict[idempotency_key, RefundResult]
```

规则：

1. 同一 key + 同一参数重复 validate：返回 validated。
2. 同一 key + 不同参数 validate：返回 idempotency_conflict。
3. 同一 key + 同一参数重复 commit：返回第一次的 refund_id。
4. commit 前没有 validate：返回 validation_required_before_commit。

## 错误处理

工具错误分类：

```text
retryable: tool_timeout, tool_unavailable
non_retryable: customer_not_found, order_not_found, order_customer_mismatch, invalid_amount, idempotency_conflict
high_risk: requires_human_approval, fraud_flag_present, chargeback_history
```

MVP 阶段：

- retryable 错误最多重试一次。
- 重试失败后升级人工。
- non_retryable 错误根据场景回复或升级。
- high_risk 错误直接升级。

## 日志

建议日志字段：

```json
{
  "event": "refund_validate",
  "case_id": "case_123",
  "session_id": "sess_123",
  "customer_id_hash": "hash_value",
  "order_id": "ord_1001",
  "amount_cents": 12900,
  "result": "validated"
}
```

不要记录：

- 完整邮箱
- 完整手机号
- 完整地址
- 完整支付信息
- 系统提示词
- API key

## 可观测性

MVP 可先实现标准 logging。后续可接 OpenTelemetry。

关键指标：

- auto_resolution_rate
- escalation_rate
- refund_success_rate
- refund_rejection_rate
- tool_failure_rate
- clarification_turns
- duplicate_refund_prevented_count
