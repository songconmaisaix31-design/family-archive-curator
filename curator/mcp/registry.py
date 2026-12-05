"""工具注册表：``(name, description, input_schema, handler)`` 四元组 + 入参校验。

新增能力 = 注册一个工具，不改 Skill、不改协议层。
入参校验用 JSON Schema 的极小子集（type / required / properties /
enum / minimum / maximum / items），足以覆盖本项目全部工具，
且不引入 jsonschema 依赖。
"""

from __future__ import annotations

from typing import Any, Callable

Handler = Callable[[dict[str, Any]], Any]

_TYPES = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "array": list,
    "object": dict,
}


class SchemaError(ValueError):
    """入参不符合 schema。"""


def _check_type(value: Any, expected: str, path: str) -> None:
    py_type = _TYPES.get(expected)
    if py_type is None:
        raise SchemaError(f"{path}: 未知类型 {expected}")
    if expected == "integer" and isinstance(value, bool):
        raise SchemaError(f"{path}: 期望 integer，得到 boolean")
    if expected == "number" and isinstance(value, bool):
        raise SchemaError(f"{path}: 期望 number，得到 boolean")
    if not isinstance(value, py_type):
        raise SchemaError(f"{path}: 期望 {expected}，得到 {type(value).__name__}")


def validate(value: Any, schema: dict[str, Any], path: str = "$") -> None:
    """按极简 JSON Schema 校验，失败抛 SchemaError。"""
    expected = schema.get("type")
    if expected:
        _check_type(value, expected, path)

    if "enum" in schema and value not in schema["enum"]:
        raise SchemaError(f"{path}: 必须是 {schema['enum']} 之一，得到 {value!r}")

    if expected in ("integer", "number"):
        if "minimum" in schema and value < schema["minimum"]:
            raise SchemaError(f"{path}: 不能小于 {schema['minimum']}，得到 {value}")
        if "maximum" in schema and value > schema["maximum"]:
            raise SchemaError(f"{path}: 不能大于 {schema['maximum']}，得到 {value}")

    if expected == "string":
        if "minLength" in schema and len(value) < schema["minLength"]:
            raise SchemaError(f"{path}: 长度不能小于 {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            raise SchemaError(f"{path}: 长度不能大于 {schema['maxLength']}")

    if expected == "array":
        item_schema = schema.get("items")
        if item_schema:
            for idx, item in enumerate(value):
                validate(item, item_schema, f"{path}[{idx}]")

    if expected == "object":
        props = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                raise SchemaError(f"{path}: 缺少必填字段 {name}")
        for name, sub in props.items():
            if name in value:
                validate(value[name], sub, f"{path}.{name}")
        if schema.get("additionalProperties") is False:
            extra = set(value) - set(props)
            if extra:
                raise SchemaError(f"{path}: 不允许的字段 {sorted(extra)}")


class ToolRegistry:
    """工具注册表。"""

    def __init__(self) -> None:
        self._tools: dict[str, dict[str, Any]] = {}

    def register(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        handler: Handler,
    ) -> None:
        if name in self._tools:
            raise ValueError(f"工具重复注册: {name}")
        if not name or "." not in name:
            raise ValueError(f"工具名应为 'namespace.action' 形式，得到 {name!r}")
        self._tools[name] = {
            "name": name,
            "description": description,
            "input_schema": input_schema,
            "handler": handler,
        }

    def get(self, name: str) -> dict[str, Any] | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)

    def describe_all(self) -> list[dict[str, Any]]:
        return [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": t["input_schema"],
            }
            for t in (self._tools[n] for n in self.names())
        ]

    def call(self, name: str, arguments: dict[str, Any] | None) -> Any:
        """校验并调用。SchemaError 原样上抛，由协议层转成 INVALID_PARAMS。"""
        tool = self._tools.get(name)
        if tool is None:
            raise KeyError(f"未知工具: {name}")
        args = arguments or {}
        if not isinstance(args, dict):
            raise SchemaError("arguments 必须是 object")
        validate(args, tool["input_schema"])
        return tool["handler"](args)
