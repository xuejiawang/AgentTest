from __future__ import annotations

from typing import Callable


class FastAPI:
    def __init__(self, *args, **kwargs):
        self.routes: dict[tuple[str, str], Callable] = {}

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return
        method = scope.get("method")
        path = scope.get("path")
        import json
        func = self.routes.get((method, path))
        if not func:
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
        payload = json.dumps(result, ensure_ascii=False).encode()
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": payload})

    def get(self, path: str):
        def decorator(func: Callable):
            self.routes[("GET", path)] = func
            return func
        return decorator

    def post(self, path: str, **kwargs):
        def decorator(func: Callable):
            self.routes[("POST", path)] = func
            return func
        return decorator
