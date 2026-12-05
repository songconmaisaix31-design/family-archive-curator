"""MCP 工具：记忆读写与状态重建。"""

from __future__ import annotations

from typing import Any

from curator.mcp.registry import ToolRegistry
from curator.memory.checkpoint import STAGES, reconstruct
from curator.tools import Context


def _memory_write(ctx: Context) -> Any:
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        run_id = ctx.resolve_run(args)
        kind = args["kind"]
        key = args["key"]
        payload = args.get("payload") or {}
        chunk_id = ctx.store.write(run_id, kind, key, payload, args.get("text"))
        return {"run_id": run_id, "kind": kind, "key": key, "chunk_id": chunk_id}

    return handler


def _memory_recall(ctx: Context) -> Any:
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        run_id = ctx.resolve_run(args)
        hits = ctx.store.recall(
            run_id,
            args["query"],
            kind=args.get("kind"),
            limit=int(args.get("limit", 8)),
        )
        return {"run_id": run_id, "query": args["query"], "count": len(hits), "hits": hits}

    return handler


def _memory_state(ctx: Context) -> Any:
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        run_id = ctx.resolve_run(args)
        state = reconstruct(ctx.store, run_id)
        return state

    return handler


def register(registry: ToolRegistry, ctx: Context) -> None:
    registry.register(
        name="memory.write",
        description="写入一个记忆块（照片记录 / 中间结果 / 简报）。同一 (run_id, kind, key) 覆盖。",
        input_schema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "kind": {
                    "type": "string",
                    "enum": ["photo", "screen", "score", "dedupe", "selection", "brief", "meta"],
                },
                "key": {"type": "string", "minLength": 1},
                "payload": {"type": "object"},
                "text": {"type": "string"},
            },
            "required": ["kind", "key"],
        },
        handler=_memory_write(ctx),
    )

    registry.register(
        name="memory.recall",
        description="混合检索（向量余弦 + 词法重合加权），供 Agent 拉取相关历史决策。",
        input_schema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "query": {"type": "string", "minLength": 1},
                "kind": {
                    "type": "string",
                    "enum": ["photo", "screen", "score", "dedupe", "selection", "brief", "meta"],
                },
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
            "required": ["query"],
        },
        handler=_memory_recall(ctx),
    )

    registry.register(
        name="memory.state",
        description="从记忆库重建指定 run 的状态（已完成阶段、下一步、台账统计）。用于幂等续跑。",
        input_schema={
            "type": "object",
            "properties": {"run_id": {"type": "string"}},
            "required": [],
        },
        handler=_memory_state(ctx),
    )


__all__ = ["register", "STAGES"]
