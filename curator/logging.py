"""结构化日志。

**所有日志一律写 stderr**：MCP 以 stdio 传 JSON-RPC，stdout 被协议独占，
往 stdout 打一行日志就会破坏协议流（宿主侧表现为「连接断开」）。
"""

from __future__ import annotations

import logging
import sys

_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARN": logging.WARNING,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
}

_FORMAT = "%(asctime)s %(levelname)-5s %(name)s | %(message)s"


def setup_logging(level: str = "INFO") -> logging.Logger:
    """配置根 logger，返回本包 logger。

    重复调用是安全的（不会叠加 handler）。
    """
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)

    handler = logging.StreamHandler(stream=sys.stderr)
    handler.setFormatter(logging.Formatter(_FORMAT, datefmt="%H:%M:%S"))
    root.addHandler(handler)
    root.setLevel(_LEVELS.get(level.upper(), logging.INFO))

    return logging.getLogger("curator")


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"curator.{name}")
