"""状态重建与幂等推进。

核心约定：**Agent 不持有状态**。
每一步开始 ``state = reconstruct(memory, run_id)``，
结束后 ``memory.commit(proposal)``。
因此「用同一 run_id 重跑」天然安全：已完成阶段会被跳过，
决策台账按 (run_id, actor, target) 去重，不会重复追加。
"""

from __future__ import annotations

from typing import Any

from curator.memory.store import MemoryStore

#: 流水线阶段（顺序即依赖）
STAGES: tuple[str, ...] = ("scan", "screen", "score", "dedupe", "select", "brief")

#: 每个阶段完成后写入的 chunk kind
STAGE_KIND = {
    "scan": "photo",
    "screen": "screen",
    "score": "score",
    "dedupe": "dedupe",
    "select": "selection",
    "brief": "brief",
}


def reconstruct(memory: MemoryStore, run_id: str) -> dict[str, Any]:
    """从记忆库重建 run 的完整状态。

    不读任何内存变量，完全由库内容推导，因此可在崩溃后任意时刻调用。
    """
    counts = {stage: memory.count(run_id, STAGE_KIND[stage]) for stage in STAGES}
    completed = [stage for stage in STAGES if is_stage_complete(memory, run_id, stage)]
    pending = [stage for stage in STAGES if not is_stage_complete(memory, run_id, stage)]

    return {
        "run_id": run_id,
        "run": memory.get_run(run_id),
        "counts": counts,
        "completed": completed,
        "pending": pending,
        "next": pending[0] if pending else None,
        "done": not pending,
        "ledger": memory.ledger_stats(run_id),
    }


def next_step(memory: MemoryStore, run_id: str) -> str | None:
    """返回下一步应执行的阶段名；全部完成时返回 None。

    依据是库中已有产物（或「已跳过」标记），而非内存计数器。
    """
    for stage in STAGES:
        if not is_stage_complete(memory, run_id, stage):
            return stage
    return None


def stage_index(stage: str) -> int:
    try:
        return STAGES.index(stage)
    except ValueError as exc:
        raise ValueError(f"未知阶段: {stage}，可选 {STAGES}") from exc


def skip_marker_key(stage: str) -> str:
    """「阶段已跳过」标记在 ``meta`` chunk 中的 key。"""
    return f"stage:{stage}"


def is_stage_complete(memory: MemoryStore, run_id: str, stage: str) -> bool:
    """阶段是否已推进。

    两种情况都算完成：
    1. 该阶段产物 kind 已有 chunk；
    2. 该阶段无候选而跳过，写了 ``meta`` 标记。

    第 2 条必不可少：空照片库时各阶段只写台账、不写产物 chunk，
    若只看 chunk 计数，``done`` 将永远为 False。
    """
    if memory.count(run_id, STAGE_KIND[stage]) > 0:
        return True
    return memory.get(run_id, "meta", skip_marker_key(stage)) is not None
