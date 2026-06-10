# 架构设计：客户支持解决智能体

## 目标

实现一个受控客服智能体，用于在安全边界内自动解决高频客服问题，并在风险或不确定性过高时升级给人工。

## 设计原则

1. LLM/Agent 负责理解用户请求、组织上下文和生成自然语言回复。
2. 确定性代码负责身份、金额、风险、政策和升级判断。
3. MCP 工具负责访问后端能力，但当前阶段使用 mock backend。
4. 高风险写操作必须经过 validate → commit 两阶段。
5. 上下文使用结构化 `CaseState` 管理，避免依赖长聊天历史。

## 运行链路

```text
用户请求
  ↓
FastAPI /chat
  ↓
support_agent.handle_message()
  ↓
intent.py 识别意图
  ↓
get_customer / lookup_order 查询事实
  ↓
policy.py 判断自动处理资格
  ↓
escalation.py 判断是否必须升级
  ↓
process_refund validate/commit 或 escalate_to_human
  ↓
生成客户可见回复 + case_state + action_taken
```

## 模块职责

### `src/app.py`

FastAPI 入口，提供：

- `GET /health`
- `POST /chat`

### `src/agent/case_state.py`

定义客服会话状态。所有中间决策写入 `CaseState`。

### `src/agent/intent.py`

MVP 阶段用规则和关键词识别意图。后续可以替换为 Claude Agent SDK。

### `src/agent/policy.py`

自动退款、退货资格、账单解释等确定性规则。

### `src/agent/escalation.py`

人工升级判断。任何高风险或低置信度情况都由这里统一处理。

### `src/agent/support_agent.py`

核心编排层：

- 解析请求
- 构造/更新 CaseState
- 调用工具
- 应用规则
- 决定下一步动作
- 生成回复

### `src/mcp_tools/*`

MCP 风格工具层。当前阶段使用本地 mock backend。

### `src/observability/logging.py`

结构化日志，注意 PII 脱敏。

## Agent SDK 集成策略

MVP 阶段不要让测试依赖真实 Claude API。

建议在 `support_agent.py` 中设计两个路径：

- `RuleBasedSupportAgent`：本地规则编排，用于测试和 MVP。
- `ClaudeSupportAgentAdapter`：预留 Claude Agent SDK 集成点，后续接入真实模型。

这样可以保证：

- 业务规则先稳定
- 测试可离线运行
- 后续替换 LLM 编排不会破坏工具和政策层

## 数据流

```text
ChatRequest
  -> IntentResult
  -> CustomerResult
  -> OrderLookupResult
  -> PolicyDecision
  -> EscalationDecision
  -> ToolExecutionResult
  -> ChatResponse
```

## 关键安全边界

- 模型不能直接决定高风险写操作。
- `process_refund(commit)` 不能绕过 `validate`。
- 工具层必须二次校验客户、订单、金额、币种和幂等键。
- 升级人工时必须生成结构化摘要，降低人工接手成本。
