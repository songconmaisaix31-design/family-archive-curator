"""集中式配置。

只从环境变量读取（可选加载仓库根目录的 ``.env``），
不在代码里硬编码任何路径，方便 NAS 上以 systemd / 容器方式注入。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

#: 仓库根目录
ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """极简 .env 解析：KEY=VALUE，# 注释，已存在的环境变量优先。"""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            # 真实环境变量优先于 .env，便于部署时覆盖
            os.environ.setdefault(key, value)


def _get_str(name: str, default: str) -> str:
    value = os.environ.get(name)
    return default if value is None or value == "" else value


def _get_int(name: str, default: int, minimum: int | None = None) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"环境变量 {name} 必须是整数，当前为 {raw!r}") from exc
    if minimum is not None and value < minimum:
        raise ValueError(f"环境变量 {name} 不能小于 {minimum}，当前为 {value}")
    return value


def _get_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ValueError(f"环境变量 {name} 必须是浮点数，当前为 {raw!r}") from exc


@dataclass(frozen=True)
class Config:
    """不可变配置对象。"""

    db_path: Path
    library: Path
    out_dir: Path
    log_level: str
    embed_dim: int
    recall_alpha: float
    target_count: int

    def ensure_dirs(self) -> None:
        """创建数据与输出目录（不改动照片库）。"""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.out_dir.mkdir(parents=True, exist_ok=True)

    @property
    def ledger_path(self) -> Path:
        """决策台账的 JSONL 镜像位置。"""
        return self.out_dir / "ledger.jsonl"

    def open_store(self):
        """按当前配置打开记忆库（SQLite + JSONL 双写）。

        延迟导入以避免 config → memory → config 的循环依赖。
        """
        from curator.memory.store import MemoryStore

        self.ensure_dirs()
        return MemoryStore(
            self.db_path,
            embed_dim=self.embed_dim,
            alpha=self.recall_alpha,
            jsonl_path=self.ledger_path,
        )


def load_config(env_file: Path | None = None) -> Config:
    _load_dotenv(env_file if env_file is not None else ROOT / ".env")

    alpha = _get_float("CURATOR_RECALL_ALPHA", 0.65)
    if not 0.0 <= alpha <= 1.0:
        raise ValueError(f"CURATOR_RECALL_ALPHA 必须在 0-1 之间，当前为 {alpha}")

    cfg = Config(
        db_path=Path(_get_str("CURATOR_DB", str(ROOT / "var" / "memory.db"))),
        library=Path(_get_str("CURATOR_LIBRARY", str(ROOT / "var" / "library"))),
        out_dir=Path(_get_str("CURATOR_OUT", str(ROOT / "out"))),
        log_level=_get_str("CURATOR_LOG_LEVEL", "INFO").upper(),
        embed_dim=_get_int("CURATOR_EMBED_DIM", 256, minimum=8),
        recall_alpha=alpha,
        target_count=_get_int("CURATOR_TARGET_COUNT", 50, minimum=1),
    )
    return cfg
