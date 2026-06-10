from fastapi.testclient import TestClient

from src import app as app_module
from src.app import app

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_chat_response_contains_contract_fields():
    response = client.post("/chat", json={
        "message": "I want a refund for order ord_1001. It arrived damaged.",
        "session_id": "sess_api",
        "customer_hint": {"customer_id": "cus_verified_1", "order_id": "ord_1001"},
    })
    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == "sess_api"
    assert body["reply"]
    assert body["case_state"]["case_id"]
    assert body["action_taken"] in {"refund_processed", "escalated", "asked_clarification", "responded"}


def test_unknown_errors_do_not_leak_traceback(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("secret traceback details")

    monkeypatch.setattr(app_module.agent, "handle_message", boom)
    response = client.post("/chat", json={"message": "hello", "session_id": "sess_err"})
    assert response.status_code == 200
    body = response.json()
    assert body["action_taken"] == "escalated"
    assert "traceback" not in body["reply"].lower()
    assert "secret" not in body["reply"].lower()
