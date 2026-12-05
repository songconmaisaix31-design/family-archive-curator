"""Agent 抽象。

**无状态约定**：``step(state) -> Proposal`` 是纯函数。
Agent 实例本身不保存任何跨调用的数据；需要什么就从传入的 ``state`` 里取。
这样任何一步都能单独重跑，也能并行跑（彼此不共享内存）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Proposal:
    """一个 Agent 输出的待提交变更。

    ``chunks`` 与 ``ledger`` 都以「想写什么」描述，不直接操作数据库，
    由 ``MemoryStore.commit()`` 统一落库。
    """

    step: str
    chunks: list[dict[str, Any]] = field(default_factory=list)
    ledger: list[dict[str, Any]] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)
    skipped: bool = False
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "chunk_count": len(self.chunks),
            "ledger_count": len(self.ledger),
            "stats": self.stats,
            "skipped": self.skipped,
            "notes": self.notes,
        }


class Agent(Protocol):
    """所有 Agent 的协议。"""

    name: str

    def step(self, state: dict[str, Any]) -> Proposal:
        ...
