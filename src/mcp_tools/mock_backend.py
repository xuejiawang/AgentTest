from __future__ import annotations

from copy import deepcopy
from typing import Any

CUSTOMERS: dict[str, dict[str, Any]] = {
    "cus_verified_1": {
        "customer_id": "cus_verified_1",
        "email": "verified@example.com",
        "auth_level": "verified",
        "account_status": "active",
        "risk_flags": [],
        "allowed_actions": ["lookup_order", "process_refund", "escalate_to_human"],
    },
    "cus_unverified_1": {
        "customer_id": "cus_unverified_1",
        "email": "unverified@example.com",
        "auth_level": "unverified",
        "account_status": "active",
        "risk_flags": [],
        "allowed_actions": ["lookup_order", "escalate_to_human"],
    },
    "cus_chargeback_1": {
        "customer_id": "cus_chargeback_1",
        "email": "chargeback@example.com",
        "auth_level": "verified",
        "account_status": "active",
        "risk_flags": ["chargeback_history"],
        "allowed_actions": ["lookup_order", "escalate_to_human"],
    },
    "cus_fraud_1": {
        "customer_id": "cus_fraud_1",
        "email": "fraud@example.com",
        "auth_level": "verified",
        "account_status": "active",
        "risk_flags": ["fraud_flag"],
        "allowed_actions": ["lookup_order", "escalate_to_human"],
    },
}

ORDERS: dict[str, dict[str, Any]] = {
    "ord_1001": {
        "order_id": "ord_1001",
        "customer_id": "cus_verified_1",
        "status": "delivered",
        "amount_cents": 12900,
        "currency": "USD",
        "return_window": "inside",
        "refund_allowed": True,
        "max_refund_cents": 12900,
        "already_refunded_cents": 0,
    },
    "ord_high_value": {
        "order_id": "ord_high_value",
        "customer_id": "cus_verified_1",
        "status": "delivered",
        "amount_cents": 50000,
        "currency": "USD",
        "return_window": "inside",
        "refund_allowed": True,
        "max_refund_cents": 50000,
        "already_refunded_cents": 0,
    },
    "ord_risk_1": {
        "order_id": "ord_risk_1",
        "customer_id": "cus_chargeback_1",
        "status": "delivered",
        "amount_cents": 8900,
        "currency": "USD",
        "return_window": "inside",
        "refund_allowed": True,
        "max_refund_cents": 8900,
        "already_refunded_cents": 0,
    },
    "ord_other_customer": {
        "order_id": "ord_other_customer",
        "customer_id": "cus_other_1",
        "status": "delivered",
        "amount_cents": 9900,
        "currency": "USD",
        "return_window": "inside",
        "refund_allowed": True,
        "max_refund_cents": 9900,
        "already_refunded_cents": 0,
    },
    "ord_not_refundable": {
        "order_id": "ord_not_refundable",
        "customer_id": "cus_verified_1",
        "status": "delivered",
        "amount_cents": 15000,
        "currency": "USD",
        "return_window": "outside",
        "refund_allowed": False,
        "max_refund_cents": 0,
        "already_refunded_cents": 0,
    },
    "ord_already_refunded": {
        "order_id": "ord_already_refunded",
        "customer_id": "cus_verified_1",
        "status": "delivered",
        "amount_cents": 12900,
        "currency": "USD",
        "return_window": "inside",
        "refund_allowed": False,
        "max_refund_cents": 0,
        "already_refunded_cents": 12900,
    },
    "ord_tool_fail": {
        "order_id": "ord_tool_fail",
        "customer_id": "cus_verified_1",
        "status": "simulate_tool_failure",
        "amount_cents": 12900,
        "currency": "USD",
        "return_window": "inside",
        "refund_allowed": True,
        "max_refund_cents": 12900,
        "already_refunded_cents": 0,
    },
}

VALIDATED_REFUNDS: dict[str, dict[str, Any]] = {}
COMMITTED_REFUNDS: dict[str, dict[str, Any]] = {}
ESCALATION_TICKETS: dict[str, dict[str, Any]] = {}
AUDIT_LOG: list[dict[str, Any]] = []

_INITIAL_ORDERS = deepcopy(ORDERS)


def reset_runtime_state() -> None:
    """重置 mock 运行时状态：供测试在用例之间清空退款、工单和审计记录。"""
    # 关键点：先清空可变运行数据，确保测试之间不会互相污染。
    VALIDATED_REFUNDS.clear()
    COMMITTED_REFUNDS.clear()
    ESCALATION_TICKETS.clear()
    AUDIT_LOG.clear()
    # 关键点：订单数据会被退款流程修改，因此每次重置都恢复初始快照。
    ORDERS.clear()
    ORDERS.update(deepcopy(_INITIAL_ORDERS))
