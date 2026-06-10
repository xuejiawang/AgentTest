from src.mcp_tools.mock_backend import COMMITTED_REFUNDS
from src.mcp_tools.refund_tools import process_refund


def payload(**kwargs):
    base = {
        "idempotency_key": "case_123:ord_1001:damaged_item",
        "customer_id": "cus_verified_1",
        "order_id": "ord_1001",
        "amount_cents": 12900,
        "currency": "USD",
        "reason_code": "damaged_item",
        "mode": "validate",
        "request_id": "req_123",
    }
    base.update(kwargs)
    return base


def test_validate_success():
    out = process_refund(payload())
    assert out.ok
    assert out.status == "validated"


def test_commit_without_validate_fails():
    out = process_refund(payload(mode="commit"))
    assert not out.ok
    assert out.error_code == "validation_required_before_commit"


def test_commit_after_validate_succeeds():
    process_refund(payload())
    out = process_refund(payload(mode="commit"))
    assert out.ok
    assert out.status == "succeeded"
    assert len(COMMITTED_REFUNDS) == 1


def test_duplicate_idempotency_key_returns_same_refund_id():
    process_refund(payload())
    first = process_refund(payload(mode="commit"))
    second = process_refund(payload(mode="commit"))
    assert second.ok
    assert second.refund_id == first.refund_id
    assert second.reason == "idempotent_replay"
    assert len(COMMITTED_REFUNDS) == 1


def test_same_idempotency_key_with_different_params_conflicts():
    process_refund(payload())
    out = process_refund(payload(amount_cents=1000))
    assert not out.ok
    assert out.error_code == "idempotency_conflict"


def test_invalid_amount_rejected():
    out = process_refund(payload(amount_cents=0))
    assert not out.ok
    assert out.error_code == "invalid_amount"
