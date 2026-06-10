from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from src.agent.support_agent import CustomerHint, SupportAgent

app = FastAPI(title="Customer Support Agent MVP")
agent = SupportAgent()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    session_id: str | None = None
    customer_hint: CustomerHint | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    case_state: dict[str, Any]
    action_taken: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    try:
        result = agent.handle_message(request.message, request.session_id, request.customer_hint)
        return ChatResponse(**result.__dict__)
    except Exception:
        session_id = request.session_id or "sess_error"
        return ChatResponse(
            session_id=session_id,
            reply="I’m sorry, but I’m having trouble accessing the support system right now. I’ll connect you with a specialist who can help.",
            case_state={"risk_reasons": ["internal_error"]},
            action_taken="escalated",
        )
