from pydantic import ValidationError

from src.mcp_tools.mock_backend import ESCALATION_TICKETS
from src.mcp_tools.schemas import EscalateToHumanInput, EscalateToHumanOutput


def escalate_to_human(payload: EscalateToHumanInput | dict) -> EscalateToHumanOutput:
    """创建人工升级 mock 工单：保存升级原因、证据和建议下一步。"""
    try:
        # 关键点：工单工具同样返回结构化错误，避免上层因校验异常中断。
        data = payload if isinstance(payload, EscalateToHumanInput) else EscalateToHumanInput.model_validate(payload)
    except ValidationError:
        return EscalateToHumanOutput(ok=False, ticket_id=None, priority=None, status="failed", error_code="missing_reason_code")
    if not data.case_id:
        return EscalateToHumanOutput(ok=False, ticket_id=None, priority=None, status="failed", error_code="missing_case_id")
    if not data.reason_code:
        return EscalateToHumanOutput(ok=False, ticket_id=None, priority=None, status="failed", error_code="missing_reason_code")
    # 关键点：mock 后端用递增编号模拟工单系统的 ticket_id。
    ticket_id = f"ticket_{len(ESCALATION_TICKETS) + 1001}"
    ESCALATION_TICKETS[ticket_id] = data.model_dump(mode="json") | {"ticket_id": ticket_id, "status": "created"}
    return EscalateToHumanOutput(ok=True, ticket_id=ticket_id, priority=data.priority, status="created")
