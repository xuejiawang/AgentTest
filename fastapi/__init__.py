from __future__ import annotations

from typing import Callable


class FastAPI:
    def __init__(self, *args, **kwargs):
        """初始化轻量 FastAPI 兼容对象，保存路由映射。"""
        self.routes: dict[tuple[str, str], Callable] = {}

    async def __call__(self, scope, receive, send):
        """处理 ASGI 请求：按方法和路径分发到已注册的路由函数。"""
        if scope.get("type") != "http":
            return
        method = scope.get("method")
        path = scope.get("path")
        import json
        func = self.routes.get((method, path))
        if not func:
            # 关键点：未注册路由返回标准 JSON 404，满足测试客户端预期。
            await send({"type": "http.response.start", "status": 404, "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body", "body": b"{\"detail\":\"Not Found\"}"})
            return
        body = b""
        more = True
        while more:
            event = await receive()
            body += event.get("body", b"")
            more = event.get("more_body", False)
        if method == "POST":
            # 关键点：POST 请求按函数注解自动构造 Pydantic 请求模型。
            annotations = getattr(func, "__annotations__", {})
            request_data = json.loads(body.decode() or "{}")
            for name, model in annotations.items():
                if name == "return":
                    continue
                if isinstance(model, str):
                    model = func.__globals__.get(model, model)
                arg = model.model_validate(request_data) if hasattr(model, "model_validate") else request_data
                result = func(arg)
                break
            else:
                result = func()
        else:
            result = func()
        if hasattr(result, "model_dump"):
            result = result.model_dump(mode="json")
        # 关键点：使用 ensure_ascii=False，保证中文响应或注释相关字段不会被转义。
        payload = json.dumps(result, ensure_ascii=False).encode()
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": payload})

    def get(self, path: str):
        """注册 GET 路由装饰器。"""
        def decorator(func: Callable):
            """保存 GET 路由函数并原样返回，保持装饰器行为。"""
            self.routes[("GET", path)] = func
            return func
        return decorator

    def post(self, path: str, **kwargs):
        """注册 POST 路由装饰器，忽略本地兼容层暂不使用的额外参数。"""
        def decorator(func: Callable):
            """保存 POST 路由函数并原样返回，保持装饰器行为。"""
            self.routes[("POST", path)] = func
            return func
        return decorator
