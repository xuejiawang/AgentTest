from __future__ import annotations

from pydantic import BaseModel


class Response:
    def __init__(self, status_code: int, body):
        """保存测试响应的状态码和响应体。"""
        self.status_code = status_code
        self._body = body

    def json(self):
        """返回 JSON 形式响应体，兼容 Pydantic 模型输出。"""
        if isinstance(self._body, BaseModel):
            return self._body.model_dump(mode="json")
        return self._body


class TestClient:
    __test__ = False
    def __init__(self, app):
        """初始化轻量测试客户端，直接持有应用实例。"""
        self.app = app

    def get(self, path: str):
        """直接调用已注册的 GET 路由并包装为 Response。"""
        func = self.app.routes[("GET", path)]
        return Response(200, func())

    def post(self, path: str, json=None):
        """直接调用已注册的 POST 路由，按注解构造请求模型。"""
        func = self.app.routes[("POST", path)]
        annotations = getattr(func, "__annotations__", {})
        if annotations:
            # 关键点：测试客户端模拟 FastAPI 的请求体模型解析。
            for name, model in annotations.items():
                if name == "return":
                    continue
                if isinstance(model, str):
                    model = func.__globals__.get(model, model)
                request = model.model_validate(json or {}) if hasattr(model, "model_validate") else (json or {})
                return Response(200, func(request))
        return Response(200, func())
