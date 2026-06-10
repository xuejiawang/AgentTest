from pydantic import ValidationError

from src.mcp_tools.mock_backend import ESCALATION_TICKETS
from src.mcp_tools.schemas import EscalateToHumanInput, EscalateToHumanOutput


def escalate_to_human(payload: EscalateToHumanInput | dict) -> EscalateToHumanOutput:
    try:
        data = payload if isinstance(payload, EscalateToHumanInput) else EscalateToHumanInput.model_validate(payload)
    except ValidationError:
        return EscalateToHumanOutput(ok=False, ticket_id=None, priority=None, status="failed", error_code="missing_reason_code")
    if not data.case_id:
        return EscalateToHumanOutput(ok=False, ticket_id=None, priority=None, status="failed", error_code="missing_case_id")
    if not data.reason_code:
        return EscalateToHumanOutput(ok=False, ticket_id=None, priority=None, status="failed", error_code="missing_reason_code")
    ticket_id = f"ticket_{len(ESCALATION_TICKETS) + 1001}"
    ESCALATION_TICKETS[ticket_id] = data.model_dump(mode="json") | {"ticket_id": ticket_id, "status": "created"}
    return EscalateToHumanOutput(ok=True, ticket_id=ticket_id, priority=data.priority, status="created")
