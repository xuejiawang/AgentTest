from __future__ import annotations

import re

from src.agent.case_state import Intent

ORDER_RE = re.compile(r"\b(ord_[A-Za-z0-9_]+)\b", re.IGNORECASE)
AMOUNT_RE = re.compile(r"\$\s*(\d+(?:\.\d{1,2})?)")


def classify_intent(message: str) -> tuple[Intent, float]:
    text = message.lower()
    if any(word in text for word in ["refund", "money back", "damaged", "not refundable"]):
        return Intent.refund_request, 0.92
    if any(word in text for word in ["return", "send back"]):
        return Intent.return_request, 0.86
    if any(word in text for word in ["charge", "billing", "dispute", "charged", "invoice"]):
        return Intent.billing_dispute, 0.84
    if any(word in text for word in ["login", "account", "password", "locked"]):
        return Intent.account_issue, 0.84
    if any(word in text for word in ["where is", "status", "tracking", "shipped"]):
        return Intent.order_status, 0.82
    return Intent.unknown, 0.4


def extract_order_id(message: str) -> str | None:
    match = ORDER_RE.search(message)
    return match.group(1) if match else None


def extract_amount_cents(message: str) -> int | None:
    match = AMOUNT_RE.search(message)
    if not match:
        return None
    return int(round(float(match.group(1)) * 100))


def infer_reason_code(message: str) -> str:
    text = message.lower()
    if "damaged" in text or "broken" in text:
        return "damaged_item"
    if "wrong" in text:
        return "wrong_item"
    if "charge" in text or "billing" in text:
        return "billing_dispute"
    return "customer_request"
