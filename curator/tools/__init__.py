"""工具层。

所有 MCP 工具的实现在这里。每个模块暴露 ``register(registry, ctx)``，
把 handler 闭包绑定到运行时上下文，**工具本身不持有状态**。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from curator.config import Config
from curator.memory.store import MemoryStore


@dataclass
class Context:
    """运行时上下文：配置 + 记忆库 + 默认 run_id。

    只装「依赖」，不装「状态」。状态永远在 ``MemoryStore`` 里。
    """

    cfg: Config
    store: MemoryStore
    run_id: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def resolve_run(self, args: dict[str, Any]) -> str:
        run_id = args.get("run_id") or self.run_id
        if not run_id:
            raise ValueError("缺少 run_id：请在参数中传入，或先设置默认 run")
        return str(run_id)

    def ledger_jsonl(self) -> str:
        return str(self.cfg.out_dir / "ledger.jsonl")


__all__ = ["Context", "photos", "memory_tools", "ledger_tools"]
