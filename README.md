# Customer Support Agent MVP

This repository implements a local, testable MVP of a customer support resolution agent for refunds, returns, billing disputes, account issues, and order status questions. It uses deterministic policy code plus mock MCP-style tools; it does **not** connect to production customer, order, ticketing, or payment systems.

## What is included

- FastAPI-compatible API with:
  - `GET /health`
  - `POST /chat`
- Rule-based intent detection with a reserved Claude Agent SDK integration seam in `src/agent/support_agent.py`.
- Deterministic refund policy in `src/agent/policy.py`.
- Deterministic human escalation logic in `src/agent/escalation.py`.
- Mock MCP tools:
  - `get_customer`
  - `lookup_order`
  - `process_refund`
  - `escalate_to_human`
- Offline pytest suite covering policy, escalation, refund idempotency, agent flows, and API contract.

## Install dependencies

Recommended in a fresh virtual environment:

```bash
python -m pip install -e '.[dev]'
```

The source tree also contains tiny compatibility shims for `pydantic` and `fastapi` so the test suite can run in restricted offline CI environments where packages cannot be downloaded. In a normal environment, install the dependencies above before running the service.

## Run tests

```bash
pytest
```

## Start the API

```bash
uvicorn src.app:app --reload
```

Then open:

```bash
curl http://localhost:8000/health
```

Expected response:

```json
{"status":"ok"}
```

## Example requests

### 1. Automatic low-risk refund

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "I want a refund for order ord_1001. It arrived damaged.",
    "session_id": "sess_demo_refund",
    "customer_hint": {"customer_id": "cus_verified_1", "order_id": "ord_1001"}
  }'
```

Expected `action_taken`: `refund_processed`.

### 2. High-risk escalation

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "Please refund order ord_high_value.",
    "session_id": "sess_demo_escalate",
    "customer_hint": {"customer_id": "cus_verified_1", "order_id": "ord_high_value"}
  }'
```

Expected `action_taken`: `escalated`.

### 3. Missing information clarification

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "I want a refund.",
    "session_id": "sess_demo_clarify"
  }'
```

Expected `action_taken`: `asked_clarification`.


## New teammate onboarding

For a detailed walkthrough of the codebase, business flows, safety boundaries, mock data, and debugging checklist, see [`docs/project_onboarding_guide.md`](docs/project_onboarding_guide.md).

## Safety notes

- Refunds require `validate` before `commit`.
- Duplicate `idempotency_key` values do not create duplicate refunds.
- Unverified identity, high refund amounts, risk flags, legal/regulatory keywords, ownership mismatches, and repeated tool failures escalate to a specialist.
- Customer replies do not expose internal thresholds, risk labels, tool stack errors, tracebacks, or system prompts.
