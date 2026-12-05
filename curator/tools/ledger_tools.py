"""MCP 工具：决策台账读写。"""

from __future__ import annotations

from typing import Any

from curator.mcp.registry import ToolRegistry
from curator.tools import Context

#: 固定理由码清单（见 ADR-0003）
REASON_CODES = (
    "DROP_SCREENSHOT",
    "DROP_BLUR",
    "DROP_RECEIPT",
    "DROP_DUPLICATE",
    "PICK_EVENT_REPRESENTATIVE",
    "PICK_PERSON_BOOST",
    "PICK_TIME_COVERAGE",
    "SKIP_NO_CANDIDATE",
)

ACTIONS = ("keep", "drop", "merge", "pick", "skip")


def _ledger_append(ctx: Context) -> Any:
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        run_id = ctx.resolve_run(args)
        inserted = ctx.store.append_ledger(
            run_id,
            args["actor"],
            args["action"],
            args["target"],
            args["reason"],
            args.get("note", ""),
            args.get("evidence"),
            jsonl_path=ctx.ledger_jsonl(),
        )
        return {"run_id": run_id, "target": args["target"], "inserted": inserted}

    return handler


def _ledger_read(ctx: Context) -> Any:
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        run_id = ctx.resolve_run(args)
        rows = ctx.store.read_ledger(
            run_id,
            target=args.get("target"),
            reason=args.get("reason"),
            action=args.get("action"),
            limit=args.get("limit"),
        )
        return {
            "run_id": run_id,
            "count": len(rows),
            "rows": rows,
            "stats": ctx.store.ledger_stats(run_id),
        }

    return handler


def register(registry: ToolRegistry, ctx: Context) -> None:
    registry.register(
        name="ledger.append",
        description="追加一条决策记录。同一 (run_id, actor, target) 幂等，重跑不会重复追加。",
        input_schema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "actor": {
                    "type": "string",
                    "enum": ["screener", "grader", "deduper", "representor", "pipeline"],
                },
                "action": {"type": "string", "enum": list(ACTIONS)},
                "target": {"type": "string", "minLength": 1},
                "reason": {"type": "string", "enum": list(REASON_CODES)},
                "note": {"type": "string"},
                "evidence": {"type": "object"},
            },
            "required": ["actor", "action", "target", "reason"],
        },
        handler=_ledger_append(ctx),
    )

    registry.register(
        name="ledger.read",
        description="读取决策台账，可按 target / reason / action 过滤。支撑「为什么选这张」。",
        input_schema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "target": {"type": "string"},
                "reason": {"type": "string"},
                "action": {"type": "string", "enum": list(ACTIONS)},
                "limit": {"type": "integer", "minimum": 1},
            },
            "required": [],
        },
        handler=_ledger_read(ctx),
    )


__all__ = ["register", "REASON_CODES", "ACTIONS"]
