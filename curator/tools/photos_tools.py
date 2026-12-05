"""MCP 工具：照片库扫描（只读，无副作用）。"""

from __future__ import annotations

from typing import Any

from curator.mcp.registry import ToolRegistry
from curator.tools import Context
from curator.tools.photos import scan_library


def _library_scan(ctx: Context) -> Any:
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        root = args.get("root") or str(ctx.cfg.library)
        limit = args.get("limit")
        photos = scan_library(root, recursive=bool(args.get("recursive", True)), limit=limit)
        with_exif = sum(1 for p in photos if p.get("taken_source") == "exif")
        return {
            "root": root,
            "count": len(photos),
            "with_exif_time": with_exif,
            "fallback_mtime": len(photos) - with_exif,
            "photos": photos,
        }

    return handler


def register(registry: ToolRegistry, ctx: Context) -> None:
    registry.register(
        name="library.scan",
        description="只读扫描照片库，返回文件元数据与 EXIF 拍摄时间（EXIF 不可用则回退 mtime）。",
        input_schema={
            "type": "object",
            "properties": {
                "root": {"type": "string"},
                "recursive": {"type": "boolean"},
                "limit": {"type": "integer", "minimum": 1},
            },
            "required": [],
        },
        handler=_library_scan(ctx),
    )


__all__ = ["register"]
