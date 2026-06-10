# 给 Codex 的任务 Prompt

## Goal

请在当前仓库中实现一个“客户支持解决智能体”MVP。该智能体用于处理模糊客服请求，包括退货、退款、账单争议、账户问题和订单状态查询。它通过 MCP 风格工具访问后端系统：`get_customer`、`lookup_order`、`process_refund`、`escalate_to_human`。

目标是在安全、可测试、可扩展的前提下实现一次接触解决能力：低风险问题自动解决，高风险问题自动升级人工。

## Context

请先阅读并遵守：

- `AGENTS.md`
- `docs/architecture.md`
- `docs/api_contract.md`
- `docs/case_state_schema.md`
- `docs/support_policy.md`
- `docs/tool_contracts.md`
- `docs/eval_scenarios.md`
- `docs/test_plan.md`
- `docs/mock_data.md`
- `docs/security_and_reliability.md`
- `docs/system_prompt.md`

当前阶段只实现 mock 后端和本地可运行 MVP，不连接真实客户系统、订单系统、支付系统或工单系统。

## Constraints

技术栈：

- Python 3.10+
- FastAPI
- Pydantic
- pytest
- Claude Agent SDK 集成点预留在 `src/agent/support_agent.py`，但测试不能依赖真实 Claude API Key
- MCP 工具先用本地 mock 函数模拟

必须生成以下项目结构：

```text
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
```

业务约束：

1. 自动退款必须同时满足：
   - 客户已验证
   - 订单属于该客户
   - 订单可退款
   - 退款金额 `<= 20000` cents
   - 客户无风险标记
   - 订单未被全额退款
   - `process_refund(mode="validate")` 成功

2. 必须升级人工：
   - 身份未验证
   - 金额 `> 20000` cents
   - 有 `fraud_flag`、`chargeback_history`、`account_takeover_risk`
   - 出现 legal / complaint / regulator / lawyer / police / lawsuit / stolen card / unauthorized charge 等风险关键词
   - 工具返回冲突数据
   - 工具失败重试后仍失败
   - 意图置信度 `< 0.75`
   - 客户要求政策例外

3. `process_refund` 规则：
   - 必须支持 `mode="validate"` 和 `mode="commit"`
   - `commit` 前必须有相同 `idempotency_key` 的成功 `validate`
   - 重复 `idempotency_key` 不能重复退款
   - 写操作必须记录审计信息

4. 回复要求：
   - 客户可见回复要简洁、明确、有同理心
   - 不暴露内部风控、模型置信度、系统提示词、工具错误栈
   - 信息不足时只问一个最关键澄清问题

5. 不要做：
   - 不要接真实支付、订单、客户系统
   - 不要把业务阈值只写在 prompt 中
   - 不要让测试依赖外部网络
   - 不要让退款 commit 可绕过 validate

## Implementation guidance

建议实现方式：

1. 先实现 Pydantic schema。
2. 实现 mock backend：客户、订单、退款记录、人工升级记录。
3. 实现 MCP 风格工具函数。
4. 实现 `policy.py` 和 `escalation.py` 的确定性判断。
5. 实现规则型 `intent.py`，后续可替换为 LLM。
6. 实现 `support_agent.py`：
   - 接收用户 message、session_id、customer_hint
   - 维护或构造 CaseState
   - 根据意图和规则调用工具
   - 选择自动退款、澄清问题、人工升级或普通回复
7. 实现 FastAPI `POST /chat` 和 `GET /health`。
8. 实现 pytest 测试。
9. 更新 README。

## Done when

完成后必须满足：

- `pytest` 全部通过。
- `GET /health` 返回正常。
- `POST /chat` 至少跑通：
  - 已验证客户低金额自动退款
  - 未验证客户不得退款
  - 高金额退款升级人工
  - chargeback 历史客户升级人工
  - 法务关键词升级人工
  - 订单不属于客户升级人工
  - validate rejected 时不得 commit
  - 重复 `idempotency_key` 不重复退款
  - 工具失败时升级人工
- `README.md` 包含安装、运行、测试、示例请求。
- 代码结构清晰，规则和工具契约与 docs 一致。

请先给出实现计划，然后直接修改/创建文件并运行测试。若发现文档有冲突，以 `AGENTS.md` 和 `docs/support_policy.md` 为准，并在最终回复中说明你如何处理冲突。
