from pydantic import ValidationError

from src.mcp_tools.mock_backend import ORDERS
from src.mcp_tools.schemas import LookupOrderInput, LookupOrderOutput, OrderData


def lookup_order(payload: LookupOrderInput | dict) -> LookupOrderOutput:
    """查询订单 mock 数据：校验订单存在性和客户归属关系。"""
    try:
        # 关键点：工具输入校验失败时返回错误码，不把异常抛给智能体编排层。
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
    # 关键点：订单不属于当前客户时仍返回订单证据，但标记为不可自动处理。
    if order["customer_id"] != data.customer_id:
        return LookupOrderOutput(ok=False, found=True, order=OrderData.model_validate(order), error_code="order_customer_mismatch")
    return LookupOrderOutput(ok=True, found=True, order=OrderData.model_validate(order))
