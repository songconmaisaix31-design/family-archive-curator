"""MCP stdio 服务端：把注册表接到 JSON-RPC 上。

stdout 只承载协议消息，日志一律走 stderr（见 ``curator/logging.py``）。
"""

from __future__ import annotations

import sys
from typing import Any, BinaryIO

from curator.config import Config
from curator.logging import get_logger
from curator.mcp import protocol
from curator.mcp.registry import SchemaError, ToolRegistry
from curator.memory.store import MemoryStore
from curator.tools import Context
from curator.tools import ledger_tools, memory_tools, photos_tools

log = get_logger("mcp.server")


def build_registry(ctx: Context) -> ToolRegistry:
    registry = ToolRegistry()
    photos_tools.register(registry, ctx)
    memory_tools.register(registry, ctx)
    ledger_tools.register(registry, ctx)
    _register_curator_tools(registry, ctx)
    return registry


def _register_curator_tools(registry: ToolRegistry, ctx: Context) -> None:
    """``curator.run_step`` 走 MCP 暴露，供宿主驱动整条流水线。"""

    def handler(args: dict[str, Any]) -> dict[str, Any]:
        # 延迟导入，避免 curator.mcp 与 curator.agents 循环依赖
        from curator.agents.pipeline import run_step

        run_id = ctx.resolve_run(args)
        library = args.get("library") or str(ctx.cfg.library)
        ctx.store.ensure_run(run_id, library)
        return run_step(
            ctx.store,
            run_id,
            library,
            target_count=int(args.get("target_count", ctx.cfg.target_count)),
            stage=args.get("stage"),
        )

    registry.register(
        name="curator.run_step",
        description="执行一个可重跑的策展步骤（缺省按记忆库推导下一步）。",
        input_schema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "library": {"type": "string"},
                "stage": {
                    "type": "string",
                    "enum": ["scan", "screen", "score", "dedupe", "select", "brief"],
                },
                "target_count": {"type": "integer", "minimum": 1},
            },
            "required": [],
        },
        handler=handler,
    )


def handle_message(registry: ToolRegistry, message: dict[str, Any]) -> dict[str, Any] | None:
    """处理单条 JSON-RPC 消息。通知（无 id）返回 None。"""
    req_id = message.get("id")
    method = message.get("method")
    params = message.get("params") or {}

    if message.get("jsonrpc") != protocol.JSONRPC_VERSION:
        if req_id is None:
            return None
        return protocol.make_error(req_id, protocol.INVALID_REQUEST, "jsonrpc 必须为 2.0")

    # 通知不需要回复
    if req_id is None and method is not None:
        log.debug("收到通知: %s", method)
        return None

    try:
        if method == "initialize":
            return protocol.make_response(req_id, protocol.make_initialize_result())

        if method == "ping":
            return protocol.make_response(req_id, {})

        if method == "tools/list":
            tools = [protocol.describe_tool(t) for t in registry.describe_all()]
            return protocol.make_response(req_id, {"tools": tools})

        if method == "tools/call":
            name = params.get("name")
            if not name:
                raise protocol.RpcError(protocol.INVALID_PARAMS, "缺少工具名 name")
            arguments = params.get("arguments") or {}
            try:
                result = registry.call(name, arguments)
            except KeyError:
                raise protocol.RpcError(protocol.METHOD_NOT_FOUND, f"未知工具: {name}")
            except SchemaError as exc:
                raise protocol.RpcError(protocol.INVALID_PARAMS, f"入参校验失败: {exc}")
            return protocol.make_response(req_id, protocol.tool_result(result))

        raise protocol.RpcError(protocol.METHOD_NOT_FOUND, f"未知方法: {method}")

    except protocol.RpcError as exc:
        return {"jsonrpc": protocol.JSONRPC_VERSION, "id": req_id, "error": exc.to_dict()}
    except FileNotFoundError as exc:
        return protocol.make_error(req_id, protocol.INTERNAL_ERROR, str(exc))
    except Exception as exc:  # noqa: BLE001 - 协议层必须兜底，不能崩
        log.exception("工具调用异常: %s", method)
        return protocol.make_error(req_id, protocol.INTERNAL_ERROR, f"{type(exc).__name__}: {exc}")


def serve(
    cfg: Config,
    stdin: BinaryIO | None = None,
    stdout: BinaryIO | None = None,
    framed: bool = False,
) -> int:
    """stdio 主循环。返回进程退出码。"""
    stdin = stdin or sys.stdin.buffer
    stdout = stdout or sys.stdout.buffer

    cfg.ensure_dirs()
    store = cfg.open_store()
    ctx = Context(cfg=cfg, store=store)
    registry = build_registry(ctx)

    log.info("MCP server 就绪：%d 个工具，db=%s", len(registry.names()), cfg.db_path)

    try:
        while True:
            try:
                message = protocol.read_message(stdin)
            except protocol.RpcError as exc:
                protocol.write_message(
                    stdout, {"jsonrpc": "2.0", "id": None, "error": exc.to_dict()}, framed
                )
                continue

            if message is None:
                log.info("stdin 关闭，退出")
                break

            if isinstance(message, list):
                # 批量请求：逐条处理，过滤掉通知
                replies = [r for r in (handle_message(registry, m) for m in message) if r]
                if replies:
                    protocol.write_message(stdout, replies, framed)
                continue

            reply = handle_message(registry, message)
            if reply is not None:
                protocol.write_message(stdout, reply, framed)
    except KeyboardInterrupt:
        log.info("收到中断信号，退出")
    finally:
        store.close()
    return 0
