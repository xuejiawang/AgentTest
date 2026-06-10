from __future__ import annotations

from pydantic import BaseModel


class Response:
    def __init__(self, status_code: int, body):
        self.status_code = status_code
        self._body = body

    def json(self):
        if isinstance(self._body, BaseModel):
            return self._body.model_dump(mode="json")
        return self._body


class TestClient:
    __test__ = False
    def __init__(self, app):
        self.app = app

    def get(self, path: str):
        func = self.app.routes[("GET", path)]
        return Response(200, func())

    def post(self, path: str, json=None):
        func = self.app.routes[("POST", path)]
        annotations = getattr(func, "__annotations__", {})
        if annotations:
            for name, model in annotations.items():
                if name == "return":
                    continue
                if isinstance(model, str):
                    model = func.__globals__.get(model, model)
                request = model.model_validate(json or {}) if hasattr(model, "model_validate") else (json or {})
                return Response(200, func(request))
        return Response(200, func())
