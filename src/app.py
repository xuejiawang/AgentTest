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
    """健康检查接口：用于确认 API 进程已启动并可接收请求。"""
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """聊天入口：把外部请求交给支持智能体，并统一转换为 API 响应。"""
    try:
        # 关键点：正常路径只暴露智能体生成的结构化结果，保持与 API 契约一致。
        result = agent.handle_message(request.message, request.session_id, request.customer_hint)
        return ChatResponse(**result.__dict__)
    except Exception:
        # 关键点：兜底异常不能把内部错误、工具栈信息或系统细节暴露给客户。
        session_id = request.session_id or "sess_error"
        return ChatResponse(
            session_id=session_id,
            reply="I’m sorry, but I’m having trouble accessing the support system right now. I’ll connect you with a specialist who can help.",
            case_state={"risk_reasons": ["internal_error"]},
            action_taken="escalated",
        )
