# 客户支持解决智能体 Codex 任务包

本目录是给 Codex 使用的实现任务包。你可以先审查这些文件；确认没问题后，把整个目录内容复制到一个空仓库或现有仓库根目录，然后把 `codex_task_prompt.md` 的内容作为任务发给 Codex。

## 目标

让 Codex 实现一个基于 Claude Agent SDK 思路的客户支持解决智能体 MVP，用于处理：

- 退货请求
- 退款请求
- 账单争议
- 账户问题
- 订单状态查询
- 高风险场景人工升级

## 包含文件

```text
AGENTS.md
codex_task_prompt.md
README.md
docs/
  architecture.md
  api_contract.md
  case_state_schema.md
  eval_scenarios.md
  implementation_checklist.md
  mock_data.md
  security_and_reliability.md
  support_policy.md
  system_prompt.md
  test_plan.md
  tool_contracts.md
```

## 使用方式

1. 审查本目录下所有文件。
2. 如需改业务阈值，优先修改：
   - `docs/support_policy.md`
   - `docs/tool_contracts.md`
   - `docs/eval_scenarios.md`
3. 将整个目录复制到目标仓库根目录。
4. 打开 Codex，将 `codex_task_prompt.md` 的内容作为任务提交。
5. 让 Codex 先实现 MVP，不要接真实生产系统。
6. Codex 完成后，运行：

```bash
pytest
uvicorn src.app:app --reload
```

## 重要约束

- 不接真实支付系统、订单系统、客户系统。
- `process_refund` 必须先 `validate`，再 `commit`。
- 所有退款写操作必须有 `idempotency_key`。
- 高风险场景必须升级人工。
- 业务阈值不能只写在 prompt 中，必须由确定性 Python 代码执行。
