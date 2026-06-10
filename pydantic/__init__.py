from __future__ import annotations

from copy import deepcopy
from typing import Any, get_args, get_origin, get_type_hints


class ValidationError(Exception):
    pass


class _FieldInfo:
    def __init__(self, default: Any = None, default_factory=None, **kwargs):
        self.default = default
        self.default_factory = default_factory
        self.kwargs = kwargs


def Field(default: Any = None, default_factory=None, **kwargs):
    return _FieldInfo(default=default, default_factory=default_factory, **kwargs)


def model_validator(*args, **kwargs):
    def decorator(func):
        func.__model_validator__ = True
        return func
    return decorator


class BaseModel:
    def __init__(self, **data: Any):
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
            if name not in hints:
                setattr(self, name, value)
        for attr in dir(self):
            method = getattr(self, attr)
            if callable(method) and getattr(method, "__model_validator__", False):
                try:
                    method()
                except Exception as exc:
                    raise ValidationError(str(exc)) from exc

    @classmethod
    def _all_hints(cls) -> dict[str, Any]:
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
        for base in cls.mro():
            if name in base.__dict__:
                value = base.__dict__[name]
                if isinstance(value, _FieldInfo):
                    if value.default_factory is not None:
                        return value.default_factory()
                    return deepcopy(value.default)
                return deepcopy(value)
        return _MISSING

    @classmethod
    def _coerce(cls, value: Any, annotation: Any) -> Any:
        if value is None:
            return None
        origin = get_origin(annotation)
        args = get_args(annotation)
        if origin in (list,):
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
            return annotation(**value)
        return value

    @classmethod
    def model_validate(cls, obj: Any):
        if isinstance(obj, cls):
            return obj
        if isinstance(obj, dict):
            return cls(**obj)
        if isinstance(obj, BaseModel):
            return cls(**obj.model_dump())
        raise ValidationError(f"cannot validate {type(obj)!r}")

    def model_dump(self, mode: str | None = None) -> dict[str, Any]:
        return {k: _dump(v) for k, v in self.__dict__.items() if not k.startswith("_")}

    def model_copy(self, update: dict[str, Any] | None = None):
        data = self.model_dump()
        if update:
            data.update(update)
        return self.__class__(**data)


def _dump(value: Any) -> Any:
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
