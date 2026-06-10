# 客服自动处理与人工升级政策

## 目标

在安全、合规和客户体验之间取得平衡：

- 低风险、高频、规则明确的问题自动解决。
- 高金额、身份不明、欺诈、拒付、法务或政策例外问题升级人工。

## 意图分类

| Intent | Description |
|---|---|
| `refund_request` | 退款请求 |
| `return_request` | 退货请求 |
| `billing_dispute` | 账单争议、重复扣费、未知扣费 |
| `account_issue` | 登录、账户锁定、账户异常 |
| `order_status` | 查询订单状态 |
| `unknown` | 意图不明确 |

## 自动退款条件

自动退款必须同时满足全部条件：

1. 客户身份已验证：`customer.auth_level == "verified"`
2. 客户账户状态允许操作：`customer.account_status == "active"`
3. 订单属于该客户：`order.customer_id == customer.customer_id`
4. 订单可退款：`order.refund_allowed == true`
5. 订单在退货/退款窗口内：`order.return_window == "inside"`
6. 退款金额不超过订单可退款余额。
7. 退款金额不超过自动退款阈值：`amount_cents <= 20000`
8. 客户无风险标记：`customer.risk_flags == []`
9. 订单未被全额退款。
10. `process_refund(mode="validate")` 返回成功。

## 自动退款阈值

```text
MAX_AUTO_REFUND_CENTS = 20000
```

该阈值必须定义在代码中，例如 `src/agent/policy.py`，不能只写在 prompt 里。

## 必须升级人工的条件

满足任意一条就必须升级：

### 身份和账户风险

- 客户未验证：`auth_level != "verified"`
- 账户被锁定、关闭、暂停
- 客户身份和订单归属不一致
- 可能的账户接管风险：`account_takeover_risk`

### 金额和支付风险

- 请求退款金额 `> 20000` cents
- 请求金额超过订单可退款余额
- 订单已有全额退款
- 有拒付历史：`chargeback_history`
- 有欺诈标记：`fraud_flag`
- 客户称“盗刷”“未知扣费”“未经授权扣款”

### 法务和投诉风险

用户消息包含以下英文或中文关键词时升级：

```text
lawyer
lawsuit
legal
regulator
complaint
police
attorney
chargeback
stolen card
unauthorized charge
律师
起诉
法律
监管
投诉
报警
警察
盗刷
未经授权
拒付
```

### 工具和数据风险

- `get_customer` 无法确定客户
- `lookup_order` 返回订单不属于客户
- 工具返回冲突信息
- 工具超时或失败，重试一次仍失败
- `process_refund(validate)` 返回 `requires_human_approval`
- `process_refund(validate)` 返回 `rejected`

### 低置信度

- `intent_confidence < 0.75`
- 用户请求过于模糊，且无法通过一个澄清问题安全推进

## 澄清问题策略

信息不足但无高风险时，只问一个最关键问题。

示例：

- 缺少订单号："Could you share the order number so I can check this for you?"
- 缺少问题类型："Are you asking to return the item, request a refund, or dispute a charge?"

不要一次询问多个问题。

## 客户可见回复风格

- 简洁
- 有同理心
- 告知已完成动作或下一步
- 不暴露内部规则和风控原因

### 自动退款成功示例

```text
I’m sorry the item arrived damaged. I’ve issued your refund to the original payment method. It may take 5–10 business days to appear.
```

### 升级人工示例

```text
I’m going to connect you with a specialist who can review this request more closely. I’ve included the details you shared so you won’t need to repeat everything.
```

### 缺少订单号示例

```text
I can help with that. Could you share the order number so I can check the refund options?
```
