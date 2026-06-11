# 新同事项目上手指南：Customer Support Agent MVP

> 目标读者：刚加入项目、需要快速理解代码结构、业务流程、安全边界和测试方式的工程师、产品经理、QA 与运维同事。

本项目是一个**客户支持解决智能体 MVP**。它面向退款、退货、账单争议、账户问题和订单状态查询等客服场景，通过 FastAPI 暴露 `/chat` 和 `/health` 接口，并通过本地 mock 的 MCP 风格工具访问客户、订单、退款和人工升级能力。

当前版本的核心原则是：**LLM 或 Agent 只负责理解请求和编排流程，金额、身份、订单归属、风控、退款资格和人工升级必须由确定性代码判断**。因此，本项目即使未来接入 Claude Agent SDK，也不应把高风险判断只写进 prompt。

---

## 1. 你需要先记住的三句话

1. **业务政策在 `src/agent/policy.py`**：是否允许自动退款，由这里的确定性规则判断。
2. **人工升级在 `src/agent/escalation.py`**：身份、风险词、风控标签、工具失败、归属冲突等，都由这里统一转成人工升级原因。
3. **退款工具必须 validate → commit**：`process_refund(mode="commit")` 之前必须存在同一个 `idempotency_key` 的成功 validate 记录，重复 key 不得重复退款。

---

## 2. 项目目录怎么读

```text
.
├── README.md                         # 运行、测试、示例请求入口
├── pyproject.toml                    # 项目元数据与 pytest 配置
├── src/
│   ├── app.py                        # FastAPI API 入口：GET /health、POST /chat
│   ├── agent/
│   │   ├── support_agent.py          # 核心编排：识别意图、查客户/订单、套政策、调用工具、生成回复
│   │   ├── intent.py                 # 规则版意图识别、订单号/金额提取、退款原因推断
│   │   ├── policy.py                 # 自动退款政策
│   │   ├── escalation.py             # 人工升级判断
│   │   ├── case_state.py             # CaseState、Intent、NextAction 等状态模型
│   │   └── system_prompt.py          # 预留给后续 Agent/LLM 的系统提示词
│   ├── mcp_tools/
│   │   ├── schemas.py                # 所有工具输入输出 Pydantic schema
│   │   ├── mock_backend.py           # mock 客户、订单、退款账本、工单和审计日志
│   │   ├── customer_tools.py         # get_customer
│   │   ├── order_tools.py            # lookup_order
│   │   ├── refund_tools.py           # process_refund
│   │   └── escalation_tools.py       # escalate_to_human
│   └── observability/
│       └── logging.py                # PII 脱敏日志工具
├── tests/                            # 离线 pytest 套件
└── docs/                             # 架构、契约、策略、测试和本上手指南
```

建议阅读顺序：

1. `README.md`：先跑通测试和 API。
2. `docs/architecture.md`：理解整体调用链。
3. `src/agent/support_agent.py`：看主流程。
4. `src/agent/policy.py` 和 `src/agent/escalation.py`：看安全边界。
5. `src/mcp_tools/refund_tools.py`：看高风险写工具的幂等与两阶段提交。
6. `tests/test_agent_flows.py`、`tests/test_refund_flow.py`：看业务期望。

---

## 3. 本地运行与验证

### 3.1 安装依赖

```bash
python -m pip install -e '.[dev]'
```

说明：当前 `pyproject.toml` 中运行时依赖为空，仓库内包含极简的 `fastapi` 与 `pydantic` 兼容 shim，方便离线 CI 跑测试。真实服务环境建议安装正式 FastAPI/Pydantic/Uvicorn。

### 3.2 运行测试

```bash
pytest
```

所有测试必须离线通过，不依赖 Anthropic API Key、OpenAI API Key 或真实数据库。

### 3.3 启动 API

```bash
uvicorn src.app:app --reload
```

健康检查：

```bash
curl http://localhost:8000/health
```

期望返回：

```json
{"status":"ok"}
```

---

## 4. 核心运行链路

一次 `/chat` 请求大致会经历以下步骤：

```text
POST /chat
  ↓
ChatRequest 校验
  ↓
SupportAgent.handle_message()
  ↓
规则意图识别 classify_intent()
  ↓
预风险检查 assess_escalation()
  ↓
get_customer 查询客户
  ↓
lookup_order 查询订单（如果场景需要订单）
  ↓
按意图分流：订单状态 / 退货 / 账单争议 / 账户问题 / 退款
  ↓
退款场景：assess_refund_policy() + update_case_risk()
  ↓
低风险退款：process_refund(validate) → process_refund(commit)
高风险或不确定：escalate_to_human()
缺信息：询问澄清问题
  ↓
ChatResponse：session_id、reply、case_state、action_taken
```

`case_state` 是排查问题时最重要的结构化输出。它记录了：

- 识别出的意图与置信度。
- 客户状态与订单状态。
- 缺失字段。
- 政策判断结果。
- 风险判断结果。
- 工具错误。
- 下一步动作。
- 退款 ID 或人工工单 ID 等 metadata。

注意：`CaseState.public_dict()` 会移除客户的 `allowed_actions`，避免把内部可执行动作直接暴露给外部响应。

---

## 5. API 合同

### 5.1 `GET /health`

用途：服务健康检查。

响应示例：

```json
{"status":"ok"}
```

### 5.2 `POST /chat`

请求体：

```json
{
  "message": "I want a refund for order ord_1001. It arrived damaged.",
  "session_id": "sess_demo_refund",
  "customer_hint": {
    "customer_id": "cus_verified_1",
    "email": null,
    "order_id": "ord_1001"
  }
}
```

字段说明：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `message` | string | 是 | 用户自然语言消息，不能为空 |
| `session_id` | string or null | 否 | 会话 ID；不传则自动生成 |
| `customer_hint.customer_id` | string or null | 否 | 客户 ID 线索 |
| `customer_hint.email` | string or null | 否 | 邮箱线索 |
| `customer_hint.order_id` | string or null | 否 | 订单 ID 线索；也可以从 message 中提取 `ord_*` |

响应体：

```json
{
  "session_id": "sess_demo_refund",
  "reply": "I’m sorry for the trouble. I’ve issued your refund to the original payment method. It may take 5–10 business days to appear.",
  "case_state": {"...": "..."},
  "action_taken": "refund_processed"
}
```

`action_taken` 常见值：

| 值 | 含义 |
|---|---|
| `refund_processed` | 退款已成功处理或命中幂等重放 |
| `escalated` | 已创建人工升级工单，或进入人工处理路径 |
| `asked_clarification` | 信息不足，需要用户补充 |
| `responded` | 已直接回复用户，例如订单状态 |

---

## 6. 意图识别逻辑

MVP 使用 `src/agent/intent.py` 的关键词规则：

| 意图 | 触发关键词示例 | 置信度 |
|---|---|---:|
| `refund_request` | `refund`、`money back`、`damaged`、`not refundable` | 0.92 |
| `return_request` | `return`、`send back` | 0.86 |
| `billing_dispute` | `charge`、`billing`、`dispute`、`charged`、`invoice` | 0.84 |
| `account_issue` | `login`、`account`、`password`、`locked` | 0.84 |
| `order_status` | `where is`、`status`、`tracking`、`shipped` | 0.82 |
| `unknown` | 未匹配 | 0.40 |

辅助提取：

- 订单号：匹配 `ord_*`，例如 `ord_1001`。
- 金额：匹配美元金额，例如 `$12.99` 并转成 cents。
- 退款原因：根据 `damaged`、`broken`、`wrong`、`charge`、`billing` 等关键词推断 reason code。

后续如果接入 Claude Agent SDK，应该只替换或增强意图理解与自然语言生成，不能替代 `policy.py`、`escalation.py` 和工具层的确定性校验。

---

## 7. 自动退款完整逻辑

自动退款是本项目最重要的高风险流程。

### 7.1 自动退款必须同时满足

1. 客户已验证：`customer.auth_level == "verified"`。
2. 客户账户活跃：`customer.account_status == "active"`。
3. 订单属于该客户：`order.customer_id == customer.customer_id`。
4. 订单允许退款：`order.refund_allowed == true`。
5. 订单在退货/退款窗口内：`order.return_window == "inside"`。
6. 退款金额不超过订单可退余额。
7. 退款金额不超过自动退款上限：`20000` cents，即 200 USD。
8. 客户没有风险标签。
9. 订单未被全额退款。
10. `process_refund(mode="validate")` 成功。
11. `process_refund(mode="commit")` 成功。

### 7.2 金额如何决定

退款意图下：

1. 如果消息里写了金额，例如 `$10.00`，使用提取出的金额。
2. 否则使用订单可退余额：`order.max_refund_cents - order.already_refunded_cents`。
3. 金额小于等于 0 会被拒绝。

### 7.3 幂等键如何生成

Agent 生成的幂等键格式为：

```text
{session_id}:{order_id}:{reason_code}:{amount_cents}
```

例如：

```text
sess_demo_refund:ord_1001:damaged_item:12900
```

同一会话、同一订单、同一原因、同一金额重复提交时，工具会返回同一个 `refund_id`，不会重复扣款/退款。

### 7.4 为什么要 validate → commit

`process_refund` 是高风险写工具，因此拆成两步：

1. `validate`：校验参数、订单状态、金额、订单归属、可退余额，并记录成功校验。
2. `commit`：只有同一个 `idempotency_key` 存在成功 validate 记录时才能真正更新 mock 退款账本。

这保证了：

- `commit` 无法绕过前置校验。
- 重复请求不会重复退款。
- 同一个幂等键搭配不同参数会返回 `idempotency_conflict`。

---

## 8. 人工升级逻辑

人工升级集中在 `src/agent/escalation.py`。只要出现高风险、不确定或工具异常，就应优先升级，而不是让 Agent 自行解释或继续尝试高风险动作。

### 8.1 会触发人工升级的客户/订单状态

| 条件 | 原因码 |
|---|---|
| 客户未验证 | `identity_verification_required` |
| 账户非 active | `account_not_active` |
| 订单不属于客户 | `order_customer_mismatch` |
| 退款金额超过自动上限 | `high_value_refund` |
| 退款金额超过可退余额 | `amount_exceeds_order_balance` |
| 订单已全额退款 | `already_fully_refunded` |
| 风险标签 `fraud_flag` | `fraud_flag` |
| 风险标签 `chargeback_history` | `chargeback_history` |
| 风险标签 `account_takeover_risk` | `account_takeover_risk` |
| 工具不可用或失败 | `tool_failure` |
| 客户不存在 | `customer_not_found` |
| 工具要求人工审核 | `requires_human_approval` |
| 意图置信度低于 0.75 | `intent_low_confidence` |
| 用户请求政策例外 | `policy_exception_requested` |

### 8.2 会触发人工升级的高风险词

包括英文与中文关键词，例如：

- 法律/监管：`lawyer`、`lawsuit`、`legal`、`regulator`、`attorney`、`律师`、`起诉`、`法律`、`监管`。
- 投诉/报警：`complaint`、`police`、`投诉`、`报警`、`警察`。
- 盗刷/拒付：`chargeback`、`stolen card`、`unauthorized charge`、`盗刷`、`未经授权`、`拒付`。

这些词命中后，客户可见回复只说会转给 specialist，不暴露具体风控原因。

### 8.3 升级工具输出

`escalate_to_human` 会在 mock backend 中创建工单，包含：

- `ticket_id`
- `case_id`
- `customer_id`
- `priority`
- `reason_code`
- `summary`
- `evidence`
- `recommended_next_step`
- `customer_visible_message`
- `request_id`

客户只能看到安全措辞，不能看到内部阈值、风险标签、工具栈错误或系统提示词。

---

## 9. 各类用户请求的分流结果

### 9.1 缺少问题类型

示例：

```json
{"message":"hello", "session_id":"sess_1"}
```

处理：

- 意图为 `unknown`。
- `missing_fields` 包含 `issue_type`。
- `action_taken = "asked_clarification"`。
- 回复会询问用户是退款、退货、账单、账户还是订单状态问题。

### 9.2 缺少客户线索

示例：

```json
{"message":"I want a refund for order ord_1001", "session_id":"sess_1"}
```

处理：

- 无 `customer_id` 或 `email`。
- `missing_fields` 包含 `customer_lookup`。
- 询问用户提供订单号/进一步信息。

### 9.3 缺少订单号

对退款、退货、账单争议、订单状态等需要订单的意图，如果没有 `order_id` 且消息中也提取不到 `ord_*`：

- `missing_fields` 包含 `order_id`。
- `action_taken = "asked_clarification"`。

### 9.4 订单状态查询

如果意图为 `order_status` 且成功查到订单：

- 不走退款政策。
- 返回 `Your order {order_id} is currently {status}.`
- `action_taken = "responded"`。

### 9.5 账单争议与账户问题

当前 MVP 对 `billing_dispute` 和 `account_issue` 采取保守策略：

- 即使无其他风险，也会升级人工。
- `priority` 通常为 `normal`；如同时命中风险，则为 `high`。

原因：这些场景往往涉及身份、安全、支付争议或账户访问，不适合 MVP 自动处理。

### 9.6 退货请求

退货请求会进行基础风险判断：

- 如命中风险，升级人工。
- 如不命中风险，返回可帮助查看退货选项的普通回复。

当前版本没有实现完整退货标签/物流流程。

### 9.7 退款请求

退款请求会进入完整政策判断和两阶段退款流程：

```text
识别退款意图
  → 查询客户
  → 查询订单
  → 判断幂等重放
  → 计算退款金额
  → assess_refund_policy
  → update_case_risk
  → validate
  → commit
  → 返回 refund_processed
```

任一环节失败或风险升高都会升级人工。

---

## 10. Mock 数据速查

### 10.1 客户

| customer_id | 状态 | 风险 | 用途 |
|---|---|---|---|
| `cus_verified_1` | verified + active | 无 | 正常自动退款、订单状态、退货场景 |
| `cus_unverified_1` | unverified + active | 无 | 验证未通过，必须升级 |
| `cus_chargeback_1` | verified + active | `chargeback_history` | 拒付历史，必须升级 |
| `cus_fraud_1` | verified + active | `fraud_flag` | 欺诈风险，必须升级 |

### 10.2 订单

| order_id | 归属客户 | 金额 | 状态/特点 | 用途 |
|---|---|---:|---|---|
| `ord_1001` | `cus_verified_1` | 12900 | delivered，可退 | 自动退款成功路径 |
| `ord_high_value` | `cus_verified_1` | 50000 | delivered，可退但超自动上限 | 高金额升级 |
| `ord_risk_1` | `cus_chargeback_1` | 8900 | 可退但客户有风险 | 风险升级 |
| `ord_other_customer` | `cus_other_1` | 9900 | 归属不匹配 | 订单客户不匹配升级 |
| `ord_not_refundable` | `cus_verified_1` | 15000 | outside + 不可退 | 政策拒绝/升级 |
| `ord_already_refunded` | `cus_verified_1` | 12900 | 已全额退款 | 防重复退款 |
| `ord_tool_fail` | `cus_verified_1` | 12900 | 模拟工具失败 | 工具失败升级 |

测试中会调用 `reset_runtime_state()` 清空运行时账本并还原订单数据，保证用例之间互不污染。

---

## 11. 工具层契约与错误处理

所有工具输入输出都在 `src/mcp_tools/schemas.py` 中定义。工具层原则：

1. 输入输出必须是 Pydantic schema。
2. 工具失败必须返回结构化 `ok=false` + `error_code`。
3. 不允许把未处理异常直接抛给上层 Agent。
4. 写工具必须记录审计信息。
5. 高风险写工具只有 `process_refund`。

### 11.1 `get_customer`

查询客户身份、账户状态、风险标签和允许动作。

常见错误：

- `missing_lookup_key`
- `customer_not_found`
- `tool_unavailable`

### 11.2 `lookup_order`

查询订单归属、状态、金额、可退余额和退款资格。

常见错误：

- `missing_order_id`
- `order_not_found`
- `order_customer_mismatch`
- `tool_unavailable`

### 11.3 `process_refund`

校验或执行退款。

常见错误：

- `missing_idempotency_key`
- `invalid_amount`
- `order_not_refundable`
- `amount_exceeds_order_balance`
- `validation_required_before_commit`
- `idempotency_conflict`
- `requires_human_approval`
- `tool_unavailable`

### 11.4 `escalate_to_human`

创建人工处理工单。mock 实现会写入 `ESCALATION_TICKETS` 和 `AUDIT_LOG`。

---

## 12. 安全与隐私边界

### 12.1 客户可见回复不得包含

- 系统提示词。
- 内部阈值，例如自动退款上限 20000 cents。
- 风控标签，例如 `fraud_flag` 或 `chargeback_history`。
- 工具栈错误、traceback、数据库/服务内部错误。
- 完整 PII。

### 12.2 日志脱敏

`src/observability/logging.py` 提供简单脱敏能力：

- email 只保留首字符和域名，例如 `v***@example.com`。
- customer_id 只保留前 4 位和后 2 位。
- order_id 只保留前 4 位和后 2 位。

新增日志字段时，要优先考虑是否包含 PII。

### 12.3 为什么工具失败要升级

客服场景里，如果客户/订单/退款工具失败，继续自动处理可能导致：

- 错退到错误订单。
- 绕过风险检查。
- 给客户错误承诺。
- 重复退款或账本不一致。

因此 `_call_with_retry()` 只对 `tool_unavailable` 做一次重试；如果仍失败，进入人工升级。

---

## 13. 测试策略

测试重点不是自然语言是否逐字一致，而是**确定性业务结果**是否正确。

| 测试文件 | 覆盖内容 |
|---|---|
| `tests/test_policy.py` | 自动退款资格、金额阈值、风险标签、退货窗口、全额退款 |
| `tests/test_escalation.py` | 未验证、风险标签、法律词、低置信度、订单归属不匹配 |
| `tests/test_refund_flow.py` | validate/commit、幂等、冲突、非法金额 |
| `tests/test_agent_flows.py` | 端到端退款、升级、澄清、工具失败 |
| `tests/test_api_contract.py` | `/health`、`/chat` 响应结构、错误不泄露 traceback |

新增功能时，请优先补这些类型的测试：

1. 正常成功路径。
2. 至少一个安全拒绝/人工升级路径。
3. 工具失败路径。
4. 幂等或重试路径（如涉及写操作）。
5. API 合同不变性。

---

## 14. 常见开发任务怎么做

### 14.1 新增一种意图

1. 在 `src/agent/case_state.py` 的 `Intent` 中增加枚举值。
2. 在 `src/agent/intent.py` 中增加关键词或规则。
3. 在 `src/agent/support_agent.py` 中增加分流逻辑。
4. 如涉及安全/人工处理，在 `src/agent/escalation.py` 中增加原因码。
5. 增加 `tests/test_agent_flows.py` 覆盖。
6. 更新 `docs/api_contract.md`、`docs/eval_scenarios.md` 或本指南。

### 14.2 修改自动退款政策

1. 只在 `src/agent/policy.py` 修改核心资格判断。
2. 如果新原因需要人工升级，同步更新 `src/agent/escalation.py` 的原因集合。
3. 更新 `docs/support_policy.md`。
4. 增加/更新 `tests/test_policy.py` 和 `tests/test_agent_flows.py`。

### 14.3 新增 MCP 工具

1. 先在 `src/mcp_tools/schemas.py` 定义输入输出 schema。
2. 新建工具文件，返回结构化 `ok/error_code`。
3. 如果工具访问 mock 数据，在 `src/mcp_tools/mock_backend.py` 增加数据与 reset 逻辑。
4. 在 `docs/tool_contracts.md` 记录契约。
5. 增加工具单测和 Agent flow 测试。

### 14.4 接入真实 Claude Agent SDK

接入时请保留 `SupportAgent` 的可离线规则路径，并新增 adapter 或 orchestration seam：

- 测试默认仍使用规则实现。
- LLM 只能辅助理解、摘要、回复生成。
- 所有政策、安全、金额、身份和工具提交规则仍由确定性代码执行。
- 不要让测试依赖真实 API Key。

---

## 15. 排查问题时看什么

### 15.1 自动退款没成功

优先检查 `case_state`：

1. `intent` 是否为 `refund_request`。
2. `missing_fields` 是否为空。
3. `customer.auth_level` 是否为 `verified`。
4. `customer.risk_flags` 是否为空。
5. `order.customer_id` 是否等于 `customer.customer_id`。
6. `order.refund_allowed` 是否为 true。
7. `policy_assessment.reason_codes` 是否为空。
8. `risk.reasons` 是否为空。
9. `tool_errors` 是否为空。
10. `metadata.refund_id` 是否存在。

### 15.2 为什么升级人工

查看：

- `case_state.risk.reasons`
- `case_state.policy_assessment.reason_codes`
- `case_state.tool_errors`
- mock backend 的 `ESCALATION_TICKETS`

注意不要把内部原因码直接暴露给客户。

### 15.3 为什么重复请求没有重复退款

查看：

- `COMMITTED_REFUNDS` 是否已有相同 `idempotency_key`。
- 返回 reason 是否为 `idempotent_replay`。
- 订单 `already_refunded_cents` 是否没有因为重复请求继续增加。

---

## 16. 推荐的手工冒烟测试

### 16.1 自动退款

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "I want a refund for order ord_1001. It arrived damaged.",
    "session_id": "sess_smoke_refund",
    "customer_hint": {"customer_id": "cus_verified_1", "order_id": "ord_1001"}
  }'
```

预期：`action_taken` 为 `refund_processed`。

### 16.2 高金额升级

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "Please refund order ord_high_value.",
    "session_id": "sess_smoke_high_value",
    "customer_hint": {"customer_id": "cus_verified_1", "order_id": "ord_high_value"}
  }'
```

预期：`action_taken` 为 `escalated`。

### 16.3 缺少信息澄清

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "I want a refund.",
    "session_id": "sess_smoke_clarify"
  }'
```

预期：`action_taken` 为 `asked_clarification`。

---

## 17. 合并前检查清单

提交前请确认：

- [ ] `pytest` 全部通过。
- [ ] 新增或变更的业务规则有测试。
- [ ] 工具契约变更已更新 `docs/tool_contracts.md`。
- [ ] API 请求/响应变更已更新 `docs/api_contract.md`。
- [ ] 自动退款逻辑仍满足 validate → commit。
- [ ] 新增日志没有完整 PII。
- [ ] 客户可见回复没有内部阈值、风控标签、系统 prompt 或 traceback。
- [ ] 文档中的示例与 mock 数据一致。
