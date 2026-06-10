from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from src.mcp_tools.mock_backend import AUDIT_LOG, COMMITTED_REFUNDS, ORDERS, VALIDATED_REFUNDS
from src.mcp_tools.schemas import ProcessRefundInput, ProcessRefundOutput


def _fingerprint(data: ProcessRefundInput) -> dict[str, Any]:
    return {
        "customer_id": data.customer_id,
        "order_id": data.order_id,
        "amount_cents": data.amount_cents,
        "currency": data.currency,
        "reason_code": data.reason_code,
    }


def _same_params(stored: dict[str, Any], data: ProcessRefundInput) -> bool:
    return stored.get("fingerprint") == _fingerprint(data)


def _reject(code: str, amount: int | None = None, reason: str | None = None) -> ProcessRefundOutput:
    return ProcessRefundOutput(ok=False, status="rejected", refund_id=None, amount_cents=amount, reason=reason or code, error_code=code)


def process_refund(payload: ProcessRefundInput | dict) -> ProcessRefundOutput:
    try:
        data = payload if isinstance(payload, ProcessRefundInput) else ProcessRefundInput.model_validate(payload)
    except ValidationError:
        return _reject("missing_idempotency_key")

    if not data.idempotency_key:
        return _reject("missing_idempotency_key", data.amount_cents)
    if data.amount_cents <= 0:
        return _reject("invalid_amount", data.amount_cents)

    committed = COMMITTED_REFUNDS.get(data.idempotency_key)
    if committed:
        if not _same_params(committed, data):
            return _reject("idempotency_conflict", data.amount_cents)
        return ProcessRefundOutput(
            ok=True,
            status="succeeded",
            refund_id=committed["refund_id"],
            amount_cents=committed["amount_cents"],
            reason="idempotent_replay",
        )

    order = ORDERS.get(data.order_id)
    if not order:
        return _reject("order_not_refundable", data.amount_cents)
    if order["status"] == "simulate_tool_failure":
        return _reject("tool_unavailable", data.amount_cents)
    if order["customer_id"] != data.customer_id:
        return _reject("requires_human_approval", data.amount_cents)
    refundable_balance = max(0, int(order["max_refund_cents"]) - int(order["already_refunded_cents"]))
    if not order["refund_allowed"] or refundable_balance <= 0:
        return _reject("order_not_refundable", data.amount_cents)
    if data.amount_cents > refundable_balance:
        return _reject("amount_exceeds_order_balance", data.amount_cents)

    if data.mode == "validate":
        prior = VALIDATED_REFUNDS.get(data.idempotency_key)
        if prior and not _same_params(prior, data):
            return _reject("idempotency_conflict", data.amount_cents)
        VALIDATED_REFUNDS[data.idempotency_key] = {
            "fingerprint": _fingerprint(data),
            "amount_cents": data.amount_cents,
            "request_id": data.request_id,
        }
        AUDIT_LOG.append({"action": "refund_validate", "idempotency_key": data.idempotency_key, "request_id": data.request_id})
        return ProcessRefundOutput(ok=True, status="validated", refund_id=None, amount_cents=data.amount_cents, reason="eligible_for_auto_refund")

    validated = VALIDATED_REFUNDS.get(data.idempotency_key)
    if not validated:
        return _reject("validation_required_before_commit", data.amount_cents)
    if not _same_params(validated, data):
        return _reject("idempotency_conflict", data.amount_cents)

    refund_id = f"rf_{len(COMMITTED_REFUNDS) + 1001}"
    order["already_refunded_cents"] += data.amount_cents
    if order["already_refunded_cents"] >= order["amount_cents"]:
        order["refund_allowed"] = False
        order["max_refund_cents"] = order["already_refunded_cents"]
    COMMITTED_REFUNDS[data.idempotency_key] = {
        "fingerprint": _fingerprint(data),
        "refund_id": refund_id,
        "amount_cents": data.amount_cents,
        "request_id": data.request_id,
    }
    AUDIT_LOG.append({"action": "refund_commit", "idempotency_key": data.idempotency_key, "request_id": data.request_id, "refund_id": refund_id})
    return ProcessRefundOutput(ok=True, status="succeeded", refund_id=refund_id, amount_cents=data.amount_cents, reason="refund_processed")
