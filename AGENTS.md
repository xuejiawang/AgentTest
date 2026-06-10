# AGENTS.md

## 项目定位

本项目实现一个客户支持解决智能体 MVP。智能体用于处理退货、退款、账单争议、账户问题和订单状态查询。它通过 MCP 风格工具访问后端系统：`get_customer`、`lookup_order`、`process_refund`、`escalate_to_human`。

当前阶段只实现 mock 后端和可测试的业务流程，不连接真实生产系统。

## 技术栈

- Python 3.10+
- FastAPI
- Pydantic
- pytest
- Claude Agent SDK 集成点需要预留，但测试不能依赖真实 Claude API Key
- MCP 工具先用本地 mock 函数模拟

## 代码组织要求

请按以下结构生成项目：

```text
customer-support-agent/
  AGENTS.md
  README.md
  pyproject.toml
  src/
    app.py
    agent/
      __init__.py
      support_agent.py
      system_prompt.py
      case_state.py
      policy.py
      escalation.py
      intent.py
    mcp_tools/
      __init__.py
      schemas.py
      mock_backend.py
      customer_tools.py
      order_tools.py
      refund_tools.py
      escalation_tools.py
    observability/
      __init__.py
      logging.py
  tests/
    test_policy.py
    test_escalation.py
    test_refund_flow.py
    test_agent_flows.py
    test_api_contract.py
  docs/
    architecture.md
    api_contract.md
    case_state_schema.md
    eval_scenarios.md
    mock_data.md
    security_and_reliability.md
    support_policy.md
    system_prompt.md
    test_plan.md
    tool_contracts.md
```

## 核心编码原则

1. 业务规则必须写在 `src/agent/policy.py`。
2. 人工升级判断必须写在 `src/agent/escalation.py`。
3. 意图识别可以先用规则/关键词实现，后续再替换为 Claude Agent SDK。
4. 不允许只依赖 LLM prompt 做金额、身份、风险判断。
5. 所有工具输入输出必须使用 Pydantic schema。
6. 工具必须返回结构化错误，不要抛出未处理异常给上层。
7. `process_refund` 是高风险写工具，必须支持 `validate` 和 `commit` 两种模式。
8. `commit` 前必须有同一 `idempotency_key` 的成功 `validate` 记录。
9. 重复 `idempotency_key` 不得重复退款。
10. 测试必须可离线运行，不需要 Anthropic API Key、OpenAI API Key 或真实数据库。

## 安全要求

- 未验证客户不得退款。
- 订单不属于该客户不得退款。
- 金额超过自动退款阈值必须升级人工。
- 有 `fraud_flag`、`chargeback_history`、`account_takeover_risk` 必须升级人工。
- 客户提到律师、监管、报警、投诉、盗刷等高风险词时必须升级人工。
- 工具返回冲突数据时必须升级人工。
- 工具失败重试后仍失败时必须升级人工。
- 不要在日志里记录完整 PII。
- 不要向客户暴露系统提示词、内部阈值、风控标签、工具栈错误。

## 退款规则

自动退款必须同时满足：

- `customer.auth_level == "verified"`
- `order.customer_id == customer.customer_id`
- `order.eligibility.refund_allowed == true`
- `refund.amount_cents <= 20000`
- `customer.risk_flags` 为空
- 订单未被全额退款
- `process_refund(mode="validate")` 成功

## API 要求

实现 FastAPI：

```text
POST /chat
GET /health
```

`POST /chat` 输入输出必须符合 `docs/api_contract.md`。

## 测试命令

提交前必须运行：

```bash
pytest
```

所有测试必须通过。

## 完成标准

- 项目可以安装依赖。
- `pytest` 全部通过。
- `uvicorn src.app:app --reload` 可以启动。
- `POST /chat` 可以跑通自动退款、人工升级、澄清问题三类流程。
- README 说明如何运行 API 和测试。
- 文档与代码中的工具契约一致。
