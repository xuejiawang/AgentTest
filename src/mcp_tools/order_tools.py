from pydantic import ValidationError

from src.mcp_tools.mock_backend import ORDERS
from src.mcp_tools.schemas import LookupOrderInput, LookupOrderOutput, OrderData


def lookup_order(payload: LookupOrderInput | dict) -> LookupOrderOutput:
    try:
        data = payload if isinstance(payload, LookupOrderInput) else LookupOrderInput.model_validate(payload)
    except ValidationError:
        return LookupOrderOutput(ok=False, found=False, error_code="missing_order_id")
    if not data.order_id:
        return LookupOrderOutput(ok=False, found=False, error_code="missing_order_id")
    order = ORDERS.get(data.order_id)
    if not order:
        return LookupOrderOutput(ok=False, found=False, error_code="order_not_found")
    if order["status"] == "simulate_tool_failure":
        return LookupOrderOutput(ok=False, found=False, error_code="tool_unavailable")
    if order["customer_id"] != data.customer_id:
        return LookupOrderOutput(ok=False, found=True, order=OrderData.model_validate(order), error_code="order_customer_mismatch")
    return LookupOrderOutput(ok=True, found=True, order=OrderData.model_validate(order))
