# Implementation Checklist

Codex 实现时请逐项完成。

## Phase 1: Project setup

- [ ] 创建 `pyproject.toml`
- [ ] 添加 FastAPI、Pydantic、pytest、uvicorn 依赖
- [ ] 创建 `src` 和 `tests` 目录
- [ ] 添加 `__init__.py`

## Phase 2: Schemas

- [ ] 实现 `src/agent/case_state.py`
- [ ] 实现 `src/mcp_tools/schemas.py`
- [ ] 所有 schema 可 JSON 序列化

## Phase 3: Mock backend and tools

- [ ] 实现 mock customers
- [ ] 实现 mock orders
- [ ] 实现 refund ledgers
- [ ] 实现 `get_customer`
- [ ] 实现 `lookup_order`
- [ ] 实现 `process_refund`
- [ ] 实现 `escalate_to_human`

## Phase 4: Business rules

- [ ] 实现 `MAX_AUTO_REFUND_CENTS = 20000`
- [ ] 实现自动退款资格判断
- [ ] 实现人工升级判断
- [ ] 实现高风险关键词检测
- [ ] 实现工具错误分类

## Phase 5: Agent orchestration

- [ ] 实现规则型意图识别
- [ ] 实现 `RuleBasedSupportAgent.handle_message`
- [ ] 支持退款流程
- [ ] 支持人工升级流程
- [ ] 支持澄清问题流程
- [ ] 预留 Claude Agent SDK adapter

## Phase 6: API

- [ ] 实现 `GET /health`
- [ ] 实现 `POST /chat`
- [ ] 实现请求/响应 schema
- [ ] API 错误不泄漏 traceback

## Phase 7: Tests

- [ ] `test_policy.py`
- [ ] `test_escalation.py`
- [ ] `test_refund_flow.py`
- [ ] `test_agent_flows.py`
- [ ] `test_api_contract.py`

## Phase 8: Documentation

- [ ] 更新 README
- [ ] 说明运行方式
- [ ] 说明测试方式
- [ ] 说明 mock 数据
- [ ] 说明后续如何接真实 MCP/Claude Agent SDK

## Final verification

```bash
pytest
uvicorn src.app:app --reload
```
