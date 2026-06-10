from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from pydantic import BaseModel

from src.agent.case_state import CaseState, CustomerState, Intent, NextAction, OrderState
from src.agent.escalation import assess_escalation, update_case_risk
from src.agent.intent import classify_intent, extract_amount_cents, extract_order_id, infer_reason_code
from src.agent.policy import assess_refund_policy
from src.mcp_tools.customer_tools import get_customer
from src.mcp_tools.escalation_tools import escalate_to_human
from src.mcp_tools.order_tools import lookup_order
from src.mcp_tools.mock_backend import COMMITTED_REFUNDS
from src.mcp_tools.refund_tools import process_refund
from src.mcp_tools.schemas import EscalateToHumanInput, ProcessRefundInput


class CustomerHint(BaseModel):
    customer_id: str | None = None
    email: str | None = None
    order_id: str | None = None


@dataclass
class AgentResult:
    session_id: str
    reply: str
    case_state: dict[str, Any]
    action_taken: str


class SupportAgent:
    """Rule-based MVP with a reserved seam for future Claude Agent SDK orchestration."""

    def handle_message(self, message: str, session_id: str | None = None, customer_hint: CustomerHint | dict | None = None) -> AgentResult:
        session_id = session_id or f"sess_{uuid4().hex[:12]}"
        case = CaseState(case_id=f"case_{uuid4().hex[:12]}", session_id=session_id)
        hint = self._normalize_hint(customer_hint)
        request_id = f"req_{uuid4().hex[:12]}"

        case.intent, case.intent_confidence = classify_intent(message)
        case.requested_action = case.intent.value
        order_id = hint.order_id or extract_order_id(message)

        pre_risk = assess_escalation(message=message, intent_confidence=case.intent_confidence)
        if pre_risk.requires_human and "intent_low_confidence" not in pre_risk.reasons:
            case.risk = pre_risk
            return self._escalate(case, request_id, message, "high")

        if case.intent == Intent.unknown:
            case.missing_fields.append("issue_type")
            case.next_action = NextAction.ask_clarification
            return self._result(case, "I can help with that. Are you asking about a refund, return, charge, account access, or order status?", "asked_clarification")

        if not (hint.customer_id or hint.email):
            case.missing_fields.append("customer_lookup")
            case.next_action = NextAction.ask_clarification
            return self._result(case, "I can help with that. Could you share the order number so I can check this for you?", "asked_clarification")

        customer_out = self._call_with_retry(get_customer, {"customer_id": hint.customer_id, "email": hint.email, "request_id": request_id})
        if not customer_out.ok:
            case.tool_errors.append(customer_out.error_code or "tool_failure")
            update_case_risk(case, message)
            return self._escalate(case, request_id, message, "high")
        case.customer = CustomerState(
            customer_id=customer_out.customer_id,
            auth_level=customer_out.auth_level,
            account_status=customer_out.account_status,
            risk_flags=customer_out.risk_flags,
            allowed_actions=customer_out.allowed_actions,
        )

        update_case_risk(case, message)
        if case.risk.requires_human and case.intent in {Intent.refund_request, Intent.return_request, Intent.billing_dispute, Intent.account_issue}:
            return self._escalate(case, request_id, message, "high")

        if not order_id and case.intent in {Intent.refund_request, Intent.return_request, Intent.billing_dispute, Intent.order_status}:
            case.missing_fields.append("order_id")
            case.next_action = NextAction.ask_clarification
            return self._result(case, "I can help with that. Could you share the order number so I can check the options?", "asked_clarification")

        if order_id:
            order_out = self._call_with_retry(lookup_order, {"customer_id": case.customer.customer_id, "order_id": order_id, "request_id": request_id})
            if order_out.order:
                case.order = OrderState.model_validate(order_out.order.model_dump())
            if not order_out.ok:
                case.tool_errors.append(order_out.error_code or "tool_failure")
                update_case_risk(case, message)
                return self._escalate(case, request_id, message, "high")

        if case.intent == Intent.order_status and case.order:
            case.next_action = NextAction.respond
            return self._result(case, f"Your order {case.order.order_id} is currently {case.order.status}.", "responded")

        if case.intent in {Intent.return_request, Intent.billing_dispute, Intent.account_issue}:
            case.risk = assess_escalation(message=message, intent_confidence=case.intent_confidence, customer=case.customer, order=case.order)
            if case.risk.requires_human or case.intent in {Intent.billing_dispute, Intent.account_issue}:
                return self._escalate(case, request_id, message, "high" if case.risk.requires_human else "normal")
            case.next_action = NextAction.respond
            return self._result(case, "I can help review return options for this order. A specialist may follow up if anything needs a closer look.", "responded")

        if case.intent == Intent.refund_request and case.customer and case.order:
            reason_code = infer_reason_code(message)
            replay_prefix = f"{case.session_id}:{case.order.order_id}:{reason_code}:"
            replay = next((record for key, record in COMMITTED_REFUNDS.items() if key.startswith(replay_prefix)), None)
            if replay:
                case.metadata["refund_id"] = replay["refund_id"]
                case.requested_amount_cents = replay["amount_cents"]
                case.next_action = NextAction.respond
                return self._result(case, "I found that this refund has already been issued to the original payment method. It may take 5–10 business days to appear.", "refund_processed")

            amount_cents = extract_amount_cents(message) or max(0, case.order.max_refund_cents - case.order.already_refunded_cents)
            case.requested_amount_cents = amount_cents
            case.policy_assessment = assess_refund_policy(case.customer, case.order, amount_cents)
            update_case_risk(case, message)
            if case.risk.requires_human or not case.policy_assessment.eligible:
                return self._escalate(case, request_id, message, "high" if case.risk.requires_human else "normal")

            idem_key = f"{case.session_id}:{case.order.order_id}:{reason_code}:{amount_cents}"
            refund_payload = ProcessRefundInput(
                idempotency_key=idem_key,
                customer_id=case.customer.customer_id,
                order_id=case.order.order_id,
                amount_cents=amount_cents,
                currency=case.order.currency,
                reason_code=reason_code,
                mode="validate",
                request_id=request_id,
            )
            case.next_action = NextAction.validate_refund
            validate_out = self._call_with_retry(process_refund, refund_payload)
            if not validate_out.ok:
                case.tool_errors.append(validate_out.error_code or "tool_failure")
                update_case_risk(case, message)
                return self._escalate(case, request_id, message, "high")
            commit_payload = refund_payload.model_copy(update={"mode": "commit"})
            case.next_action = NextAction.process_refund
            commit_out = self._call_with_retry(process_refund, commit_payload)
            if not commit_out.ok:
                case.tool_errors.append(commit_out.error_code or "tool_failure")
                update_case_risk(case, message)
                return self._escalate(case, request_id, message, "high")
            case.metadata["refund_id"] = commit_out.refund_id
            case.next_action = NextAction.respond
            return self._result(case, "I’m sorry for the trouble. I’ve issued your refund to the original payment method. It may take 5–10 business days to appear.", "refund_processed")

        case.next_action = NextAction.ask_clarification
        return self._result(case, "I can help with that. Could you share the order number so I can check this for you?", "asked_clarification")

    def _normalize_hint(self, customer_hint: CustomerHint | dict | None) -> CustomerHint:
        if isinstance(customer_hint, CustomerHint):
            return customer_hint
        return CustomerHint.model_validate(customer_hint or {})

    def _call_with_retry(self, func, payload):
        first = func(payload)
        if first.ok or first.error_code not in {"tool_unavailable"}:
            return first
        return func(payload)

    def _escalate(self, case: CaseState, request_id: str, message: str, priority: str) -> AgentResult:
        if not case.risk.requires_human:
            update_case_risk(case, message)
        reason = case.risk.reasons[0] if case.risk.reasons else "needs_specialist_review"
        customer_message = "I’m going to connect you with a specialist who can review this request more closely. I’ve included the details you shared so you won’t need to repeat everything."
        case.next_action = NextAction.escalate_to_human
        out = escalate_to_human(EscalateToHumanInput(
            case_id=case.case_id,
            customer_id=case.customer.customer_id if case.customer else None,
            priority=priority,  # type: ignore[arg-type]
            reason_code=reason,
            summary="Customer support request needs specialist review.",
            evidence=[f"intent={case.intent.value}", *(f"reason={r}" for r in case.risk.reasons), *(f"tool_error={e}" for e in case.tool_errors)],
            recommended_next_step="Review the case details and contact the customer.",
            customer_visible_message=customer_message,
            request_id=request_id,
        ))
        if out.ok:
            case.metadata["ticket_id"] = out.ticket_id
        else:
            case.tool_errors.append(out.error_code or "escalation_failed")
        return self._result(case, customer_message, "escalated")

    def _result(self, case: CaseState, reply: str, action_taken: str) -> AgentResult:
        return AgentResult(session_id=case.session_id, reply=reply, case_state=case.public_dict(), action_taken=action_taken)
