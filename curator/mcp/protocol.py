"""MCP 协议层：JSON-RPC 2.0 over stdio。

只实现本项目用到的子集：
- ``initialize``  握手，声明协议版本与能力
- ``tools/list``  列出工具
- ``tools/call``  调用工具
- ``ping``        保活

为什么手写而不用官方 SDK：本项目的硬约束是**零第三方运行时依赖**，
且 NAS 上无法保证能 pip install。协议本身足够简单。
"""

from __future__ import annotations

import json
import sys
from typing import Any, BinaryIO

JSONRPC_VERSION = "2.0"
PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "family-archive-curator"
SERVER_VERSION = "0.1.0"

# JSON-RPC 2.0 标准错误码
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


class RpcError(Exception):
    """携带 JSON-RPC 错误码的业务异常。"""

    def __init__(self, code: int, message: str, data: Any = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data

    def to_dict(self) -> dict[str, Any]:
        err: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.data is not None:
            err["data"] = self.data
        return err


def make_response(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": JSONRPC_VERSION, "id": req_id, "result": result}


def make_error(req_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": JSONRPC_VERSION, "id": req_id, "error": err}


def make_initialize_result() -> dict[str, Any]:
    return {
        "protocolVersion": PROTOCOL_VERSION,
        "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        "capabilities": {"tools": {"listChanged": False}},
    }


def read_message(stream: BinaryIO) -> dict[str, Any] | None:
    """从流中读一条消息。

    同时兼容两种帧格式：
    1. ``Content-Length: N`` 分帧（LSP 风格）
    2. 单行 JSON（便于 ``echo ... | curator mcp`` 手工调试）
    """
    first = stream.readline()
    if not first:
        return None

    line = first.decode("utf-8", errors="replace").strip()
    if not line:
        return None

    # 分帧头
    if line.lower().startswith("content-length:"):
        try:
            length = int(line.split(":", 1)[1].strip())
        except ValueError as exc:
            raise RpcError(PARSE_ERROR, f"Content-Length 无效: {line}") from exc
        # 跳过其余头部直到空行
        while True:
            header = stream.readline()
            if not header or header.strip() == b"":
                break
        body = stream.read(length)
        if not body:
            return None
        try:
            return json.loads(body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise RpcError(PARSE_ERROR, f"JSON 解析失败: {exc}") from exc

    # 单行 JSON
    try:
        return json.loads(line)
    except json.JSONDecodeError as exc:
        raise RpcError(PARSE_ERROR, f"JSON 解析失败: {exc}") from exc


def write_message(stream: BinaryIO, message: dict[str, Any], framed: bool = False) -> None:
    """写一条消息。默认单行 JSON（换行分隔），可切换为 Content-Length 分帧。"""
    body = json.dumps(message, ensure_ascii=False).encode("utf-8")
    if framed:
        stream.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii"))
        stream.write(body)
    else:
        stream.write(body + b"\n")
    stream.flush()


def describe_tool(tool: dict[str, Any]) -> dict[str, Any]:
    """把内部工具元组转成 MCP tools/list 的条目。"""
    return {
        "name": tool["name"],
        "description": tool["description"],
        "inputSchema": tool["input_schema"],
    }


def tool_result(payload: Any, is_error: bool = False) -> dict[str, Any]:
    """包装工具返回值。MCP 要求 content 数组。"""
    if isinstance(payload, str):
        text = payload
    else:
        text = json.dumps(payload, ensure_ascii=False, indent=2)
    return {
        "content": [{"type": "text", "text": text}],
        "isError": is_error,
    }


def _selftest() -> int:  # pragma: no cover - 手工排障用
    print(json.dumps(make_initialize_result(), ensure_ascii=False))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(_selftest())
