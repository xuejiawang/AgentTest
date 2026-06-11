from __future__ import annotations

from copy import deepcopy
from typing import Any, get_args, get_origin, get_type_hints


class ValidationError(Exception):
    pass


class _FieldInfo:
    def __init__(self, default: Any = None, default_factory=None, **kwargs):
        """保存字段默认值、默认工厂和额外字段参数。"""
        self.default = default
        self.default_factory = default_factory
        self.kwargs = kwargs


def Field(default: Any = None, default_factory=None, **kwargs):
    """创建轻量字段描述对象，兼容项目中使用的 Pydantic Field。"""
    return _FieldInfo(default=default, default_factory=default_factory, **kwargs)


def model_validator(*args, **kwargs):
    """标记模型校验方法，供 BaseModel 初始化后自动调用。"""
    def decorator(func):
        """给被装饰方法打上模型校验标记。"""
        func.__model_validator__ = True
        return func
    return decorator


class BaseModel:
    def __init__(self, **data: Any):
        """按类型注解初始化模型，并执行轻量类型转换和模型校验。"""
        hints = self._all_hints()
        for name, annotation in hints.items():
            if name.startswith("_"):
                continue
            if name in data:
                value = data[name]
            else:
                default = self._default_for(name)
                if default is _MISSING:
                    raise ValidationError(f"missing field: {name}")
                value = default
            setattr(self, name, self._coerce(value, annotation))
        for name, value in data.items():
            # 关键点：保留额外字段以兼容真实 Pydantic 的宽松输入场景。
            if name not in hints:
                setattr(self, name, value)
        for attr in dir(self):
            method = getattr(self, attr)
            if callable(method) and getattr(method, "__model_validator__", False):
                # 关键点：模型级校验失败统一转成 ValidationError，供工具层结构化处理。
                try:
                    method()
                except Exception as exc:
                    raise ValidationError(str(exc)) from exc

    @classmethod
    def _all_hints(cls) -> dict[str, Any]:
        """收集当前模型及父类的类型注解。"""
        hints: dict[str, Any] = {}
        for base in reversed(cls.mro()):
            if base is object:
                continue
            try:
                hints.update(get_type_hints(base))
            except Exception:
                hints.update(getattr(base, "__annotations__", {}))
        return hints

    @classmethod
    def _default_for(cls, name: str):
        """获取字段默认值；遇到 default_factory 时返回新对象。"""
        for base in cls.mro():
            if name in base.__dict__:
                value = base.__dict__[name]
                if isinstance(value, _FieldInfo):
                    # 关键点：default_factory 每次调用都生成新值，避免列表/字典共享。
                    if value.default_factory is not None:
                        return value.default_factory()
                    return deepcopy(value.default)
                return deepcopy(value)
        return _MISSING

    @classmethod
    def _coerce(cls, value: Any, annotation: Any) -> Any:
        """根据类型注解执行最小必要的递归转换。"""
        if value is None:
            return None
        origin = get_origin(annotation)
        args = get_args(annotation)
        if origin in (list,):
            # 关键点：列表元素继续递归转换，支持 list[BaseModel] 等嵌套结构。
            inner = args[0] if args else Any
            return [cls._coerce(v, inner) for v in value]
        if origin is dict:
            return dict(value)
        if origin is type(None):
            return None
        if origin is not None and str(origin).endswith("UnionType"):
            for arg in args:
                if arg is type(None) and value is None:
                    return None
                try:
                    return cls._coerce(value, arg)
                except Exception:
                    pass
            return value
        if origin is not None and "Union" in str(origin):
            for arg in args:
                if arg is type(None) and value is None:
                    return None
                try:
                    return cls._coerce(value, arg)
                except Exception:
                    pass
            return value
        if isinstance(annotation, type) and issubclass(annotation, BaseModel) and isinstance(value, dict):
            # 关键点：嵌套模型输入为 dict 时自动构造成对应 BaseModel 子类。
            return annotation(**value)
        return value

    @classmethod
    def model_validate(cls, obj: Any):
        """从同类实例、字典或其他 BaseModel 实例构造当前模型。"""
        if isinstance(obj, cls):
            return obj
        if isinstance(obj, dict):
            return cls(**obj)
        if isinstance(obj, BaseModel):
            return cls(**obj.model_dump())
        raise ValidationError(f"cannot validate {type(obj)!r}")

    def model_dump(self, mode: str | None = None) -> dict[str, Any]:
        """导出模型字典，递归处理嵌套模型、列表、字典和枚举值。"""
        return {k: _dump(v) for k, v in self.__dict__.items() if not k.startswith("_")}

    def model_copy(self, update: dict[str, Any] | None = None):
        """复制当前模型，并可覆盖指定字段。"""
        data = self.model_dump()
        if update:
            data.update(update)
        return self.__class__(**data)


def _dump(value: Any) -> Any:
    """递归转换模型内部值为可 JSON 序列化的基础类型。"""
    if isinstance(value, BaseModel):
        return value.model_dump()
    if isinstance(value, list):
        return [_dump(v) for v in value]
    if isinstance(value, dict):
        return {k: _dump(v) for k, v in value.items()}
    if hasattr(value, "value"):
        return value.value
    return value


class _Missing:
    pass


_MISSING = _Missing()
