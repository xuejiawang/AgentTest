from pydantic import ValidationError

from src.mcp_tools.mock_backend import CUSTOMERS
from src.mcp_tools.schemas import GetCustomerInput, GetCustomerOutput


def get_customer(payload: GetCustomerInput | dict) -> GetCustomerOutput:
    """查询客户 mock 数据：按 customer_id 或 email 返回结构化客户信息。"""
    try:
        # 关键点：所有工具入口都先用 Pydantic 校验输入，失败时返回结构化错误。
        data = payload if isinstance(payload, GetCustomerInput) else GetCustomerInput.model_validate(payload)
    except ValidationError:
        return GetCustomerOutput(ok=False, found=False, error_code="missing_lookup_key")

    if data.customer_id == "cus_tool_fail":
        return GetCustomerOutput(ok=False, found=False, error_code="tool_unavailable")

    customer = None
    # 关键点：优先使用稳定 customer_id 查询，必要时再按 email 兜底。
    if data.customer_id:
        customer = CUSTOMERS.get(data.customer_id)
    if not customer and data.email:
        customer = next((c for c in CUSTOMERS.values() if c.get("email") == data.email), None)
    if not customer:
        return GetCustomerOutput(ok=False, found=False, error_code="customer_not_found")
    return GetCustomerOutput(ok=True, found=True, **{k: v for k, v in customer.items() if k != "email"})
